# Implementation Plan: Phases 0-2 - Backend Foundation & PubChem Integration

## Overview
Implement the foundational backend for the Betriebsanweisungs-Assistent web app, including:
- FastAPI backend scaffold with health check
- Bundled static data files with test solvents
- PubChem name→CAS resolution with German alias fallback
- Core data retrieval (MG, Sdp/Smp/Fp, GHS, LD50)
- SQLite caching and rate limiting
- Testing with 12 reference solvents

## Phase 0: Project Scaffold

### Directory Structure
```
betriebsanweisung-app/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, /api/health, /api/lookup
│   ├── config.py            # Configuration constants
│   ├── models.py            # Pydantic models for API
│   ├── services/
│   │   ├── __init__.py
│   │   ├── pubchem.py       # PubChem API client
│   │   ├── cache.py         # SQLite cache handler
│   │   └── resolver.py      # Name→CAS resolution logic
│   └── data/                # Bundled static data
│       ├── clp_hp_phrases_de.json
│       ├── mak_trgs900.csv
│       ├── wgk_rigoletto.csv
│       ├── zvg_cas_map.csv
│       └── name_aliases_de.json
├── cache/
│   └── pubchem_cache.db     # SQLite cache (gitignored)
├── requirements.txt
├── .gitignore
├── README.md
├── CLAUDE.md                # (already exists)
└── Projektplan_Betriebsanweisung_Webapp.md  # (already exists)
```

### Dependencies (requirements.txt)
- fastapi
- uvicorn[standard]
- pubchempy
- httpx
- pydantic
- python-multipart

### Key Files
1. **app/main.py**: FastAPI app with CORS, health check endpoint
2. **app/config.py**: Rate limiting settings, cache TTL (90 days), paths
3. **.gitignore**: Exclude venv, __pycache__, cache/, .env

## Phase 1: Static Data Bundle

### 1.1 name_aliases_de.json
Seed with the 12 test solvents + common German name variants:
- Pentan → 109-66-0
- Dichlormethan → 75-09-2
- Aceton → 67-64-1
- Chloroform → 67-66-3
- Methanol → 67-56-1
- Ethanol → 64-17-5
- 2-Propanol → 67-63-0
- 1-Propanol → 71-23-8
- Heptan → 142-82-5
- Toluen → 108-88-3
- 1-Butanol → 71-36-3
- 1-Pentanol → 71-41-0

Also include common variants (Toluol/Toluen, Isopropanol/2-Propanol, etc.)

### 1.2 Placeholder Data Files
Create minimal seed files for:
- **clp_hp_phrases_de.json**: Include common codes (H225, H304, P210, P280, etc.) with German text
- **mak_trgs900.csv**: Placeholder with CAS/MAK columns (can be populated later)
- **wgk_rigoletto.csv**: Placeholder with CAS/WGK columns
- **zvg_cas_map.csv**: Placeholder with CAS/ZVG columns

Note: Focus on getting structure correct; full population can happen in Phase 3.

## Phase 2: Backend Core - PubChem Integration

### 2.1 SQLite Cache (app/services/cache.py)
- Table: `cache(cas TEXT PRIMARY KEY, payload TEXT, fetched_at INTEGER)`
- Methods:
  - `get(cas)` → returns cached JSON if fresh (< 90 days)
  - `set(cas, payload)` → stores with current timestamp
  - Auto-cleanup of stale entries

### 2.2 Name Resolution (app/services/resolver.py)
Resolution priority:
1. If input looks like CAS (format: `\d+-\d+-\d`), use directly
2. Try PubChem compound lookup with exact name
3. Fall back to `name_aliases_de.json`
4. If resolved via PubChem, persist new mapping to aliases file

Methods:
- `resolve_name(input_str)` → returns CAS or None
- `get_pubchem_cid(cas_or_name)` → returns CID

### 2.3 PubChem Client (app/services/pubchem.py)
Rate limiting: asyncio.Semaphore(5) + 0.2s sleep between requests

Methods:
- `get_compound_data(cas)` → fetches from cache or PubChem
  - Molecular weight (via pubchempy)
  - CAS number, IUPAC name
- `get_pug_view_data(cid)` → fetch via httpx:
  - Experimental properties (Boiling Point, Melting Point, Flash Point)
  - GHS Classification (pictograms, H-codes, P-codes)
  - Toxicity (LD50 values)

Parsing:
- Extract free-text Sdp/Smp/Fp; use regex for units (°C, °F, K)
- Flag unparseable values with warning
- GHS: extract pictogram codes (GHS02, GHS07) and H/P codes
- LD50: prefer oral rat, flag if only dermal/inhalativ available

### 2.4 API Endpoint (app/main.py)
**POST /api/lookup**
- Input: `{"stoffe": ["Toluen", "67-56-1", ...]}`
- Output:
```json
{
  "results": [
    {
      "eingabe": "Toluen",
      "treffer": true,
      "cas": "108-88-3",
      "name_de": "Toluol",
      "name_iupac": "toluene",
      "mg": "92.14",
      "sdp": "111 °C",
      "smp": "-95 °C",
      "fp": "4 °C",
      "ghs": ["GHS02", "GHS07", "GHS08"],
      "h_codes": ["H225", "H304", "H315", "H336", "H361d", "H373"],
      "p_codes": ["P210", "P261", "P280", "P301+P310", "P331"],
      "ld50": "5000 mg/kg (oral, rat)",
      "warnungen": ["Fp aus Freitext geparst – bitte prüfen"]
    }
  ]
}
```

Error handling:
- Not found → `"treffer": false, "warnungen": ["Stoff nicht gefunden"]`
- Partial data → return what's available + warnings
- Rate limit hit → 429 with retry-after

## Implementation Steps

### Step 1: Scaffold (Phase 0)
1. Create directory structure
2. Write requirements.txt
3. Create .gitignore
4. Initialize app/main.py with FastAPI + /api/health
5. Create app/config.py with constants
6. Create empty __init__.py files

### Step 2: Static Data (Phase 1)
1. Create app/data/ directory
2. Write name_aliases_de.json with 12 test solvents
3. Create placeholder CSV/JSON files for CLP, MAK, WGK, ZVG
4. Add data loading utilities in app/services/data_loader.py

### Step 3: Cache (Phase 2.1)
1. Implement app/services/cache.py
2. Initialize cache DB on startup
3. Add cleanup task for stale entries

### Step 4: Name Resolution (Phase 2.2)
1. Implement app/services/resolver.py
2. CAS format detection
3. Alias lookup
4. PubChem name resolution
5. Alias learning (persist new mappings)

### Step 5: PubChem Client (Phase 2.3)
1. Implement rate limiting with semaphore
2. Basic compound data via pubchempy
3. PUG-View calls via httpx (GHS, properties, toxicity)
4. Free-text parsers for Sdp/Smp/Fp/LD50
5. Warning flag generation

### Step 6: API Integration (Phase 2.4)
1. Define Pydantic models in app/models.py
2. Implement /api/lookup endpoint
3. Connect resolver → PubChem → cache
4. Error handling and validation
5. CORS configuration for frontend

### Step 7: Testing
1. Test /api/health
2. Test each of 12 solvents individually via /api/lookup
3. Verify cache hits on repeat queries
4. Verify rate limiting doesn't cause errors
5. Check warning flags on problematic data

## Success Criteria

- [ ] FastAPI server runs with `uvicorn app.main:app --reload`
- [ ] GET /api/health returns 200 OK
- [ ] All 12 test solvents resolve via German name
- [ ] POST /api/lookup returns structured data with MG, Sdp/Smp/Fp, GHS, H/P codes, LD50
- [ ] Cache reduces repeat queries to PubChem
- [ ] Warnings appear for unparseable free-text fields
- [ ] Rate limiting prevents PubChem quota violations
- [ ] No external API keys needed

## Risk Mitigation

1. **German names not resolving**: Alias table covers test cases; resolver tries multiple strategies
2. **Free-text parsing fails**: Return raw text + warning instead of failing
3. **Rate limiting**: Semaphore + sleep; cache dramatically reduces live queries
4. **PubChem data differs from EU classification**: Mark source as "PubChem (bitte mit GESTIS prüfen)"

## Next Phases (Out of Scope)

- Phase 3: Enrich with H/P Wortlaut, MAK, WGK, GESTIS links (requires full static data)
- Phase 4: Frontend UI
- Phase 5: Deployment to Render
- Phase 6: Polish and error handling
