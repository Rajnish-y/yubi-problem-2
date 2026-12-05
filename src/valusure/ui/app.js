"use strict";

const MAX_BYTES = 2 * 1024 * 1024;
const sampleButton = document.getElementById("run-sample");
const fileInput = document.getElementById("case-file");
const dropzone = document.getElementById("dropzone");
const inputStatus = document.getElementById("input-status");
const resultPanel = document.getElementById("result-panel");
const emptyState = document.getElementById("empty-state");
const results = document.getElementById("results");
const statusPill = document.getElementById("status-pill");
const copyButton = document.getElementById("copy-output");
let currentOutput = null;
let comparableIds = [];
let sortAscending = true;

function byId(id) {
  return document.getElementById(id);
}

function setInputStatus(message, kind = "info") {
  inputStatus.textContent = message;
  inputStatus.dataset.kind = kind;
}

function setBusy(isBusy, message = "") {
  sampleButton.disabled = isBusy;
  fileInput.disabled = isBusy;
  copyButton.disabled = isBusy || !currentOutput;
  resultPanel.setAttribute("aria-busy", String(isBusy));
  dropzone.setAttribute("aria-disabled", String(isBusy));
  if (isBusy) {
    setInputStatus(message || "Valuation is running locally…");
    statusPill.textContent = "CALCULATING";
    statusPill.className = "status-pill status-calculating";
  }
}

function clearCurrentResult() {
  currentOutput = null;
  copyButton.disabled = true;
  byId("copy-status").textContent = "";
  results.classList.add("hidden");
  emptyState.classList.remove("hidden");
}

function showFailure(message) {
  clearCurrentResult();
  statusPill.textContent = "NEEDS ATTENTION";
  statusPill.className = "status-pill status-none";
  setInputStatus(message, "error");
}

function numberText(value, digits = 4) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function rateText(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "Not estimated";
  return `${(value * 100).toFixed(4)}% · ${(value * 10000).toFixed(2)} bp`;
}

function setStatusPill(status) {
  const labels = {
    ESTIMATED: ["ESTIMATE AVAILABLE", "status-estimated"],
    LOW_DATA_SUPPORT: ["LOW DATA SUPPORT", "status-low"],
    NOT_ESTIMABLE: ["NOT ESTIMABLE", "status-none"],
  };
  const [label, tone] = labels[status] || [String(status || "UNKNOWN"), "status-none"];
  statusPill.textContent = label;
  statusPill.className = `status-pill ${tone}`;
}

function showQuality(output) {
  const callout = byId("quality-callout");
  const title = byId("quality-title");
  const copy = byId("quality-copy");
  const symbol = byId("quality-symbol");
  if (output.status === "LOW_DATA_SUPPORT") {
    callout.dataset.kind = "low";
    title.textContent = "Limited comparable support";
    copy.textContent = output.explanation || "The estimate relies on a broad compatible-peer prior.";
    symbol.textContent = "!";
  } else if (output.status === "NOT_ESTIMABLE") {
    callout.dataset.kind = "none";
    title.textContent = "No compatible peer evidence";
    copy.textContent = output.explanation || "A point estimate is unavailable for this input.";
    symbol.textContent = "—";
  } else {
    callout.dataset.kind = "good";
    title.textContent = "Estimate available";
    copy.textContent = output.explanation || "Peer evidence supports the displayed estimate.";
    symbol.textContent = "✓";
  }
}

function showInterval(interval) {
  const container = byId("interval-content");
  const disclosure = byId("interval-disclosure");
  const level = byId("interval-level");
  container.replaceChildren();
  if (!interval) {
    level.textContent = "NOT AVAILABLE";
    const note = document.createElement("p");
    note.className = "interval-empty";
    note.textContent = "No prediction interval is available for this case.";
    container.append(note);
    disclosure.textContent = "The engine cannot return finite bounds when evidence or the finite-sample calibration rank is unavailable.";
    byId("interval-width").textContent = "—";
    return;
  }
  level.textContent = `${Math.round(interval.nominal_level * 100)}% NOMINAL · ${String(interval.status).replaceAll("_", " ")}`;
  const lower = interval.lower_bound;
  const upper = interval.upper_bound;
  if (typeof lower !== "number" || !Number.isFinite(lower) || typeof upper !== "number" || !Number.isFinite(upper)) {
    const note = document.createElement("p");
    note.className = "interval-empty";
    note.textContent = "Calibration returned no finite interval bounds for this case.";
    container.append(note);
    byId("interval-width").textContent = "—";
  } else {
    const values = document.createElement("div");
    values.className = "interval-range-labels";
    const lowerLabel = document.createElement("span");
    lowerLabel.className = "interval-bound";
    lowerLabel.append(document.createTextNode("LOWER"));
    const lowerValue = document.createElement("strong");
    lowerValue.textContent = numberText(lower);
    lowerLabel.append(lowerValue);
    const upperLabel = document.createElement("span");
    upperLabel.className = "interval-bound";
    upperLabel.append(document.createTextNode("UPPER"));
    const upperValue = document.createElement("strong");
    upperValue.textContent = numberText(upper);
    upperLabel.append(upperValue);
    values.append(lowerLabel, upperLabel);
    const track = document.createElement("div");
    track.className = "range-track";
    const point = document.createElement("span");
    point.className = "range-point";
    const estimate = outputNumber(currentOutput, "estimated_clean_price");
    const relative = estimate === null ? 0.5 : (estimate - lower) / (upper - lower || 1);
    const clamped = Math.max(0, Math.min(1, relative));
    point.style.left = `${clamped * 100}%`;
    point.setAttribute("aria-hidden", "true");
    track.append(point);
    const description = document.createElement("span");
    description.className = "sr-only";
    description.textContent = `Point estimate ${numberText(estimate)} within lower bound ${numberText(lower)} and upper bound ${numberText(upper)}.`;
    container.append(values, track, description);
    byId("interval-width").textContent = numberText(upper - lower);
  }
  disclosure.textContent = "Interval calibration uses the disclosed synthetic reference. It does not establish coverage for live or uploaded market data.";
}

function outputNumber(output, key) {
  const value = output && output[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function renderPeerRows() {
  const tbody = byId("peer-table-body");
  const filter = byId("peer-filter").value.trim().toLocaleLowerCase();
  const ordered = [...comparableIds].sort((a, b) => a.localeCompare(b) * (sortAscending ? 1 : -1));
  const visible = ordered.filter(id => id.toLocaleLowerCase().includes(filter));
  tbody.replaceChildren();
  byId("peer-table-wrap").classList.toggle("hidden", visible.length === 0);
  byId("empty-evidence").classList.toggle("hidden", visible.length > 0 || comparableIds.length === 0);
  for (const id of visible) {
    const row = document.createElement("tr");
    const identifier = document.createElement("td");
    identifier.className = "peer-identifier";
    identifier.textContent = id;
    const use = document.createElement("td");
    use.className = "included-label";
    use.textContent = "Included";
    row.append(identifier, use);
    tbody.append(row);
  }
}

function showEvidence(output) {
  comparableIds = Array.isArray(output.comparable_ids) ? output.comparable_ids.filter(id => typeof id === "string") : [];
  byId("evidence-count").textContent = `${comparableIds.length} ${comparableIds.length === 1 ? "ID" : "IDs"}`;
  byId("evidence-toolbar").classList.toggle("hidden", comparableIds.length === 0);
  byId("peer-filter").value = "";
  byId("empty-evidence").textContent = comparableIds.length === 0
    ? "No compatible comparable IDs were used for this estimate."
    : "No comparable IDs match this filter.";
  byId("empty-evidence").classList.toggle("hidden", comparableIds.length > 0);
  byId("peer-table-wrap").classList.toggle("hidden", comparableIds.length === 0);
  const header = byId("peer-table-body").closest("table").querySelector("th");
  header.setAttribute("aria-sort", sortAscending ? "ascending" : "descending");
  renderPeerRows();

  const summary = byId("exclusion-summary");
  summary.replaceChildren();
  const exclusions = Object.entries(output.exclusion_counts || {}).filter(([, count]) => typeof count === "number" && count > 0);
  if (!exclusions.length) {
    const chip = document.createElement("span");
    chip.className = "exclusion-chip";
    chip.textContent = "No excluded observations reported";
    summary.append(chip);
  }
  for (const [reason, count] of exclusions) {
    const chip = document.createElement("span");
    chip.className = "exclusion-chip";
    chip.append(document.createTextNode(`${reason.replaceAll("_", " ")}: `));
    const value = document.createElement("strong");
    value.textContent = String(count);
    chip.append(value);
    summary.append(chip);
  }
}

function showWarnings(output) {
  const list = byId("warning-list");
  list.replaceChildren();
  const warnings = Array.isArray(output.warnings) ? output.warnings : [];
  for (const warning of warnings) {
    const item = document.createElement("li");
    item.textContent = String(warning).replaceAll("_", " ");
    list.append(item);
  }
  byId("no-warnings").classList.toggle("hidden", warnings.length > 0);
}

function displayResult(output) {
  if (!output || typeof output !== "object") throw new Error("The local service returned an invalid valuation response.");
  currentOutput = output;
  emptyState.classList.add("hidden");
  results.classList.remove("hidden");
  setStatusPill(output.status);
  byId("instrument-title").textContent = `${output.instrument_id || "Unknown instrument"} · ${output.valuation_date || "No valuation date"}`;
  byId("model-version").textContent = output.model_version || "Not returned";
  byId("clean-price").textContent = numberText(output.estimated_clean_price);
  byId("dirty-price").textContent = numberText(output.estimated_dirty_price);
  byId("accrued-interest").textContent = numberText(output.estimated_accrued_interest);
  byId("credit-spread").textContent = rateText(output.estimated_credit_spread);
  byId("liquidity-adjustment").textContent = rateText(output.estimated_liquidity_adjustment);
  byId("comparable-count").textContent = Number.isFinite(output.comparable_count) ? String(output.comparable_count) : "—";
  byId("effective-support").textContent = numberText(output.effective_comparable_count, 2);
  byId("max-age").textContent = typeof output.max_comparable_age_days === "number" ? `${output.max_comparable_age_days} d` : "—";
  byId("explanation").textContent = output.explanation || "No comparable-support explanation was returned.";
  showQuality(output);
  showInterval(output.prediction_interval);
  showEvidence(output);
  showWarnings(output);
  byId("raw-json").textContent = JSON.stringify(output, null, 2);
  const origin = output.input_metadata?.data_origin === "synthetic only" ? "Synthetic sample" : "User-supplied case";
  const calibration = output.calibration_reference?.source;
  byId("result-provenance").textContent = calibration
    ? `${origin} · interval reference: ${calibration}`
    : `${origin} · no calibration reference returned`;
  copyButton.disabled = false;
  setInputStatus(`${origin} evaluated. Status: ${String(output.status || "unknown").replaceAll("_", " ")}. Uploaded data is not saved.`, "success");
}

async function readResponse(response) {
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error("The local service returned an unreadable response.");
  }
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status}).`);
  return payload;
}

async function runSample() {
  clearCurrentResult();
  setBusy(true, "Running the included synthetic valuation…");
  try {
    const response = await fetch("/api/v1/sample", { method: "GET", cache: "no-store" });
    displayResult(await readResponse(response));
  } catch (error) {
    showFailure(error instanceof Error ? error.message : "The sample could not be evaluated.");
  } finally {
    setBusy(false);
  }
}

async function uploadCase(file) {
  if (!file.name.toLowerCase().endsWith(".json")) {
    showFailure("Choose a .json valuation file.");
    fileInput.value = "";
    return;
  }
  if (file.size > MAX_BYTES) {
    showFailure("This file is larger than the 2 MiB upload limit.");
    fileInput.value = "";
    return;
  }
  if (file.size === 0) {
    showFailure("The selected JSON file is empty.");
    fileInput.value = "";
    return;
  }
  clearCurrentResult();
  setBusy(true, `Validating ${file.name} in memory…`);
  try {
    const bytes = await file.arrayBuffer();
    let body;
    try {
      body = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      throw new Error("The selected file must use UTF-8 JSON encoding.");
    }
    try {
      JSON.parse(body);
    } catch {
      throw new Error("The selected file is not valid JSON. Check its syntax and try again.");
    }
    const response = await fetch("/api/v1/valuations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      cache: "no-store",
    });
    displayResult(await readResponse(response));
  } catch (error) {
    showFailure(error instanceof Error ? error.message : "The valuation case could not be evaluated.");
  } finally {
    setBusy(false);
    fileInput.value = "";
  }
}

function showBenchmarkUnavailable(message) {
  byId("benchmark-origin").textContent = "REPORT UNAVAILABLE";
  byId("benchmark-error").textContent = message;
  byId("benchmark-error").classList.remove("hidden");
  byId("benchmark-content").classList.add("hidden");
}

function showBenchmark(report) {
  const models = [
    { key: "peer_baseline", label: "Weighted peer baseline", short: "Peer baseline", ridge: false },
    { key: "ridge_challenger", label: "Ridge challenger", short: "Ridge", ridge: true },
  ];
  const tbody = byId("benchmark-table-body");
  tbody.replaceChildren();
  const chartData = [];
  for (const model of models) {
    const point = report.point_estimates?.[model.key];
    const cohort = report.uncertainty?.[model.key]?.find(row => row.cohort === "ALL");
    if (!point || !cohort) continue;
    const row = document.createElement("tr");
    for (const value of [
      model.label,
      numberText(point.mae_clean_price, 3),
      numberText(point.rmse_clean_price, 3),
      `${(cohort.empirical_coverage * 100).toFixed(1)}%`,
    ]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    tbody.append(row);
    chartData.push({ label: model.short, value: point.mae_clean_price, ridge: model.ridge });
  }
  if (chartData.length === 0) {
    showBenchmarkUnavailable("The report did not include the expected held-out model and interval metrics.");
    return;
  }
  const chart = byId("benchmark-chart");
  chart.replaceChildren();
  const max = Math.max(...chartData.map(item => item.value), Number.EPSILON);
  for (const datum of chartData) {
    const row = document.createElement("div");
    row.className = "benchmark-bar-row";
    const label = document.createElement("span");
    label.className = "benchmark-bar-label";
    label.textContent = datum.label;
    const track = document.createElement("span");
    track.className = "benchmark-bar-track";
    const fill = document.createElement("span");
    fill.className = `benchmark-bar-fill${datum.ridge ? " ridge" : ""}`;
    fill.style.display = "block";
    fill.style.width = `${Math.max(0, datum.value / max * 100)}%`;
    track.append(fill);
    const value = document.createElement("span");
    value.className = "benchmark-bar-value";
    value.textContent = datum.value.toFixed(3);
    row.append(label, track, value);
    chart.append(row);
  }
  chart.setAttribute("aria-label", `Synthetic benchmark clean-price MAE. ${chartData.map(item => `${item.label}: ${item.value.toFixed(3)} price points`).join("; ")}.`);
  byId("benchmark-origin").textContent = `${report.data_origin || "UNKNOWN ORIGIN"} · ${report.full_evaluation?.test_count ?? "?"} TEST CASES`;
  byId("benchmark-method").textContent = `Held-out test set: ${report.full_evaluation?.train_count ?? "?"} train · ${report.full_evaluation?.calibration_count ?? "?"} calibration · ${report.full_evaluation?.test_count ?? "?"} test cases. Results use the committed synthetic benchmark report.`;
  const limitations = byId("benchmark-limitations");
  limitations.replaceChildren();
  for (const note of Array.isArray(report.limitations) ? report.limitations : []) {
    const item = document.createElement("span");
    item.className = "benchmark-limitation";
    item.textContent = note;
    limitations.append(item);
  }
  byId("benchmark-error").classList.add("hidden");
  byId("benchmark-content").classList.remove("hidden");
}

async function loadBenchmark() {
  try {
    const response = await fetch("/api/v1/benchmark", { method: "GET", cache: "no-store" });
    const report = await readResponse(response);
    if (report.data_origin !== "synthetic only") throw new Error("The benchmark report has an unexpected data-origin label.");
    showBenchmark(report);
  } catch (error) {
    showBenchmarkUnavailable(error instanceof Error ? error.message : "The synthetic benchmark report could not be loaded.");
  }
}

async function copyOutput() {
  if (!currentOutput) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify(currentOutput, null, 2));
    byId("copy-status").textContent = "Exact engine response copied.";
  } catch {
    byId("copy-status").textContent = "Clipboard access is unavailable. Expand the engine response to select it manually.";
  }
}

sampleButton.addEventListener("click", runSample);
fileInput.addEventListener("change", () => {
  const [file] = fileInput.files || [];
  if (file) uploadCase(file);
});
dropzone.addEventListener("dragover", event => {
  event.preventDefault();
  if (!fileInput.disabled) dropzone.classList.add("is-dragging");
});
dropzone.addEventListener("dragleave", event => {
  if (!dropzone.contains(event.relatedTarget)) dropzone.classList.remove("is-dragging");
});
dropzone.addEventListener("drop", event => {
  event.preventDefault();
  dropzone.classList.remove("is-dragging");
  if (fileInput.disabled) return;
  const [file] = event.dataTransfer?.files || [];
  if (file) uploadCase(file);
});
byId("peer-filter").addEventListener("input", renderPeerRows);
byId("sort-peers").addEventListener("click", () => {
  sortAscending = !sortAscending;
  const button = byId("sort-peers");
  button.setAttribute("aria-pressed", String(!sortAscending));
  button.setAttribute("aria-label", `Sort comparable IDs ${sortAscending ? "descending" : "ascending"}`);
  const header = byId("peer-table-body").closest("table").querySelector("th");
  header.setAttribute("aria-sort", sortAscending ? "ascending" : "descending");
  renderPeerRows();
});
copyButton.addEventListener("click", copyOutput);
for (const link of document.querySelectorAll(".nav-link")) {
  link.addEventListener("click", () => {
    for (const item of document.querySelectorAll(".nav-link")) {
      item.classList.remove("active");
      item.removeAttribute("aria-current");
    }
    link.classList.add("active");
    link.setAttribute("aria-current", "location");
  });
}
loadBenchmark();