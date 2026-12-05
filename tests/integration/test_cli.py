import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class CliSmokeTests(unittest.TestCase):
    def test_one_command_demo_returns_point_and_labelled_interval(self):
        completed = subprocess.run(
            [sys.executable, "run.py", "demo"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        output = json.loads(completed.stdout)
        self.assertEqual(output["status"], "LOW_DATA_SUPPORT")
        self.assertIsNotNone(output["estimated_clean_price"])
        self.assertEqual(output["prediction_interval"]["status"], "CALIBRATED_SYNTHETIC_REFERENCE")
        self.assertLessEqual(
            output["prediction_interval"]["lower_bound"],
            output["prediction_interval"]["upper_bound"],
        )
        self.assertEqual(output["input_metadata"]["data_origin"], "synthetic only")


if __name__ == "__main__":
    unittest.main()
