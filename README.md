# ValuSure — Yubi Problem 2

ValuSure is an explainable valuation and uncertainty engine for **fixed-rate, bullet, non-amortizing bonds**. It returns clean/dirty price, accrued interest, separate credit-spread and liquidity adjustments, comparable support, warnings, and a prediction interval when calibration data supports one.

This repository contains no real market observations or market-data connection. The included sample and benchmark data are deterministic synthetic examples. They verify implementation and evaluation mechanics; they do not establish live-market valuation accuracy.

## Run the sample

One command builds the pinned Docker image and runs the complete sample valuation plus its synthetic calibration reference:

```bash
docker compose run --build --rm valusure
```

With Python 3.11 installed locally, no package installation or network access is needed:

```bash
python run.py demo
```

The sample deliberately returns `LOW_DATA_SUPPORT`: only one peer clears its local similarity threshold. It still returns a broad prior estimate and labels the interval `CALIBRATED_SYNTHETIC_REFERENCE`, making the synthetic calibration source explicit.

## Local reviewer interface

Launch the dependency-free, loopback-only browser reviewer on Windows with Python 3.11:

```powershell
py -3.11 -S run.py ui
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000). Stop it with `Ctrl+C`. You can also run `make ui` where Make is available, or choose another local port with `py -3.11 -S run.py ui --port 8765`.

The Analyst Workstation offers a synthetic sample or a `.json` case through drag-and-drop or the file chooser. It presents the engine’s clean/dirty price, accrued interest, interval bounds, separate spread values, support status, comparable identifiers, aggregate exclusions and warnings. Comparable IDs can be filtered and sorted. The current engine response does not contain each peer’s attributes, date, weight or spread, so the interface does not display or infer those fields. **Copy engine response** copies the exact JSON returned by Python.

The Model Benchmarks section reads the checked-in `reports/benchmark.json` through a read-only local route. Its report is synthetic, single-seed evidence, not live-market performance. It is not recalculated in JavaScript. The interface uses no external requests, fonts, tracking or browser storage. Uploaded cases are limited to 2 MiB, validated and evaluated in memory, and not saved. Prediction intervals for uploaded cases still use the disclosed synthetic calibration reference; they are not calibrated to uploaded market observations.
## Checks and benchmark

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python run.py benchmark
```

The benchmark command writes `reports/benchmark.json` and `reports/benchmark.md`. It reports point errors, nominal versus measured interval coverage, cohort results, interval widths and Winkler scores, serial P50/P95/P99 valuation latency, throughput, a 10× workload, and traced Python allocation peak. Every report includes the runtime and limitations. Figures are generated from one fixed synthetic seed and are not market performance claims.

On POSIX systems, `make run`, `make test`, and `make benchmark` are also available.

## Architecture

```text
src/valusure/
  schemas.py       strict versioned bond and curve inputs
  cashflows.py     regular coupon schedule and accrued interest
  curves.py        zero-curve validation and interpolation
  valuation.py     discounted cash-flow pricing
  comparables.py   as-of filters, weighted median and shrinkage
  features.py      train-only scaling and ridge challenger
  uncertainty.py   split conformal intervals and diagnostics
  synthetic.py     isolated seeded benchmark generator
  evaluation.py    time-forward, issuer-disjoint comparison
  benchmark.py     latency, throughput, memory and report output
  cli.py           shared valuation, demo, benchmark and UI launcher
  web.py           loopback-only HTTP server for the local reviewer
  ui/              dependency-free HTML, CSS and JavaScript interface
tests/             unit, integration, edge and leakage invariants
```

The production-style baseline is deliberately transparent: hard compatibility gates; recency and similarity weights; a weighted median robust to isolated outliers; and a broad compatible-peer prior for sparse local matches. A separate standardized ridge challenger is fitted only on the training partition. It is accepted in the synthetic benchmark only if held-out price MAE improves, overall interval coverage is no lower than the baseline, and measured coverage is at least the configured 85% floor for a nominal 90% interval. The sample valuation command continues to use the comparable baseline.

## Assumptions and supported scope

- Input schema version is `1`; rates and spreads are decimal annual rates (`0.01` = 100 bp).
- Bond cash flows are regular fixed coupons with annual, semiannual, quarterly or monthly frequency. Irregular stubs, floaters, amortization, embedded options, inflation indexation and default/recovery cash flows are rejected or unsupported.
- Accrued coupon uses ACT/ACT-ICMA over the reference coupon period. Curve time uses ACT/365F. Same-day cash flows are included at time zero.
- Reference rates are continuously compounded. Tenor interpolation is linear; outside the curve, the nearest rate is held flat and a warning is returned.
- Comparable credit spreads and liquidity adjustments are separate explicitly labelled continuous rates. Only compatible currency, seniority and security status pass hard filters. Future, self, optionally same-issuer, stale and matured observations are excluded.
- Sparse local matches return `LOW_DATA_SUPPORT`; no compatible evidence returns `NOT_ESTIMABLE`. Prediction bounds are omitted when the conformal finite-sample rank is unavailable.

See [assumptions](docs/assumptions.md), [model card](docs/model_card.md), [benchmark method](docs/benchmark_method.md), [architecture decisions](docs/architecture_decisions.md), and [AI audit log](docs/ai_audit_log.md) for definitions, limitations, and defense notes.
