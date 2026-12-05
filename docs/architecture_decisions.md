# Architecture decisions

## ADR-001: narrow the supported contract

Support regular fixed-rate bullet bonds first. Reject unsupported schedules and instrument features rather than silently approximating them. This keeps the discounting and accrued-interest invariants independently testable.

## ADR-002: keep the peer baseline as the reference model

Use hard compatibility filters, an age/similarity weight, weighted medians, and explicit broad-prior shrinkage. Preserve component estimates and comparable identifiers in output so a reviewer can explain each result. Add the ridge model as a challenger; do not let complexity replace the baseline without identical held-out evaluation.

## ADR-003: separate credit and liquidity inputs

The input schema carries credit spread and liquidity adjustment as separate continuous rates. The pricing engine adds both to the reference zero rate. Synthetic generator exposes their structural sources separately. In real data, the split is only defensible if a lawful source or documented model supports both fields; otherwise the caller must mark them unavailable or use a disclosed combined premium.

## ADR-004: use conformal intervals with finite-sample refusal

Calibrate price residuals on a separate partition and report test coverage and width. If the finite-sample rank exceeds the calibration sample, return no numeric bounds instead of clamping to a smaller quantile. Small cohorts fall back to pooled calibration with an explicit flag.

## ADR-005: keep runtime dependency-free

Use only Python 3.11 standard library. This keeps local execution offline and makes dependency pinning straightforward. Docker pins the official multi-platform Python image by version and digest. Ridge uses a small partial-pivot linear solver; this is appropriate for the fixed low-dimensional demonstration but not a substitute for optimized numerical libraries at large model scales.


## ADR-006: add an optional local reviewer page

Add a vanilla HTML/CSS/JavaScript page and Python standard-library HTTP server for the demo and JSON-case upload workflow. Bind only to IPv4 loopback, cap JSON bodies at 2 MiB, avoid persistence and external calls, and reuse the existing Python engine. Keep CLI and Docker sample paths intact. The UI must disclose that uploaded-case intervals still use synthetic reference calibration.

## ADR-007: present evidence without expanding the valuation contract

Evolve the local reviewer into an analyst workstation while keeping Python authoritative. Benchmark cards read the existing committed synthetic report through an explicit read-only loopback route. Comparable evidence remains limited to identifiers and aggregate support/exclusion counts because the version 1 output does not include per-peer attributes, timestamps, weights or spreads. A future peer-detail view requires its own reviewed engine/API contract; the UI must not infer those fields.