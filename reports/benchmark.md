# ValuSure Benchmark Report

> Generated synthetic data only. These figures are not market observations or real-market performance claims.

## Environment and workload

- Runtime: Python 3.11.0 (CPython) on Windows-10-10.0.26300-SP0
- Processor: Intel64 Family 6 Model 151 Stepping 2, GenuineIntel; concurrency: 1
- Valuations timed: 100; mean prior comparable rows: 460.0
- Full evaluation: 240 train / 100 calibration / 100 test; 0.263s wall time
- Serial valuation throughput: 1425.2 valuations/s
- Latency: P50 0.795 ms, P95 0.884 ms, P99 0.923 ms
- Peak traced Python allocations during the valuation loop: 0.04 MiB

## Held-out test point estimates

| Model | Clean-price MAE | Clean-price RMSE | Credit-spread MAE | Liquidity-adjustment MAE |
|---|---:|---:|---:|---:|
| Weighted peer baseline | 3.058 | 4.406 | 63.5 bp | 11.6 bp |
| Ridge challenger | 1.489 | 1.951 | 35.1 bp | 8.0 bp |

## Prediction intervals

| Model | Cohort | N | Nominal | Measured coverage | Mean width (price points) | Mean Winkler score |
|---|---|---:|---:|---:|---:|---:|
| Peer Baseline | ALL | 100 | 90% | 85.0% | 11.949 | 19.623 |
| Peer Baseline | HY | 23 | 90% | 91.3% | 26.849 | 29.045 |
| Peer Baseline | IG | 77 | 90% | 83.1% | 7.498 | 16.809 |
| Ridge Challenger | ALL | 100 | 90% | 97.0% | 8.993 | 9.488 |
| Ridge Challenger | HY | 23 | 90% | 95.7% | 9.415 | 10.689 |
| Ridge Challenger | IG | 77 | 90% | 97.4% | 8.867 | 9.129 |

## Method and limits

The peer baseline uses compatible prior spread observations with recency/similarity weights, a weighted median, and broad-prior shrinkage. The ridge challenger uses standardized features fitted only on the train partition. Both models use separate calibration residuals and the exact finite-sample split-conformal order statistic; test labels are not used for fitting or calibration. Partition issuers are disjoint and dates are chronological. The synthetic process adds a credit/liquidity regime shift between periods.

Synthetic results test code paths and statistical accounting under known assumptions. They do not establish calibration or pricing accuracy for live fixed-income markets. Results use one seed; no across-seed uncertainty is claimed.
