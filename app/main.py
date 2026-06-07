"""FastAPI main application."""
import csv
import json
from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.models import LookupRequest, LookupResponse, ChemicalResult
from app.services.resolver import get_resolver
from app.services.pubchem import get_client
from app.services.cache import get_cache
from app.services.enrichment import get_enrichment
from app.config import MAK_FILE, WGK_FILE, ZVG_FILE, GESTIS_URL_TEMPLATE, STATIC_DIR


# Initialize FastAPI app
app = FastAPI(
    title="Betriebsanweisungs-Assistent API",
    description="Chemical data lookup for German safety instructions",
    version="0.1.0"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Load static data on startup
mak_data = {}
wgk_data = {}
zvg_data = {}


@app.on_event("startup")
async def startup_event():
    """Load static data files on startup."""
    global mak_data, wgk_data, zvg_data

    # Load MAK data
    if MAK_FILE.exists():
        with open(MAK_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            mak_data = {row['cas']: row['mak'] for row in reader}

    # Load WGK data
    if WGK_FILE.exists():
        with open(WGK_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            wgk_data = {row['cas']: row['wgk'] for row in reader}

    # Load ZVG data
    if ZVG_FILE.exists():
        with open(ZVG_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            zvg_data = {row['cas']: row['zvg'] for row in reader}

    # Cleanup stale cache entries
    cache = get_cache()
    deleted = cache.cleanup_stale()
    if deleted > 0:
        print(f"Cleaned up {deleted} stale cache entries")


@app.get("/")
async def index():
    """Serve the frontend single-page UI."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "betriebsanweisungs-assistent",
        "version": "0.1.0"
    }


@app.post("/api/lookup", response_model=LookupResponse)
async def lookup_chemicals(request: LookupRequest) -> LookupResponse:
    """
    Look up chemical data for a list of substances.

    Each substance can be:
    - A German chemical name (e.g., "Toluen")
    - A CAS number (e.g., "108-88-3")
    """
    resolver = get_resolver()
    pubchem_client = get_client()
    enrichment = get_enrichment()

    results: List[ChemicalResult] = []

    for stoff in request.stoffe:
        result = await process_substance(stoff, resolver, pubchem_client)
        results.append(result)

    # Collect all H/P codes and get German text
    all_codes = enrichment.collect_all_codes(results)
    h_p_wortlaut = enrichment.get_wortlaut(sorted(list(all_codes)))

    return LookupResponse(results=results, h_p_wortlaut=h_p_wortlaut)


async def process_substance(
    stoff: str,
    resolver,
    pubchem_client
) -> ChemicalResult:
    """Process a single substance input."""
    # Try to resolve to CAS and CID
    resolution = resolver.resolve(stoff)

    if not resolution:
        return ChemicalResult(
            eingabe=stoff,
            treffer=False,
            warnungen=["Stoff nicht gefunden"]
        )

    cas, cid = resolution

    # Fetch PubChem data
    try:
        pubchem_data = await pubchem_client.get_compound_data(cas, cid)
    except Exception as e:
        return ChemicalResult(
            eingabe=stoff,
            treffer=False,
            cas=cas,
            warnungen=[f"PubChem-Abruf fehlgeschlagen: {str(e)}"]
        )

    # Enrich with static data
    mak_value = mak_data.get(cas)
    wgk_value = wgk_data.get(cas)
    zvg_number = zvg_data.get(cas)

    gestis_url = None
    if zvg_number:
        gestis_url = GESTIS_URL_TEMPLATE.format(zvg=zvg_number)

    # Build result
    warnings = pubchem_data.get("warnings", [])

    # Get German name from resolver aliases if available
    german_name = None
    for name, cas_lookup in resolver.aliases.items():
        if cas_lookup == cas:
            german_name = name.title()
            break

    result = ChemicalResult(
        eingabe=stoff,
        treffer=True,
        cas=cas,
        name_de=german_name,
        name_iupac=pubchem_data.get("name_iupac"),
        mg=pubchem_data.get("mg"),
        sdp=pubchem_data.get("sdp"),
        smp=pubchem_data.get("smp"),
        fp=pubchem_data.get("fp"),
        ghs=pubchem_data.get("ghs", []),
        h_codes=pubchem_data.get("h_codes", []),
        p_codes=pubchem_data.get("p_codes", []),
        ld50=pubchem_data.get("ld50"),
        mak=mak_value,
        wgk=wgk_value,
        gestis_url=gestis_url,
        warnungen=warnings
    )

    return result


# Mount static assets (CSS/JS). Registered after API routes so /api/* is unaffected.
app.mount("/static", StaticFiles(directory=STATIC_DIR, html=True), name="static")


if __name__ == "__main__":
    import os
    import uvicorn

    # Bind to the port provided by the host (Render sets $PORT); default for local dev.
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
