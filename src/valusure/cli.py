"""Command-line entry points for sample valuation and reproducible benchmarks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .benchmark import render_markdown, run_benchmark
from .comparables import ComparableConfig, ComparableObservation, estimate_comparable_spread
from .curves import ZeroCurve
from .errors import DataValidationError
from .evaluation import run_evaluation
from .schemas import Bond, CurveNode, SCHEMA_VERSION
from .synthetic import generate_dataset
from .valuation import price_bond


ROOT = Path(__file__).resolve().parents[2]


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataValidationError(f"cannot read JSON input {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise DataValidationError("JSON input must have an object at the top level")
    return value


def _load_config(path: Path) -> tuple[ComparableConfig, dict[str, Any]]:
    config = _load_json(path)
    if config.get("config_version") != 1:
        raise DataValidationError("unsupported config_version")
    try:
        comparable = ComparableConfig(**config["comparable"])
        conformal = config["conformal"]
        ridge = config["ridge"]
        synthetic = config["synthetic"]
    except (KeyError, TypeError) as exc:
        raise DataValidationError(f"invalid config sections: {exc}") from exc
    return comparable, {"conformal": conformal, "ridge": ridge, "synthetic": synthetic}


def _load_case_mapping(
    raw: dict[str, Any], *, source: str
) -> tuple[Bond, ZeroCurve, list[ComparableObservation], dict[str, Any]]:
    if not isinstance(raw, dict):
        raise DataValidationError("valuation input must be a JSON object")
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise DataValidationError(f"schema_version must equal {SCHEMA_VERSION}")
    allowed = {
        "schema_version", "data_origin", "generator_seed", "sample_note",
        "bond", "reference_curve", "comparables",
    }
    unknown = raw.keys() - allowed
    if unknown:
        raise DataValidationError(
            f"unsupported valuation input fields: {', '.join(sorted(unknown))}")
    if "data_origin" in raw and not isinstance(raw["data_origin"], str):
        raise DataValidationError("data_origin must be text when provided")
    if "generator_seed" in raw and (
        isinstance(raw["generator_seed"], bool) or not isinstance(raw["generator_seed"], int)
    ):
        raise DataValidationError("generator_seed must be an integer when provided")
    if "sample_note" in raw and not isinstance(raw["sample_note"], str):
        raise DataValidationError("sample_note must be text when provided")
    if source == "synthetic only" and raw.get("data_origin") != "synthetic only":
        raise DataValidationError("sample data_origin must be explicitly synthetic only")
    try:
        bond = Bond.from_mapping(raw["bond"])
    except KeyError as exc:
        raise DataValidationError("missing valuation input field: bond") from exc
    curve_raw = raw.get("reference_curve")
    if not isinstance(curve_raw, list):
        raise DataValidationError("reference_curve must be a list of curve nodes")
    curve = ZeroCurve(CurveNode.from_mapping(node) for node in curve_raw)
    comps_raw = raw.get("comparables")
    if not isinstance(comps_raw, list):
        raise DataValidationError("comparables must be a list")
    observations = [ComparableObservation.from_mapping(item) for item in comps_raw]
    if source == "synthetic only":
        metadata = {
            key: raw[key]
            for key in ("data_origin", "generator_seed", "sample_note")
            if key in raw
        }
    else:
        metadata = {"data_origin": "user supplied"}
    return bond, curve, observations, metadata


def _load_sample(path: Path) -> tuple[Bond, ZeroCurve, list[ComparableObservation], dict[str, Any]]:
    return _load_case_mapping(_load_json(path), source="synthetic only")


def _evaluate_case(
    bond: Bond,
    curve: ZeroCurve,
    observations: list[ComparableObservation],
    metadata: dict[str, Any],
    config_path: Path,
) -> dict[str, Any]:
    config, sections = _load_config(config_path)
    spread = estimate_comparable_spread(bond, observations, config)
    valuation = None
    interval = None
    if spread.estimated_spread is not None and spread.estimated_liquidity_adjustment is not None:
        valuation = price_bond(
            bond, curve,
            credit_spread=spread.estimated_spread,
            liquidity_adjustment=spread.estimated_liquidity_adjustment,
        )
        conformal = sections["conformal"]
        ridge = sections["ridge"]
        sim = sections["synthetic"]
        evaluation = run_evaluation(
            dataset=generate_dataset(**sim),
            config=config,
            alpha=conformal["alpha"],
            minimum_cohort_size=conformal["minimum_cohort_size"],
            minimum_test_coverage=ridge["minimum_test_coverage"],
            ridge_penalty=ridge["penalty"],
        )
        quantile = evaluation.baseline.calibration_quantile_price_points
        if quantile is not None:
            interval = {
                "nominal_level": 1.0 - conformal["alpha"],
                "lower_bound": valuation.estimated_clean_price - quantile,
                "upper_bound": valuation.estimated_clean_price + quantile,
                "method": "split_conformal_absolute_clean_price_residual",
                "calibration_count": evaluation.baseline.calibration_count,
                "cohort": "ALL",
                "cohort_fallback": True,
                "status": "CALIBRATED_SYNTHETIC_REFERENCE",
            }
        else:
            interval = {
                "nominal_level": 1.0 - conformal["alpha"],
                "lower_bound": None,
                "upper_bound": None,
                "method": "split_conformal_absolute_clean_price_residual",
                "calibration_count": evaluation.baseline.calibration_count,
                "cohort": "ALL",
                "cohort_fallback": True,
                "status": "INSUFFICIENT_CALIBRATION",
            }
    else:
        evaluation = None
    output: dict[str, Any] = {
        "schema_version": 1,
        "instrument_id": bond.instrument_id,
        "valuation_date": bond.valuation_date.isoformat(),
        "model_version": "peer-weighted-median-dcf-0.1.0",
        "status": spread.status,
        "estimated_clean_price": valuation.estimated_clean_price if valuation else None,
        "estimated_accrued_interest": valuation.estimated_accrued_interest if valuation else None,
        "estimated_dirty_price": valuation.estimated_dirty_price if valuation else None,
        "estimated_credit_spread": spread.estimated_spread,
        "estimated_liquidity_adjustment": spread.estimated_liquidity_adjustment,
        "prediction_interval": interval,
        "comparable_count": spread.comparable_count,
        "effective_comparable_count": spread.effective_comparable_count,
        "max_comparable_age_days": spread.max_observation_age_days,
        "comparable_ids": list(spread.comparable_ids),
        "exclusion_counts": dict(spread.exclusion_counts),
        "explanation": spread.explanation,
        "warnings": list(valuation.warnings) if valuation else ["no_compatible_comparable_spreads"],
        "input_metadata": metadata,
        "calibration_reference": (
            {
                "source": "deterministic synthetic generator; not a market calibration set",
                "seed": evaluation.seed,
                "calibration_count": evaluation.calibration_count,
                "synthetic_test_coverage": next(
                    row["empirical_coverage"]
                    for row in evaluation.baseline.interval_metrics if row["cohort"] == "ALL"
                ),
            } if evaluation else None
        ),
    }
    return output


def sample_valuation(
    sample_path: Path, config_path: Path
) -> dict[str, Any]:
    bond, curve, observations, metadata = _load_sample(sample_path)
    return _evaluate_case(bond, curve, observations, metadata, config_path)


def valuation_from_mapping(
    raw: dict[str, Any], config_path: Path
) -> dict[str, Any]:
    """Evaluate a versioned user case through the same engine as the CLI sample."""
    bond, curve, observations, metadata = _load_case_mapping(raw, source="user supplied")
    return _evaluate_case(bond, curve, observations, metadata, config_path)

def _render_benchmark_summary(report: dict[str, Any]) -> str:
    baseline = report["point_estimates"]["peer_baseline"]
    ridge = report["point_estimates"]["ridge_challenger"]
    latency = report["valuation_workload"]["latency_ms"]
    tenfold = report["tenfold_workload"]
    return (
        f"ValuSure synthetic benchmark: {report['full_evaluation']['wall_seconds_including_evaluator_call']:.3f}s; "
        f"P50/P95/P99 {latency['p50']:.3f}/{latency['p95']:.3f}/{latency['p99']:.3f} ms. "
        f"Price MAE baseline/ridge {baseline['mae_clean_price']:.3f}/{ridge['mae_clean_price']:.3f} points. "
        f"10x test workload {tenfold['test_count']} in {tenfold['wall_seconds_including_generation_and_evaluation']:.2f}s. "
        f"Ridge accepted: {report['point_estimates']['ridge_deployment_recommended']}."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="valusure", description="Explainable illiquid bond valuation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    demo = subparsers.add_parser("demo", help="value the included synthetic sample and run its reference calibration")
    demo.add_argument("--sample", type=Path, default=ROOT / "data" / "sample" / "valuation_case.json")
    demo.add_argument("--config", type=Path, default=ROOT / "configs" / "default.json")
    benchmark = subparsers.add_parser("benchmark", help="run held-out metrics and latency benchmark")
    benchmark.add_argument("--outdir", type=Path, default=ROOT / "reports")
    benchmark.add_argument("--no-write", action="store_true", help="print results without writing report files")
    ui = subparsers.add_parser("ui", help="launch the loopback-only browser reviewer")
    ui.add_argument("--port", type=int, default=8000, help="local port (default: 8000)")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            print(json.dumps(sample_valuation(args.sample, args.config), indent=2, allow_nan=False))
            return 0
        if args.command == "ui":
            if not 1 <= args.port <= 65535:
                parser.error("--port must be between 1 and 65535")
            from .web import serve
            serve(args.port)
            return 0
        report = run_benchmark()
        if not args.no_write:
            args.outdir.mkdir(parents=True, exist_ok=True)
            (args.outdir / "benchmark.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            (args.outdir / "benchmark.md").write_text(render_markdown(report), encoding="utf-8")
        print(_render_benchmark_summary(report))
        if not args.no_write:
            print(f"Wrote {args.outdir / 'benchmark.json'} and {args.outdir / 'benchmark.md'}")
        return 0
    except (DataValidationError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"valusure: {exc}", file=sys.stderr)
        return 2

