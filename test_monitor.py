"""Unit tests for npm CLI download ETL, SQL views, and contamination-resistant MAD detector."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import sqlite3
import pandas as pd

import monitor


class TestMonitor(TestCase):
    def test_dates(self):
        for name, pkg in monitor.PACKAGES.items():
            self.assertEqual(len(monitor.read(name, pkg)), 334)

    def test_missing(self):
        payload = b'{"package":"test","downloads":[{"day":"2026-01-01","downloads":1}]}'
        with patch.object(Path, "read_bytes", return_value=payload):
            with self.assertRaises(ValueError):
                monitor.read("test", "test")

    def test_detect_catches_surge_and_avoids_echo_false_positives(self):
        codex_raw = monitor.read("Codex", monitor.PACKAGES["Codex"])
        scored = monitor.detect(codex_raw).set_index("day")
        self.assertFalse(scored.iloc[:28]["flag"].any())
        for surge_day in ("2026-04-30", "2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04", "2026-05-05", "2026-05-06", "2026-05-11"):
            self.assertTrue(bool(scored.loc[surge_day, "flag"]), surge_day)
        for echo_monday in ("2026-05-18", "2026-05-25", "2026-06-01"):
            self.assertFalse(bool(scored.loc[echo_monday, "flag"]), echo_monday)

    def test_summary(self):
        df = pd.read_csv(monitor.ROOT / "monthly.csv")
        self.assertEqual(len(df), 44)
        codex = df[df.tool == "Codex"].set_index("month")
        self.assertAlmostEqual(codex.loc["2026-05", "first6"], 0.83731, 4)
        self.assertAlmostEqual(codex.loc["2026-06", "growth"], -0.799015, 5)
        self.assertAlmostEqual(codex.loc["2026-06", "shift"], 0.10615, 4)

    def test_flags(self):
        df = pd.read_csv(monitor.ROOT / "daily.csv")
        self.assertFalse(df.groupby("tool").head(28)["flag"].any())
        self.assertEqual(int(df["flag"].sum()), 23)

    def test_split(self):
        frame = pd.read_csv(monitor.ROOT / "compare.csv")
        self.assertEqual(len(frame), 120)
        self.assertFalse(frame.duplicated(["tool", "month", "k"]).any())
        r = frame.query("tool=='Codex' and month=='2026-06' and k==6").iloc[0]
        self.assertEqual(r.total_change, -191269484)
        self.assertEqual(r.early_change, -190668050)
        self.assertEqual(r.rest_change, -601434)
        self.assertAlmostEqual(r.early_fraction, 0.9969, 4)
        self.assertAlmostEqual(r.rest_growth, 0.0256, 4)

    def test_zero_net_change_and_month_gap(self):
        d = pd.DataFrame({
            "day": ["2026-01-01", "2026-01-10", "2026-02-01", "2026-02-10", "2026-04-01"],
            "tool": ["example"] * 5,
            "downloads": [5, 15, 10, 10, 30],
        })
        with sqlite3.connect(":memory:") as db:
            d.to_sql("daily", db, index=False)
            m = pd.read_sql((monitor.ROOT / "monthly.sql").read_text(encoding="utf8"), db)
            self.assertTrue(pd.isna(m.set_index("month").loc["2026-04", "growth"]))
            m.to_sql("monthly", db, index=False)
            r = pd.read_sql((monitor.ROOT / "compare.sql").read_text(encoding="utf8"), db)
            self.assertEqual(len(r), 3)
            self.assertTrue(r.early_fraction.isna().all())

    def test_equal_weekday_mix(self):
        data = pd.read_csv(monitor.ROOT / "daily.csv", parse_dates=["day"])
        weeks = pd.read_csv(monitor.ROOT / "weeks.csv")
        self.assertEqual(len(weeks), 44)
        for r in weeks.itertuples():
            d = data[(data.tool == r.tool) & data.day.between(r.start_day, r.end_day)]
            self.assertEqual(d.day.dt.day_of_week.value_counts().to_dict(), dict.fromkeys(range(7), 3))
            self.assertEqual(int(d.downloads.sum()), int(r.volume))

    def test_incomplete_window(self):
        data = pd.read_csv(monitor.ROOT / "daily.csv")
        with sqlite3.connect(":memory:") as db:
            data[data.day != "2026-02-18"].to_sql("daily", db, index=False)
            weeks = pd.read_sql((monitor.ROOT / "weeks.sql").read_text(encoding="utf8"), db)
            self.assertFalse((weeks.month == "2026-02").any())
            self.assertTrue(weeks.loc[weeks.month == "2026-03", "growth"].isna().all())
