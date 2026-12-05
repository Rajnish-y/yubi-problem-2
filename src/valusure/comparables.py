"""Leakage-safe comparable filtering and robust weighted-median spread inference."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Iterable, Mapping

from .conventions import year_fraction_act_365f
from .errors import DataValidationError
from .schemas import Bond
from .validation import finite_number, parse_date, positive_number, required_text

SPREAD_CONVENTION = "CONTINUOUS_ZERO_SPREAD"
RATING_ORDER = (
    "AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-",
    "BB+", "BB", "BB-", "B+", "B", "B-", "CCC", "CC", "C", "D",
)
_RATING_INDEX = {rating: index for index, rating in enumerate(RATING_ORDER)}


@dataclass(frozen=True, slots=True)
class ComparableObservation:
    instrument_id: str
    issuer_id: str
    currency: str
    observation_date: date
    maturity_date: date
    coupon_rate: float
    seniority: str
    secured_flag: bool
    rating: str
    sector: str
    liquidity_tier: str
    spread: float
    liquidity_adjustment: float
    spread_convention: str

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ComparableObservation":
        required = {
            "instrument_id", "issuer_id", "currency", "observation_date", "maturity_date",
            "coupon_rate", "seniority", "secured_flag", "rating", "sector", "spread", "spread_convention",
            "liquidity_tier", "liquidity_adjustment",
        }
        if not isinstance(raw, Mapping):
            raise DataValidationError("comparable observation must be a JSON object")
        missing, unknown = required - raw.keys(), raw.keys() - required
        if missing:
            raise DataValidationError(f"missing comparable fields: {', '.join(sorted(missing))}")
        if unknown:
            raise DataValidationError(f"unsupported comparable fields: {', '.join(sorted(unknown))}")
        secured = raw["secured_flag"]
        if not isinstance(secured, bool):
            raise DataValidationError("comparable secured_flag must be a boolean")
        convention = required_text(raw["spread_convention"], "spread_convention")
        if convention != SPREAD_CONVENTION:
            raise DataValidationError(f"unsupported spread_convention: {convention}")
        observation_date = parse_date(raw["observation_date"], "observation_date")
        maturity_date = parse_date(raw["maturity_date"], "maturity_date")
        if maturity_date <= observation_date:
            raise DataValidationError("comparable maturity_date must follow observation_date")
        coupon_rate = finite_number(raw["coupon_rate"], "comparable coupon_rate")
        if coupon_rate < 0:
            raise DataValidationError("comparable coupon_rate must be non-negative")
        return cls(
            instrument_id=required_text(raw["instrument_id"], "instrument_id"),
            issuer_id=required_text(raw["issuer_id"], "issuer_id"),
            currency=required_text(raw["currency"], "currency").upper(),
            observation_date=observation_date,
            maturity_date=maturity_date,
            coupon_rate=coupon_rate,
            seniority=required_text(raw["seniority"], "comparable seniority").upper(),
            secured_flag=secured,
            rating=required_text(raw["rating"], "comparable rating").upper(),
            sector=required_text(raw["sector"], "comparable sector").upper(),
            liquidity_tier=required_text(raw["liquidity_tier"], "comparable liquidity_tier").upper(),
            spread=finite_number(raw["spread"], "comparable spread"),
            liquidity_adjustment=finite_number(raw["liquidity_adjustment"], "comparable liquidity_adjustment"),
            spread_convention=convention,
        )


@dataclass(frozen=True, slots=True)
class ComparableConfig:
    lookback_days: int = 365
    recency_half_life_days: float = 120.0
    min_comparables: int = 3
    similarity_floor: float = 0.20
    prior_strength: float = 3.0
    exclude_same_issuer: bool = True

    def __post_init__(self) -> None:
        if isinstance(self.lookback_days, bool) or not isinstance(self.lookback_days, int) or self.lookback_days <= 0:
            raise DataValidationError("lookback_days must be a positive integer")
        if isinstance(self.min_comparables, bool) or not isinstance(self.min_comparables, int) or self.min_comparables <= 0:
            raise DataValidationError("min_comparables must be a positive integer")
        if not math.isfinite(self.recency_half_life_days) or self.recency_half_life_days <= 0:
            raise DataValidationError("recency_half_life_days must be finite and positive")
        if not math.isfinite(self.similarity_floor) or not 0 <= self.similarity_floor <= 1:
            raise DataValidationError("similarity_floor must be between zero and one")
        if not math.isfinite(self.prior_strength) or self.prior_strength < 0:
            raise DataValidationError("prior_strength must be finite and non-negative")
        if not isinstance(self.exclude_same_issuer, bool):
            raise DataValidationError("exclude_same_issuer must be a boolean")


@dataclass(frozen=True, slots=True)
class ComparableEstimate:
    status: str
    estimated_spread: float | None
    estimated_liquidity_adjustment: float | None
    local_spread: float | None
    broad_prior_spread: float | None
    local_liquidity_adjustment: float | None
    broad_prior_liquidity_adjustment: float | None
    comparable_count: int
    effective_comparable_count: float
    comparable_ids: tuple[str, ...]
    max_observation_age_days: int | None
    exclusion_counts: tuple[tuple[str, int], ...]
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["comparable_ids"] = list(self.comparable_ids)
        result["exclusion_counts"] = dict(self.exclusion_counts)
        return result


def _rating_distance(left: str, right: str) -> float:
    li, ri = _RATING_INDEX.get(left), _RATING_INDEX.get(right)
    if li is None or ri is None:
        return 5.0 if left != right else 0.0
    return float(abs(li - ri))


def _weighted_median(values: list[tuple[float, float]]) -> float:
    if not values:
        raise DataValidationError("cannot calculate a weighted median without observations")
    ordered = sorted(values, key=lambda pair: pair[0])
    total = math.fsum(weight for _, weight in ordered)
    if not math.isfinite(total) or total <= 0:
        raise DataValidationError("comparable weights must sum to a finite positive value")
    cutoff = total / 2.0
    cumulative = 0.0
    for value, weight in ordered:
        cumulative += weight
        if cumulative >= cutoff:
            return value
    return ordered[-1][0]


def estimate_comparable_spread(
    target: Bond,
    observations: Iterable[ComparableObservation],
    config: ComparableConfig = ComparableConfig(),
) -> ComparableEstimate:
    """Estimate a continuous zero spread using compatible, as-of observations only.

    Currency, seniority and secured status are hard gates. Similarity and age
    produce exponential weights; a weighted median limits single-price outlier
    influence. A broad compatible-peer median stabilizes sparse local matches.
    """
    counts = {
        "future": 0, "self_instrument": 0, "same_issuer": 0, "currency": 0,
        "security_rank": 0, "stale": 0, "nonpositive_remaining_term": 0,
    }
    eligible: list[tuple[ComparableObservation, int, float, float]] = []
    for obs in observations:
        if obs.observation_date > target.valuation_date:
            counts["future"] += 1
            continue
        if obs.instrument_id == target.instrument_id:
            counts["self_instrument"] += 1
            continue
        if config.exclude_same_issuer and obs.issuer_id == target.issuer_id:
            counts["same_issuer"] += 1
            continue
        if obs.currency != target.currency:
            counts["currency"] += 1
            continue
        if obs.seniority != target.seniority or obs.secured_flag != target.secured_flag:
            counts["security_rank"] += 1
            continue
        age = (target.valuation_date - obs.observation_date).days
        if age > config.lookback_days:
            counts["stale"] += 1
            continue
        if obs.maturity_date <= target.valuation_date:
            counts["nonpositive_remaining_term"] += 1
            continue
        remaining = year_fraction_act_365f(target.valuation_date, obs.maturity_date)
        target_term = year_fraction_act_365f(target.valuation_date, target.maturity_date)
        rating_gap = _rating_distance(target.rating, obs.rating)
        sector_gap = 0.0 if target.sector == obs.sector else 1.0
        liquidity_gap = abs(
            {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(target.liquidity_tier, 3)
            - {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(obs.liquidity_tier, 3)
        )
        term_gap = abs(target_term - remaining)
        coupon_gap = abs(target.coupon_rate - obs.coupon_rate)
        age_weight = math.exp(-age / config.recency_half_life_days)
        similarity = math.exp(
            -0.45 * rating_gap - 0.40 * sector_gap - 0.25 * liquidity_gap
            -0.35 * term_gap - 2.0 * coupon_gap
        )
        local_weight = age_weight * similarity
        eligible.append((obs, age, local_weight, age_weight))

    counts["eligible"] = len(eligible)
    if not eligible:
        return ComparableEstimate(
            status="NOT_ESTIMABLE", estimated_spread=None, local_spread=None,
            estimated_liquidity_adjustment=None, broad_prior_spread=None,
            local_liquidity_adjustment=None, broad_prior_liquidity_adjustment=None,
            comparable_count=0, effective_comparable_count=0.0,
            comparable_ids=(), max_observation_age_days=None,
            exclusion_counts=tuple(sorted(counts.items())),
            explanation="No compatible, non-stale, as-of spread observations are available.",
        )

    local = [(obs.spread, weight) for obs, _, weight, _ in eligible if weight >= config.similarity_floor]
    broad = [(obs.spread, age_weight) for obs, _, _, age_weight in eligible]
    prior = _weighted_median(broad)
    liquidity_prior = _weighted_median([(obs.liquidity_adjustment, weight) for obs, _, _, weight in eligible])
    local_median = _weighted_median(local) if local else None
    local_liquidity = _weighted_median([
        (obs.liquidity_adjustment, weight)
        for obs, _, weight, _ in eligible if weight >= config.similarity_floor
    ]) if local else None
    if local_median is None:
        estimate = prior
        liquidity_estimate = liquidity_prior
        effective_n = 0.0
        local_ids: tuple[str, ...] = ()
        max_age = max(age for _, age, _, _ in eligible)
    else:
        local_weight_sum = math.fsum(weight for _, weight in local)
        squared_weight_sum = math.fsum(weight * weight for _, weight in local)
        effective_n = local_weight_sum * local_weight_sum / squared_weight_sum
        estimate = (effective_n * local_median + config.prior_strength * prior) / (effective_n + config.prior_strength)
        liquidity_estimate = (
            effective_n * local_liquidity + config.prior_strength * liquidity_prior
        ) / (effective_n + config.prior_strength)
        chosen = [(obs.instrument_id, age) for obs, age, weight, _ in eligible if weight >= config.similarity_floor]
        local_ids = tuple(sorted(instrument_id for instrument_id, _ in chosen))
        max_age = max(age for _, age in chosen)
    status = "ESTIMATED" if len(local) >= config.min_comparables else "LOW_DATA_SUPPORT"
    message = (
        "Robust weighted-median spread shrunk toward a recency-weighted compatible-peer prior."
        if status == "ESTIMATED"
        else "Sparse local peer support; estimate uses a broad compatible-peer prior and must not be treated as high confidence."
    )
    return ComparableEstimate(
        status=status,
        estimated_spread=estimate,
        estimated_liquidity_adjustment=liquidity_estimate,
        local_spread=local_median,
        broad_prior_spread=prior,
        local_liquidity_adjustment=local_liquidity,
        broad_prior_liquidity_adjustment=liquidity_prior,
        comparable_count=len(local),
        effective_comparable_count=effective_n,
        comparable_ids=local_ids,
        max_observation_age_days=max_age,
        exclusion_counts=tuple(sorted(counts.items())),
        explanation=message,
    )

