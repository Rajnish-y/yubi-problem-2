"""Regular fixed-coupon cash-flow schedule and accrued-interest calculation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .conventions import add_months
from .errors import DataValidationError
from .schemas import Bond


@dataclass(frozen=True, slots=True)
class CashFlow:
    payment_date: date
    coupon: float
    principal: float

    @property
    def amount(self) -> float:
        return self.coupon + self.principal


def coupon_dates(bond: Bond) -> tuple[date, ...]:
    """Build a regular schedule anchored on issue_date; stubs are rejected."""
    months = 12 // bond.coupon_frequency
    dates: list[date] = []
    step = 1
    while True:
        payment = add_months(bond.issue_date, step * months)
        if payment >= bond.maturity_date:
            if payment != bond.maturity_date:
                raise DataValidationError("stub coupon schedules are unsupported")
            dates.append(payment)
            break
        dates.append(payment)
        step += 1
        if step > 1200:
            raise DataValidationError("coupon schedule exceeds supported 100-year horizon")
    return tuple(dates)


def cash_flow_schedule(bond: Bond) -> tuple[CashFlow, ...]:
    coupon = bond.face_value * bond.coupon_rate / bond.coupon_frequency
    schedule = coupon_dates(bond)
    return tuple(
        CashFlow(payment_date=payment, coupon=coupon, principal=bond.face_value if payment == bond.maturity_date else 0.0)
        for payment in schedule
    )


def accrued_interest(bond: Bond) -> float:
    """ACT/ACT-ICMA accrual for a regular coupon period.

    Accrual is coupon-per-period times actual elapsed days divided by actual
    reference-period days. On a coupon date accrued interest resets to zero.
    """
    if bond.valuation_date == bond.issue_date:
        return 0.0
    dates = (bond.issue_date,) + coupon_dates(bond)
    for previous, following in zip(dates, dates[1:]):
        if previous <= bond.valuation_date <= following:
            if bond.valuation_date == following:
                return 0.0
            elapsed = (bond.valuation_date - previous).days
            period_days = (following - previous).days
            coupon = bond.face_value * bond.coupon_rate / bond.coupon_frequency
            return coupon * elapsed / period_days
    return 0.0

