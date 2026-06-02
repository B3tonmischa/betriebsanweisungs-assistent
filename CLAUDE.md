# CLAUDE.md — Betriebsanweisungs-Assistent (Web-App)

Always-loaded context for this project. The full plan is in
`Projektplan_Betriebsanweisung_Webapp.md` — read it before implementing a phase.

## What this is
A web app for chemistry students. They enter a list of chemicals (German name or CAS);
the app returns the data needed for the "Versuchsbezogene Betriebsanweisung nach § 14
GefStoffV" in German, copy-paste-ready, to fill into `Musterbetriebsanweisung.docx`.

## Non-negotiable rule
This is an **Ausfüllhilfe, not an authoritative/legal source.** Every value must be
verifiable against the Sicherheitsdatenblatt / GESTIS, and the assistant's sign-off stays
in the human loop. Never present uncertain data as confirmed — flag it (see Risks).

## Architecture
Browser (static HTML/JS, German UI) → FastAPI backend → PubChem (live) + bundled static
tables. No external DB; only a local SQLite cache + bundled JSON/CSV files.

## Tech stack
Python 3.11+, FastAPI, uvicorn, `pubchempy`, `httpx` (PUG-View), SQLite (stdlib).
Frontend: plain HTML/CSS/JS (`fetch`), optional `htmx`. No build step. Output in German.

## Where each form field comes from
- **PubChem (free, no API key):** MG, Sdp./Smp./Fp., GHS pictograms, H/P **codes**, LD50.
- **Bundled CLP table:** the German *Wortlaut* of H/EUH/P codes. This is a lookup, NOT a
  translation — official text from CLP Annex III/IV.
- **Bundled lists:** MAK (TRGS 900), WGK (UBA Rigoletto).
- **GESTIS:** verification deep-link only (via ZVG number). **Never scrape or bulk-query
  GESTIS or ECHA — their terms forbid it.**
- **Student fills themselves:** Ansatz, Mol, Präparat, Stoffmenge, Gefahren f. Mensch/Umwelt,
  Schutzmaßnahmen, Verhalten im Gefahrenfall, Entsorgung.

## Bundled static data files
`clp_hp_phrases_de.json`, `mak_trgs900.csv`, `wgk_rigoletto.csv`, `zvg_cas_map.csv`,
`name_aliases_de.json` (seed with the 12 test solvents).

## PubChem usage rules
No API key. Stay under 5 req/s and 400 req/min (limit is shared across all users via the
server IP) — throttle with a semaphore/sleep and cache results in SQLite (TTL ~90 days).

## Known risks → required handling
1. Sdp/Smp/Fp/LD50 are **free text** in PubChem (PUG-View), not clean numbers. Parse what
   you can; on doubt, output the raw text + a "bitte prüfen" warning. Do not guess.
2. PubChem GHS data is aggregated and may differ from the EU-harmonised classification.
   Mark the source; offer the GESTIS link.
3. German names often don't resolve in PubChem ("Toluen", "Dichlormethan"). Resolution
   order: exact name → `name_aliases_de.json` → CAS. Persist confirmed pairs back to the alias file.
4. Missing MAK/WGK → output "nicht gefunden – bitte prüfen", never an empty field.

## Test set (from the example PDF; expected values known)
Pentan, Dichlormethan, Aceton, Chloroform, Methanol, Ethanol, 2-Propanol, 1-Propanol,
Heptan, Toluen, 1-Butanol, 1-Pentanol.

## Dev conventions
- Build in the phases defined in the Projektplan (0→6); confirm the plan before large edits.
- Keep secrets out of the repo (none needed for PubChem).
- Run locally: `uvicorn app.main:app --reload`, then test against the solvent set above.
