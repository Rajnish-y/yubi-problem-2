"""Shared strict parsing and numeric validation helpers."""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from .errors import DataValidationError


def parse_date(value: Any, field: str) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise DataValidationError(f"{field} must be an ISO date (YYYY-MM-DD)")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise DataValidationError(f"{field} must be an ISO date (YYYY-MM-DD)") from exc
    if parsed.isoformat() != value:
        raise DataValidationError(f"{field} must use canonical YYYY-MM-DD format")
    return parsed


def finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DataValidationError(f"{field} must be a number")
    result = float(value)
    if not math.isfinite(result):
        raise DataValidationError(f"{field} must be finite")
    return result


def positive_number(value: Any, field: str) -> float:
    result = finite_number(value, field)
    if result <= 0:
        raise DataValidationError(f"{field} must be greater than zero")
    return result


def required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DataValidationError(f"{field} must be a non-empty string")
    if value != value.strip():
        raise DataValidationError(f"{field} must not contain surrounding whitespace")
    return value

