"""唐若怀 | Walk-forward anomaly screening (3sigma, IQR, IsolationForest, and contamination-resistant MAD) and release-window comparisons."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parent


def roll(df: pd.DataFrame, z_thresh: float = 3.5, mad_floor: float = 0.15) -> pd.DataFrame:
    df = df.sort_values("day").reset_index(drop=True)
    y = df["downloads"].to_numpy(dtype=float)
    n = len(y)
    # Naive weekday median for baseline comparisons (3sigma, IQR, IsolationForest)
    s_y = pd.Series(y)
    weekday = pd.concat([s_y.shift(k) for k in (7, 14, 21, 28)], axis=1).median(axis=1, skipna=False)
    z_naive = np.log((s_y + 1.0) / (weekday + 1.0))
    if z_naive.first_valid_index() != 28 or z_naive.iloc[28:].isna().any():
        raise RuntimeError("Invalid weekday baseline warm-up")

    # Contamination-resistant causal baseline for MAD robust screening
    clean_y = y.copy()
    clean_z = np.full(n, np.nan, dtype=float)
    mad_flag = np.zeros(n, dtype=bool)
    clean_hist: list[float] = []
    for i in range(28, n):
        base = float(np.median([clean_y[i - 7], clean_y[i - 14], clean_y[i - 21], clean_y[i - 28]]))
        zi = float(np.log((y[i] + 1.0) / (base + 1.0)))
        clean_z[i] = zi
        if len(clean_hist) >= 14:
            arr = np.asarray(clean_hist[-56:], dtype=float)
            med = float(np.median(arr))
            mad = max(mad_floor, 1.4826 * float(np.median(np.abs(arr - med))))
            is_anom = abs(zi - med) / mad > z_thresh
        else:
            is_anom = abs(zi) > np.log(4.0)
        mad_flag[i] = is_anom
        if is_anom:
            clean_y[i] = base
        else:
            clean_hist.append(zi)

    result = []
    for start in range(84, n, 7):
        train = z_naive.iloc[start - 56:start].to_numpy()
        test = z_naive.iloc[start:start + 7].to_numpy()
        lo, hi = np.quantile(train, [0.25, 0.75])
        anomaly = IsolationForest(n_estimators=100, contamination=0.02, random_state=42).fit(train[:, None])
        frame = df.iloc[start:start + 7][["day", "tool", "downloads"]].copy()
        frame["train_until"] = df["day"].iloc[start - 1]
        frame["ratio"] = np.exp(clean_z[start:start + 7])
        frame["mean3sd"] = np.abs(test - train.mean()) > 3.0 * train.std(ddof=1)
        frame["iqr"] = (test < lo - 1.5 * (hi - lo)) | (test > hi + 1.5 * (hi - lo))
        frame["forest"] = anomaly.predict(test[:, None]) == -1
        frame["mad_robust"] = mad_flag[start:start + 7]
        result.append(frame)
    return pd.concat(result, ignore_index=True)


def run() -> None:
    d = pd.read_csv(ROOT / "daily.csv")
    flags = pd.concat([roll(g) for _, g in d.groupby("tool")], ignore_index=True)
    if not (flags["day"] > flags["train_until"]).all():
        raise RuntimeError("Future leakage detected in walk-forward splits")
    flags.to_csv(ROOT / "walkforward.csv", index=False, float_format="%.6f")
    methods = ["mean3sd", "iqr", "forest", "mad_robust"]
    print("flags\n", flags.groupby("tool")[methods].sum())
    print("\nCodex May window:")
    print(flags.query("tool=='Codex' and '2026-04-30'<=day<='2026-05-26' and (mean3sd or iqr or forest or mad_robust)").to_string(index=False))

    wide = d.pivot(index="day", columns="tool", values="downloads").sort_index()
    wide.index = pd.to_datetime(wide.index)
    wide.div(wide.sum(axis=1), axis=0).resample("MS").mean().to_csv(ROOT / "mean_daily_share.csv", float_format="%.6f")

    events = pd.read_csv(ROOT / "releases.csv")
    reports = []
    for day in sorted(set(events["npm_utc"].str[:10])):
        i = wide.index.get_loc(pd.Timestamp(day))
        if i < 7 or i + 7 > len(wide):
            continue
        before, after = wide.iloc[i - 7:i].sum(), wide.iloc[i:i + 7].sum()
        row = {"day": day, "before": before["Codex"], "after": after["Codex"], "share": after["Codex"] / after.sum()}
        row.update((after / before).to_dict())
        reports.append(row)
    windows = pd.DataFrame(reports)
    windows.to_csv(ROOT / "windows.csv", index=False, float_format="%.7f")
    print("events / median:", len(windows), round(float(windows["Codex"].median()), 4))


if __name__ == "__main__":
    run()
