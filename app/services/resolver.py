"""Name resolution service for chemical names and CAS numbers."""
import json
import re
from typing import Optional, Tuple
import pubchempy as pcp

from app.config import ALIASES_FILE


class NameResolver:
    """Resolves chemical names and CAS numbers to PubChem CIDs."""

    def __init__(self):
        """Initialize resolver and load aliases."""
        self.aliases = self._load_aliases()

    def _load_aliases(self) -> dict:
        """Load German name aliases from JSON file."""
        if not ALIASES_FILE.exists():
            return {}

        with open(ALIASES_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)

    def _save_aliases(self):
        """Persist updated aliases to JSON file."""
        with open(ALIASES_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.aliases, f, ensure_ascii=False, indent=2)

    def _is_cas_format(self, input_str: str) -> bool:
        """Check if input looks like a CAS number (pattern: digits-digits-digit)."""
        return bool(re.match(r'^\d+-\d+-\d$', input_str.strip()))

    def resolve(self, input_str: str) -> Optional[Tuple[str, int]]:
        """
        Resolve input to (CAS, CID) tuple.

        Resolution strategy:
        1. If input is CAS format, use directly
        2. Check alias table (case-insensitive)
        3. Try PubChem name lookup
        4. If found via PubChem, learn the mapping

        Returns:
            Tuple of (cas, cid) if successful, None otherwise
        """
        input_str = input_str.strip()

        # Strategy 1: Direct CAS format
        if self._is_cas_format(input_str):
            cid = self._cas_to_cid(input_str)
            if cid:
                return (input_str, cid)
            return None

        # Strategy 2: Alias table lookup (case-insensitive)
        input_lower = input_str.lower()
        if input_lower in self.aliases:
            cas = self.aliases[input_lower]
            cid = self._cas_to_cid(cas)
            if cid:
                return (cas, cid)

        # Strategy 3: PubChem name lookup
        result = self._name_to_cas_and_cid(input_str)
        if result:
            cas, cid = result
            # Learn this mapping for future use
            self._learn_alias(input_lower, cas)
            return (cas, cid)

        return None

    def _cas_to_cid(self, cas: str) -> Optional[int]:
        """Convert CAS number to PubChem CID."""
        try:
            compounds = pcp.get_compounds(cas, 'name')
            if compounds:
                return compounds[0].cid
        except Exception:
            pass
        return None

    def _name_to_cas_and_cid(self, name: str) -> Optional[Tuple[str, int]]:
        """
        Look up chemical name in PubChem, return (CAS, CID).

        Returns None if not found or no CAS available.
        """
        try:
            compounds = pcp.get_compounds(name, 'name')
            if not compounds:
                return None

            compound = compounds[0]
            # Try to get CAS from synonyms
            for synonym in compound.synonyms or []:
                if self._is_cas_format(synonym):
                    return (synonym, compound.cid)

            # If no CAS in synonyms, we can't use it
            return None

        except Exception:
            return None

    def _learn_alias(self, name_lower: str, cas: str):
        """Persist a newly discovered name→CAS mapping."""
        if name_lower not in self.aliases:
            self.aliases[name_lower] = cas
            try:
                self._save_aliases()
            except Exception:
                # Fail silently if we can't save
                pass


# Global resolver instance
_resolver = None


def get_resolver() -> NameResolver:
    """Get or create the global resolver instance."""
    global _resolver
    if _resolver is None:
        _resolver = NameResolver()
    return _resolver
