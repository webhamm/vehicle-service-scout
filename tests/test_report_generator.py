import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from cost_estimator import estimate_baseline  # noqa: E402
from models import Location, QuoteRecord, RecallNotice, ServiceScope, Session, Shop, Vehicle  # noqa: E402
from report_generator import generate_html, generate_markdown  # noqa: E402


class TestReportGenerator(unittest.TestCase):
    def test_markdown_and_html_render_recalls_safety_and_escape_html(self):
        session = Session(
            session_id="rep-1",
            created_at="2026-01-01T00:00:00Z",
            updated_at="2026-01-01T00:00:00Z",
            vehicle=Vehicle(
                year=2019,
                make="Honda",
                model="Civic",
                mileage=65000,
                open_recalls=[
                    RecallNotice(
                        campaign_number="23V858000",
                        component="FUEL SYSTEM",
                        summary="Fuel pump impeller issue.",
                    )
                ],
            ),
            location=Location(query="98101"),
            service=ServiceScope(
                mode="diagnostic",
                catalog_key="alternator_replacement",
                title="Alternator Replacement",
                symptoms=["Battery light flickering"],
                safety_flags=["Stalling risk"],
            ),
            baseline=estimate_baseline("alternator_replacement", mode="diagnostic", cost_tier="high"),
            shops=[
                Shop(
                    shop_id="s1",
                    name="Bob's <Best> Auto & Tire",
                    distance_miles=2.5,
                    google_rating=4.8,
                    google_review_count=180,
                    bbb_grade="A+",
                    bbb_accredited=True,
                    email="bob@bobsauto.net",
                    certifications=["ASE Blue Seal"],
                    quote=QuoteRecord(status="replied", total_usd=740.0, is_itemized=True, response_hours=5.0),
                )
            ],
        )

        md = generate_markdown(session)
        self.assertIn("23V858000", md)
        self.assertIn("Safety Red Flag", md)
        self.assertIn("Bob's <Best> Auto & Tire", md)
        self.assertIn("$740.00", md)

        doc = generate_html(session)
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("23V858000", doc)
        self.assertIn("toggleResp", doc)
        self.assertNotIn("Bob's <Best> Auto & Tire", doc)  # Escaped in inline JSON & HTML
        self.assertIn("\\u003cBest\\u003e", doc)


if __name__ == "__main__":
    unittest.main()
