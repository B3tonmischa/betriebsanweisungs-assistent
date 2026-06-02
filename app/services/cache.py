"""SQLite cache for PubChem data."""
import json
import sqlite3
import time
from pathlib import Path
from typing import Optional, Dict, Any

from app.config import CACHE_DB_PATH, CACHE_TTL_DAYS


class PubChemCache:
    """SQLite-based cache for PubChem compound data."""

    def __init__(self, db_path: Path = CACHE_DB_PATH):
        """Initialize cache and create table if needed."""
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Create cache table if it doesn't exist."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                cas TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                fetched_at INTEGER NOT NULL
            )
        """)
        conn.commit()
        conn.close()

    def get(self, cas: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached data for a CAS number.

        Returns None if not found or expired (older than CACHE_TTL_DAYS).
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT payload, fetched_at FROM cache WHERE cas = ?",
            (cas,)
        )
        result = cursor.fetchone()
        conn.close()

        if not result:
            return None

        payload_str, fetched_at = result

        # Check if cache is still fresh
        age_days = (time.time() - fetched_at) / 86400  # seconds to days
        if age_days > CACHE_TTL_DAYS:
            return None

        return json.loads(payload_str)

    def set(self, cas: str, payload: Dict[str, Any]):
        """Store data in cache with current timestamp."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "INSERT OR REPLACE INTO cache (cas, payload, fetched_at) VALUES (?, ?, ?)",
            (cas, json.dumps(payload), int(time.time()))
        )

        conn.commit()
        conn.close()

    def cleanup_stale(self):
        """Remove entries older than CACHE_TTL_DAYS."""
        cutoff = int(time.time()) - (CACHE_TTL_DAYS * 86400)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("DELETE FROM cache WHERE fetched_at < ?", (cutoff,))
        deleted = cursor.rowcount

        conn.commit()
        conn.close()

        return deleted


# Global cache instance
_cache = None


def get_cache() -> PubChemCache:
    """Get or create the global cache instance."""
    global _cache
    if _cache is None:
        _cache = PubChemCache()
    return _cache
