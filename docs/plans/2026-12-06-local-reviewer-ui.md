# Implementation Plan: Local ValuSure Reviewer Interface

## Overview

Add an optional loopback-only browser interface that delegates all calculations to the existing Python engine. Keep dependencies empty, retain the current CLI and Docker sample, and handle uploads in memory.

## Requirements

- User-approved design: `docs/specs/2026-12-06-local-reviewer-ui-design.md`.
- HTTP contract: `docs/api/openapi.yaml`.
- Loopback binding, JSON-only uploads, 2 MiB body limit, no persistence or external calls.
- Exact output parity with the engine and clear synthetic-calibration disclosure.

## Implementation Steps

### Phase 1: Reusable engine boundary
1. **Separate input parsing from sample provenance** (File: `src/valusure/cli.py`)
   - Action: Refactor sample evaluation into a mapping-based function; preserve the CLI's synthetic-only sample check and stamp uploaded cases as user-supplied.
   - Why: Let the web handler reuse the real engine without making uploaded market data appear synthetic.
   - Dependencies: None.
   - Risk: Medium; CLI output must remain identical.
2. **Verify engine parity and provenance** (File: `tests/integration/test_cli.py`)
   - Action: Add mapping-path tests against current sample output and uploaded provenance.
   - Why: Protect pricing and interval behavior during extraction.
   - Dependencies: Step 1.
   - Risk: Low.

### Phase 2: Local HTTP interface
3. **Implement API contract** (File: `src/valusure/web.py`)
   - Action: Add allow-listed static routes, sample GET, JSON valuation POST, content-type/size validation, JSON error responses, and fixed loopback binding.
   - Why: Keep uploads local and stateless.
   - Dependencies: Phase 1 and API contract.
   - Risk: Medium.
4. **Build accessible reviewer page** (Files: `src/valusure/ui/index.html`, `src/valusure/ui/app.css`, `src/valusure/ui/app.js`)
   - Action: Add sample and JSON upload actions, result/status panels, peer evidence, warnings, raw output details, and synthetic calibration disclosures.
   - Why: Make the engine reviewable without reimplementing it in JavaScript.
   - Dependencies: Step 3.
   - Risk: Medium.
5. **Add launch commands** (Files: `run.py`, `src/valusure/cli.py`, `Makefile`)
   - Action: Add `ui` CLI command and `make ui`, with a configurable port and fixed `127.0.0.1` host.
   - Why: Provide a simple local launch while retaining existing commands.
   - Dependencies: Step 3.
   - Risk: Low.

### Phase 3: Verification and documentation
6. **Exercise HTTP behavior and security bounds** (File: `tests/integration/test_web.py`)
   - Action: Cover sample parity, valid upload, malformed/invalid input, body limit, unsupported media type, sparse/no-peer states, static routes, and loopback binding.
   - Why: Verify the full browser-to-engine boundary and fail-closed input handling.
   - Dependencies: Phases 1–2.
   - Risk: Medium.
7. **Document launch, limits, and submission UI** (Files: `README.md`, `SUBMISSION.md`, `docs/assumptions.md`)
   - Action: Add UI instructions, local-only and synthetic calibration caveats, and describe the actual page.
   - Why: Keep technical claims aligned with implementation.
   - Dependencies: Phase 2.
   - Risk: Low.
8. **Verify CLI, tests, benchmark, Docker, and browser** (Files: project commands and UI assets)
   - Action: Run all unit/integration tests, existing CLI commands, Compose sample, UI requests, and inspect browser behavior at desktop and narrow viewport sizes.
   - Why: Confirm no regression and provide the requested execution evidence/screenshots.
   - Dependencies: Steps 1–7.
   - Risk: Medium; Docker/browser availability may limit verification.

## Testing Strategy

- Unit: mapping input parsing, provenance, validation paths.
- Integration: local HTTP server over ephemeral loopback port; exact sample output parity; upload, error, `LOW_DATA_SUPPORT`, and `NOT_ESTIMABLE`.
- End-to-end: browser Run Sample and upload flow; keyboard operation; desktop/mobile layout; inspect browser console and network requests.
- Regression: full `python -S -m unittest discover -s tests -p 'test_*.py' -v`, `python -S run.py demo`, `python -S run.py benchmark --no-write`, and `docker compose run --build --rm valusure`.

## Success Criteria

- [ ] User can run the UI with `make ui` or `python run.py ui`.
- [ ] Server binds only to `127.0.0.1` and accepts bounded JSON only.
- [ ] UI outputs match the Python engine exactly and show uncertainty/provenance honestly.
- [ ] `LOW_DATA_SUPPORT`, `NOT_ESTIMABLE`, and validation states are understandable.
- [ ] Existing core tests, CLI, benchmark, and Docker sample remain functional.
- [ ] README, submission, and limitations accurately describe the interface.
- [ ] Screenshots and clean Git status are captured before completion.