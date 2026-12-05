import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.comparables import (
    ComparableConfig,
    ComparableObservation,
    estimate_comparable_spread,
)
from valusure.errors import DataValidationError
from valusure.schemas import Bond


def target(**updates):
    raw = {
        "instrument_id": "TARGET",
        "issuer_id": "TARGET-ISSUER",
        "currency": "INR",
        "face_value": 100.0,
        "coupon_rate": 0.08,
        "coupon_frequency": 2,
        "issue_date": "2020-01-01",
        "maturity_date": "2030-01-01",
        "valuation_date": "2025-01-01",
        "seniority": "SENIOR_UNSECURED",
        "secured_flag": False,
        "rating": "BBB",
        "sector": "FINANCIALS",
        "liquidity_tier": "MEDIUM",
    }
    raw.update(updates)
    return Bond.from_mapping(raw)


def observation(instrument_id, spread, **updates):
    raw = {
        "instrument_id": instrument_id,
        "issuer_id": f"ISSUER-{instrument_id}",
        "currency": "INR",
        "observation_date": "2025-01-01",
        "maturity_date": "2030-01-01",
        "coupon_rate": 0.08,
        "seniority": "SENIOR_UNSECURED",
        "secured_flag": False,
        "rating": "BBB",
        "sector": "FINANCIALS",
        "liquidity_tier": "MEDIUM",
        "spread": spread,
        "liquidity_adjustment": 0.0015,
        "spread_convention": "CONTINUOUS_ZERO_SPREAD",
    }
    raw.update(updates)
    return ComparableObservation.from_mapping(raw)


class ComparableSchemaTests(unittest.TestCase):
    def test_requires_explicit_spread_convention_and_rejects_price_fields(self):
        raw = {
            "instrument_id": "C1", "issuer_id": "I1", "currency": "INR",
            "observation_date": "2025-01-01", "maturity_date": "2030-01-01",
            "coupon_rate": 0.08, "seniority": "SENIOR_UNSECURED", "secured_flag": False,
            "rating": "BBB", "sector": "FINANCIALS", "spread": 0.02,
            "liquidity_tier": "MEDIUM", "liquidity_adjustment": 0.0015,
            "spread_convention": "YIELD_SPREAD",
        }
        with self.assertRaisesRegex(DataValidationError, "unsupported spread_convention"):
            ComparableObservation.from_mapping(raw)
        raw["spread_convention"] = "CONTINUOUS_ZERO_SPREAD"
        raw["price"] = 99.0
        with self.assertRaisesRegex(DataValidationError, "unsupported comparable fields"):
            ComparableObservation.from_mapping(raw)


class ComparableInferenceTests(unittest.TestCase):
    def test_future_self_same_issuer_and_hard_mismatches_are_excluded(self):
        observations = [
            observation("FUTURE", 0.02, observation_date="2025-01-02"),
            observation("TARGET", 0.03),
            observation("OWN-ISSUER", 0.04, issuer_id="TARGET-ISSUER"),
            observation("USD", 0.05, currency="USD"),
            observation("SUBORD", 0.06, seniority="SUBORDINATED"),
            observation("SECURED", 0.07, secured_flag=True),
            observation("VALID", 0.025),
        ]
        result = estimate_comparable_spread(target(), observations)
        counts = dict(result.exclusion_counts)
        self.assertEqual(result.status, "LOW_DATA_SUPPORT")
        self.assertEqual(result.comparable_ids, ("VALID",))
        self.assertEqual(counts["future"], 1)
        self.assertEqual(counts["self_instrument"], 1)
        self.assertEqual(counts["same_issuer"], 1)
        self.assertEqual(counts["currency"], 1)
        self.assertEqual(counts["security_rank"], 2)

    def test_expired_comparable_is_rejected_without_negative_tenor_math(self):
        expired = observation(
            "EXPIRED", 0.025, observation_date="2024-02-01", maturity_date="2024-12-31"
        )
        result = estimate_comparable_spread(target(), [expired])
        self.assertEqual(result.status, "NOT_ESTIMABLE")
        self.assertEqual(dict(result.exclusion_counts)["nonpositive_remaining_term"], 1)

    def test_stale_observations_are_not_used(self):
        stale = observation("STALE", 0.025, observation_date="2023-01-01")
        result = estimate_comparable_spread(target(), [stale])
        self.assertEqual(result.status, "NOT_ESTIMABLE")
        self.assertIsNone(result.estimated_spread)
        self.assertEqual(dict(result.exclusion_counts)["stale"], 1)

    def test_weighted_median_resists_one_extreme_outlier(self):
        comps = [
            observation("C1", 0.010), observation("C2", 0.012),
            observation("C3", 0.013), observation("OUTLIER", 0.50),
        ]
        result = estimate_comparable_spread(target(), comps)
        self.assertEqual(result.status, "ESTIMATED")
        self.assertEqual(result.comparable_count, 4)
        self.assertLess(result.estimated_spread, 0.02)
        self.assertAlmostEqual(result.local_spread, 0.012)

    def test_sparse_local_support_is_flagged_and_uses_peer_prior(self):
        result = estimate_comparable_spread(target(), [observation("C1", 0.02)])
        self.assertEqual(result.status, "LOW_DATA_SUPPORT")
        self.assertAlmostEqual(result.estimated_spread, 0.02)
        self.assertEqual(result.comparable_count, 1)

    def test_comparable_config_rejects_unusable_limits(self):
        with self.assertRaises(DataValidationError):
            ComparableConfig(min_comparables=0)
        with self.assertRaises(DataValidationError):
            ComparableConfig(similarity_floor=1.5)
        with self.assertRaises(DataValidationError):
            ComparableConfig(min_comparables=1.5)


if __name__ == "__main__":
    unittest.main()
