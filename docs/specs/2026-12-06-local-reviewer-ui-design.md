# Design: Local ValuSure Reviewer Interface

Date: 2026-12-06
Status: Approved for implementation by the user

## Goal

Add a small local browser interface for running the existing ValuSure valuation engine. Keep the valuation, comparable inference, and uncertainty calculations in Python. Preserve the command-line sample and benchmark workflows.

## User flow

1. A reviewer opens the local interface at `http://127.0.0.1:8000`.
2. They can run the bundled synthetic sample or select a `.json` valuation case that follows schema version 1.
3. The browser posts JSON to the local Python process. The process validates and evaluates it using the same Python functions as the CLI.
4. The page presents clean and dirty prices, accrued interest, the separate credit and liquidity estimates, comparable evidence, interval bounds/status, data quality, and warnings.
5. `LOW_DATA_SUPPORT` and `NOT_ESTIMABLE` receive explicit text labels and explanations. Uploaded bytes are evaluated in memory and discarded after the response.

## Architecture

- Python standard-library `http.server`; no new runtime packages or external services.
- Bind only to IPv4 loopback (`127.0.0.1`). Use same-origin requests; do not enable CORS.
- `GET /api/v1/sample` runs the existing bundled synthetic case.
- `POST /api/v1/valuations` accepts one `application/json` case body, capped at 2 MiB, and returns the existing versioned valuation output.
- Static HTML, CSS, and vanilla JavaScript are served by the same process. The browser only renders returned fields; it performs no pricing, peer inference, or interval calculations.
- Uploaded input provenance is stamped as `user supplied`. The engine's current interval reference remains synthetic; the page must say so next to every displayed synthetic interval.
- Errors return short JSON messages without stack traces. File-path access, persistence, authentication, external network calls, and market-data access are out of scope.

## Interface content

- Header with local-only and synthetic-data disclosures.
- Primary actions: Run sample and Upload valuation JSON.
- Result summary with data-quality status, instrument/date, clean/dirty price, accrued interest, credit spread, liquidity adjustment, and prediction interval state.
- Comparable count/effective count/IDs, exclusion totals, warnings, and collapsible raw response.
- Loading, disabled, validation-error, server-error, `LOW_DATA_SUPPORT`, and `NOT_ESTIMABLE` states.
- Semantic labels, keyboard operation, visible focus, live status announcements, and responsive layout.

## Limits and risks

- It is a local demonstration tool, not a deployed or authenticated service.
- Binding to loopback and omitting CORS limits network exposure; a process on the same computer can still call it.
- The UI accepts only JSON cases. The upload is not written to disk.
- The point estimate can use user-supplied observations, but prediction intervals continue to use the disclosed synthetic reference calibration. This is not evidence of live-market calibration.
- Input schema and instrument support remain unchanged: regular fixed-rate bullet bonds only.

## Acceptance criteria

- Existing CLI demo and benchmark remain unchanged and pass.
- The UI sample response equals the existing Python engine output exactly.
- Valid upload, invalid JSON/schema, oversize request, unsupported media type, `LOW_DATA_SUPPORT`, and `NOT_ESTIMABLE` are covered.
- The HTTP server reports and listens on `127.0.0.1` only.
- `make ui` and `python run.py ui` launch the interface; existing Docker one-command sample remains intact.
- README, submission section 3, API contract, and limitations describe the actual behavior.