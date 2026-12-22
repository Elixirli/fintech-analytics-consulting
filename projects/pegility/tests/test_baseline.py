import tempfile
import unittest
from pathlib import Path
from src.baseline import ROOT, reconcile

P = ROOT / "data/public/usdc_2026-04-30_positions.csv"
M = ROOT / "data/public/usdc_2026-04-30_metadata.json"

class BaselineTests(unittest.TestCase):
    def test_disclosure_reconciles(self):
        data = reconcile(P, M)
        self.assertEqual(data["reserve_usd"], 77123668726)
        self.assertEqual(data["disclosed_reserve_surplus_usd"], 76077932)
        self.assertEqual(data["by_category_usd"]["treasury"], 19110672894)
        self.assertTrue(all(data["checks"].values()))
        self.assertFalse(data["simulation_ready"])
        self.assertIsNone(data["available_cash_usd"])

    def test_changed_amount_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.csv"
            path.write_text(P.read_text().replace("548784062", "548784063"))
            with self.assertRaisesRegex(ValueError, "reconciliation failed"):
                reconcile(path, M)

    def test_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.csv"
            contents = P.read_text()
            path.write_text(contents + contents.splitlines()[1] + "\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                reconcile(path, M)

    def test_negative_position_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.csv"
            path.write_text(P.read_text().replace("548784062", "-548784062"))
            with self.assertRaisesRegex(ValueError, "Negative asset"):
                reconcile(path, M)
