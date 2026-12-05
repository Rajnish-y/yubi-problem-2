"""Reproducible end-to-end and per-valuation performance measurements."""

from __future__ import annotations

import platform
import statistics
import sys
import time
import tracemalloc
from dataclasses import asdict
from typing import Any

from .comparables import ComparableConfig, estimate_comparable_spread
from .evaluation import run_evaluation
from .synthetic import generate_dataset
from .valuation import price_bond


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * percentile)))
    return ordered[index]


def run_benchmark(config: ComparableConfig = ComparableConfig()) -> dict[str, Any]:
    generation_started = time.perf_counter()
    dataset = generate_dataset()
    dataset_generation_seconds = time.perf_counter() - generation_started
    test_cases = dataset.cases_for("test")
    durations_ns: list[int] = []
    total_start = time.perf_counter()
    for case in test_cases:
        started = time.perf_counter_ns()
        estimate = estimate_comparable_spread(case.bond, case.observations, config)
        if estimate.estimated_spread is None or estimate.estimated_liquidity_adjustment is None:
            raise RuntimeError("benchmark encountered an unestimable synthetic case")
        price_bond(
            case.bond,
            case.curve,
            credit_spread=estimate.estimated_spread,
            liquidity_adjustment=estimate.estimated_liquidity_adjustment,
        )
        durations_ns.append(time.perf_counter_ns() - started)
    serial_seconds = time.perf_counter() - total_start

    tracemalloc.start()
    for case in test_cases[: min(10, len(test_cases))]:
        estimate = estimate_comparable_spread(case.bond, case.observations, config)
        if estimate.estimated_spread is None or estimate.estimated_liquidity_adjustment is None:
            raise RuntimeError("memory benchmark encountered an unestimable synthetic case")
        price_bond(
            case.bond, case.curve, credit_spread=estimate.estimated_spread,
            liquidity_adjustment=estimate.estimated_liquidity_adjustment,
        )
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    eval_started = time.perf_counter()
    evaluation = run_evaluation(dataset, config)
    evaluation_wall_seconds = time.perf_counter() - eval_started
    stress_started = time.perf_counter()
    stress_dataset = generate_dataset(train_count=240, calibration_count=100, test_count=1000)
    stress_evaluation = run_evaluation(stress_dataset, config)
    stress_wall_seconds = time.perf_counter() - stress_started
    peer_counts = [len(case.observations) for case in test_cases]
    return {
        "benchmark_version": 1,
        "data_origin": "synthetic only",
        "environment": {
            "python": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "os": platform.platform(),
            "processor": platform.processor() or "not reported by host",
            "concurrency": 1,
        },
        "valuation_workload": {
            "test_cases": len(test_cases),
            "mean_prior_comparable_rows": statistics.fmean(peer_counts),
            "observation_dates": "strictly before each valuation date",
            "serial_batch_seconds": serial_seconds,
            "throughput_per_second": len(test_cases) / serial_seconds if serial_seconds else None,
            "latency_ms": {
                "p50": _percentile([value / 1e6 for value in durations_ns], 0.50),
                "p95": _percentile([value / 1e6 for value in durations_ns], 0.95),
                "p99": _percentile([value / 1e6 for value in durations_ns], 0.99),
            },
            "peak_traced_python_memory_bytes_during_valuation_loop": peak_bytes,
            "memory_measurement_iterations": min(10, len(test_cases)),
        },
        "full_evaluation": {
            "train_count": evaluation.train_count,
            "calibration_count": evaluation.calibration_count,
            "test_count": evaluation.test_count,
            "dataset_generation_seconds": dataset_generation_seconds,
            "elapsed_seconds_inside_evaluator": evaluation.elapsed_seconds,
            "wall_seconds_including_evaluator_call": evaluation_wall_seconds,
        },
        "tenfold_workload": {
            "train_count": stress_evaluation.train_count,
            "calibration_count": stress_evaluation.calibration_count,
            "test_count": stress_evaluation.test_count,
            "wall_seconds_including_generation_and_evaluation": stress_wall_seconds,
            "throughput_test_cases_per_second": 1000 / stress_wall_seconds if stress_wall_seconds else None,
        },
        "point_estimates": {
            "peer_baseline": asdict(evaluation.baseline.metrics),
            "ridge_challenger": asdict(evaluation.ridge_challenger.metrics),
            "ridge_deployment_recommended": evaluation.ridge_deployment_recommended,
        },
        "uncertainty": {
            "peer_baseline": list(evaluation.baseline.interval_metrics),
            "ridge_challenger": list(evaluation.ridge_challenger.interval_metrics),
        },
        "limitations": [
            "Synthetic-only data; timings are from one Windows host and a single serial process.",
            "Traced Python allocations do not include all native/runtime memory.",
            "One seed and one predeclared regime shift; no confidence interval over benchmark seeds is reported.",
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    env = report["environment"]
    workload = report["valuation_workload"]
    eval_data = report["full_evaluation"]
    baseline = report["point_estimates"]["peer_baseline"]
    ridge = report["point_estimates"]["ridge_challenger"]
    lines = [
        "# ValuSure Benchmark Report",
        "",
        "> Generated synthetic data only. These figures are not market observations or real-market performance claims.",
        "",
        "## Environment and workload",
        "",
        f"- Runtime: Python {env['python']} ({env['implementation']}) on {env['os']}",
        f"- Processor: {env['processor']}; concurrency: {env['concurrency']}",
        f"- Valuations timed: {workload['test_cases']}; mean prior comparable rows: {workload['mean_prior_comparable_rows']:.1f}",
        f"- Full evaluation: {eval_data['train_count']} train / {eval_data['calibration_count']} calibration / {eval_data['test_count']} test; {eval_data['wall_seconds_including_evaluator_call']:.3f}s wall time",
        f"- Serial valuation throughput: {workload['throughput_per_second']:.1f} valuations/s",
        f"- Latency: P50 {workload['latency_ms']['p50']:.3f} ms, P95 {workload['latency_ms']['p95']:.3f} ms, P99 {workload['latency_ms']['p99']:.3f} ms",
        f"- Peak traced Python allocations during the valuation loop: {workload['peak_traced_python_memory_bytes_during_valuation_loop'] / (1024 * 1024):.2f} MiB",
        "",
        "## Held-out test point estimates",
        "",
        "| Model | Clean-price MAE | Clean-price RMSE | Credit-spread MAE | Liquidity-adjustment MAE |",
        "|---|---:|---:|---:|---:|",
        f"| Weighted peer baseline | {baseline['mae_clean_price']:.3f} | {baseline['rmse_clean_price']:.3f} | {baseline['mae_credit_spread_bps']:.1f} bp | {baseline['mae_liquidity_adjustment_bps']:.1f} bp |",
        f"| Ridge challenger | {ridge['mae_clean_price']:.3f} | {ridge['rmse_clean_price']:.3f} | {ridge['mae_credit_spread_bps']:.1f} bp | {ridge['mae_liquidity_adjustment_bps']:.1f} bp |",
        "",
        "## Prediction intervals",
        "",
        "| Model | Cohort | N | Nominal | Measured coverage | Mean width (price points) | Mean Winkler score |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for model_name in ("peer_baseline", "ridge_challenger"):
        for row in report["uncertainty"][model_name]:
            coverage = "n/a" if row["empirical_coverage"] is None else f"{row['empirical_coverage']:.1%}"
            width = "n/a" if row["mean_width"] is None else f"{row['mean_width']:.3f}"
            score = "n/a" if row["mean_interval_score"] is None else f"{row['mean_interval_score']:.3f}"
            lines.append(
                f"| {model_name.replace('_', ' ').title()} | {row['cohort']} | {row['interval_count']} | {row['nominal_coverage']:.0%} | {coverage} | {width} | {score} |"
            )
    lines += [
        "",
        "## Method and limits",
        "",
        "The peer baseline uses compatible prior spread observations with recency/similarity weights, a weighted median, and broad-prior shrinkage. The ridge challenger uses standardized features fitted only on the train partition. Both models use separate calibration residuals and the exact finite-sample split-conformal order statistic; test labels are not used for fitting or calibration. Partition issuers are disjoint and dates are chronological. The synthetic process adds a credit/liquidity regime shift between periods.",
        "",
        "Synthetic results test code paths and statistical accounting under known assumptions. They do not establish calibration or pricing accuracy for live fixed-income markets. Results use one seed; no across-seed uncertainty is claimed.",
        "",
    ]
    return "\n".join(lines)

