"""Enrichment service for H/P-Wortlaut (German phrase lookup)."""
import json
from typing import Dict, List, Set
from pathlib import Path

from app.config import CLP_PHRASES_FILE


class EnrichmentService:
    """Service for looking up CLP H/P phrases in German."""

    def __init__(self):
        """Initialize enrichment service and load CLP phrases."""
        self.clp_phrases = self._load_clp_phrases()

    def _load_clp_phrases(self) -> Dict[str, str]:
        """Load CLP phrases from JSON file."""
        if not CLP_PHRASES_FILE.exists():
            return {}

        with open(CLP_PHRASES_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)

    def get_wortlaut(self, codes: List[str]) -> Dict[str, str]:
        """
        Get German text (Wortlaut) for H/P codes.

        Args:
            codes: List of H/P codes (e.g., ["H225", "P210", "P280"])

        Returns:
            Dictionary mapping code to German text
        """
        result = {}

        for code in codes:
            if code in self.clp_phrases:
                result[code] = self.clp_phrases[code]
            else:
                # Mark missing codes
                result[code] = f"[Text für {code} nicht verfügbar]"

        return result

    def collect_all_codes(self, results: List) -> Set[str]:
        """
        Collect all unique H/P codes from a list of chemical results.

        Args:
            results: List of ChemicalResult objects

        Returns:
            Set of unique codes
        """
        all_codes = set()

        for result in results:
            # Collect H-codes
            if hasattr(result, 'h_codes'):
                all_codes.update(result.h_codes)

            # Collect P-codes
            if hasattr(result, 'p_codes'):
                all_codes.update(result.p_codes)

        return all_codes


# Global enrichment service instance
_enrichment = None


def get_enrichment() -> EnrichmentService:
    """Get or create the global enrichment service."""
    global _enrichment
    if _enrichment is None:
        _enrichment = EnrichmentService()
    return _enrichment
