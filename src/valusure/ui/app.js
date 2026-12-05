"use strict";

const MAX_BYTES = 2 * 1024 * 1024;
const sampleButton = document.getElementById("run-sample");
const fileInput = document.getElementById("case-file");
const inputStatus = document.getElementById("input-status");
const resultPanel = document.querySelector(".result-panel");
const emptyState = document.getElementById("empty-state");
const results = document.getElementById("results");
const statusPill = document.getElementById("status-pill");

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
  resultPanel.setAttribute("aria-busy", String(isBusy));
  if (isBusy) {
    setInputStatus(message || "Valuation is running on this computer…");
    statusPill.textContent = "CALCULATING";
    statusPill.className = "status-pill status-idle";
  }
}

function showFailure(message) {
  emptyState.classList.remove("hidden");
  results.classList.add("hidden");
  statusPill.textContent = "NEEDS ATTENTION";
  statusPill.className = "status-pill status-none";
  setInputStatus(message, "error");
}

function numberText(value, digits = 4) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "Not estimable";
}

function rateText(value) {
  return typeof value === "number" && Number.isFinite(value)
    ? `${(value * 100).toFixed(4)}% continuous rate`
    : "Not estimable";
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
  container.replaceChildren();
  if (!interval) {
    const note = document.createElement("p");
    note.className = "interval-status";
    note.textContent = "No interval available for this case.";
    container.append(note);
    disclosure.textContent = "The engine does not return bounds when peer evidence or the conformal calibration rank is unavailable.";
    return;
  }
  const bounds = document.createElement("div");
  bounds.className = "interval-values";
  const lower = document.createElement("span");
  lower.className = "interval-bound";
  lower.textContent = "LOWER BOUND";
  const lowerValue = document.createElement("strong");
  lowerValue.textContent = numberText(interval.lower_bound);
  lower.append(lowerValue);
  const dash = document.createElement("span");
  dash.className = "interval-dash";
  dash.setAttribute("aria-hidden", "true");
  const upper = document.createElement("span");
  upper.className = "interval-bound";
  upper.textContent = "UPPER BOUND";
  const upperValue = document.createElement("strong");
  upperValue.textContent = numberText(interval.upper_bound);
  upper.append(upperValue);
  bounds.append(lower, dash, upper);
  const status = document.createElement("p");
  status.className = "interval-status";
  status.textContent = `${Math.round(interval.nominal_level * 100)}% nominal · ${interval.status}`;
  container.append(bounds, status);
  disclosure.textContent = "Calibration uses a deterministic synthetic reference, not uploaded market observations. It is not evidence of live-market coverage.";
}

function showEvidence(output) {
  byId("comparable-count").textContent = `${output.comparable_count} ${output.comparable_count === 1 ? "peer" : "peers"}`;
  byId("explanation").textContent = output.explanation || "No comparable explanation was returned.";
  const summary = byId("evidence-summary");
  summary.replaceChildren();
  const chips = [
    ["Effective support", numberText(output.effective_comparable_count, 2)],
    ["Max observation age", typeof output.max_comparable_age_days === "number" ? `${output.max_comparable_age_days} days` : "—"],
  ];
  for (const [label, value] of chips) {
    const chip = document.createElement("span");
    chip.className = "evidence-chip";
    const strong = document.createElement("strong");
    strong.textContent = value;
    chip.append(document.createTextNode(`${label}: `), strong);
    summary.append(chip);
  }
  const exclusionEntries = Object.entries(output.exclusion_counts || {}).filter(([, count]) => count > 0);
  if (exclusionEntries.length) {
    const chip = document.createElement("span");
    chip.className = "evidence-chip";
    const strong = document.createElement("strong");
    strong.textContent = exclusionEntries.map(([name, count]) => `${name} ${count}`).join(" · ");
    chip.append(document.createTextNode("Excluded: "), strong);
    summary.append(chip);
  }
  const list = byId("peer-list");
  list.replaceChildren();
  const peerIds = Array.isArray(output.comparable_ids) ? output.comparable_ids : [];
  byId("peer-list-wrap").classList.toggle("hidden", peerIds.length === 0);
  for (const peerId of peerIds) {
    const item = document.createElement("li");
    item.textContent = peerId;
    list.append(item);
  }
  if (peerIds.length === 0) {
    const empty = document.createElement("span");
    empty.className = "empty-evidence";
    empty.textContent = "No compatible comparable IDs were used.";
    summary.append(empty);
  }
}

function showWarnings(output) {
  const list = byId("warning-list");
  list.replaceChildren();
  const warnings = Array.isArray(output.warnings) ? output.warnings : [];
  for (const warning of warnings) {
    const item = document.createElement("li");
    item.textContent = warning.replaceAll("_", " ");
    list.append(item);
  }
  byId("no-warnings").classList.toggle("hidden", warnings.length > 0);
}

function displayResult(output) {
  emptyState.classList.add("hidden");
  results.classList.remove("hidden");
  setStatusPill(output.status);
  byId("instrument-title").textContent = `${output.instrument_id} · ${output.valuation_date}`;
  byId("model-version").textContent = output.model_version || "Valuation engine";
  byId("clean-price").textContent = numberText(output.estimated_clean_price);
  byId("dirty-price").textContent = numberText(output.estimated_dirty_price);
  byId("accrued-interest").textContent = numberText(output.estimated_accrued_interest);
  byId("credit-spread").textContent = rateText(output.estimated_credit_spread);
  byId("liquidity-adjustment").textContent = rateText(output.estimated_liquidity_adjustment);
  showQuality(output);
  showInterval(output.prediction_interval);
  showEvidence(output);
  showWarnings(output);
  byId("raw-json").textContent = JSON.stringify(output, null, 2);
  const origin = output.input_metadata?.data_origin === "synthetic only" ? "Synthetic sample" : "User-supplied case";
  setInputStatus(`${origin} evaluated. Data quality: ${String(output.status).replaceAll("_", " ")}. Uploaded data is not saved.`, "success");
}

async function readResponse(response) {
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error("The local service returned an unreadable response.");
  }
  if (!response.ok) {
    throw new Error(payload.error || `Request failed (${response.status}).`);
  }
  return payload;
}

async function runSample() {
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
  setBusy(true, `Validating ${file.name} in memory…`);
  try {
    const bytes = await file.arrayBuffer();
    let body;
    try {
      body = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      showFailure("The selected file must use UTF-8 JSON encoding.");
      return;
    }
    try {
      JSON.parse(body);
    } catch {
      showFailure("The selected file is not valid JSON. Check its syntax and try again.");
      return;
    }
    const response = await fetch("/api/v1/valuations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      cache: "no-store",
    });
    displayResult(await readResponse(response));
  } catch (error) {
    showFailure(error instanceof SyntaxError
      ? "The selected file is not valid JSON. Check its syntax and try again."
      : error instanceof Error ? error.message : "The valuation case could not be evaluated.");
  } finally {
    setBusy(false);
    fileInput.value = "";
  }
}

sampleButton.addEventListener("click", runSample);
fileInput.addEventListener("change", () => {
  const [file] = fileInput.files || [];
  if (file) uploadCase(file);
});