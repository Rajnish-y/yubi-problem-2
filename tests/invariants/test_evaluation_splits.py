import sys
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.errors import DataValidationError
from valusure.evaluation import validate_evaluation_splits
from valusure.synthetic import generate_dataset


class SplitInvariantTests(unittest.TestCase):
    def test_generator_partitions_are_issuer_disjoint_chronological_and_asof(self):
        dataset = generate_dataset(seed=17, train_count=8, calibration_count=6, test_count=6)
        validate_evaluation_splits(dataset.cases)
        for case in dataset.cases:
            self.assertTrue(all(obs.observation_date < case.bond.valuation_date for obs in case.observations))
            self.assertNotIn(case.bond.issuer_id, {obs.issuer_id for obs in case.observations})

    def test_generator_is_deterministic_for_seed(self):
        left = generate_dataset(seed=33, train_count=2, calibration_count=2, test_count=2)
        right = generate_dataset(seed=33, train_count=2, calibration_count=2, test_count=2)
        self.assertEqual(left.cases[0].bond, right.cases[0].bond)
        self.assertEqual(left.cases[0].actual_clean_price, right.cases[0].actual_clean_price)
        self.assertEqual(left.cases[0].observations, right.cases[0].observations)

    def test_issuer_leakage_and_future_comparables_fail_closed(self):
        dataset = generate_dataset(seed=29, train_count=2, calibration_count=2, test_count=2)
        first = dataset.cases[0]
        second = dataset.cases[2]
        history = tuple(obs for obs in second.observations if obs.issuer_id != first.bond.issuer_id)
        mutated = replace(second, bond=replace(second.bond, issuer_id=first.bond.issuer_id), observations=history)
        with self.assertRaisesRegex(DataValidationError, "issuer IDs must be disjoint"):
            validate_evaluation_splits([*dataset.cases[:2], mutated, *dataset.cases[3:]])
        case = dataset.cases[-1]
        future_peer = replace(case.observations[0], observation_date=case.bond.valuation_date + timedelta(days=1))
        with self.assertRaisesRegex(DataValidationError, "future or same-day comparable"):
            validate_evaluation_splits([*dataset.cases[:-1], replace(case, observations=case.observations + (future_peer,))])


if __name__ == "__main__":
    unittest.main()
