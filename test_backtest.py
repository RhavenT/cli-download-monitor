from unittest import TestCase
from backtest import *
class TestForward(TestCase):
    def test_no_future(self):
        d=pd.read_csv(ROOT/'daily.csv').query("tool=='Codex'").iloc[:99].copy()
        a=roll(d)
        d.loc[d.index[-1],'downloads']*=500
        b=roll(d)
        pd.testing.assert_frame_equal(a.iloc[:-1],b.iloc[:-1])
    def test_window(self):
        r=pd.read_csv(ROOT/'windows.csv').set_index('day').loc['2026-04-30']
        y=pd.read_csv(ROOT/'daily.csv').query("tool=='Codex'").set_index('day').downloads
        self.assertEqual(r.before,y.loc['2026-04-23':'2026-04-29'].sum())
        self.assertEqual(r.after,y.loc['2026-04-30':'2026-05-06'].sum())
    def test_coverage(self):
        r=pd.read_csv(ROOT/'walkforward.csv')
        self.assertTrue((r.train_until<r.day).all())
        self.assertTrue((r.groupby('tool').size()==250).all())
        self.assertFalse(r.duplicated(['tool','day']).any())
