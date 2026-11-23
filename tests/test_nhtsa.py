import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import nhtsa  # noqa: E402


class TestNhtsa(unittest.TestCase):
    def test_decode_vin_invalid_length(self):
        res = nhtsa.decode_vin("SHORT123")
        self.assertFalse(res["ok"])
        self.assertIn("17", res["error"])

    @patch("nhtsa._fetch_json")
    def test_decode_vin_success(self, mock_fetch):
        mock_fetch.return_value = {
            "Results": [
                {
                    "ModelYear": "2019",
                    "Make": "HONDA",
                    "Model": "Civic",
                    "Trim": "EX",
                    "DisplacementL": "1.5",
                    "EngineCylinders": "4",
                    "FuelTypePrimary": "Gasoline",
                    "DriveType": "FWD",
                    "BodyClass": "Sedan/Saloon",
                    "ErrorCode": "0",
                }
            ]
        }
        res = nhtsa.decode_vin("2HGFC1F3XKH123456")
        self.assertTrue(res["ok"])
        self.assertEqual(res["year"], 2019)
        self.assertEqual(res["make"], "Honda")
        self.assertEqual(res["model"], "Civic")
        self.assertIn("1.5L", res["engine"])

    @patch("nhtsa._fetch_json")
    def test_fetch_recalls_parses_notices(self, mock_fetch):
        mock_fetch.return_value = {
            "results": [
                {
                    "NHTSACampaignNumber": "23V858000",
                    "Component": "FUEL SYSTEM, GASOLINE",
                    "Summary": "Fuel pump impeller may swell and fail.",
                    "Conequence": "Engine stall while driving.",
                    "Remedy": "Dealers will replace the fuel pump module free of charge.",
                    "ReportReceivedDate": "18/12/2023",
                }
            ]
        }
        res = nhtsa.fetch_recalls("Honda", "Civic", 2019)
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["recalls"][0].campaign_number, "23V858000")

    @patch("nhtsa._fetch_json")
    def test_fetch_complaint_summary_groups_and_matches(self, mock_fetch):
        mock_fetch.return_value = {
            "results": [
                {"components": "ELECTRICAL SYSTEM", "summary": "Alternator failed and battery drained.", "dateOfIncident": "2024-01-10"},
                {"components": "ELECTRICAL SYSTEM", "summary": "Starter clicking noise.", "dateOfIncident": "2024-02-01"},
                {"components": "SERVICE BRAKES", "summary": "Rear brake squeal.", "dateOfIncident": "2024-03-05"},
            ]
        }
        res = nhtsa.fetch_complaint_summary("Honda", "Civic", 2019, symptom_keywords=["alternator"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["total_complaints"], 3)
        self.assertEqual(res["top_components"][0]["component"], "ELECTRICAL SYSTEM")
        self.assertEqual(res["top_components"][0]["count"], 2)
        self.assertEqual(len(res["symptom_matches"]), 1)


if __name__ == "__main__":
    unittest.main()
