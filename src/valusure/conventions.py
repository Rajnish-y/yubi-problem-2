"""Explicitly supported date and coupon conventions."""

from __future__ import annotations

import calendar
from datetime import date

from .errors import DataValidationError


def add_months(anchor: date, month_offset: int) -> date:
    month_index = anchor.year * 12 + anchor.month - 1 + month_offset
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    day = min(anchor.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def year_fraction_act_365f(start: date, end: date) -> float:
    """Actual calendar days divided by 365; used for curve time coordinates."""
    if end < start:
        raise DataValidationError("end date must not precede start date")
    return (end - start).days / 365.0

