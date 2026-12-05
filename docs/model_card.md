# Model card — ValuSure 0.1.0

## Purpose

Estimate a clean and dirty price for regular fixed-rate bullet bonds from contractual cash flows, a reference zero curve, and compatible prior spread observations. Return support diagnostics and a split-conformal prediction interval when calibration support is adequate.

## Intended and excluded use

The engine is intended for research, reproducible evaluation and technical demonstration. The included examples are synthetic. It is not approved for trading, accounting, collateral, customer pricing, investment advice, or production valuation. No real market data, market-data licenses, or operational controls were provided.

## Model hierarchy

1. Deterministic contractual cash flows and continuously compounded curve discounting.
2. Comparable spread and liquidity estimates using hard compatibility filters, recency/similarity weights, robust weighted medians and shrinkage to a broad prior.
3. A standardized ridge challenger trained on the train partition only. Feature means and scales are learned on training rows only. It is selected only by a predeclared held-out error/calibration gate; the baseline remains available and is used by the demo CLI.
4. Split conformal absolute clean-price residuals. The order statistic is `ceil((n_cal + 1) * (1 - alpha))`, one-indexed. A rank beyond available calibration scores yields no numeric interval.

## Uncertainty interpretation

The interval is a prediction interval for repeated examples under exchangeability between calibration and future observations. It is not a 90% posterior probability about one fixed bond. The synthetic benchmark deliberately shifts the data-generating regime over time, so measured coverage may differ from nominal. A small subgroup falls back to the pooled calibration set and is marked as such. Coverage is not a guarantee under arbitrary distribution shift.

## Synthetic evidence

The fixed seed `20261205` creates 240 training issuers, 100 calibration issuers and 100 test issuers on strictly increasing dates. The test period contains a declared rate, credit and liquidity regime change. Reported point errors, coverage, interval widths and runtime are reproducible for that generator and environment only. They do not establish live-market performance.

## Known limitations

- Only regular fixed-rate bullets and one accrued-interest convention are supported.
- Observations must already contain explicitly separated continuous credit spread and liquidity adjustment; no trade-price-to-spread solver or real data adapter is included.
- The comparable weighting function and shrinkage strength are configured heuristics, not estimated economic laws.
- A single synthetic seed and synthetic issuer population cannot represent the breadth, regime changes, data errors or market microstructure of actual illiquid assets.
- No concurrency, distributed service, persistence, access control, monitoring or human approval workflow is implemented.

