"""唐若怀 · npm CLI 下载观察与抗污染异常监测。默认读取固定快照，--fetch 重取同一时间段。"""
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
import json
import sqlite3
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
PACKAGES = {
    "Codex": "@openai/codex",
    "Claude": "@anthropic-ai/claude-code",
    "Gemini": "@google/gemini-cli",
    "OpenCode": "opencode-ai",
}
DATES = pd.date_range("2026-01-01", "2026-11-30").strftime("%Y-%m-%d").tolist()


def read(tool: str, package: str, fetch: bool = False) -> pd.DataFrame:
    path = ROOT / "raw" / f"{tool}.json"
    url = "https://api.npmjs.org/downloads/range/2026-01-01:2026-11-30/" + quote(package, safe="@")
    if fetch:
        with urlopen(url, timeout=20) as resp:
            raw_bytes = resp.read()
        data = json.loads(raw_bytes)
    else:
        data = json.loads(path.read_bytes())
    frame = pd.DataFrame(data["downloads"]).sort_values("day").reset_index(drop=True)
    if (
        data.get("package") != package
        or frame.day.tolist() != DATES
        or not pd.api.types.is_integer_dtype(frame.downloads)
        or frame.downloads.min() < 0
    ):
        raise ValueError(f"Invalid daily series: {tool}")
    if fetch:
        path.write_text(json.dumps(data), encoding="utf8")
    return frame.assign(tool=tool)


def detect(df: pd.DataFrame, z_thresh: float = 3.5, mad_floor: float = 0.15) -> pd.DataFrame:
    """Contamination-resistant causal weekday baseline + rolling MAD Modified Z-score.

    Replaces previously flagged anomalies with their expected baseline before computing
    subsequent matching-weekday medians, preventing spike-induced echo false positives.
    """
    df = df.sort_values("day").reset_index(drop=True)
    y = df["downloads"].to_numpy(dtype=float)
    n = len(y)
    clean_y = y.copy()
    ratios = np.full(n, np.nan, dtype=float)
    flags = np.zeros(n, dtype=bool)
    clean_residuals: list[float] = []

    for i in range(28, n):
        base = float(np.median([clean_y[i - 7], clean_y[i - 14], clean_y[i - 21], clean_y[i - 28]]))
        ratio = (y[i] + 1.0) / (base + 1.0)
        ratios[i] = ratio
        z_log = float(np.log(ratio))
        window = clean_residuals[-56:]
        if len(window) >= 14:
            arr = np.asarray(window, dtype=float)
            med = float(np.median(arr))
            mad = max(mad_floor, 1.4826 * float(np.median(np.abs(arr - med))))
            is_anom = abs(z_log - med) / mad > z_thresh
        else:
            is_anom = abs(z_log) > np.log(4.0)
        flags[i] = is_anom
        if is_anom:
            clean_y[i] = base
        else:
            clean_residuals.append(z_log)

    return df.assign(ratio=ratios, flag=flags)


def run(fetch: bool = False) -> None:
    daily = pd.concat([detect(read(k, v, fetch)) for k, v in PACKAGES.items()], ignore_index=True)
    with sqlite3.connect(":memory:") as db:
        daily.to_sql("daily", db, index=False)
        m = pd.read_sql((ROOT / "monthly.sql").read_text(encoding="utf8"), db)
        m.to_sql("monthly", db, index=False)
        parts = pd.read_sql((ROOT / "compare.sql").read_text(encoding="utf8"), db)
        weeks = pd.read_sql((ROOT / "weeks.sql").read_text(encoding="utf8"), db)

    month_keys = ["tool", daily.day.str[:7].rename("month")]
    last21 = daily.sort_values("day").groupby(month_keys).tail(21)
    reference = last21.groupby(["tool", last21.day.str[:7]]).downloads.sum()
    if list(reference.index) != list(zip(weeks.tool, weeks.month)):
        raise RuntimeError("weeks.sql index mismatch")
    np.testing.assert_array_equal(weeks.volume, reference)
    np.testing.assert_allclose(weeks.growth, reference.groupby(level=0).pct_change())
    weeks.to_csv(ROOT / "weeks.csv", index=False)

    for k, sub in parts.groupby("k"):
        early = daily.day.str[-2:].astype(int) <= k

        def _monthly(mask, agg):
            sub_df = daily[mask]
            return sub_df.groupby(["tool", sub_df.day.str[:7]]).downloads.agg(agg)

        begin = _monthly(early, "sum").groupby(level=0).diff().dropna()
        rest = _monthly(~early, "mean").groupby(level=0).pct_change().dropna()
        if list(begin.index) != list(zip(sub.tool, sub.month)):
            raise RuntimeError(f"compare.sql index mismatch for k={k}")
        np.testing.assert_allclose(sub.early_change, begin)
        np.testing.assert_allclose(sub.rest_growth, rest)
    parts.to_csv(ROOT / "compare.csv", index=False)

    groups = daily.groupby(["tool", daily.day.str[:7]])
    check = groups.downloads.agg(["sum", "median"])
    np.testing.assert_allclose(check, m[["total", "typical"]])
    np.testing.assert_allclose(check.groupby(level=0).pct_change(), m[["growth", "shift"]])
    daily.to_csv(ROOT / "daily.csv", index=False)
    m.to_csv(ROOT / "monthly.csv", index=False)

    # Secondary check: Codex window sensitivity
    codex = daily[daily.tool == "Codex"].set_index("day")
    may_14 = float(codex.loc["2026-05-18":"2026-05-31", "downloads"].sum())
    jun_14 = float(codex.loc["2026-06-17":"2026-06-30", "downloads"].sum())
    last14_growth = jun_14 / may_14 - 1.0

    may = codex.loc["2026-05-11":"2026-05-31", "downloads"]
    jun = codex.loc["2026-06-10":"2026-06-30", "downloads"]
    last21 = jun.mean() / may.mean() - 1
    omit_one = jun.mean() / may.drop("2026-05-11").mean() - 1
    lines = ["# 下载异常复核清单", "", "## 总量与日中位数方向相反的月份", ""]
    for row in m[m.growth * m["shift"] < 0].itertuples():
        lines.append(f"- {row.tool} {row.month} ｜总量 {row.growth:+.2%}，日中位数 {row.shift:+.2%}")
    lines += [
        "",
        "## Codex 5–6 月二次脉冲敏感性复核",
        "",
        f"- 两月各取最后 21 天，6 月日均环比 **{last21:+.2%}**。仅剔除 5 月 11 日后按各自天数重算，日均环比 **{omit_one:+.2%}**。",
        f"- 两月各取最后 14 天（5/18–5/31 与 6/17–6/30），6 月日均环比 **{last14_growth:+.2%}**。两个月的起始日期均有变化。",
        "",
        "## MAD 异常候选（倍数以校正过高峰的过去四周同一星期几中位数为基准）",
        "",
    ]
    for row in daily[daily.flag].itertuples():
        lines.append(f"- {row.day} {row.tool} · {row.downloads:,} 次 · {row.ratio:.2f} 倍")
    (ROOT / "brief.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(f"daily={len(daily)} monthly={len(m)} flags={int(daily.flag.sum())} codex_last14={last14_growth:+.4%}")


if __name__ == "__main__":
    run("--fetch" in sys.argv)
