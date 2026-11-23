import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from cost_estimator import estimate_baseline  # noqa: E402
from models import Location, ServiceScope, Session, Shop, Vehicle  # noqa: E402
from rfq_generator import generate_rfq_for_shop, parse_reply_text  # noqa: E402


class TestRfqGenerator(unittest.TestCase):
    def test_diagnostic_vs_routine_rfq_drafts(self):
        shop = Shop(shop_id="s1", name="Apex Auto", email="quotes@apexauto.net")
        routine_session = Session(
            session_id="r1",
            created_at="",
            updated_at="",
            vehicle=Vehicle(year=2021, make="Subaru", model="Outback", mileage=42000),
            location=Location(query="98101"),
            service=ServiceScope(mode="routine", catalog_key="brake_pads_rotors_front", title="Front Brakes"),
            baseline=estimate_baseline("brake_pads_rotors_front", mode="routine"),
        )
        r_draft = generate_rfq_for_shop(routine_session, shop, customer_name="Chris")
        self.assertIn("Front Brakes", r_draft["subject"])
        self.assertIn("mailto:quotes@apexauto.net?", r_draft["mailto_url"])
        self.assertLessEqual(len(r_draft["web_form_body"]), 600)
        self.assertNotIn("diagnostic/inspection fee", r_draft["email_body"].lower())

        diag_session = Session(
            session_id="d1",
            created_at="",
            updated_at="",
            vehicle=Vehicle(year=2018, make="Ford", model="Escape", mileage=88000),
            location=Location(query="98101"),
            service=ServiceScope(
                mode="diagnostic",
                catalog_key="alternator_replacement",
                title="Alternator Replacement",
                symptoms=["Battery light on", "Headlights dim at idle"],
                obd_codes=["P0562"],
                likely_causes=["Failing alternator"],
            ),
            baseline=estimate_baseline("alternator_replacement", mode="diagnostic"),
        )
        d_draft = generate_rfq_for_shop(diag_session, shop, customer_name="Chris")
        self.assertIn("diagnostic/inspection fee", d_draft["email_body"].lower())
        self.assertIn("P0562", d_draft["email_body"])

    def test_parse_reply_text_extracts_itemized_quote(self):
        sample = """
        Hi Chris,
        Our diagnostic fee is $135, which is waived and applied toward the repair if you move forward.
        For an OEM Denso alternator:
        Parts: $345.00
        Labor: $270.00
        Shop supplies: $18.50
        Environmental disposal fee: $6.00
        Sales tax: $29.10
        Total out-the-door: $668.60
        Backed by our 24 month / 24,000 mile warranty.
        """
        parsed = parse_reply_text(sample)
        self.assertEqual(parsed["parts_usd"], 345.0)
        self.assertEqual(parsed["labor_usd"], 270.0)
        self.assertEqual(parsed["shop_supplies_usd"], 18.5)
        self.assertEqual(parsed["environmental_fees_usd"], 6.0)
        self.assertEqual(parsed["tax_usd"], 29.1)
        self.assertEqual(parsed["total_usd"], 668.6)
        self.assertEqual(parsed["diagnostic_fee_usd"], 135.0)
        self.assertTrue(parsed["diagnostic_fee_waived"])
        self.assertTrue(parsed["is_itemized"])
        self.assertEqual(parsed["parts_tier"], "oem")
        self.assertEqual(parsed["warranty_months"], 24)
        self.assertEqual(parsed["warranty_miles"], 24000)


if __name__ == "__main__":
    unittest.main()
