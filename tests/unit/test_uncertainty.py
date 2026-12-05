import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.errors import DataValidationError
from valusure.uncertainty import (
    CohortCalibrators,
    PredictionExample,
    evaluate_intervals,
    fit_split_conformal,
    interval_score,
)


def examples(count, *, partition="calibration", errors=None, cohort="BBB"):
    errors = errors if errors is not None else [1.0] * count
    return [
        PredictionExample(
            instrument_id=f"{partition}-{cohort}-{index}", issuer_id=f"issuer-{partition}-{cohort}-{index}",
            prediction=100.0, actual=100.0 + errors[index], partition=partition, cohort=cohort,
        )
        for index in range(count)
    ]


class SplitConformalTests(unittest.TestCase):
    def test_finite_sample_order_statistic_is_one_indexed(self):
        records = examples(9, errors=[float(i) for i in range(1, 10)])
        calibrator = fit_split_conformal(records, alpha=0.10)
        self.assertEqual(calibrator.rank, 9)
        self.assertEqual(calibrator.quantile, 9.0)
        result = calibrator.interval(100.0)
        self.assertEqual(result.status, "CALIBRATED")
        self.assertAlmostEqual(result.nominal_level, 0.90)
        self.assertEqual(result.lower_bound, 91.0)
        self.assertEqual(result.upper_bound, 109.0)

    def test_unavailable_finite_sample_rank_does_not_claim_finite_interval(self):
        calibrator = fit_split_conformal(examples(8), alpha=0.10)
        self.assertEqual(calibrator.rank, 9)
        self.assertIsNone(calibrator.quantile)
        result = calibrator.interval(100.0)
        self.assertEqual(result.status, "INSUFFICIENT_CALIBRATION")
        self.assertIsNone(result.lower_bound)
        self.assertIsNone(result.upper_bound)

    def test_calibrator_refuses_train_or_test_rows_and_duplicate_ids(self):
        with self.assertRaisesRegex(DataValidationError, "calibration partition only"):
            fit_split_conformal(examples(1, partition="test"))
        duplicate = examples(2)
        duplicate[1] = PredictionExample("calibration-BBB-0", "other", 100.0, 101.0, "calibration")
        with self.assertRaisesRegex(DataValidationError, "instrument IDs must be unique"):
            fit_split_conformal(duplicate)

    def test_invalid_alpha_and_overflowed_residual_are_rejected(self):
        with self.assertRaises(DataValidationError):
            fit_split_conformal(examples(1), alpha=1.0)
        overflow = [PredictionExample("x", "i", 1e308, -1e308, "calibration")]
        with self.assertRaisesRegex(DataValidationError, "residuals must be finite"):
            fit_split_conformal(overflow)


class CalibrationMetricsTests(unittest.TestCase):
    def test_cohort_falls_back_to_pooled_calibrator_when_small(self):
        rows = examples(1, cohort="AAA") + examples(8, cohort="BBB")
        calibrators = CohortCalibrators.fit(rows, alpha=0.10, minimum_cohort_size=2)
        interval = calibrators.interval(100.0, cohort="AAA")
        self.assertTrue(interval.cohort_fallback)
        self.assertEqual(interval.calibration_count, 9)
        self.assertEqual(interval.status, "CALIBRATED")

    def test_metrics_report_nominal_measured_coverage_and_winkler_score(self):
        calibrators = CohortCalibrators.fit(examples(9, errors=[0.1] * 9), alpha=0.10)
        test = [
            PredictionExample("t1", "test-i1", 100.0, 100.05, "test", "BBB"),
            PredictionExample("t2", "test-i2", 100.0, 100.20, "test", "BBB"),
        ]
        metrics = evaluate_intervals(calibrators, test)
        cohort = next(row for row in metrics if row.cohort == "BBB")
        self.assertEqual(cohort.count, 2)
        self.assertEqual(cohort.interval_count, 2)
        self.assertEqual(cohort.unavailable_count, 0)
        self.assertAlmostEqual(cohort.nominal_coverage, 0.90)
        self.assertAlmostEqual(cohort.empirical_coverage, 0.50)
        self.assertAlmostEqual(cohort.coverage_gap, -0.40)
        self.assertAlmostEqual(cohort.mean_width, 0.2)
        self.assertAlmostEqual(cohort.mean_interval_score, 1.2)

    def test_winkler_score_hand_calculated_cases(self):
        self.assertEqual(interval_score(5, 4, 6, 0.1), 2)
        self.assertAlmostEqual(interval_score(3, 4, 6, 0.1), 22)
        self.assertAlmostEqual(interval_score(7, 4, 6, 0.1), 22)

    def test_evaluator_accepts_test_partition_only(self):
        calibrators = CohortCalibrators.fit(examples(9), alpha=0.10)
        with self.assertRaisesRegex(DataValidationError, "test partition only"):
            evaluate_intervals(calibrators, examples(1, partition="calibration"))


if __name__ == "__main__":
    unittest.main()
