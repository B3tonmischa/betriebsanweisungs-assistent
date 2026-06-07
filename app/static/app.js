"use strict";

// --- Constants -------------------------------------------------------------

const TEST_SOLVENTS = [
  "Pentan", "Dichlormethan", "Aceton", "Chloroform", "Methanol", "Ethanol",
  "2-Propanol", "1-Propanol", "Heptan", "Toluen", "1-Butanol", "1-Pentanol",
];

// German names of the GHS pictograms, for display when PubChem supplies codes.
const GHS_NAMES = {
  GHS01: "Explodierende Bombe",
  GHS02: "Flamme",
  GHS03: "Flamme über Kreis",
  GHS04: "Gasflasche",
  GHS05: "Ätzwirkung",
  GHS06: "Totenkopf",
  GHS07: "Ausrufezeichen",
  GHS08: "Gesundheitsgefahr",
  GHS09: "Umwelt",
};

const NOT_FOUND = "nicht gefunden – bitte prüfen";

// --- Elements --------------------------------------------------------------

const $ = (id) => document.getElementById(id);
const input = $("stoffe-input");
const statusEl = $("status");
const resultsSection = $("results-section");
const resultsBody = $("results-body");
const wortlautSection = $("wortlaut-section");
const wortlautList = $("wortlaut-list");

// Holds the last response so copy-actions can rebuild text.
let lastResults = [];

// --- Helpers ---------------------------------------------------------------

function parseInput(raw) {
  return raw
    .split(/[\n,;]+/)
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function setStatus(kind, html) {
  if (!kind) {
    statusEl.hidden = true;
    statusEl.className = "status";
    statusEl.innerHTML = "";
    return;
  }
  statusEl.hidden = false;
  statusEl.className = "status " + kind;
  statusEl.innerHTML = html;
}

function esc(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function value(v) {
  return v != null && String(v).trim() !== "" ? String(v).trim() : null;
}

// Combined "Sdp. / Smp." display value.
function tempCombined(r) {
  const parts = [];
  if (value(r.sdp)) parts.push("Sdp.: " + r.sdp);
  if (value(r.smp)) parts.push("Smp.: " + r.smp);
  return parts.length ? parts.join("\n") : null;
}

// Combined "MAK, LD50, WGK" — null MAK/WGK become the explicit "bitte prüfen" flag.
function makLd50WgkParts(r) {
  return [
    { label: "MAK", val: value(r.mak), flagIfMissing: true },
    { label: "LD50", val: value(r.ld50), flagIfMissing: false },
    { label: "WGK", val: value(r.wgk), flagIfMissing: true },
  ];
}

function ghsDisplay(r) {
  const codes = Array.isArray(r.ghs) ? r.ghs.filter(Boolean) : [];
  if (!codes.length) return null;
  return codes
    .map((c) => (GHS_NAMES[c] ? `${c} (${GHS_NAMES[c]})` : c))
    .join(", ");
}

function hpCodesDisplay(r) {
  const codes = [...(r.h_codes || []), ...(r.p_codes || [])];
  return codes.length ? codes.join(", ") : null;
}

// --- Rendering -------------------------------------------------------------

function renderRow(r) {
  const tr = document.createElement("tr");

  if (!r.treffer) {
    tr.className = "not-found";
    const warn = (r.warnungen && r.warnungen.join(" ")) || "Stoff nicht gefunden";
    tr.innerHTML = `
      <td class="stoff-name">${esc(r.eingabe)}</td>
      <td colspan="7" class="flag">${esc(warn)} – bitte manuell ergänzen.</td>
      <td></td>`;
    return tr;
  }

  // Stoff cell: German name (fallback to input), CAS, IUPAC, GESTIS link.
  const name = value(r.name_de) || value(r.eingabe);
  let stoffHtml = `<div class="stoff-name">${esc(name)}</div><div class="stoff-meta">`;
  if (value(r.cas)) stoffHtml += `CAS: ${esc(r.cas)}<br>`;
  if (value(r.name_iupac)) stoffHtml += `${esc(r.name_iupac)}<br>`;
  if (value(r.gestis_url)) {
    stoffHtml += `<a href="${esc(r.gestis_url)}" target="_blank" rel="noopener">GESTIS prüfen ↗</a>`;
  }
  stoffHtml += `</div>`;

  // MAK/LD50/WGK cell
  const mlw = makLd50WgkParts(r)
    .map((p) => {
      if (p.val) return `${p.label}: ${esc(p.val)}`;
      const cls = p.flagIfMissing ? "flag" : "muted";
      return `<span class="${cls}">${p.label}: ${NOT_FOUND}</span>`;
    })
    .join("<br>");

  const temp = tempCombined(r);
  const ghs = ghsDisplay(r);
  const hp = hpCodesDisplay(r);

  const cell = (v, cls) =>
    v ? `<td class="${cls || ""}">${esc(v).replace(/\n/g, "<br>")}</td>`
      : `<td class="cell-empty">—</td>`;

  tr.innerHTML =
    `<td>${stoffHtml}</td>` +
    cell(value(r.mg)) +
    cell(temp) +
    cell(value(r.fp)) +
    cell(ghs) +
    (hp ? `<td class="codes">${esc(hp)}</td>` : `<td class="cell-empty">—</td>`) +
    `<td>${mlw}</td>` +
    `<td class="stoffmenge-cell" title="Vom Studierenden auszufüllen"></td>` +
    `<td><button type="button" class="copy-btn secondary" data-cas="${esc(r.cas || "")}">Zeile kopieren</button></td>`;

  // Per-row warnings (e.g. temperatures parsed from free text).
  if (r.warnungen && r.warnungen.length) {
    const stoffCell = tr.querySelector("td");
    const badge = document.createElement("div");
    badge.className = "warn-badge";
    badge.textContent = r.warnungen.join(" · ");
    stoffCell.appendChild(badge);
  }

  // Wire up the copy button for this row.
  tr.querySelector(".copy-btn").addEventListener("click", (e) => {
    copyText(rowToTSV(r), e.target);
  });

  return tr;
}

function renderResults(data) {
  lastResults = data.results || [];
  resultsBody.innerHTML = "";

  if (!lastResults.length) {
    resultsSection.hidden = true;
    wortlautSection.hidden = true;
    return;
  }

  lastResults.forEach((r) => resultsBody.appendChild(renderRow(r)));
  resultsSection.hidden = false;

  renderWortlaut(data.h_p_wortlaut || {});
}

function sortCodeKey(code) {
  let group = 3;
  if (code.startsWith("EUH")) group = 1;
  else if (code.startsWith("H")) group = 0;
  else if (code.startsWith("P")) group = 2;
  const num = parseInt((code.match(/\d+/) || ["0"])[0], 10);
  return [group, num, code];
}

function renderWortlaut(wortlaut) {
  const codes = Object.keys(wortlaut);
  if (!codes.length) {
    wortlautSection.hidden = true;
    return;
  }
  codes.sort((a, b) => {
    const ka = sortCodeKey(a), kb = sortCodeKey(b);
    return ka[0] - kb[0] || ka[1] - kb[1] || ka[2].localeCompare(kb[2]);
  });

  wortlautList.innerHTML = "";
  codes.forEach((code) => {
    const text = wortlaut[code];
    const missing = /nicht verfügbar/i.test(text);
    const dt = document.createElement("dt");
    dt.textContent = code;
    const dd = document.createElement("dd");
    dd.textContent = text;
    if (missing) dd.className = "missing";
    wortlautList.appendChild(dt);
    wortlautList.appendChild(dd);
  });
  wortlautSection.hidden = false;
}

// --- Copy (clipboard) ------------------------------------------------------

// One tab-separated row in the column order of the Word template (8 cells;
// the last "Stoffmenge" cell is left empty for the student). Newlines within a
// field are collapsed to "; " so the row pastes into a single table row.
function rowToTSV(r) {
  const oneLine = (s) => (s ? String(s).replace(/\s*\n\s*/g, "; ") : "");
  const name = value(r.name_de) || value(r.eingabe) || "";
  const stoff = value(r.cas) ? `${name} (CAS ${r.cas})` : name;

  const mlw = makLd50WgkParts(r)
    .map((p) => `${p.label}: ${p.val || (p.flagIfMissing ? NOT_FOUND : "n. v.")}`)
    .join("; ");

  const fields = [
    stoff,
    value(r.mg) || "",
    oneLine(tempCombined(r)),
    value(r.fp) || "",
    ghsDisplay(r) || "",
    hpCodesDisplay(r) || "",
    mlw,
    "", // Stoffmenge — student fills
  ];
  return fields.join("\t");
}

function tableToTSV() {
  return lastResults
    .filter((r) => r.treffer)
    .map(rowToTSV)
    .join("\n");
}

function wortlautToText() {
  return Array.from(wortlautList.querySelectorAll("dt"))
    .map((dt) => `${dt.textContent}: ${dt.nextElementSibling.textContent}`)
    .join("\n");
}

async function copyText(text, btn) {
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
  } catch (e) {
    // Fallback for non-secure contexts / older browsers.
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) { /* ignore */ }
    document.body.removeChild(ta);
  }
  if (btn) {
    const original = btn.textContent;
    btn.textContent = "✓ kopiert";
    btn.classList.add("copied");
    setTimeout(() => {
      btn.textContent = original;
      btn.classList.remove("copied");
    }, 1500);
  }
}

// --- Lookup ----------------------------------------------------------------

async function runLookup() {
  const stoffe = parseInput(input.value);
  if (!stoffe.length) {
    setStatus("error", "Bitte mindestens einen Stoff (Name oder CAS-Nummer) eingeben.");
    return;
  }

  $("lookup-btn").disabled = true;
  setStatus("loading", `<span class="spinner"></span>Daten werden abgerufen … (${stoffe.length} Stoff(e))`);
  resultsSection.hidden = true;
  wortlautSection.hidden = true;

  try {
    const resp = await fetch("/api/lookup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stoffe }),
    });
    if (!resp.ok) {
      throw new Error(`Server antwortete mit HTTP ${resp.status}`);
    }
    const data = await resp.json();
    renderResults(data);

    const found = (data.results || []).filter((r) => r.treffer).length;
    const total = (data.results || []).length;
    setStatus(
      found === total ? null : "error",
      found === total ? "" : `${found} von ${total} Stoffen gefunden. Nicht gefundene Stoffe sind rot markiert.`
    );
  } catch (err) {
    setStatus("error", `Fehler beim Abruf: ${esc(err.message)}. Läuft der Server? Bitte erneut versuchen.`);
  } finally {
    $("lookup-btn").disabled = false;
  }
}

// --- Wiring ----------------------------------------------------------------

$("lookup-btn").addEventListener("click", runLookup);

$("testset-btn").addEventListener("click", () => {
  input.value = TEST_SOLVENTS.join("\n");
  input.focus();
});

$("clear-btn").addEventListener("click", () => {
  input.value = "";
  lastResults = [];
  resultsSection.hidden = true;
  wortlautSection.hidden = true;
  setStatus(null);
  input.focus();
});

$("copy-table-btn").addEventListener("click", (e) => copyText(tableToTSV(), e.target));
$("copy-wortlaut-btn").addEventListener("click", (e) => copyText(wortlautToText(), e.target));

// Ctrl/Cmd+Enter submits from the textarea.
input.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    runLookup();
  }
});
