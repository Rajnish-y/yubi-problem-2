"""Training-only scaling and a small deterministic ridge-regression challenger."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Iterable, Literal

from .comparables import ComparableEstimate, RATING_ORDER
from .conventions import year_fraction_act_365f
from .errors import DataValidationError
from .schemas import Bond
from .validation import finite_number

TARGETS = ("credit", "liquidity")
SECTORS = ("FINANCIALS", "INDUSTRIALS", "ENERGY", "UTILITIES")
LIQUIDITY_TIERS = ("HIGH", "MEDIUM", "LOW")
FEATURE_NAMES = (
    "peer_credit_spread", "peer_liquidity_adjustment", "remaining_term_years", "coupon_rate",
    "rating_rank", "secured", "effective_comparable_count",
    *(f"sector_{name.lower()}" for name in SECTORS),
    *(f"liquidity_{name.lower()}" for name in LIQUIDITY_TIERS),
)


def feature_vector(bond: Bond, estimate: ComparableEstimate) -> tuple[float, ...]:
    """Build features from as-of peer estimates and contractual/static fields."""
    rating_rank = RATING_ORDER.index(bond.rating) / max(1, len(RATING_ORDER) - 1) if bond.rating in RATING_ORDER else 0.5
    values = [
        estimate.estimated_spread if estimate.estimated_spread is not None else 0.0,
        estimate.estimated_liquidity_adjustment if estimate.estimated_liquidity_adjustment is not None else 0.0,
        year_fraction_act_365f(bond.valuation_date, bond.maturity_date),
        bond.coupon_rate,
        rating_rank,
        float(bond.secured_flag),
        estimate.effective_comparable_count,
    ]
    values.extend(float(bond.sector == sector) for sector in SECTORS)
    values.extend(float(bond.liquidity_tier == tier) for tier in LIQUIDITY_TIERS)
    if len(values) != len(FEATURE_NAMES) or not all(math.isfinite(value) for value in values):
        raise DataValidationError("model feature vector is malformed or non-finite")
    return tuple(values)


@dataclass(frozen=True, slots=True)
class LabeledFeatureRow:
    instrument_id: str
    features: tuple[float, ...]
    actual_credit_spread: float
    actual_liquidity_adjustment: float
    partition: str

    def __post_init__(self) -> None:
        if self.partition not in {"train", "calibration", "test"}:
            raise DataValidationError("model row partition must be train, calibration, or test")
        if not self.instrument_id:
            raise DataValidationError("model row instrument_id is required")
        if len(self.features) != len(FEATURE_NAMES):
            raise DataValidationError("model row feature count does not match model schema")
        for value in self.features:
            finite_number(value, "feature")
        finite_number(self.actual_credit_spread, "actual_credit_spread")
        finite_number(self.actual_liquidity_adjustment, "actual_liquidity_adjustment")


def _solve(matrix: list[list[float]], target: list[float]) -> list[float]:
    """Solve a small dense system with partial pivoting."""
    n = len(target)
    augmented = [row[:] + [target[index]] for index, row in enumerate(matrix)]
    for column in range(n):
        pivot = max(range(column, n), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            raise DataValidationError("ridge normal matrix is singular")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(n):
            if row == column:
                continue
            factor = augmented[row][column]
            if factor:
                augmented[row] = [
                    value - factor * pivot_value
                    for value, pivot_value in zip(augmented[row], augmented[column])
                ]
    return [augmented[index][-1] for index in range(n)]


class RidgeSpreadModel:
    """Small interpretable ridge model, with scaling fitted on training rows only."""

    def __init__(self, target: Literal["credit", "liquidity"], ridge: float = 10.0):
        if target not in TARGETS:
            raise DataValidationError(f"target must be one of {TARGETS}")
        if not math.isfinite(ridge) or ridge <= 0:
            raise DataValidationError("ridge regularization must be finite and positive")
        self.target = target
        self.ridge = ridge
        self.means: tuple[float, ...] | None = None
        self.scales: tuple[float, ...] | None = None
        self.coefficients: tuple[float, ...] | None = None
        self.training_count = 0

    def fit(self, rows: Iterable[LabeledFeatureRow]) -> "RidgeSpreadModel":
        data = list(rows)
        if not data:
            raise DataValidationError("ridge model requires training rows")
        if any(row.partition != "train" for row in data):
            raise DataValidationError("ridge model may be fit on train partition only")
        if len({row.instrument_id for row in data}) != len(data):
            raise DataValidationError("ridge training instrument IDs must be unique")
        width = len(FEATURE_NAMES)
        means = [statistics.fmean(row.features[column] for row in data) for column in range(width)]
        scales = [statistics.pstdev(row.features[column] for row in data) or 1.0 for column in range(width)]
        normalized = [[1.0] + [(row.features[j] - means[j]) / scales[j] for j in range(width)] for row in data]
        target_values = [row.actual_credit_spread if self.target == "credit" else row.actual_liquidity_adjustment for row in data]
        dimension = width + 1
        gram = [[0.0] * dimension for _ in range(dimension)]
        cross = [0.0] * dimension
        for vector, outcome in zip(normalized, target_values):
            for i in range(dimension):
                cross[i] += vector[i] * outcome
                for j in range(dimension):
                    gram[i][j] += vector[i] * vector[j]
        for index in range(1, dimension):
            gram[index][index] += self.ridge
        coefficients = _solve(gram, cross)
        if not all(math.isfinite(value) for value in coefficients):
            raise DataValidationError("ridge fit produced non-finite coefficients")
        self.means, self.scales = tuple(means), tuple(scales)
        self.coefficients = tuple(coefficients)
        self.training_count = len(data)
        return self

    def predict(self, features: tuple[float, ...]) -> float:
        if self.coefficients is None or self.means is None or self.scales is None:
            raise DataValidationError("ridge model has not been fit")
        if len(features) != len(FEATURE_NAMES):
            raise DataValidationError("prediction feature count does not match model schema")
        values = [1.0] + [(finite_number(features[j], "feature") - self.means[j]) / self.scales[j] for j in range(len(features))]
        prediction = math.fsum(coefficient * value for coefficient, value in zip(self.coefficients, values))
        if not math.isfinite(prediction):
            raise DataValidationError("ridge prediction is not finite")
        return prediction

