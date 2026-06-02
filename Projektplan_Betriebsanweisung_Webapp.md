# Projektplan — Betriebsanweisungs-Assistent (Web-App)

**Zweck:** Studierende geben eine Liste von Chemikalien ein; das Tool liefert die für die
"Versuchsbezogene Betriebsanweisung nach § 14 GefStoffV" benötigten Stoffdaten in
deutscher, kopierfertiger Form. Die Studierenden fügen die Daten in die Word-Vorlage
(`Musterbetriebsanweisung.docx`) ein und ergänzen die eigenen Angaben selbst.

> Das Tool ist eine **Ausfüllhilfe, keine rechtsverbindliche Quelle.** Jede Angabe ist
> gegen das Sicherheitsdatenblatt / GESTIS zu prüfen; die Freigabe erfolgt wie bisher
> durch die/den Assistent:in.

---

## 1. Welche Daten kommen woher

Die Tabellenspalten der Vorlage zerfallen in drei Gruppen:

### Gruppe 1 — sprachunabhängig (direkt aus PubChem)
| Spalte | Quelle | Hinweis |
|---|---|---|
| MG (Molekulargewicht) | PubChem `MolecularWeight` | unproblematisch |
| Sdp. / Smp. / Fp. | PubChem PUG-View "Experimental Properties" | Freitext, muss geparst werden (Risiko, s. §6) |
| Gefahrensymbol (GHS02 …) | PubChem PUG-View "GHS Classification" | EU-harmonisierte Einstufung bevorzugen |
| H-/P-Nummern (H225, P210 …) | PubChem PUG-View "GHS Classification" | nur Codes, Text folgt aus Gruppe 2 |
| LD50 | PubChem PUG-View "Toxicity" | Freitext, Auswahl oral/dermal/inhalativ |

PubChem ist kostenlos, ohne API-Key, Limit: max. 5 Anfragen/Sek., 400/Min.

### Gruppe 2 — standardisierter deutscher Text (mitgelieferte statische Tabelle)
"Wortlaut der wesentlichen H- und P-Sätze" ist **kein Übersetzungsproblem**, sondern
ein Nachschlagevorgang: Der amtliche deutsche Wortlaut jedes Codes steht in Anhang III/IV
der CLP-Verordnung (EG) Nr. 1272/2008 und ist frei veröffentlicht (BAuA).
→ Als statische Datei `clp_hp_phrases_de.json` mitliefern (Code → deutscher Wortlaut).

### Gruppe 3 — deutschlandspezifische Werte (mitgelieferte Listen)
| Spalte | Quelle | Form |
|---|---|---|
| MAK | TRGS 900 / DFG-MAK-Liste | `mak_trgs900.csv` (CAS → Wert), in App gebündelt |
| WGK | UBA-Datenbank Rigoletto / Bundesanzeiger | `wgk_rigoletto.csv` (CAS → WGK), gebündelt |

GESTIS hat zwar alle Daten in einem, verbietet aber jede programmatische/Massen-Nutzung.
→ GESTIS nur als **Verifizierungs-Deeplink** je Stoff einbinden (über ZVG-Nummer).

### Vom Studierenden selbst (nicht vom Tool)
Ansatz, Mol, Name des Präparats, benötigte Stoffmenge, Gefahren für Mensch/Umwelt,
Schutzmaßnahmen, Verhalten im Gefahrenfall, Entsorgung.

---

## 2. Architektur

```
Browser (statisches HTML/JS, UI auf Deutsch)
        │  POST /api/lookup  {stoffe: ["Toluen", "67-56-1", ...]}
        ▼
FastAPI-Backend (Python)
   1. Namensauflösung  (Name/CAS → PubChem-CID)
   2. PubChem-Abfrage  (MG, Sdp/Smp/Fp, GHS, LD50)  + Cache
   3. Anreicherung     (H/P-Wortlaut, MAK, WGK, GESTIS-Link)  aus gebündelten Tabellen
        ▼
   JSON-Antwort: pro Stoff eine fertige Tabellenzeile + gesammelter H/P-Wortlaut
```

Keine externe Datenbank nötig: nur PubChem live + ein lokaler SQLite-Cache + die
gebündelten statischen Tabellen.

---

## 3. Tech-Stack

- **Backend:** Python 3.11+, FastAPI, uvicorn, `pubchempy`, `httpx` (PUG-View-Calls), SQLite (stdlib)
- **Frontend:** reines HTML/CSS/JavaScript (`fetch`), optional `htmx` — kein Build-Step
- **Daten (gebündelt):** JSON/CSV-Dateien im Repo
- **Hosting:** Render (Free-Tier zum Start; ~7 €/Monat für "always-on" ohne Cold-Start)
- **Kosten:** Software 0 € (alles Open-Source/MIT); APIs 0 €; optional Domain ~10–15 €/Jahr

---

## 4. Gebündelte statische Daten (das "Mini-Datenbank"-Paket)

| Datei | Inhalt | Quelle | Pflege |
|---|---|---|---|
| `clp_hp_phrases_de.json` | H/EUH/P-Code → deutscher Wortlaut | CLP Anhang III/IV (BAuA) | bei neuer ATP |
| `mak_trgs900.csv` | CAS → MAK | TRGS 900 | jährlich |
| `wgk_rigoletto.csv` | CAS → WGK | UBA Rigoletto / Bundesanzeiger | jährlich |
| `zvg_cas_map.csv` | CAS → ZVG-Nr. (für GESTIS-Link) | IFA-Tabelle (XLSX) | selten |
| `name_aliases_de.json` | dt. Name → CAS (Seed: Praktikumssolventien) | manuell, wächst durch Nutzung | laufend |

---

## 5. Daten-Modell / API

**`POST /api/lookup`** → Eingabe: Liste aus Namen und/oder CAS-Nummern.
Antwort pro Stoff:
```json
{
  "eingabe": "Toluen",
  "treffer": true,
  "cas": "108-88-3",
  "name_de": "Toluol",
  "mg": "92.14",
  "sdp": "111 °C", "smp": "-95 °C", "fp": "4 °C",
  "ghs": ["GHS02","GHS07","GHS08"],
  "h_codes": ["H225","H304", "..."],
  "p_codes": ["P210","P280", "..."],
  "mak": "...", "ld50": "...", "wgk": "WGK 3",
  "gestis_url": "https://gestis.dguv.de/data?name=...",
  "warnungen": ["Fp aus Freitext geparst – bitte prüfen"]
}
```
Plus ein zusammengeführter Block "Wortlaut der H-/P-Sätze" über alle Stoffe (dedupliziert).

**Cache:** SQLite `cache(cas TEXT PRIMARY KEY, payload JSON, fetched_at)`, TTL ~90 Tage.
**Rate-Limit-Schutz:** Semaphore/Sleep, damit Server-IP unter 5 req/s bleibt
(das Limit gilt für alle Studierenden gemeinsam, da eine gemeinsame Server-IP).

---

## 6. Bekannte Risiken & Umgang damit

1. **Sdp/Smp/Fp/LD50 sind in PubChem Freitext**, kein sauberes Zahlenfeld. Parser schreiben,
   bei Unsicherheit Rohtext + Warnung ausgeben statt zu raten.
2. **GHS-Einstufung in PubChem ist aggregiert** und kann von der EU-harmonisierten
   Einstufung abweichen. Quelle kennzeichnen, GESTIS-Link zur Prüfung anbieten.
3. **Deutsche Namen lösen in PubChem oft nicht auf** ("Toluen", "Dichlormethan").
   Reihenfolge: exakter Name → Alias-Tabelle → CAS. Bestätigte Paare in `name_aliases_de.json` lernen.
4. **MAK/WGK haben Lücken.** Fehlt ein Wert, klar "nicht gefunden – bitte prüfen" ausgeben,
   nicht leer lassen.

---

## 7. Umsetzung in Phasen

- **Phase 0 — Setup:** Repo, venv, Abhängigkeiten, FastAPI-Skelett, `/api/health`.
- **Phase 1 — Datenpaket:** die fünf gebündelten Tabellen aus §4 zusammenstellen
  (teils manuell). Seed `name_aliases_de.json` mit den 12 Testsolventien.
- **Phase 2 — Backend-Kern:** Namensauflösung + PubChem-Abruf (MG/GHS/Sdp/Smp/Fp/LD50) + Cache.
- **Phase 3 — Anreicherung:** H/P-Wortlaut, MAK, WGK, GESTIS-Link einsetzen.
- **Phase 4 — Frontend:** Eingabeliste, Ergebnistabelle (Spalten = Vorlage), Kopier-Buttons,
  H/P-Wortlaut-Block, deutsche Oberfläche, Disclaimer.
- **Phase 5 — Deploy & Test:** Render-Deploy, Test mit den 12 Solventien unten.
- **Phase 6 — Politur:** Fehlerbehandlung, Warn-Flags, "nicht gefunden"-Zustände.

**Optionale Erweiterung (später):** direkt eine ausgefüllte `.docx` aus der Vorlage erzeugen
(statt nur Copy-Paste). Vorlage und docx-Werkzeuge liegen vor.

---

## 8. Testfälle (aus der Beispiel-PDF)

Pentan, Dichlormethan, Aceton, Chloroform, Methanol, Ethanol, 2-Propanol, 1-Propanol,
Heptan, Toluen, 1-Butanol, 1-Pentanol.
Erwartete Werte sind durch die ausgefüllte Beispiel-Betriebsanweisung bekannt und dienen
als Soll-Vergleich.

---

## 9. Offene Entscheidungen

- Hosting: Render Free (Cold-Start ~30–60 s) **oder** ~7 €/Monat always-on? — Empfehlung: Free zum Start.
- Erweiterung "fertige .docx erzeugen": jetzt einplanen oder erst nach MVP? — Empfehlung: nach MVP.
