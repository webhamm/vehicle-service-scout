import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from models import Shop  # noqa: E402
import web_enricher  # noqa: E402


SAMPLE_SHOP_HTML = """
<!doctype html>
<html>
<head><title>Reliable Wrench Auto</title></head>
<body>
  <h1>Reliable Wrench Auto Repair</h1>
  <p>We are ASE Blue Seal and AAA Approved Auto Repair, plus NAPA AutoCare and Carfax Top-Rated!</p>
  <p>All repairs backed by our 3 year / 36,000 mile warranty.</p>
  <p>Oil Change Special: Full Synthetic $79.95 including inspection. Free brake check!</p>
  <a href="mailto:service@reliablewrench.net">Email Service Desk</a>
  <a href="/request-quote">Request an Estimate</a>
  <p>Ignore placeholder test@example.com and icon@2x.png</p>
</body>
</html>
"""

ANTI_BOT_HTML = "<html><title>Just a moment...</title><body>cf-browser-verification verify you are human</body></html>"


class TestWebEnricher(unittest.TestCase):
    def test_extract_signals_from_html(self):
        sig = web_enricher.extract_signals_from_html(SAMPLE_SHOP_HTML, "https://reliablewrench.net")
        self.assertEqual(sig["emails"], ["service@reliablewrench.net"])
        self.assertEqual(sig["contact_form_url"], "https://reliablewrench.net/request-quote")
        self.assertIn("ASE Blue Seal", sig["certifications"])
        self.assertIn("AAA Approved", sig["certifications"])
        self.assertIn("NAPA AutoCare", sig["certifications"])
        self.assertIn("Carfax Top-Rated", sig["certifications"])
        self.assertEqual(sig["warranty_months"], 36)
        self.assertEqual(sig["warranty_miles"], 36000)
        self.assertTrue(any("$79.95" in s for s in sig["published_specials"]))

    def test_anti_bot_detection(self):
        self.assertTrue(web_enricher._is_anti_bot_page(ANTI_BOT_HTML))
        self.assertFalse(web_enricher._is_anti_bot_page(SAMPLE_SHOP_HTML))

    @patch("web_enricher._fetch_html")
    def test_enrich_shop_updates_fields_and_returns_bbb_queries(self, mock_fetch):
        mock_fetch.side_effect = [(SAMPLE_SHOP_HTML, "ok"), (None, "http_404")]
        shop = Shop(
            shop_id="reliable",
            name="Reliable Wrench Auto",
            address="100 Main St, Seattle, WA 98101",
            website="https://reliablewrench.net",
        )
        res = web_enricher.enrich_shop_from_website(shop, fallback_location="98101", max_subpages=1)
        self.assertEqual(res["website_status"], "ok")
        self.assertEqual(shop.email, "service@reliablewrench.net")
        self.assertEqual(shop.warranty_months, 36)
        self.assertIn("site:bbb.org", res["research_queries"]["bbb_query"])

    @patch("web_enricher._fetch_html", return_value=(None, "gated_use_web_search"))
    def test_enrich_shop_backs_off_cleanly_on_gated_site(self, _mock_fetch):
        shop = Shop(shop_id="gated", name="Gated Garage", website="https://gated.example")
        res = web_enricher.enrich_shop_from_website(shop)
        self.assertEqual(res["website_status"], "gated_use_web_search")
        self.assertIn("bbb_query", res["research_queries"])


if __name__ == "__main__":
    unittest.main()
