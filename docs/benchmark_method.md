# Benchmark method

## Partitions and leakage controls

The deterministic generator creates 240 train, 100 calibration and 100 test target issuers. Valuation dates advance from 2024-01-15 to 2024-04-15 to 2024-07-15. Issuer IDs are disjoint across the three target partitions. A target sees only seed peers or observations from earlier periods; same-day and later peers are not used. The test labels are used only to calculate held-out metrics.

The peer model is not fitted. The ridge challenger fits feature scaling and coefficients on the train partition only. Calibration labels choose its separate conformal quantile; test labels are used neither to fit the model nor calibrate the interval. The point-error comparison uses identical test issuers.

## Synthetic process

The generator creates 120 separate seed-peer observations and stylized bonds across six rating classes, four sectors, three liquidity tiers, secured status, coupon and tenor. Credit spread is a declared sum of rating, sector, tenor, secured and period-regime effects plus issuer noise. Liquidity adjustment has a separate tier and regime effect. Peer observations have small synthetic measurement noise. Train/calibration/test periods add increasing rate and spread shocks. All values are simulated; no historical or current market observation is implied.

## Predeclared metrics and selection gate

- Clean-price MAE, RMSE and median absolute error in price points.
- Credit-spread and liquidity-adjustment MAE in basis points.
- Nominal and measured interval coverage, coverage gap, mean/median width, and Winkler score, overall and by IG/HY cohort.
- Serial operation P50/P95/P99 latency, throughput and traced Python allocation peak on one host.
- 10× test workload wall time with 1,000 held-out synthetic target cases.

The ridge challenger is accepted in the benchmark only if test clean-price MAE is lower than the peer baseline, test overall interval coverage is no lower than baseline, and measured coverage is at least the configured 85% floor for the nominal 90% interval. This rule selects a benchmark challenger; it does not authorize production use.

## Interpretation limits

The benchmark uses one seed and one regime path. It does not report uncertainty across seeds, compare against market quotes, or validate any vendor/Yubi data. Runtime is host-specific and serial. Traced Python memory excludes native/runtime memory. The recorded reports include exact environment, sample counts, command, and results from the run that generated them.

