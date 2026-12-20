from unittest import TestCase
from unittest.mock import patch
from monitor import *

class TestMonitor(TestCase):
    def test_dates(self):
        for name,pkg in PACKAGES.items():
            self.assertEqual(len(read(name,pkg)),334)
    def test_missing(self):
        with patch.object(Path,'read_bytes',return_value=b'{"package":"test","downloads":[{"day":"2026-01-01","downloads":1}]}'):
            with self.assertRaises(ValueError):
                read('test','test')
    def test_summary(self):
        df=pd.read_csv(ROOT/'monthly.csv')
        self.assertEqual(len(df),44)
        codex=df[df.tool=='Codex'].set_index('month')
        self.assertAlmostEqual(codex.loc['2026-05','first6'],.83731,4)
        self.assertAlmostEqual(codex.loc['2026-06','growth'],-.799015,5)
        self.assertAlmostEqual(codex.loc['2026-06','shift'],.10615,4)
    def test_flags(self):
        df=pd.read_csv(ROOT/'daily.csv')
        self.assertFalse(df.groupby('tool').head(28).flag.any())
        self.assertEqual(df.flag.sum(),28)
