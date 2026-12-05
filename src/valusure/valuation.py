"""Discounted-cash-flow baseline for fixed-rate bullet bonds."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from .cashflows import accrued_interest, cash_flow_schedule
from .conventions import year_fraction_act_365f
from .curves import ZeroCurve
from .errors import DataValidationError
from .schemas import Bond
from .validation import finite_number

MODEL_VERSION = "dcf-baseline-0.1.0"


@dataclass(frozen=True, slots=True)
class ValuationResult:
    instrument_id: str
    valuation_date: str
    model_version: str
    status: str
    estimated_clean_price: float
    estimated_accrued_interest: float
    estimated_dirty_price: float
    credit_spread: float
    liquidity_adjustment: float
    curve_extrapolated: bool
    explanation: str
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["warnings"] = list(self.warnings)
        return result


def price_bond(
    bond: Bond,
    curve: ZeroCurve,
    *,
    credit_spread: float = 0.0,
    liquidity_adjustment: float = 0.0,
) -> ValuationResult:
    spread = finite_number(credit_spread, "credit_spread")
    liquidity = finite_number(liquidity_adjustment, "liquidity_adjustment")
    dirty = 0.0
    extrapolated = False
    for flow in cash_flow_schedule(bond):
        if flow.payment_date < bond.valuation_date:
            continue
        t = year_fraction_act_365f(bond.valuation_date, flow.payment_date)
        quote = curve.zero_rate(t)
        extrapolated |= quote.extrapolated
        exponent = -(quote.zero_rate + spread + liquidity) * t
        try:
            discount = math.exp(exponent)
        except OverflowError as exc:
            raise DataValidationError("discount factor overflow; rate/tenor is outside numeric support") from exc
        present_value = flow.amount * discount
        if not math.isfinite(present_value):
            raise DataValidationError("discounted cash flow is not finite")
        dirty += present_value
    interest = accrued_interest(bond)
    clean = dirty - interest
    if not all(math.isfinite(value) for value in (clean, interest, dirty)):
        raise DataValidationError("valuation produced a non-finite price")
    warnings = ("reference_curve_flat_extrapolation",) if extrapolated else ()
    return ValuationResult(
        instrument_id=bond.instrument_id,
        valuation_date=bond.valuation_date.isoformat(),
        model_version=MODEL_VERSION,
        status="ESTIMATED",
        estimated_clean_price=clean,
        estimated_accrued_interest=interest,
        estimated_dirty_price=dirty,
        credit_spread=spread,
        liquidity_adjustment=liquidity,
        curve_extrapolated=extrapolated,
        explanation="Discounted contractual cash flows on a continuously compounded ACT/365F curve; spread and liquidity adjustment are additive.",
        warnings=warnings,
    )

