# Problem 2 — Illiquid Asset Valuation & Uncertainty Calibration

**Candidate Name:** Rajnish Kumar Yadav

**Institution & Roll Identifier:** Vit Chennai, 23BCE1703

**GitHub Repository Link:** [https://github.com/Rajnish-y/yubi-problem-2](https://github.com/Rajnish-y/yubi-problem-2)

**Target Commit Hash:** Use the final published source commit hash from the handoff.

## 1. Problem Definition

Estimate a defensible value for an illiquid fixed-rate instrument when recent trades are sparse or noisy. Return the point estimate with supporting peer evidence, separate credit and liquidity adjustments, data-quality status, warnings, and a statistically calibrated prediction interval. The implemented scope is regular fixed-rate bullet bonds; unsupported instruments are rejected.

## 2. Solution Approach with Use Case

The caller supplies bond terms, a reference curve, and timestamped compatible spread observations. ValuSure filters peers as of the valuation date, estimates credit and liquidity components, discounts contractual cash flows, and reports the estimate and uncertainty. Sparse peers produce `LOW_DATA_SUPPORT`; absent compatible peers produce `NOT_ESTIMABLE`.

The transparent weighted-median peer model is the reference baseline. A regularized ridge challenger is kept only when it improves held-out clean-price MAE without reducing interval coverage. This favors explainability and reviewability over model complexity.

## 3. User Interface Design

The user-facing surface is a local Analyst Workstation served by Python’s standard-library HTTP server. Its in-page navigation covers Valuation Workspace, Methodology, Model Benchmarks and System Information; it offers the synthetic sample, JSON drag-and-drop/browse, exact engine-response copy, and responsive evidence/diagnostic views. It shows returned comparable identifiers and aggregate exclusion counts only; the current engine response does not provide row-level peer attributes, dates, spreads or weights. The benchmark panel reads the committed synthetic report and labels its limits. The server binds only to `127.0.0.1`; uploads are size-limited, processed in memory and not saved. No external requests or tracking are used. Uploaded-case prediction intervals still use synthetic calibration and are not calibrated to live market data.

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

