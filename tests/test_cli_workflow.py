import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCOUT_PY = REPO_ROOT / "skills" / "vehicle-service-scout" / "scripts" / "scout.py"


class TestCliWorkflow(unittest.TestCase):
    def _run(self, *args: str, data_dir: Path) -> subprocess.CompletedProcess:
        cmd = [sys.executable, str(SCOUT_PY), "--data-dir", str(data_dir), *args]
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def test_end_to_end_five_shop_comparison_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "sessions"
            out_dir = Path(tmp) / "reports"

            # 1. Catalog check
            r_cat = self._run("--json", "catalog", data_dir=data_dir)
            self.assertEqual(r_cat.returncode, 0, r_cat.stderr)
            self.assertGreaterEqual(len(json.loads(r_cat.stdout)), 25)

            # 2. Init diagnostic session
            r_init = self._run(
                "--json",
                "init",
                "--session-id",
                "e2e-civic",
                "--year",
                "2019",
                "--make",
                "Honda",
                "--model",
                "Civic",
                "--mileage",
                "72000",
                "--location",
                "98101",
                "--no-geocode",
                "--mode",
                "diagnostic",
                "--catalog-key",
                "alternator_replacement",
                "--symptoms",
                "Battery warning light,Dim headlights",
                "--obd-codes",
                "P0562",
                "--likely-causes",
                "Failing alternator,Weak battery",
                data_dir=data_dir,
            )
            self.assertEqual(r_init.returncode, 0, r_init.stderr)

            # 3. Baseline estimate
            r_est = self._run("--json", "estimate", "e2e-civic", "--cost-tier", "high", data_dir=data_dir)
            self.assertEqual(r_est.returncode, 0, r_est.stderr)
            est = json.loads(r_est.stdout)
            self.assertGreater(est["total_expected_usd"], 500.0)
            self.assertGreater(est["environmental_fees_usd"], 0.0)
            self.assertGreater(est["diagnostic_fee_usd"], 0.0)

            # 4. Add 5 candidate shops
            shops = [
                ("Emerald City Auto", "independent", "2.1", "4.9", "410", "A+", "true", "0", "service@emerald.net", "ASE Blue Seal,AAA Approved"),
                ("Pacific Honda Specialist", "specialist", "4.5", "4.8", "290", "A+", "true", "1", "desk@pachonda.net", "ASE Certified"),
                ("QuickWrench Chain", "chain", "1.4", "4.1", "520", "B+", "false", "5", "quotes@quickwrench.net", ""),
                ("Metro Auto Works", "independent", "6.8", "4.7", "145", "A", "true", "0", "info@metroauto.net", "NAPA AutoCare"),
                ("Silent Garage", "independent", "1.8", "4.6", "95", "NR", "false", "0", "silent@garage.net", ""),
            ]
            shop_ids = []
            for name, stype, dist, gr, gc, bbb, acc, comp, email, certs in shops:
                r_add = self._run(
                    "--json",
                    "add-shop",
                    "e2e-civic",
                    "--name",
                    name,
                    "--shop-type",
                    stype,
                    "--distance",
                    dist,
                    "--google-rating",
                    gr,
                    "--google-reviews",
                    gc,
                    "--bbb-grade",
                    bbb,
                    "--bbb-accredited",
                    acc,
                    "--bbb-complaints",
                    comp,
                    "--email",
                    email,
                    "--certifications",
                    certs,
                    data_dir=data_dir,
                )
                self.assertEqual(r_add.returncode, 0, r_add.stderr)
                shop_ids.append(json.loads(r_add.stdout)["shop_id"])

            # 5. Draft RFQs for all 5 shops
            r_rfq = self._run("--json", "draft-rfqs", "e2e-civic", "--customer-name", "Chris", data_dir=data_dir)
            self.assertEqual(r_rfq.returncode, 0, r_rfq.stderr)
            rfqs = json.loads(r_rfq.stdout)
            self.assertEqual(rfqs["draft_count"], 5)

            # 6. Record 3 replies, 1 public price, 1 no_response
            self._run(
                "record-quote", "e2e-civic", shop_ids[0],
                "--total", "760", "--parts", "360", "--labor", "320", "--env-fees", "6", "--supplies", "24", "--tax", "50",
                "--response-hours", "3", "--warranty-months", "36", "--warranty-miles", "36000", "--availability", "Tomorrow 9am",
                data_dir=data_dir,
            )
            self._run(
                "record-quote", "e2e-civic", shop_ids[1],
                "--reply-text", "Diagnostic is $140 waived toward repair. OEM Parts: $410, Labor: $340, Env: $6, Tax: $44. Total: $800. 24 month / 24,000 mile warranty.",
                "--response-hours", "6",
                data_dir=data_dir,
            )
            self._run(
                "record-quote", "e2e-civic", shop_ids[2],
                "--status", "public_price", "--total", "920", "--itemized", "false",
                data_dir=data_dir,
            )
            self._run(
                "record-quote", "e2e-civic", shop_ids[3],
                "--total", "735", "--parts", "340", "--labor", "325", "--env-fees", "6", "--supplies", "20", "--tax", "44",
                "--response-hours", "36",
                data_dir=data_dir,
            )
            self._run("mark-status", "e2e-civic", shop_ids[4], "--status", "no_response", data_dir=data_dir)

            # 7. Score with responsiveness=high vs responsiveness=off
            r_sc_high = self._run("--json", "score", "e2e-civic", "--profile", "balanced", "--responsiveness", "high", data_dir=data_dir)
            self.assertEqual(r_sc_high.returncode, 0, r_sc_high.stderr)
            sc_high = json.loads(r_sc_high.stdout)
            self.assertEqual(sc_high["total_shop_count"], 5)
            self.assertEqual(sc_high["quoted_shop_count"], 4)
            self.assertEqual(sc_high["rankings"][0]["shop_id"], shop_ids[0])
            self.assertEqual(sc_high["rankings"][-1]["shop_id"], shop_ids[4])

            r_sc_off = self._run("--json", "score", "e2e-civic", "--profile", "balanced", "--responsiveness", "off", data_dir=data_dir)
            self.assertEqual(r_sc_off.returncode, 0, r_sc_off.stderr)
            sc_off = json.loads(r_sc_off.stdout)
            self.assertEqual(sc_off["weights"]["responsiveness"], 0.0)

            # 8. Generate Markdown & HTML reports
            r_rep = self._run("--json", "report", "e2e-civic", "--out-dir", str(out_dir), data_dir=data_dir)
            self.assertEqual(r_rep.returncode, 0, r_rep.stderr)
            md_file = out_dir / "report.md"
            html_file = out_dir / "report.html"
            self.assertTrue(md_file.exists())
            self.assertTrue(html_file.exists())
            self.assertIn("Emerald City Auto", md_file.read_text(encoding="utf-8"))
            self.assertIn("Live Ranking Weights", html_file.read_text(encoding="utf-8"))

    def test_dotenv_loader_populates_missing_vars_without_overwriting(self):
        import os
        sys.path.insert(0, str(SCOUT_PY.parent))
        import scout as scout_mod

        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                '# comment\nVSS_TEST_KEY="from_file"\nexport VSS_EXISTING_KEY=from_file\n',
                encoding="utf-8",
            )
            os.environ.pop("VSS_TEST_KEY", None)
            os.environ["VSS_EXISTING_KEY"] = "already_set"
            try:
                scout_mod._load_dotenv_files([env_file])
                self.assertEqual(os.environ.get("VSS_TEST_KEY"), "from_file")
                self.assertEqual(os.environ.get("VSS_EXISTING_KEY"), "already_set")
            finally:
                os.environ.pop("VSS_TEST_KEY", None)
                os.environ.pop("VSS_EXISTING_KEY", None)


if __name__ == "__main__":
    unittest.main()
