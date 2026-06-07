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

**Response includes:**
- Individual chemical data (CAS, names, properties, H/P codes, LD50)
- `h_p_wortlaut`: Deduplicated German text for all H/P codes across all chemicals
  ```json
  {
    "results": [...],
    "h_p_wortlaut": {
      "H225": "Flüssigkeit und Dampf leicht entzündbar.",
      "H351": "Kann vermutlich Krebs erzeugen.",
      "P210": "Von Hitze, heißen Oberflächen, Funken, offenen Flammen sowie anderen Zündquellenarten fernhalten. Nicht rauchen.",
      ...
    }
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
- ✅ Phase 3: Datenanreicherung (GHS-Extraktion, LD50, CLP-Datenbank, H/P-Wortlaut) **← 100% Complete**

### Phase 3 Features (Fully Working)
- **GHS H-Codes**: Automatische Extraktion aus PubChem (1-3 Codes pro Stoff)
- **GHS P-Codes**: Automatische Extraktion (24-36 Codes pro Stoff)
- **LD50-Werte**: Toxizitätsdaten (oral, Ratte) für 83% der Testsolventen
- **CLP-Datenbank**: 237 deutsche H/EUH/P-Phrasen
- **Temperaturkonvertierung**: Automatisch Celsius + Fahrenheit (z.B. "64.6 °C (148.3 °F)")
- **h_p_wortlaut**: Deduplizierte deutsche Volltexte für alle H/P-Codes im Response

## Noch offen

- Phase 4: Frontend-UI (HTML/CSS/JS)
- Phase 5: Deployment (Render)
- Phase 6: Fehlerbehandlung & Politur
