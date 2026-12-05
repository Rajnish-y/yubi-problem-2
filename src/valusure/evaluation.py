"""Chronological/issuer-disjoint evaluation of baseline and ridge challenger."""

from __future__ import annotations

import math
import statistics
import time
from dataclasses import asdict, dataclass
from typing import Iterable

from .comparables import ComparableConfig, ComparableEstimate, estimate_comparable_spread
from .errors import DataValidationError
from .features import LabeledFeatureRow, RidgeSpreadModel, feature_vector
from .synthetic import SyntheticCase, SyntheticDataset, generate_dataset
from .uncertainty import CohortCalibrators, PredictionExample, evaluate_intervals
from .valuation import price_bond


@dataclass(frozen=True, slots=True)
class PointMetrics:
    count: int
    mae_clean_price: float
    rmse_clean_price: float
    median_absolute_clean_price_error: float
    mae_credit_spread_bps: float
    mae_liquidity_adjustment_bps: float


@dataclass(frozen=True, slots=True)
class ModelEvaluation:
    model_name: str
    metrics: PointMetrics
    interval_metrics: tuple[dict[str, object], ...]
    calibration_count: int
    calibration_rank: int
    calibration_quantile_price_points: float | None


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    seed: int
    synthetic_only: bool
    train_count: int
    calibration_count: int
    test_count: int
    issuer_disjoint: bool
    chronological_dates: bool
    comparable_config: dict[str, object]
    baseline: ModelEvaluation
    ridge_challenger: ModelEvaluation
    ridge_deployment_recommended: bool
    elapsed_seconds: float
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class _Prediction:
    case: SyntheticCase
    comparable: ComparableEstimate
    features: tuple[float, ...]
    baseline_credit: float
    baseline_liquidity: float
    ridge_credit: float
    ridge_liquidity: float
    baseline_price: float
    ridge_price: float


def validate_evaluation_splits(cases: Iterable[SyntheticCase]) -> None:
    rows = list(cases)
    expected = {"train", "calibration", "test"}
    grouped: dict[str, list[SyntheticCase]] = {key: [] for key in expected}
    all_instrument_ids: set[str] = set()
    for case in rows:
        if case.partition not in expected:
            raise DataValidationError(f"unknown evaluation partition: {case.partition}")
        grouped[case.partition].append(case)
        if case.bond.instrument_id in all_instrument_ids:
            raise DataValidationError("instrument IDs must be unique across evaluation partitions")
        all_instrument_ids.add(case.bond.instrument_id)
        ids = {observation.instrument_id for observation in case.observations}
        issuers = {observation.issuer_id for observation in case.observations}
        if case.bond.instrument_id in ids or case.bond.issuer_id in issuers:
            raise DataValidationError("target instrument/issuer leaked into its comparable observations")
        if any(observation.observation_date >= case.bond.valuation_date for observation in case.observations):
            raise DataValidationError("future or same-day comparable observation leaked into evaluation case")
    for partition in expected:
        if not grouped[partition]:
            raise DataValidationError(f"evaluation partition is empty: {partition}")
        if len({case.bond.issuer_id for case in grouped[partition]}) != len(grouped[partition]):
            raise DataValidationError(f"issuer IDs must be unique within {partition} partition")
    issuer_sets = [
        {case.bond.issuer_id for case in grouped[partition]}
        for partition in ("train", "calibration", "test")
    ]
    if issuer_sets[0] & issuer_sets[1] or issuer_sets[0] & issuer_sets[2] or issuer_sets[1] & issuer_sets[2]:
        raise DataValidationError("issuer IDs must be disjoint across train/calibration/test")
    train_end = max(case.bond.valuation_date for case in grouped["train"])
    calibration_start = min(case.bond.valuation_date for case in grouped["calibration"])
    calibration_end = max(case.bond.valuation_date for case in grouped["calibration"])
    test_start = min(case.bond.valuation_date for case in grouped["test"])
    if not train_end < calibration_start or not calibration_end < test_start:
        raise DataValidationError("train, calibration and test periods must be strictly chronological")


def _spread_prediction_metrics(predictions: list[_Prediction], model: str) -> PointMetrics:
    price_errors: list[float] = []
    credit_errors: list[float] = []
    liquidity_errors: list[float] = []
    for row in predictions:
        if model == "baseline":
            credit, liquidity, price = row.baseline_credit, row.baseline_liquidity, row.baseline_price
        else:
            credit, liquidity, price = row.ridge_credit, row.ridge_liquidity, row.ridge_price
        case = row.case
        price_errors.append(price - case.actual_clean_price)
        credit_errors.append(credit - case.actual_credit_spread)
        liquidity_errors.append(liquidity - case.actual_liquidity_adjustment)
    absolute = [abs(error) for error in price_errors]
    return PointMetrics(
        count=len(predictions),
        mae_clean_price=statistics.fmean(absolute),
        rmse_clean_price=math.sqrt(statistics.fmean(error * error for error in price_errors)),
        median_absolute_clean_price_error=statistics.median(absolute),
        mae_credit_spread_bps=statistics.fmean(abs(error) for error in credit_errors) * 10000.0,
        mae_liquidity_adjustment_bps=statistics.fmean(abs(error) for error in liquidity_errors) * 10000.0,
    )


def _model_evaluation(
    model_name: str,
    test_rows: list[_Prediction],
    calibration_rows: list[_Prediction],
    *,
    alpha: float,
    minimum_cohort_size: int,
) -> ModelEvaluation:
    def values(row: _Prediction) -> tuple[float, float, float]:
        if model_name == "peer_weighted_median":
            return row.baseline_credit, row.baseline_liquidity, row.baseline_price
        return row.ridge_credit, row.ridge_liquidity, row.ridge_price

    calibration_examples = [
        PredictionExample(
            instrument_id=row.case.bond.instrument_id,
            issuer_id=row.case.bond.issuer_id,
            prediction=values(row)[2],
            actual=row.case.actual_clean_price,
            partition="calibration",
            cohort=row.case.cohort,
        )
        for row in calibration_rows
    ]
    test_examples = [
        PredictionExample(
            instrument_id=row.case.bond.instrument_id,
            issuer_id=row.case.bond.issuer_id,
            prediction=values(row)[2],
            actual=row.case.actual_clean_price,
            partition="test",
            cohort=row.case.cohort,
        )
        for row in test_rows
    ]
    calibrators = CohortCalibrators.fit(
        calibration_examples, alpha=alpha, minimum_cohort_size=minimum_cohort_size
    )
    metrics = evaluate_intervals(calibrators, test_examples)
    return ModelEvaluation(
        model_name=model_name,
        metrics=_spread_prediction_metrics(test_rows, "baseline" if model_name == "peer_weighted_median" else "ridge"),
        interval_metrics=tuple(metric.to_dict() for metric in metrics),
        calibration_count=calibrators.pooled.calibration_count,
        calibration_rank=calibrators.pooled.rank,
        calibration_quantile_price_points=calibrators.pooled.quantile,
    )


def run_evaluation(
    dataset: SyntheticDataset | None = None,
    config: ComparableConfig = ComparableConfig(),
    *,
    alpha: float = 0.10,
    minimum_cohort_size: int = 25,
    minimum_test_coverage: float = 0.85,
    ridge_penalty: float = 10.0,
) -> EvaluationReport:
    started = time.perf_counter()
    data = dataset or generate_dataset()
    validate_evaluation_splits(data.cases)
    rows: list[tuple[SyntheticCase, ComparableEstimate, tuple[float, ...]]] = []
    for case in data.cases:
        comparable = estimate_comparable_spread(case.bond, case.observations, config)
        if comparable.estimated_spread is None or comparable.estimated_liquidity_adjustment is None:
            raise DataValidationError(f"synthetic case {case.bond.instrument_id} has no comparable estimate")
        rows.append((case, comparable, feature_vector(case.bond, comparable)))
    training_rows = [
        LabeledFeatureRow(
            instrument_id=case.bond.instrument_id,
            features=features,
            actual_credit_spread=case.actual_credit_spread,
            actual_liquidity_adjustment=case.actual_liquidity_adjustment,
            partition=case.partition,
        )
        for case, _, features in rows if case.partition == "train"
    ]
    credit_model = RidgeSpreadModel("credit", ridge=ridge_penalty).fit(training_rows)
    liquidity_model = RidgeSpreadModel("liquidity", ridge=ridge_penalty).fit(training_rows)
    predictions: list[_Prediction] = []
    for case, comparable, features in rows:
        baseline_credit = comparable.estimated_spread
        baseline_liquidity = comparable.estimated_liquidity_adjustment
        ridge_credit = credit_model.predict(features)
        ridge_liquidity = max(0.0, liquidity_model.predict(features))
        baseline_price = price_bond(
            case.bond, case.curve, credit_spread=baseline_credit,
            liquidity_adjustment=baseline_liquidity,
        ).estimated_clean_price
        ridge_price = price_bond(
            case.bond, case.curve, credit_spread=ridge_credit,
            liquidity_adjustment=ridge_liquidity,
        ).estimated_clean_price
        predictions.append(_Prediction(
            case, comparable, features, baseline_credit, baseline_liquidity,
            ridge_credit, ridge_liquidity, baseline_price, ridge_price,
        ))
    training = [row for row in predictions if row.case.partition == "train"]
    calibration = [row for row in predictions if row.case.partition == "calibration"]
    test = [row for row in predictions if row.case.partition == "test"]
    baseline_eval = _model_evaluation(
        "peer_weighted_median", test, calibration, alpha=alpha, minimum_cohort_size=minimum_cohort_size
    )
    ridge_eval = _model_evaluation(
        "ridge_challenger", test, calibration, alpha=alpha, minimum_cohort_size=minimum_cohort_size
    )
    baseline_coverage = next(
        (row["empirical_coverage"] for row in baseline_eval.interval_metrics if row.get("cohort") == "ALL"), None
    )
    ridge_coverage = next(
        (row["empirical_coverage"] for row in ridge_eval.interval_metrics if row.get("cohort") == "ALL"), None
    )
    deploy_ridge = (
        ridge_eval.metrics.mae_clean_price < baseline_eval.metrics.mae_clean_price
        and baseline_coverage is not None
        and ridge_coverage is not None
        and ridge_coverage >= baseline_coverage
        and ridge_coverage >= minimum_test_coverage
    )
    elapsed = time.perf_counter() - started
    return EvaluationReport(
        seed=data.seed,
        synthetic_only=True,
        train_count=len(training),
        calibration_count=len(calibration),
        test_count=len(test),
        issuer_disjoint=True,
        chronological_dates=True,
        comparable_config={
            "lookback_days": config.lookback_days,
            "recency_half_life_days": config.recency_half_life_days,
            "min_comparables": config.min_comparables,
            "similarity_floor": config.similarity_floor,
            "prior_strength": config.prior_strength,
            "ridge_penalty": ridge_penalty,
            "conformal_alpha": alpha,
            "minimum_cohort_size": minimum_cohort_size,
            "minimum_test_coverage": minimum_test_coverage,
        },
        baseline=baseline_eval,
        ridge_challenger=ridge_eval,
        ridge_deployment_recommended=deploy_ridge,
        elapsed_seconds=elapsed,
        notes=(
            "All values and observations are generated by the seeded stylized simulator; none are real market data.",
            "Train, calibration, and test use distinct issuer IDs and increasing dates.",
            "Each scored case sees only peer observations dated strictly before its valuation date.",
            "Ridge scaling is fit on train rows only; calibration labels select conformal residual quantiles; test labels are held out.",
            "Regime shocks are deliberately shifted between periods; observed coverage is a stress result, not a live guarantee.",
            "The ridge challenger is not recommended for deployment unless it improves held-out price error and preserves the declared coverage floor.",
            f"Predeclared ridge acceptance gate: lower test clean-price MAE than the peer baseline, test interval coverage no lower than baseline, and at least {minimum_test_coverage:.0%} empirical overall coverage at nominal {1.0 - alpha:.0%}.",
        ),
    )

