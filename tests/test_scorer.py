import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "vehicle-service-scout" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from cost_estimator import estimate_baseline  # noqa: E402
from models import Location, QuoteRecord, ScoringConfig, ServiceScope, Session, Shop, Vehicle  # noqa: E402
from scorer import resolve_weights, score_bbb, score_distance, score_reviews, score_session  # noqa: E402


class TestScorer(unittest.TestCase):
    def test_bayesian_review_smoothing_prevents_low_count_bias(self):
        tiny_5star = Shop(shop_id="tiny", name="Tiny Shop", google_rating=5.0, google_review_count=2)
        proven_48 = Shop(shop_id="proven", name="Proven Shop", google_rating=4.8, google_review_count=450)
        self.assertGreater(score_reviews(proven_48)["score"], score_reviews(tiny_5star)["score"])

    def test_bbb_scoring_rewards_accreditation_and_penalizes_unresolved(self):
        good = Shop(shop_id="g", name="Good", bbb_grade="A+", bbb_accredited=True, bbb_complaints_3yr=0)
        bad = Shop(shop_id="b", name="Bad", bbb_grade="B", bbb_accredited=False, bbb_complaints_3yr=6, bbb_unresolved_complaints=2)
        neutral = Shop(shop_id="n", name="Neutral", bbb_grade="NR")
        self.assertEqual(score_bbb(good)["score"], 100.0)
        self.assertEqual(score_bbb(neutral)["score"], 60.0)
        self.assertLess(score_bbb(bad)["score"], 45.0)

    def test_distance_decay(self):
        s_near = Shop(shop_id="a", name="A", distance_miles=0.8)
        s_mid = Shop(shop_id="b", name="B", distance_miles=8.0)
        s_far = Shop(shop_id="c", name="C", distance_miles=35.0)
        self.assertEqual(score_distance(s_near, 15.0), 100.0)
        self.assertGreater(score_distance(s_mid, 15.0), 50.0)
        self.assertEqual(score_distance(s_far, 15.0), 0.0)

    def test_responsiveness_off_redistributes_weights_to_one(self):
        w_off = resolve_weights(ScoringConfig(profile="balanced", responsiveness_importance="off"))
        w_high = resolve_weights(ScoringConfig(profile="balanced", responsiveness_importance="high"))
        self.assertEqual(w_off["responsiveness"], 0.0)
        self.assertAlmostEqual(sum(w_off.values()), 1.0, places=3)
        self.assertEqual(w_high["responsiveness"], 0.20)
        self.assertAlmostEqual(sum(w_high.values()), 1.0, places=3)

    def test_session_scoring_and_responsiveness_toggle(self):
        baseline = estimate_baseline("brake_pads_rotors_front", mode="routine", cost_tier="medium")
        session = Session(
            session_id="s1",
            created_at="2026-01-01T00:00:00Z",
            updated_at="2026-01-01T00:00:00Z",
            vehicle=Vehicle(year=2020, make="Toyota", model="Camry"),
            location=Location(query="43215"),
            service=ServiceScope(mode="routine", catalog_key="brake_pads_rotors_front", title="Front Brakes"),
            baseline=baseline,
            shops=[
                Shop(
                    shop_id="fast-fair",
                    name="Fast Fair Auto",
                    distance_miles=3.2,
                    google_rating=4.8,
                    google_review_count=260,
                    bbb_grade="A+",
                    bbb_accredited=True,
                    certifications=["ASE Blue Seal"],
                    quote=QuoteRecord(status="replied", total_usd=480.0, is_itemized=True, response_hours=3.0),
                ),
                Shop(
                    shop_id="slow-vague",
                    name="Slow Vague Auto",
                    distance_miles=3.2,
                    google_rating=4.8,
                    google_review_count=260,
                    bbb_grade="A+",
                    bbb_accredited=True,
                    certifications=["ASE Blue Seal"],
                    quote=QuoteRecord(status="replied", total_usd=475.0, is_itemized=False, response_hours=72.0),
                ),
                Shop(
                    shop_id="no-reply",
                    name="Silent Shop",
                    distance_miles=1.2,
                    google_rating=4.9,
                    google_review_count=500,
                    bbb_grade="A+",
                    quote=QuoteRecord(status="no_response"),
                ),
            ],
        )

        res_high = score_session(session, ScoringConfig(profile="balanced", responsiveness_importance="high"))
        self.assertEqual(res_high["rankings"][0]["shop_id"], "fast-fair")
        self.assertEqual(res_high["rankings"][-1]["shop_id"], "no-reply")

        res_off = score_session(session, ScoringConfig(profile="balanced", responsiveness_importance="off"))
        # When responsiveness is off, slightly cheaper shop wins between otherwise identical peers
        self.assertEqual(res_off["rankings"][0]["shop_id"], "slow-vague")


if __name__ == "__main__":
    unittest.main()
