"""Seeded, explicitly synthetic market-like data for reproducible evaluation."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date

from .cashflows import cash_flow_schedule
from .comparables import ComparableObservation
from .conventions import add_months
from .curves import ZeroCurve
from .schemas import Bond, CurveNode
from .valuation import price_bond

RATINGS = ("AAA", "AA", "A", "BBB", "BB", "B")
RATING_WEIGHTS = (0.07, 0.13, 0.20, 0.30, 0.20, 0.10)
SECTORS = ("FINANCIALS", "INDUSTRIALS", "ENERGY", "UTILITIES")
SECTOR_WEIGHTS = (0.35, 0.30, 0.18, 0.17)
LIQUIDITY = ("HIGH", "MEDIUM", "LOW")
LIQUIDITY_WEIGHTS = (0.25, 0.50, 0.25)
RATING_CREDIT_BPS = {"AAA": 55, "AA": 80, "A": 115, "BBB": 165, "BB": 285, "B": 470}
SECTOR_CREDIT_BPS = {"FINANCIALS": 15, "INDUSTRIALS": 0, "ENERGY": 25, "UTILITIES": -5}
LIQUIDITY_BPS = {"HIGH": 5, "MEDIUM": 18, "LOW": 42}


@dataclass(frozen=True, slots=True)
class SyntheticCase:
    bond: Bond
    curve: ZeroCurve
    observations: tuple[ComparableObservation, ...]
    actual_credit_spread: float
    actual_liquidity_adjustment: float
    actual_clean_price: float
    cohort: str
    partition: str


@dataclass(frozen=True, slots=True)
class SyntheticDataset:
    seed: int
    cases: tuple[SyntheticCase, ...]
    seed_observation_count: int
    description: str = "Synthetic values generated from a disclosed stylized spread process; not market observations."

    def cases_for(self, partition: str) -> tuple[SyntheticCase, ...]:
        return tuple(case for case in self.cases if case.partition == partition)


def _curve(regime: int) -> ZeroCurve:
    level = 0.040 + 0.005 * regime
    slope = 0.0015
    return ZeroCurve([
        CurveNode(tenor_years=tenor, zero_rate=level + slope * (tenor - 1.0))
        for tenor in (1.0, 3.0, 5.0, 10.0, 15.0, 20.0)
    ])


def _make_profile(
    rng: random.Random,
    *,
    issuer_id: str,
    instrument_id: str,
    valuation_date: date,
    regime: int,
    observation_noise: bool,
) -> tuple[Bond, float, float, ComparableObservation]:
    rating = rng.choices(RATINGS, weights=RATING_WEIGHTS, k=1)[0]
    sector = rng.choices(SECTORS, weights=SECTOR_WEIGHTS, k=1)[0]
    liquidity_tier = rng.choices(LIQUIDITY, weights=LIQUIDITY_WEIGHTS, k=1)[0]
    secured = rng.random() < 0.28
    tenor_months = rng.choice((24, 36, 48, 60, 84, 120, 180))
    coupon_rate = min(0.22, max(0.0, rng.gauss(0.085, 0.022)))
    issue_date = add_months(valuation_date, -24)
    maturity_date = add_months(issue_date, 24 + tenor_months)
    bond = Bond.from_mapping({
        "instrument_id": instrument_id,
        "issuer_id": issuer_id,
        "currency": "INR",
        "face_value": 100.0,
        "coupon_rate": coupon_rate,
        "coupon_frequency": 2,
        "issue_date": issue_date.isoformat(),
        "maturity_date": maturity_date.isoformat(),
        "valuation_date": valuation_date.isoformat(),
        "day_count_convention": "ACT/ACT_ICMA",
        "seniority": "SENIOR_UNSECURED" if not secured else "SENIOR_SECURED",
        "secured_flag": secured,
        "rating": rating,
        "sector": sector,
        "liquidity_tier": liquidity_tier,
    })
    remaining_years = tenor_months / 12.0
    credit_bps = (
        RATING_CREDIT_BPS[rating]
        + SECTOR_CREDIT_BPS[sector]
        + 9.0 * (remaining_years - 5.0)
        - (35.0 if secured else 0.0)
        + 18.0 * regime
        + rng.gauss(0.0, 34.0)
    )
    credit_spread = max(-0.0005, credit_bps / 10000.0)
    liquidity_bps = LIQUIDITY_BPS[liquidity_tier] + 4.0 * regime + rng.gauss(0.0, 3.0)
    liquidity_adjustment = max(0.0, liquidity_bps / 10000.0)
    if observation_noise:
        observed_credit = credit_spread + rng.gauss(0.0, 0.0004)
        observed_liquidity = max(0.0, liquidity_adjustment + rng.gauss(0.0, 0.0002))
    else:
        observed_credit = credit_spread
        observed_liquidity = liquidity_adjustment
    observation = ComparableObservation.from_mapping({
        "instrument_id": instrument_id,
        "issuer_id": issuer_id,
        "currency": "INR",
        "observation_date": valuation_date.isoformat(),
        "maturity_date": maturity_date.isoformat(),
        "coupon_rate": coupon_rate,
        "seniority": bond.seniority,
        "secured_flag": secured,
        "rating": rating,
        "sector": sector,
        "liquidity_tier": liquidity_tier,
        "spread": observed_credit,
        "liquidity_adjustment": observed_liquidity,
        "spread_convention": "CONTINUOUS_ZERO_SPREAD",
    })
    return bond, credit_spread, liquidity_adjustment, observation


def generate_dataset(
    *, seed: int = 20261205, train_count: int = 240, calibration_count: int = 100, test_count: int = 100,
) -> SyntheticDataset:
    """Generate an issuer-disjoint, chronological synthetic evaluation set.

    Train, calibration, and test observation dates are ordered. A target sees
    only seed or earlier-period peer observations, never same-period or future
    target labels. The seed peer pool is generated from a separate issuer set.
    """
    if min(train_count, calibration_count, test_count) <= 0:
        raise ValueError("all synthetic partitions must contain at least one case")
    seed_rng = random.Random(seed ^ 0x5A17)
    seed_date = date(2023, 10, 15)
    peer_observations: list[ComparableObservation] = []
    for index in range(120):
        _, _, _, observation = _make_profile(
            seed_rng,
            issuer_id=f"SEED-ISSUER-{index:04d}",
            instrument_id=f"SEED-BOND-{index:04d}",
            valuation_date=seed_date,
            regime=0,
            observation_noise=True,
        )
        peer_observations.append(observation)

    rng = random.Random(seed)
    period_specs = (
        ("train", date(2024, 1, 15), 0, train_count),
        ("calibration", date(2024, 4, 15), 1, calibration_count),
        ("test", date(2024, 7, 15), 2, test_count),
    )
    cases: list[SyntheticCase] = []
    past_observations = list(peer_observations)
    for partition, valuation_date, regime, count in period_specs:
        period_observations: list[ComparableObservation] = []
        for index in range(count):
            issuer_id = f"{partition.upper()}-ISSUER-{index:04d}"
            instrument_id = f"{partition.upper()}-BOND-{index:04d}"
            bond, credit, liquidity, observation = _make_profile(
                rng,
                issuer_id=issuer_id,
                instrument_id=instrument_id,
                valuation_date=valuation_date,
                regime=regime,
                observation_noise=True,
            )
            curve = _curve(regime)
            actual = price_bond(bond, curve, credit_spread=credit, liquidity_adjustment=liquidity)
            cohort = "IG" if rating_rank(bond.rating) <= rating_rank("BBB") else "HY"
            cases.append(SyntheticCase(
                bond=bond,
                curve=curve,
                observations=tuple(past_observations),
                actual_credit_spread=credit,
                actual_liquidity_adjustment=liquidity,
                actual_clean_price=actual.estimated_clean_price,
                cohort=cohort,
                partition=partition,
            ))
            period_observations.append(observation)
        past_observations.extend(period_observations)
    return SyntheticDataset(seed, tuple(cases), len(peer_observations))


def rating_rank(rating: str) -> int:
    try:
        return RATINGS.index(rating)
    except ValueError:
        return len(RATINGS)

