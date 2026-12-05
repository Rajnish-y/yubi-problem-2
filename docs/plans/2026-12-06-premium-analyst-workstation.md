# Implementation Plan: Premium ValuSure Analyst Workstation

## Overview

Redesign the local reviewer as the approved Analyst Workstation while keeping Python authoritative for valuation. Add a read-only view of the checked-in synthetic benchmark report, make current engine evidence easier to review, and preserve CLI, Docker, loopback-only operation and zero runtime dependencies.

## Requirements

- Vanilla HTML/CSS/JavaScript; Python standard-library HTTP server.
- Reuse exact Python valuation results; no pricing or statistical logic in JavaScript.
- Sample, JSON drag/drop/file chooser, clear validation/error/loading/success and support-status states.
- Show clean/dirty/accrued values, interval, separate credit/liquidity estimates, actual comparable IDs/exclusion aggregates, warnings and diagnostics.
- Benchmark section uses the checked-in synthetic report and labels provenance/limits.
- Local-only, no external requests, persistence or upload changes.
- Responsive layouts and keyboard/accessibility checks at requested viewports.
- Update README and SUBMISSION section 3; no runtime dependency changes.

## Architecture changes

- `docs/api/openapi.yaml`: contract for `GET /api/v1/benchmark` was added before implementation in the design commit.
- `src/valusure/web.py`: serve the committed benchmark JSON through a fixed allowlisted read-only route.
- `src/valusure/ui/index.html`, `app.css`, `app.js`: new navigation, analyst workspace and result/evidence/diagnostic surfaces.
- `tests/integration/test_web.py`: exact benchmark endpoint contract and regression coverage.
- `README.md`, `SUBMISSION.md`: explain the actual redesigned interface and benchmark disclosure.
- `reports/ui-redesign/`: requested rendered screenshots/evidence, if the browser host permits persistent image export.

## Implementation steps

### Phase 1: Benchmark route and analyst shell

1. **Add benchmark route contract test** (File: `tests/integration/test_web.py`)
   - Action: assert `GET /api/v1/benchmark` returns the committed JSON exactly, has JSON content type and safe headers; missing/malformed report errors are safe if test injection is practical.
   - Why: prevent benchmark UI from showing stale or fabricated metrics.
   - Dependencies: OpenAPI route contract in `docs/api/openapi.yaml`.
   - Risk: Low.
2. **Implement fixed report route** (File: `src/valusure/web.py`)
   - Action: add a constant path and a GET-only response for `reports/benchmark.json`; preserve error handling, same-origin policy, content length and security headers.
   - Why: provide actual benchmark results without JavaScript copies or recalculation.
   - Dependencies: Step 1.
   - Risk: Low.
3. **Replace marketing-first page structure** (File: `src/valusure/ui/index.html`)
   - Action: add responsive application navigation, local/synthetic indicators, input workspace, result regions and methodology/benchmark/system anchors; no history or placeholder routes.
   - Why: place the reviewer task and estimate first.
   - Dependencies: design spec.
   - Risk: Medium (selector/accessibility contracts with JavaScript).
4. **Define workstation tokens and responsive layout** (File: `src/valusure/ui/app.css`)
   - Action: implement selected palette/type/spacing tokens, desktop analyst shell, reflowing table and mobile navigation with visible focus and reduced-motion support.
   - Why: apply the approved visual system consistently.
   - Dependencies: Step 3.
   - Risk: Medium (dense numeric values and table reflow).

### Phase 2: Exact result and diagnostic views

1. **Map engine fields to the new result surface** (File: `src/valusure/ui/app.js`)
   - Action: render returned prices, interval bounds/nominal status, component rates, support counts, IDs, exclusions, model version and warnings using text nodes; leave missing values explicit.
   - Why: make the output explainable without duplicating valuation logic.
   - Dependencies: Phase 1 shell.
   - Risk: Medium (status/null combinations).
2. **Add benchmark display** (Files: `src/valusure/ui/app.js`, `src/valusure/ui/index.html`)
   - Action: fetch and render the report's baseline/ridge price errors and measured coverage with its synthetic-only, one-seed limitations; show an unavailable state on failure.
   - Why: expose actual evaluation evidence without presenting it as market performance.
   - Dependencies: Phase 1 benchmark route.
   - Risk: Medium (report schema / zero or missing cohorts).
3. **Add safe interval/component visuals** (Files: `src/valusure/ui/app.js`, `src/valusure/ui/app.css`)
   - Action: draw an accessible numeric range with point marker and labeled component values; do not infer a probability density, sensitivity curve or per-case observed coverage.
   - Why: visually explain returned facts only.
   - Dependencies: Step 1.
   - Risk: Medium (bounds may be null or absent).

### Phase 3: Input and evidence interactions

1. **Support drag/drop plus browse** (Files: `src/valusure/ui/index.html`, `src/valusure/ui/app.js`, `src/valusure/ui/app.css`)
   - Action: implement accessible drag events alongside the existing file chooser, preserving 2 MiB, `.json`, UTF-8 and schema feedback rules.
   - Why: make case loading faster while retaining keyboard access.
   - Dependencies: Phase 1.
   - Risk: Medium (browser file events and duplicate submissions).
2. **Filter and sort actual comparable identifiers** (Files: `src/valusure/ui/index.html`, `src/valusure/ui/app.js`)
   - Action: show returned IDs in a semantic table; filter and sort IDs only, label every returned ID as used, and show exclusion counts separately. Do not invent peer attributes or weights.
   - Why: make available evidence reviewable within the current result contract.
   - Dependencies: Phase 2 result mapping.
   - Risk: Low.
3. **Add exact-output copy and recovery states** (Files: `src/valusure/ui/index.html`, `src/valusure/ui/app.js`)
   - Action: add a user-triggered copy of the JSON engine response, readable field/service errors, no stale-result presentation, and retriable actions.
   - Why: enable review handoff without persistence or a new export service.
   - Dependencies: Phase 2.
   - Risk: Low.

### Phase 4: Verification, documentation and polish

1. **Update product-facing docs** (Files: `README.md`, `SUBMISSION.md`)
   - Action: describe the actual navigation, benchmark source, interaction set, local-only boundaries and limitations.
   - Why: keep the submission truthful and independently runnable.
   - Dependencies: Phases 1–3.
   - Risk: Low.
2. **Run server/engine integration and browser flows** (Files: `tests/integration/test_web.py`, `src/valusure/ui/*`)
   - Action: run all 46 existing tests plus new route tests; inspect sample, upload, invalid input, `LOW_DATA_SUPPORT`, `NOT_ESTIMABLE`, evidence and benchmark through the actual browser.
   - Why: prove both engine parity and visible behavior.
   - Dependencies: Phases 1–3.
   - Risk: Medium (browser upload fixture and error state setup).
3. **Inspect requested viewport set and capture screenshots** (Files: `reports/ui-redesign/*` if supported)
   - Action: render 1440, 1280, 768, 390 and 375 px; check overflow, keyboard/focus and browser console; record any unavailable screen-reader-only tests.
   - Why: validate the responsive design in rendered output.
   - Dependencies: Step 2.
   - Risk: Medium (screenshot export capability).
4. **Run full regression and clean execution checks** (Repository commands)
   - Action: rerun unit/integration tests, CLI demo, synthetic benchmark and existing Docker Compose sample; inspect final Git diff and status.
   - Why: verify the core and published workflow remain intact.
   - Dependencies: all prior steps.
   - Risk: Low to Medium (Docker daemon availability).

## Testing strategy

- **Unit/integration:** Python `unittest` suite; exact equality between the benchmark route and committed `reports/benchmark.json`; existing valuation parity, validation, support states, size limit and loopback tests.
- **Browser functional:** run sample, set a valid local JSON file, invalid JSON/schema, copy, filter/sort, navigation anchors and retry behavior.
- **Rendered/accessibility:** inspect keyboard navigation, focus, status announcements, contrast, reduced motion and no page overflow at 1440/1280/768/390/375 px. Use actual screenshots for the primary, success, upload, evidence, diagnostic and both data-quality states.
- **Regression:** Docker Compose one-command sample, CLI demo and synthetic benchmark.
- No new frontend test framework or runtime dependency unless an existing browser harness is discovered and already available.

## Success criteria

- [ ] Benchmark route matches its OpenAPI contract and committed report.
- [ ] Python engine remains the only valuation/statistics implementation.
- [ ] All input, loading, error and result states work in browser.
- [ ] No invented row-level evidence or live-market claims.
- [ ] Requested responsive viewports render without horizontal overflow.
- [ ] CLI, Docker workflow, dependencies and local-only guarantees remain intact.
- [ ] README and submission description reflect observed behavior.
- [ ] Final report distinguishes automated tests, browser observations and unverified checks.