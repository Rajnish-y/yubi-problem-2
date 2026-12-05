import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.evaluation import run_evaluation
from valusure.synthetic import generate_dataset


class EndToEndEvaluationTests(unittest.TestCase):
    def test_ridge_challenger_improves_synthetic_holdout_without_coverage_loss(self):
        report = run_evaluation(generate_dataset(seed=20261205))
        self.assertTrue(report.synthetic_only)
        self.assertTrue(report.issuer_disjoint)
        self.assertTrue(report.chronological_dates)
        self.assertEqual((report.train_count, report.calibration_count, report.test_count), (240, 100, 100))
        self.assertLess(
            report.ridge_challenger.metrics.mae_clean_price,
            report.baseline.metrics.mae_clean_price,
        )
        self.assertTrue(report.ridge_deployment_recommended)
        self.assertLess(report.elapsed_seconds, 3.0)


if __name__ == "__main__":
    unittest.main()
