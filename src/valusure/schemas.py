"""Versioned input and output records for the initial pricing core."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping

from .errors import DataValidationError, UnsupportedInstrumentError
from .validation import finite_number, parse_date, positive_number, required_text

SCHEMA_VERSION = 1
SUPPORTED_FREQUENCIES = frozenset({1, 2, 4, 12})
SUPPORTED_DAY_COUNTS = frozenset({"ACT/ACT_ICMA"})


@dataclass(frozen=True, slots=True)
class Bond:
    instrument_id: str
    issuer_id: str
    currency: str
    face_value: float
    coupon_rate: float
    coupon_frequency: int
    issue_date: date
    maturity_date: date
    valuation_date: date
    day_count_convention: str = "ACT/ACT_ICMA"
    instrument_type: str = "FIXED_RATE_BULLET"
    seniority: str = "SENIOR_UNSECURED"
    secured_flag: bool = False
    rating: str = "NR"
    sector: str = "UNKNOWN"
    liquidity_tier: str = "UNKNOWN"

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "Bond":
        if not isinstance(raw, Mapping):
            raise DataValidationError("bond must be a JSON object")
        required = {
            "instrument_id", "issuer_id", "currency", "face_value", "coupon_rate",
            "coupon_frequency", "issue_date", "maturity_date", "valuation_date",
        }
        allowed = required | {
            "day_count_convention", "instrument_type", "seniority", "secured_flag", "rating", "sector",
            "liquidity_tier",
        }
        missing, unknown = required - raw.keys(), raw.keys() - allowed
        if missing:
            raise DataValidationError(f"missing bond fields: {', '.join(sorted(missing))}")
        if unknown:
            raise DataValidationError(f"unsupported bond fields: {', '.join(sorted(unknown))}")

        kind = raw.get("instrument_type", "FIXED_RATE_BULLET")
        if kind != "FIXED_RATE_BULLET":
            raise UnsupportedInstrumentError(f"unsupported instrument_type: {kind}")
        frequency = raw["coupon_frequency"]
        if isinstance(frequency, bool) or not isinstance(frequency, int) or frequency not in SUPPORTED_FREQUENCIES:
            raise DataValidationError(f"coupon_frequency must be one of {sorted(SUPPORTED_FREQUENCIES)}")
        day_count = raw.get("day_count_convention", "ACT/ACT_ICMA")
        if day_count not in SUPPORTED_DAY_COUNTS:
            raise DataValidationError(f"unsupported day_count_convention: {day_count}")
        secured = raw.get("secured_flag", False)
        if not isinstance(secured, bool):
            raise DataValidationError("secured_flag must be a boolean")

        bond = cls(
            instrument_id=required_text(raw["instrument_id"], "instrument_id"),
            issuer_id=required_text(raw["issuer_id"], "issuer_id"),
            currency=required_text(raw["currency"], "currency").upper(),
            face_value=positive_number(raw["face_value"], "face_value"),
            coupon_rate=finite_number(raw["coupon_rate"], "coupon_rate"),
            coupon_frequency=frequency,
            issue_date=parse_date(raw["issue_date"], "issue_date"),
            maturity_date=parse_date(raw["maturity_date"], "maturity_date"),
            valuation_date=parse_date(raw["valuation_date"], "valuation_date"),
            day_count_convention=day_count,
            instrument_type=kind,
            seniority=required_text(raw.get("seniority", "SENIOR_UNSECURED"), "seniority").upper(),
            secured_flag=secured,
            rating=required_text(raw.get("rating", "NR"), "rating").upper(),
            sector=required_text(raw.get("sector", "UNKNOWN"), "sector").upper(),
            liquidity_tier=required_text(raw.get("liquidity_tier", "UNKNOWN"), "liquidity_tier").upper(),
        )
        if bond.coupon_rate < 0:
            raise DataValidationError("coupon_rate must be non-negative")
        if bond.maturity_date <= bond.issue_date:
            raise DataValidationError("maturity_date must be after issue_date")
        if not bond.issue_date <= bond.valuation_date <= bond.maturity_date:
            raise DataValidationError("valuation_date must be on or between issue_date and maturity_date")
        return bond


@dataclass(frozen=True, slots=True)
class CurveNode:
    tenor_years: float
    zero_rate: float

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "CurveNode":
        if not isinstance(raw, Mapping) or set(raw) != {"tenor_years", "zero_rate"}:
            raise DataValidationError("curve node requires exactly tenor_years and zero_rate")
        tenor = positive_number(raw["tenor_years"], "tenor_years")
        rate = finite_number(raw["zero_rate"], "zero_rate")
        return cls(tenor_years=tenor, zero_rate=rate)

