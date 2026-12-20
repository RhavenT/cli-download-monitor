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
    def test_split(self):
        frame=pd.read_csv(ROOT/'compare.csv')
        self.assertEqual(len(frame),120)
        self.assertFalse(frame.duplicated(['tool','month','k']).any())
        r=frame.query("tool=='Codex' and month=='2026-06' and k==6").iloc[0]
        self.assertEqual(r.total_change,-191269484)
        self.assertEqual(r.early_change,-190668050)
        self.assertEqual(r.rest_change,-601434)
        self.assertAlmostEqual(r.early_fraction,0.9969,4)
        self.assertAlmostEqual(r.rest_growth,0.0256,4)
    def test_zero_net_change(self):
        d=pd.DataFrame({'day':['2026-01-01','2026-01-10','2026-02-01','2026-02-10'],
                        'tool':['example']*4,'downloads':[5,15,10,10]})
        with sqlite3.connect(':memory:') as db:
            d.to_sql('daily',db,index=False)
            pd.read_sql((ROOT/'monthly.sql').read_text(),db).to_sql('monthly',db,index=False)
            r=pd.read_sql((ROOT/'compare.sql').read_text(),db)
            self.assertEqual(len(r),3)
            self.assertTrue(r.early_fraction.isna().all())
