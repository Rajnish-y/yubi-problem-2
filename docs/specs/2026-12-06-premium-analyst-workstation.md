# Design: ValuSure Premium Analyst Workstation

Date: 2026-12-06
Status: Direction A approved by the user; detailed implementation spec

## Product goal

Turn the current single-page reviewer into a focused analyst workstation for examining an illiquid fixed-rate bond estimate. A reviewer should understand the value, its uncertainty, the evidence returned by the engine, and the limitations before relying on the result.

The existing Python engine remains authoritative. The browser only submits cases and presents returned values. The redesign stays on standard-library Python plus semantic HTML, CSS and vanilla JavaScript, with no new runtime or build dependencies.

## Research and design rationale

Public descriptions of Bloomberg fixed-income products emphasize instrument-level visibility, analytics and methodology in the decision workflow. Stripe Dashboard documentation demonstrates grouped search results with column headings and sorting where supported. Linear documents configurable views and keyboard interaction. ValuSure adapts those general patterns into a single local review workflow; it does not copy their visual assets or reproduce their product surfaces.

- Bloomberg references: https://professional.bloomberg.com/products/bloomberg-terminal/ and https://professional.bloomberg.com/products/indices/fixed-income/
- Stripe reference: https://docs.stripe.com/dashboard/search
- Linear reference: https://linear.app/docs/display-options

The current interface spends substantial space on a marketing-style hero before the valuation task. The redesign places the case actions, status and result in the first screen, then reveals evidence and model context below. A compact dark navigation rail gives the light analytical canvas a clear frame. Financial values use tabular figures, concise units and explicit price-point/rate labels. Amber, green and muted red states always include text labels so color is never the only signal.

## Directions compared

### A — Analyst workstation (selected)

A compact navy rail anchors the application. A restrained top bar shows local-only and synthetic-data status. The center canvas uses a two-column input/result workspace on desktop; the result column has the clean price and interval as its strongest elements. Evidence and diagnostics follow in compact, labeled sections. At narrow widths, the rail becomes a keyboard-accessible top navigation and the workspace stacks.

Trade-off: higher information density and faster comparison, with a greater need for disciplined spacing and responsive reflow.

### B — Investment memo

A light, document-like page presents the valuation as a narrative memo, with the point estimate at top and evidence and caveats in a long vertical reading order.

Trade-off: better for printing or one-off narrative review, but makes the input-to-result workflow and recurring technical evaluation slower to scan.

A is selected because the primary use is interactive review by an engineer or analyst, not preparing a printable memo.

## Information architecture

1. **Valuation workspace** — sample and JSON upload actions, input state, current output and evidence.
2. **Methodology** — supported instrument scope, comparable matching explanation, pricing conventions and interval calibration disclosure.
3. **Model benchmarks** — current contents of the committed synthetic benchmark report, marked synthetic and single-seed; no live-market implication.
4. **System information** — local-only processing, Python engine version returned by the engine, no persistence, upload limit and supported instrument scope.

There is no Valuation History: the application intentionally does not persist cases. Navigation targets are in-page anchors and must all work; there are no placeholder routes or theme controls.

## Main user flows

### Run the sample

1. Open the workspace in its idle state. The sample button and JSON drop area are visible together.
2. Choose **Run synthetic sample**. Show an inline busy state and disable duplicate submissions.
3. Render the engine result without changing any valuation values. Show `LOW_DATA_SUPPORT` prominently for the included case, with a visible synthetic-data label.
4. The reviewer can move to evidence or diagnostics, copy the exact JSON response, or run another case.

### Upload a case

1. Drop a `.json` file or activate the labeled file chooser. The chooser remains a complete non-drag alternative.
2. Reject wrong extension, empty files, files above 2 MiB, invalid UTF-8, malformed JSON and schema errors with plain-language feedback.
3. Submit only same-origin JSON to the loopback Python server. Keep bytes in memory and clear the file control after the response.
4. Render the exact Python engine result. State that uploaded-case intervals use synthetic calibration.

### Review edge states

- `ESTIMATED`: show the estimate and interval with the calibration source next to it.
- `LOW_DATA_SUPPORT`: show the point estimate if returned, a distinct caution and actual peer-support counts.
- `NOT_ESTIMABLE`: omit numeric price fields that are null, explain that the estimate is unavailable, and show actual exclusions and warnings.
- Validation/service failure: retain no stale successful result as current; put the error beside the input action and preserve keyboard focus.

## Desktop wireframe — 1440 / 1280 px

```text
┌───────────────┬──────────────────────────────────────────────────────────────┐
│ VALUSURE      │ Valuation workspace            LOCAL ONLY · SYNTHETIC SAMPLE │
│               ├──────────────────────────────┬───────────────────────────────┤
│ Workspace  ● │ INPUT / CASE                 │ RESULT / QUALITY STATUS       │
│ Methodology   │ [Run synthetic sample]       │ Instrument / valuation date   │
│ Benchmarks    │ [Drop JSON or browse]        │ Clean price (primary)         │
│ System info   │ UTF-8 JSON · 2 MiB · local   │ Dirty price · accrued interest│
│               │                              │ Interval bounds + estimate    │
│               │ Upload privacy and scope    │ Credit / liquidity components │
│               ├──────────────────────────────┴───────────────────────────────┤
│               │ COMPARABLE EVIDENCE · actual IDs / aggregate exclusions      │
│               ├──────────────────────────────────────────────────────────────┤
│               │ MODEL DIAGNOSTICS · warnings · methodology · raw JSON         │
└───────────────┴──────────────────────────────────────────────────────────────┘
```

## Mobile wireframe — 375 / 390 px

```text
┌──────────────────────────────────┐
│ V ValuSure              LOCAL     │
│ Workspace  Method  Bench  System  │  ← scrollable/wrapping, keyboard usable
├──────────────────────────────────┤
│ Valuation workspace              │
│ LOCAL ONLY · SYNTHETIC REFERENCE  │
│ [Run synthetic sample]            │
│ [Drop JSON / Browse]              │
│                                  │
│ RESULT · LOW DATA SUPPORT         │
│ Clean price                       │
│ 112.2858                          │
│ Lower ───── ● ───────── Upper     │
│ Dirty · accrued · credit · liq.   │
│                                  │
│ Comparable evidence               │
│ Model diagnostics                 │
└──────────────────────────────────┘
```

## Visual tokens

| Token | Value | Use |
|---|---|---|
| `--nav` | `#142536` | Navigation rail and shell anchors |
| `--canvas` | `#F3F5F7` | Main workspace background |
| `--surface` | `#FFFFFF` | Result and evidence surfaces |
| `--ink` | `#142333` | Primary text and financial values |
| `--muted` | `#586A79` | Supporting text, minimum AA checked |
| `--line` | `#D7E0E7` | Section and table dividers |
| `--accent` | `#11776F` | Primary action and estimate marker |
| `--accent-soft` | `#E5F2EF` | Estimate highlight |
| `--warning` | `#8A5B14` on `#FFF4DD` | Low support and synthetic caution |
| `--critical` | `#9B343B` on `#FFF0EF` | Validation and service errors |
| `--positive` | `#17664E` on `#E9F4EE` | Successful estimate state |
| Type | system sans; `ui-monospace` for IDs; `font-variant-numeric: tabular-nums` | No remote fonts or network requests |
| Type scale | 12, 13, 14, 16, 20, 24, 32 px | Dense labels through page title |
| Spacing | 4, 8, 12, 16, 24, 32 px | Reusable layout rhythm |
| Radius | 3 px controls, 6 px panels | Restrained corners |
| Elevation | one subtle shell shadow only | Avoid floating-card excess |

Contrast checks will use final rendered colors. Interactive targets will be at least 24 CSS px with comfortable 40–44 px controls where layout allows. Focus indicators remain visible. Reduced-motion preference is respected.

## Component inventory

- Application rail / responsive navigation
- Local-only and synthetic provenance badges
- Case action panel with sample button and JSON drag/drop/file chooser
- Input status, inline validation and loading state
- Result header and data-quality callout
- Primary clean-price metric; dirty price and accrued-interest metrics
- Numeric interval track with lower, point and upper values; no invented distribution curve
- Separate credit and liquidity figures
- Comparable evidence table with filterable/sortable IDs and explicit included status, plus aggregate exclusion counts
- Benchmark summary table/chart sourced from the existing `reports/benchmark.json`
- Warning list, methodology disclosure, raw engine response and copy-output action

No per-peer attributes, dates, weights or spreads are in the current `ValuationResult` contract. The UI must not invent them. It will show returned comparable identifiers and aggregate support/exclusion counts. A richer per-peer table requires a separately reviewed engine/API change.

## Data and visualization rules

- Price and interval graphics use only the current Python result.
- Credit/liquidity bars use only returned component rates and retain numeric labels.
- Benchmark view reads the existing synthetic report through a new read-only local route. Its endpoint contract is added to OpenAPI before implementation. The UI labels its data origin and seed/workload limitations. No new synthetic metrics are computed in JavaScript.
- Observed interval coverage is a benchmark cohort statistic, not a per-valuation fact. Do not show it beside an individual case as though it were case-specific.
- If a bound, metric or comparable identifier is absent, display an explicit unavailable state.

## Behavior, security and responsiveness

- Keep `/` and the existing valuation endpoints working. Add only the read-only benchmark report route needed by the in-page benchmark panel.
- Bind to `127.0.0.1`; no external URLs, fonts, telemetry, cloud uploads, browser storage or uploaded-case persistence.
- Use semantic sections/table markup, labels, keyboard-operable upload/copy/filter/sort controls, live status announcements and visible focus.
- Desktop checks: 1440 and 1280 px. Tablet: 768 px. Mobile: 390 and 375 px. No horizontal page overflow; evidence table may reflow into labeled cards on mobile.
- Every button/link must perform its named action. No history, unsupported manual valuation form, theme switch, export service or fake chart.

## Acceptance checks

- Existing CLI, Docker sample and all core-engine tests remain unchanged and pass.
- Sample and uploaded cases display values equal to their Python engine outputs.
- UI covers idle, loading, success, `LOW_DATA_SUPPORT`, `NOT_ESTIMABLE`, malformed/invalid upload and service error states.
- Comparable IDs can be filtered/sorted; aggregate exclusions and model warnings remain visible.
- Copy action copies the exact engine JSON response; no custom valuation logic runs in JavaScript.
- Benchmark view matches the committed JSON report and states synthetic provenance.
- Rendered screenshot review at 1440, 1280, 768, 390 and 375 px; keyboard pass across sample/upload/navigation/copy; browser console has no errors; no external requests.
- Screenshots saved for idle workspace, sample, uploaded case, evidence, diagnostics, low support, not estimable and mobile.
- Update README, SUBMISSION section 3 and design/architecture docs; no runtime dependency changes.

## Risks and limitations

1. The current result payload lacks row-level peer facts. The evidence panel is intentionally limited to actual IDs and aggregate counts until a separate API design changes the contract.
2. Uploaded-case intervals still use synthetic calibration. This limitation must remain near the interval and in the methodology disclosure.
3. The benchmark report is a checked-in single-seed synthetic snapshot. A missing or invalid report must show an unavailable state, not estimated values.
4. Local-only does not mean the process is authenticated from other local processes. Keep the server binding and request-size protections unchanged.
5. Manual accessibility testing can cover keyboard and rendered contrast; full screen-reader conformance is not established by browser screenshots alone.