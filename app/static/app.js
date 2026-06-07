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
const wortlautCount = $("wortlaut-count");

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
    copyRich(buildTableHTML(buildRowHTML(r)), rowToTSV(r), e.target);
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

  const n = codes.length;
  const rows = Math.ceil(n / 2);
  const satzWort = n === 1 ? "H-/P-Satz" : "H-/P-Sätze";
  const zeileWort = rows === 1 ? "Zeile" : "Zeilen";
  wortlautCount.textContent =
    `${n} ${satzWort} – im Word-Dokument ${rows} ${zeileWort} (2 Spalten) im Wortlaut-Bereich anlegen.`;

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

// Build a <td> from an array of plain-text lines (escaped, joined with <br>).
function cellHTML(lines) {
  const html = (lines || [])
    .filter((l) => l != null && String(l).trim() !== "")
    .map((l) => esc(l))
    .join("<br>");
  return `<td>${html}</td>`;
}

// One <tr> with 8 <td> in the column order of the Word template, so that
// pasting (as text/html) spreads the values across the associated table cells.
function buildRowHTML(r) {
  const split = (s) => (s ? String(s).split("\n") : []);
  const name = value(r.name_de) || value(r.eingabe) || "";
  const stoffLines = [name];
  if (value(r.cas)) stoffLines.push("CAS " + r.cas);

  const mlwLines = makLd50WgkParts(r).map(
    (p) => `${p.label}: ${p.val || (p.flagIfMissing ? NOT_FOUND : "n. v.")}`
  );

  return (
    "<tr>" +
    cellHTML(stoffLines) +              // 1 eingesetzte Stoffe und Produkt(e)
    cellHTML([value(r.mg)]) +           // 2 MG
    cellHTML(split(tempCombined(r))) +  // 3 Sdp. / Smp.
    cellHTML([value(r.fp)]) +           // 4 Fp
    cellHTML([ghsDisplay(r)]) +         // 5 Gefahrensymbol / Bezeichnung
    cellHTML([hpCodesDisplay(r)]) +     // 6 Nummern der H/P-Sätze
    cellHTML(mlwLines) +                // 7 MAK, LD50, WGK (combined cell)
    "<td></td>" +                       // 8 Stoffmenge (student fills)
    "</tr>"
  );
}

// Wrap one or more <tr> in a bordered table (border survives the paste so the
// Word cell gridlines stay recognisable).
function buildTableHTML(trs) {
  return `<table border="1" cellspacing="0"><tbody>${trs}</tbody></table>`;
}

// Combined code+text per cell, laid out across the template's 2 columns
// (left → right → next row). Each Word row holds two H/P sentences.
function wortlautEntries() {
  return Array.from(wortlautList.querySelectorAll("dt")).map(
    (dt) => `${dt.textContent} ${dt.nextElementSibling.textContent}`
  );
}

function buildWortlautHTML() {
  const entries = wortlautEntries();
  let rows = "";
  for (let i = 0; i < entries.length; i += 2) {
    rows += "<tr>" + cellHTML([entries[i]]) + cellHTML([entries[i + 1]]) + "</tr>";
  }
  return buildTableHTML(rows);
}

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
  const entries = wortlautEntries();
  const lines = [];
  for (let i = 0; i < entries.length; i += 2) {
    lines.push(entries[i + 1] != null ? `${entries[i]}\t${entries[i + 1]}` : entries[i]);
  }
  return lines.join("\n");
}

function flashCopied(btn) {
  if (!btn) return;
  const original = btn.textContent;
  btn.textContent = "✓ kopiert";
  btn.classList.add("copied");
  setTimeout(() => {
    btn.textContent = original;
    btn.classList.remove("copied");
  }, 1500);
}

// Copy rich content: an HTML table (so Word spreads values across cells) plus a
// plain-text TSV alternative. Falls back to selecting an off-screen node and
// execCommand("copy") on older / non-secure contexts (still carries the HTML).
async function copyRich(html, plainText, btn) {
  if (!html && !plainText) return;
  try {
    if (navigator.clipboard && window.ClipboardItem) {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/html": new Blob([html], { type: "text/html" }),
          "text/plain": new Blob([plainText], { type: "text/plain" }),
        }),
      ]);
    } else {
      throw new Error("ClipboardItem unsupported");
    }
  } catch (e) {
    // Fallback: select an off-screen element and copy the current selection.
    const holder = document.createElement("div");
    holder.innerHTML = html;
    holder.setAttribute("contenteditable", "true");
    holder.style.position = "fixed";
    holder.style.left = "-9999px";
    holder.style.top = "0";
    document.body.appendChild(holder);
    const sel = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(holder);
    sel.removeAllRanges();
    sel.addRange(range);
    try { document.execCommand("copy"); } catch (_) { /* ignore */ }
    sel.removeAllRanges();
    document.body.removeChild(holder);
  }
  flashCopied(btn);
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

$("copy-table-btn").addEventListener("click", (e) => {
  const trs = lastResults.filter((r) => r.treffer).map(buildRowHTML).join("");
  copyRich(buildTableHTML(trs), tableToTSV(), e.target);
});
$("copy-wortlaut-btn").addEventListener("click", (e) =>
  copyRich(buildWortlautHTML(), wortlautToText(), e.target)
);

// Ctrl/Cmd+Enter submits from the textarea.
input.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    runLookup();
  }
});
