import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import geo  # noqa: E402


class TestGeo(unittest.TestCase):
    def test_haversine_and_driving_estimate(self):
        # Seattle Space Needle to Pike Place Market (~1.0 straight mile)
        straight = geo.haversine_miles(47.6205, -122.3493, 47.6097, -122.3422)
        self.assertGreater(straight, 0.5)
        self.assertLess(straight, 1.5)
        driving = geo.estimate_driving_miles(47.6205, -122.3493, 47.6097, -122.3422)
        self.assertGreater(driving, straight)

    @patch("geo.urllib.request.urlopen", side_effect=OSError("offline"))
    def test_geocode_offline_returns_none(self, _mock_open):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache.json"
            self.assertIsNone(geo.geocode_query("98101", cache_path=cache))


if __name__ == "__main__":
    unittest.main()
