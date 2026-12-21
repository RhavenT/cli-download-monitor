"""唐若怀 | Guard the published snapshot in GitHub Actions."""
import unittest
from sync_bi import sync


class SnapshotTests(unittest.TestCase):
    def test_all_rows(self):
        rows = sync()
        self.assertEqual(len(rows), 1336)
        self.assertEqual(sum(r[4] for r in rows), 23)
        flags = {r[1]: r[4] for r in rows if r[0] == "Codex"}
        self.assertEqual(flags["2026-05-11"], 1)
        for day in ("05-18", "05-25", "06-01"):
            self.assertEqual(flags["2026-" + day], 0)
