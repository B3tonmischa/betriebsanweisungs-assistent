"""Configuration constants for the application."""
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "app" / "data"
STATIC_DIR = BASE_DIR / "app" / "static"
CACHE_DIR = BASE_DIR / "cache"

# Cache settings
CACHE_DB_PATH = CACHE_DIR / "pubchem_cache.db"
CACHE_TTL_DAYS = 90

# PubChem rate limiting
# PubChem limit: 5 requests/second, 400 requests/minute
# Using conservative values to account for shared server IP
PUBCHEM_MAX_CONCURRENT = 5
PUBCHEM_REQUEST_DELAY = 0.2  # seconds between requests

# Data files
ALIASES_FILE = DATA_DIR / "name_aliases_de.json"
CLP_PHRASES_FILE = DATA_DIR / "clp_hp_phrases_de.json"
MAK_FILE = DATA_DIR / "mak_trgs900.csv"
WGK_FILE = DATA_DIR / "wgk_rigoletto.csv"
ZVG_FILE = DATA_DIR / "zvg_cas_map.csv"

# GESTIS deep link template
GESTIS_URL_TEMPLATE = "https://gestis.dguv.de/data?name={zvg}"
