# Betriebsanweisungs-Assistent

Web-App zur Unterstützung beim Ausfüllen der "Versuchsbezogenen Betriebsanweisung nach § 14 GefStoffV".

## Setup

1. Python 3.11+ installieren
2. Dependencies installieren:

```bash
pip install -r requirements.txt
```

## Starten

```bash
uvicorn app.main:app --reload
```

Der Server läuft dann auf `http://localhost:8000`

## API Endpoints

### Health Check
```
GET /api/health
```

### Chemical Lookup
```
POST /api/lookup
Content-Type: application/json

{
  "stoffe": ["Toluen", "67-56-1", "Aceton"]
}
```

## Testfälle

Die folgenden 12 Solventien sind als Test-Set vorgesehen:
- Pentan
- Dichlormethan
- Aceton
- Chloroform
- Methanol
- Ethanol
- 2-Propanol
- 1-Propanol
- Heptan
- Toluen
- 1-Butanol
- 1-Pentanol

## Implementierte Phasen

- ✅ Phase 0: Projekt-Scaffold
- ✅ Phase 1: Datenpaket (Alias-Tabelle + Placeholder-Dateien)
- ✅ Phase 2: Backend-Kern (PubChem-Integration, Cache, Rate Limiting)

## Noch offen

- Phase 3: H/P-Wortlaut, vollständige MAK/WGK-Daten, GESTIS-Links
- Phase 4: Frontend-UI
- Phase 5: Deployment
- Phase 6: Fehlerbehandlung & Politur
