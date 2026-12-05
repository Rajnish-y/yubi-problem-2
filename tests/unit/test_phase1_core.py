import json
import math
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from valusure.cashflows import accrued_interest, cash_flow_schedule, coupon_dates
from valusure.curves import ZeroCurve
from valusure.errors import DataValidationError, UnsupportedInstrumentError
from valusure.schemas import Bond, CurveNode
from valusure.valuation import price_bond


def sample_bond(**updates):
    raw = {
        "instrument_id": "BOND-1",
        "issuer_id": "ISSUER-1",
        "currency": "INR",
        "face_value": 100.0,
        "coupon_rate": 0.05,
        "coupon_frequency": 2,
        "issue_date": "2024-01-01",
        "maturity_date": "2025-01-01",
        "valuation_date": "2024-04-01",
    }
    raw.update(updates)
    return Bond.from_mapping(raw)


class SchemaTests(unittest.TestCase):
    def test_non_finite_and_unknown_values_are_rejected(self):
        with self.assertRaisesRegex(DataValidationError, "finite"):
            sample_bond(face_value=math.nan)
        with self.assertRaisesRegex(DataValidationError, "unsupported bond fields"):
            sample_bond(embedded_option=True)

    def test_unsupported_day_count_and_instrument_are_rejected(self):
        with self.assertRaisesRegex(DataValidationError, "unsupported day_count"):
            sample_bond(day_count_convention="30/360")
        with self.assertRaises(UnsupportedInstrumentError):
            sample_bond(instrument_type="FLOATING_RATE")

    def test_date_order_and_frequency_are_checked(self):
        with self.assertRaisesRegex(DataValidationError, "valuation_date"):
            sample_bond(valuation_date="2025-01-02")
        with self.assertRaisesRegex(DataValidationError, "coupon_frequency"):
            sample_bond(coupon_frequency=3)


class CashFlowTests(unittest.TestCase):
    def test_schedule_reconciles_coupon_and_principal(self):
        bond = sample_bond()
        flows = cash_flow_schedule(bond)
        self.assertEqual(coupon_dates(bond), (date(2024, 7, 1), date(2025, 1, 1)))
        self.assertEqual([flow.coupon for flow in flows], [2.5, 2.5])
        self.assertEqual([flow.principal for flow in flows], [0.0, 100.0])
        self.assertAlmostEqual(sum(flow.amount for flow in flows), 105.0)

    def test_icma_accrual_and_coupon_date_reset(self):
        self.assertAlmostEqual(accrued_interest(sample_bond()), 1.25)
        self.assertEqual(accrued_interest(sample_bond(valuation_date="2024-07-01")), 0.0)
        self.assertEqual(accrued_interest(sample_bond(valuation_date="2024-01-01")), 0.0)

    def test_irregular_stub_is_explicitly_rejected(self):
        bond = sample_bond(maturity_date="2025-02-01", valuation_date="2024-04-01")
        with self.assertRaisesRegex(DataValidationError, "stub coupon"):
            cash_flow_schedule(bond)

    def test_maturity_cashflow_is_redemption_plus_coupon(self):
        flows = cash_flow_schedule(sample_bond(valuation_date="2025-01-01"))
        self.assertEqual(flows[-1].payment_date, date(2025, 1, 1))
        self.assertEqual(flows[-1].amount, 102.5)


class CurveAndPricingTests(unittest.TestCase):
    def test_linear_curve_interpolation_and_flat_extrapolation(self):
        curve = ZeroCurve([CurveNode(1.0, 0.02), CurveNode(3.0, 0.04)])
        self.assertAlmostEqual(curve.zero_rate(2.0).zero_rate, 0.03)
        self.assertFalse(curve.zero_rate(2.0).extrapolated)
        self.assertTrue(curve.zero_rate(4.0).extrapolated)
        self.assertEqual(curve.zero_rate(4.0).zero_rate, 0.04)

    def test_zero_curve_golden_clean_dirty_and_accrual(self):
        bond = sample_bond()
        result = price_bond(bond, ZeroCurve([CurveNode(1.0, 0.0)]))
        self.assertAlmostEqual(result.estimated_dirty_price, 105.0)
        self.assertAlmostEqual(result.estimated_accrued_interest, 1.25)
        self.assertAlmostEqual(result.estimated_clean_price, 103.75)
        self.assertAlmostEqual(
            result.estimated_dirty_price,
            result.estimated_clean_price + result.estimated_accrued_interest,
        )

    def test_increasing_rate_or_spread_cannot_increase_value(self):
        bond = sample_bond()
        curve = ZeroCurve([CurveNode(0.25, 0.02), CurveNode(1.0, 0.03)])
        base = price_bond(bond, curve, credit_spread=0.01).estimated_dirty_price
        shocked = price_bond(bond, curve, credit_spread=0.02).estimated_dirty_price
        higher_curve = price_bond(
            bond, ZeroCurve([CurveNode(0.25, 0.03), CurveNode(1.0, 0.04)]), credit_spread=0.01
        ).estimated_dirty_price
        self.assertLess(shocked, base)
        self.assertLess(higher_curve, base)

    def test_duplicate_curve_tenors_are_rejected(self):
        with self.assertRaisesRegex(DataValidationError, "duplicate tenors"):
            ZeroCurve([CurveNode(1.0, 0.02), CurveNode(1.0, 0.03)])


if __name__ == "__main__":
    unittest.main()
