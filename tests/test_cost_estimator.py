import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from cost_estimator import (  # noqa: E402
    classify_quote_vs_baseline,
    estimate_baseline,
    infer_cost_tier_from_location,
    list_catalog_services,
)


class TestCostEstimator(unittest.TestCase):
    def test_catalog_has_routine_and_repair_jobs(self):
        items = list_catalog_services()
        self.assertGreaterEqual(len(items), 25)
        keys = {i["key"] for i in items}
        self.assertIn("oil_change_synthetic", keys)
        self.assertIn("brake_pads_rotors_front", keys)
        self.assertIn("alternator_replacement", keys)

    def test_infer_cost_tier_from_zip(self):
        self.assertEqual(infer_cost_tier_from_location("98101"), "very_high")
        self.assertEqual(infer_cost_tier_from_location("90210"), "high")
        self.assertEqual(infer_cost_tier_from_location("43215"), "medium")

    def test_baseline_includes_parts_labor_supplies_env_and_tax(self):
        b = estimate_baseline(
            "brake_pads_rotors_front",
            mode="routine",
            cost_tier="medium",
            shop_type="independent",
            sales_tax_rate=0.08,
        )
        self.assertGreater(b.parts_shop_expected_usd, b.parts_retail_expected_usd)
        self.assertEqual(b.labor_rate_usd, 135.0)
        self.assertGreater(b.shop_supplies_usd, 0.0)
        self.assertGreater(b.environmental_fees_usd, 0.0)
        self.assertEqual(b.diagnostic_fee_usd, 0.0)
        self.assertLess(b.total_low_usd, b.total_expected_usd)
        self.assertLess(b.total_expected_usd, b.total_high_usd)

    def test_diagnostic_mode_adds_diagnostic_fee_to_high(self):
        b = estimate_baseline("alternator_replacement", mode="diagnostic", cost_tier="medium")
        self.assertGreater(b.diagnostic_fee_usd, 0.0)
        self.assertGreater(b.total_high_usd - b.total_expected_usd, b.diagnostic_fee_usd)

    def test_classify_quote_verdicts(self):
        b = estimate_baseline("brake_pads_rotors_front", mode="routine", cost_tier="medium")
        self.assertEqual(classify_quote_vs_baseline(b.total_low_usd * 0.5, b)["flag"], "suspiciously_low")
        self.assertEqual(classify_quote_vs_baseline(b.total_expected_usd * 0.90, b)["flag"], "great_deal")
        self.assertEqual(classify_quote_vs_baseline(b.total_expected_usd * 1.02, b)["flag"], "fair")
        self.assertEqual(classify_quote_vs_baseline(b.total_high_usd * 1.10, b)["flag"], "above_market")
        self.assertEqual(classify_quote_vs_baseline(b.total_high_usd * 1.40, b)["flag"], "overpriced")


if __name__ == "__main__":
    unittest.main()
