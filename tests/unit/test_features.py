import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.errors import DataValidationError
from valusure.features import FEATURE_NAMES, LabeledFeatureRow, RidgeSpreadModel


def row(identifier, partition, x, credit, liquidity):
    features = tuple(float(x if index == 0 else 0.0) for index in range(len(FEATURE_NAMES)))
    return LabeledFeatureRow(identifier, features, credit, liquidity, partition)


class RidgeModelTests(unittest.TestCase):
    def test_ridge_fits_training_rows_and_predicts_finite_values(self):
        training = [row(f"i{index}", "train", float(index), 0.01 + index * 0.001, 0.001) for index in range(20)]
        model = RidgeSpreadModel("credit", ridge=0.1).fit(training)
        prediction = model.predict(training[10].features)
        self.assertTrue(0.01 < prediction < 0.03)
        self.assertEqual(model.training_count, 20)

    def test_calibration_and_test_labels_cannot_fit_model(self):
        with self.assertRaisesRegex(DataValidationError, "train partition only"):
            RidgeSpreadModel("credit").fit([row("i1", "calibration", 1, 0.02, 0.001)])

    def test_duplicate_training_ids_are_rejected(self):
        duplicate = [row("same", "train", 1, 0.01, 0.001), row("same", "train", 2, 0.02, 0.002)]
        with self.assertRaisesRegex(DataValidationError, "IDs must be unique"):
            RidgeSpreadModel("credit").fit(duplicate)


if __name__ == "__main__":
    unittest.main()
