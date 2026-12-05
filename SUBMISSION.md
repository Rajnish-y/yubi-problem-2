# Problem 2 — Illiquid Asset Valuation & Uncertainty Calibration

**Candidate Name:** Rajnish Kumar Yadav

**Institution & Roll Identifier:** Vit Chennai, 23BCE1703

**GitHub Repository Link:** [https://github.com/Rajnish-y/yubi-problem-2](https://github.com/Rajnish-y/yubi-problem-2)

**Target Commit Hash:** e76422c36ee0192b15a3f6d8b17cd10084ce24df

## 1. Problem Definition

Estimate a defensible value for an illiquid fixed-rate instrument when recent trades are sparse or noisy. Return the point estimate with supporting peer evidence, separate credit and liquidity adjustments, data-quality status, warnings, and a statistically calibrated prediction interval. The implemented scope is regular fixed-rate bullet bonds; unsupported instruments are rejected.

## 2. Solution Approach with Use Case

The caller supplies bond terms, a reference curve, and timestamped compatible spread observations. ValuSure filters peers as of the valuation date, estimates credit and liquidity components, discounts contractual cash flows, and reports the estimate and uncertainty. Sparse peers produce `LOW_DATA_SUPPORT`; absent compatible peers produce `NOT_ESTIMABLE`.

The transparent weighted-median peer model is the reference baseline. A regularized ridge challenger is kept only when it improves held-out clean-price MAE without reducing interval coverage. This favors explainability and reviewability over model complexity.

## 3. User Interface Design

The reviewer interface is a local-only browser page served by Python's standard-library HTTP server. Reviewers can run the synthetic sample or upload a supported JSON case. It displays prices, separate credit and liquidity estimates, comparable evidence, data-quality status and warnings. Uploads are size-limited, processed in memory and not saved. Prediction intervals use the disclosed synthetic calibration reference, not uploaded market data. The existing JSON CLI and one-command Docker sample remain available.

## 4. System Architecture & Technical Approach

Regular coupon cash flows use ACT/ACT-ICMA accrued interest. Curve times use ACT/365F, continuously compounded zero rates, linear tenor interpolation, and flagged flat extrapolation. Price is the discounted cash-flow sum after adding the separately supplied continuous credit spread and liquidity adjustment.

Comparable matching uses hard currency, seniority and secured-status gates; it excludes future, self, stale and (by default) same-issuer observations. Exponential recency/similarity weights feed a weighted median, shrunk toward a broad compatible-peer prior when local support is weak. Ridge scaling is fitted on train data only.

## 5. Invariants, Concurrency & Edge Conditions

Tests cover cash-flow reconciliation, clean/dirty identity, rate/spread monotonicity, invalid/unsupported terms, coupon dates, stubs, curve validation, future/self/issuer leakage, currency/security mismatch, stale and matured peers, outliers, sparse support, conformal rank boundaries, partition separation, interval score, and cohort fallback. The tool is a serial CLI; it does not claim a concurrency or service-level guarantee.

## 6. Empirical Benchmarks & Performance Metrics

The benchmark is a disclosed seeded synthetic process with 240 train, 100 calibration and 100 issuer-disjoint chronological test cases. On the fixed holdout, weighted-peer clean-price MAE/RMSE were 3.058/4.406 points; ridge MAE/RMSE were 1.489/1.951. At nominal 90%, test coverage was 85% for the peer baseline and 97% for ridge. These values are synthetic-only and do not imply market accuracy. Host, latency, throughput, memory and 10× results are in `reports/benchmark.md`.

## 7. Trade-Off Analysis & Scalability Limits

Peer inference scans prior observations, so its direct bottleneck is O(number of prior observations) per target. At 10× scale, index peers by currency, seniority/security, rating, sector and time; query an as-of shortlist before calculating exact similarities. The low-dimensional pure-Python ridge solver favors zero dependencies over optimized matrix throughput.

## 8. AI Assistance Audit Log

OpenAI Codex assisted with code, tests and documentation. An AI-generated nested test layout first ran zero tests while exiting successfully; inspection caught the false green, package markers were added, and discovery was rerun with executed tests. Details and evidence are in `docs/ai_audit_log.md`.

