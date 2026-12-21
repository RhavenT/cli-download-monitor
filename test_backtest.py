"""Unit tests for walk-forward anomaly screening and release-window comparisons."""
from unittest import TestCase
import pandas as pd

import backtest


class TestForward(TestCase):
    def test_no_future(self):
        d = pd.read_csv(backtest.ROOT / "daily.csv").query("tool=='Codex'").iloc[:99].copy()
        a = backtest.roll(d)
        d.loc[d.index[-1], "downloads"] *= 500
        b = backtest.roll(d)
        pd.testing.assert_frame_equal(a.iloc[:-1], b.iloc[:-1])

    def test_window(self):
        r = pd.read_csv(backtest.ROOT / "windows.csv").set_index("day").loc["2026-04-30"]
        y = pd.read_csv(backtest.ROOT / "daily.csv").query("tool=='Codex'").set_index("day").downloads
        self.assertEqual(int(r.before), int(y.loc["2026-04-23":"2026-04-29"].sum()))
        self.assertEqual(int(r.after), int(y.loc["2026-04-30":"2026-05-06"].sum()))

    def test_coverage_and_mad_advantage(self):
        r = pd.read_csv(backtest.ROOT / "walkforward.csv")
        self.assertTrue((r.train_until < r.day).all())
        self.assertTrue((r.groupby("tool").size() == 250).all())
        self.assertFalse(r.duplicated(["tool", "day"]).any())
        codex = r[r.tool == "Codex"].set_index("day")
        self.assertTrue(bool(codex.loc["2026-05-11", "mad_robust"]))
        self.assertFalse(bool(codex.loc["2026-05-18", "mad_robust"]))
        self.assertFalse(bool(codex.loc["2026-05-25", "mad_robust"]))
        mondays = codex.loc[["2026-05-18", "2026-05-25", "2026-06-01"]]
        self.assertEqual(mondays[["mean3sd", "iqr", "forest", "mad_robust"]].sum().tolist(), [0, 3, 1, 0])
        daily = pd.read_csv(backtest.ROOT / "daily.csv").set_index(["tool", "day"])
        flags = r.set_index(["tool", "day"]).mad_robust
        self.assertTrue((flags == daily.flag.reindex(flags.index)).all())
