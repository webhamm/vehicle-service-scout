import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from discovery import classify_shop_type, discover_shops  # noqa: E402
from models import Location, ServiceScope, Session, Vehicle  # noqa: E402


def _make_session() -> Session:
    return Session(
        session_id="test-disc",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
        vehicle=Vehicle(year=2020, make="Honda", model="Civic"),
        location=Location(query="98101", lat=47.6097, lon=-122.3331),
        service=ServiceScope(mode="routine", catalog_key="brake_pads_rotors_front", title="Front Brakes"),
    )


class _FakeResponse:
    def __init__(self, payload: dict):
        self._bytes = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestDiscovery(unittest.TestCase):
    def test_classify_shop_type(self):
        self.assertEqual(classify_shop_type("Firestone Complete Auto Care"), "chain")
        self.assertEqual(classify_shop_type("Honda of Seattle", make="Honda"), "dealership")
        self.assertEqual(classify_shop_type("Summit Auto Group", primary_type="car_dealer"), "dealership")
        self.assertEqual(classify_shop_type("Moss Alley Motors", make="Honda"), "independent")
        self.assertEqual(classify_shop_type("Japanese Auto Specialists", make="Honda"), "specialist")
        self.assertEqual(classify_shop_type("Mike's Garage", make="Honda"), "independent")

    def test_zero_key_fallback(self):
        session = _make_session()
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GOOGLE_PLACES_API_KEY", None)
            res = discover_shops(session, limit=5)
        self.assertEqual(res["mode"], "agent_web_search")
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(len(res["suggested_queries"]), 3)

    @patch("discovery.urllib.request.urlopen")
    def test_google_places_discovery_parses_operational_shops(self, mock_urlopen):
        mock_urlopen.return_value = _FakeResponse(
            {
                "places": [
                    {
                        "id": "place-1",
                        "displayName": {"text": "Emerald City Auto Repair"},
                        "formattedAddress": "123 Pine St, Seattle, WA 98101",
                        "location": {"latitude": 47.6150, "longitude": -122.3300},
                        "nationalPhoneNumber": "(206) 555-0101",
                        "websiteUri": "https://emeraldcityauto.example",
                        "rating": 4.9,
                        "userRatingCount": 320,
                        "businessStatus": "OPERATIONAL",
                        "reviews": [{"rating": 5, "text": {"text": "Honest quote and fast brake job!"}}],
                    },
                    {
                        "id": "place-closed",
                        "displayName": {"text": "Closed Garage"},
                        "businessStatus": "CLOSED_PERMANENTLY",
                    },
                ]
            }
        )
        session = _make_session()
        res = discover_shops(session, limit=5, api_key="fake-key")
        self.assertEqual(res["mode"], "google_places_api")
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["shops"]), 1)
        shop = res["shops"][0]
        self.assertEqual(shop.name, "Emerald City Auto Repair")
        self.assertEqual(shop.google_rating, 4.9)
        self.assertEqual(shop.google_review_count, 320)
        self.assertIsNotNone(shop.distance_miles)
        self.assertEqual(len(shop.review_highlights), 1)


if __name__ == "__main__":
    unittest.main()
