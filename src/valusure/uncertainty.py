"""Split-conformal prediction intervals and calibration diagnostics."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Iterable

from .errors import DataValidationError
from .validation import finite_number


@dataclass(frozen=True, slots=True)
class PredictionExample:
    instrument_id: str
    issuer_id: str
    prediction: float
    actual: float
    partition: str
    cohort: str = "ALL"

    def __post_init__(self) -> None:
        if not self.instrument_id or not self.issuer_id:
            raise DataValidationError("prediction examples require instrument_id and issuer_id")
        if self.partition not in {"train", "calibration", "test"}:
            raise DataValidationError("partition must be train, calibration, or test")
        finite_number(self.prediction, "prediction")
        finite_number(self.actual, "actual")


@dataclass(frozen=True, slots=True)
class PredictionInterval:
    prediction: float
    lower_bound: float | None
    upper_bound: float | None
    nominal_level: float
    method: str
    calibration_count: int
    cohort: str
    cohort_fallback: bool
    status: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class SplitConformalCalibrator:
    alpha: float
    calibration_count: int
    rank: int
    quantile: float | None
    method: str = "split_conformal_absolute_price_residual"

    @property
    def nominal_level(self) -> float:
        return 1.0 - self.alpha

    def interval(self, prediction: float, *, cohort: str = "ALL", fallback: bool = False) -> PredictionInterval:
        point = finite_number(prediction, "prediction")
        if self.quantile is None:
            return PredictionInterval(
                prediction=point, lower_bound=None, upper_bound=None,
                nominal_level=self.nominal_level, method=self.method,
                calibration_count=self.calibration_count, cohort=cohort,
                cohort_fallback=fallback, status="INSUFFICIENT_CALIBRATION",
            )
        return PredictionInterval(
            prediction=point,
            lower_bound=point - self.quantile,
            upper_bound=point + self.quantile,
            nominal_level=self.nominal_level,
            method=self.method,
            calibration_count=self.calibration_count,
            cohort=cohort,
            cohort_fallback=fallback,
            status="CALIBRATED",
        )


def fit_split_conformal(
    calibration_examples: Iterable[PredictionExample], *, alpha: float = 0.10
) -> SplitConformalCalibrator:
    """Fit the finite-sample absolute-residual conformal quantile.

    Examples must be predictions made by a model fitted without the calibration
    rows. The 1-indexed order statistic is ceil((n+1)*(1-alpha)); if that rank
    is n+1, the distribution-free finite-sample interval is unbounded, so this
    implementation refuses to report a finite interval.
    """
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise DataValidationError("alpha must be finite and strictly between zero and one")
    records = list(calibration_examples)
    if not records:
        raise DataValidationError("at least one calibration example is required")
    if any(record.partition != "calibration" for record in records):
        raise DataValidationError("calibrator accepts calibration partition only")
    ids = [record.instrument_id for record in records]
    if len(set(ids)) != len(ids):
        raise DataValidationError("calibration instrument IDs must be unique")
    scores = sorted(abs(record.actual - record.prediction) for record in records)
    if not all(math.isfinite(score) for score in scores):
        raise DataValidationError("calibration residuals must be finite")
    rank = math.ceil((len(scores) + 1) * (1.0 - alpha))
    quantile = scores[rank - 1] if rank <= len(scores) else None
    return SplitConformalCalibrator(alpha, len(scores), rank, quantile)


class CohortCalibrators:
    """Use per-cohort calibration only with adequate support; otherwise pool."""

    def __init__(self, pooled: SplitConformalCalibrator, cohorts: dict[str, SplitConformalCalibrator]):
        self.pooled = pooled
        self.cohorts = dict(cohorts)

    @classmethod
    def fit(
        cls,
        calibration_examples: Iterable[PredictionExample],
        *,
        alpha: float = 0.10,
        minimum_cohort_size: int = 30,
    ) -> "CohortCalibrators":
        if isinstance(minimum_cohort_size, bool) or not isinstance(minimum_cohort_size, int) or minimum_cohort_size < 1:
            raise DataValidationError("minimum_cohort_size must be a positive integer")
        records = list(calibration_examples)
        pooled = fit_split_conformal(records, alpha=alpha)
        grouped: dict[str, list[PredictionExample]] = defaultdict(list)
        for record in records:
            grouped[record.cohort].append(record)
        local = {
            cohort: fit_split_conformal(rows, alpha=alpha)
            for cohort, rows in grouped.items()
            if len(rows) >= minimum_cohort_size
        }
        return cls(pooled, local)

    def interval(self, prediction: float, *, cohort: str = "ALL") -> PredictionInterval:
        calibrator = self.cohorts.get(cohort)
        fallback = calibrator is None
        return (calibrator or self.pooled).interval(prediction, cohort=cohort, fallback=fallback)


@dataclass(frozen=True, slots=True)
class CohortMetrics:
    cohort: str
    count: int
    interval_count: int
    unavailable_count: int
    nominal_coverage: float
    empirical_coverage: float | None
    coverage_gap: float | None
    mean_width: float | None
    median_width: float | None
    mean_interval_score: float | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def interval_score(actual: float, lower: float, upper: float, alpha: float) -> float:
    """Winkler interval score; lower is better for equal nominal level."""
    if not all(math.isfinite(value) for value in (actual, lower, upper, alpha)):
        raise DataValidationError("interval score inputs must be finite")
    if lower > upper or not 0 < alpha < 1:
        raise DataValidationError("interval bounds or alpha are invalid")
    width = upper - lower
    if actual < lower:
        return width + (2.0 / alpha) * (lower - actual)
    if actual > upper:
        return width + (2.0 / alpha) * (actual - upper)
    return width


def evaluate_intervals(
    calibrators: CohortCalibrators,
    test_examples: Iterable[PredictionExample],
) -> tuple[CohortMetrics, ...]:
    records = list(test_examples)
    if any(record.partition != "test" for record in records):
        raise DataValidationError("interval evaluation accepts test partition only")
    if len({record.instrument_id for record in records}) != len(records):
        raise DataValidationError("test instrument IDs must be unique")
    grouped: dict[str, list[tuple[PredictionExample, PredictionInterval]]] = defaultdict(list)
    for record in records:
        interval = calibrators.interval(record.prediction, cohort=record.cohort)
        grouped[record.cohort].append((record, interval))
        grouped["ALL"].append((record, interval))
    metrics: list[CohortMetrics] = []
    for cohort, rows in sorted(grouped.items()):
        ready = [(record, interval) for record, interval in rows if interval.lower_bound is not None]
        if not ready:
            metrics.append(CohortMetrics(
                cohort=cohort,
                count=len(rows),
                interval_count=0,
                unavailable_count=len(rows),
                nominal_coverage=calibrators.pooled.nominal_level,
                empirical_coverage=None,
                coverage_gap=None,
                mean_width=None,
                median_width=None,
                mean_interval_score=None,
            ))
            continue
        covered = [interval.lower_bound <= record.actual <= interval.upper_bound for record, interval in ready]
        widths = [interval.upper_bound - interval.lower_bound for _, interval in ready]
        scores = [
            interval_score(record.actual, interval.lower_bound, interval.upper_bound, calibrators.pooled.alpha)
            for record, interval in ready
        ]
        coverage = sum(covered) / len(covered)
        nominal = calibrators.pooled.nominal_level
        metrics.append(CohortMetrics(
            cohort=cohort,
            count=len(rows),
            interval_count=len(ready),
            unavailable_count=len(rows) - len(ready),
            nominal_coverage=nominal,
            empirical_coverage=coverage,
            coverage_gap=coverage - nominal,
            mean_width=statistics.fmean(widths),
            median_width=statistics.median(widths),
            mean_interval_score=statistics.fmean(scores),
        ))
    return tuple(metrics)

