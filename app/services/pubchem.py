"""PubChem API client with rate limiting and data parsing."""
import asyncio
import re
from typing import Dict, Any, List, Optional
import httpx
import pubchempy as pcp

from app.config import PUBCHEM_MAX_CONCURRENT, PUBCHEM_REQUEST_DELAY
from app.services.cache import get_cache


# Global semaphore for rate limiting
_rate_limiter = asyncio.Semaphore(PUBCHEM_MAX_CONCURRENT)


class PubChemClient:
    """Client for fetching chemical data from PubChem."""

    def __init__(self):
        """Initialize PubChem client."""
        self.cache = get_cache()

    async def get_compound_data(self, cas: str, cid: int) -> Dict[str, Any]:
        """
        Fetch comprehensive compound data from PubChem.

        Uses cache when available. Falls back to fresh fetch.
        """
        # Check cache first
        cached = self.cache.get(cas)
        if cached:
            return cached

        # Fetch fresh data
        data = await self._fetch_fresh_data(cas, cid)

        # Cache the result
        self.cache.set(cas, data)

        return data

    async def _fetch_fresh_data(self, cas: str, cid: int) -> Dict[str, Any]:
        """Fetch fresh data from PubChem with rate limiting."""
        result = {
            "cas": cas,
            "cid": cid,
            "warnings": []
        }

        # Rate-limited fetch
        async with _rate_limiter:
            # Basic compound data (molecular weight, names)
            compound_data = await self._get_basic_data(cid)
            result.update(compound_data)

            await asyncio.sleep(PUBCHEM_REQUEST_DELAY)

            # PUG-View data (properties, GHS, toxicity)
            pug_view_data = await self._get_pug_view_data(cid)
            result.update(pug_view_data)

        return result

    async def _get_basic_data(self, cid: int) -> Dict[str, Any]:
        """Fetch basic compound data using pubchempy."""
        try:
            # Run blocking pubchempy call in thread pool
            loop = asyncio.get_event_loop()
            compound = await loop.run_in_executor(
                None,
                lambda: pcp.Compound.from_cid(cid)
            )

            return {
                "name_iupac": compound.iupac_name,
                "mg": str(compound.molecular_weight) if compound.molecular_weight else None,
                "molecular_formula": compound.molecular_formula
            }
        except Exception:
            return {
                "name_iupac": None,
                "mg": None,
                "molecular_formula": None
            }

    async def _get_pug_view_data(self, cid: int) -> Dict[str, Any]:
        """Fetch PUG-View data (properties, GHS, toxicity)."""
        result = {
            "sdp": None,
            "smp": None,
            "fp": None,
            "ghs": [],
            "h_codes": [],
            "p_codes": [],
            "ld50": None,
            "warnings": []
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON"
                response = await client.get(url)

                if response.status_code != 200:
                    result["warnings"].append("PubChem PUG-View Daten nicht verfügbar")
                    return result

                data = response.json()

                # Extract sections
                sections = data.get("Record", {}).get("Section", [])

                # Parse experimental properties
                props = self._extract_properties(sections)
                result.update(props)

                # Parse GHS classification
                ghs_data = self._extract_ghs(sections)
                result.update(ghs_data)

                # Parse toxicity
                toxicity = self._extract_toxicity(sections)
                result.update(toxicity)

        except Exception as e:
            result["warnings"].append(f"PubChem-Abruf fehlgeschlagen: {str(e)}")

        return result

    def _extract_properties(self, sections: List[Dict]) -> Dict[str, Any]:
        """Extract experimental properties (Boiling Point, Melting Point, Flash Point)."""
        result = {"sdp": None, "smp": None, "fp": None, "warnings": []}

        for section in sections:
            if section.get("TOCHeading") == "Chemical and Physical Properties":
                subsections = section.get("Section", [])
                for subsection in subsections:
                    if subsection.get("TOCHeading") == "Experimental Properties":
                        props = subsection.get("Section", [])
                        for prop in props:
                            heading = prop.get("TOCHeading", "")
                            info = prop.get("Information", [])

                            if "Boiling Point" in heading and info:
                                result["sdp"] = self._parse_temperature(info[0])
                                if "°C" not in result["sdp"] and "°F" not in result["sdp"]:
                                    result["warnings"].append("Sdp aus Freitext geparst – bitte prüfen")

                            elif "Melting Point" in heading and info:
                                result["smp"] = self._parse_temperature(info[0])
                                if "°C" not in result["smp"] and "°F" not in result["smp"]:
                                    result["warnings"].append("Smp aus Freitext geparst – bitte prüfen")

                            elif "Flash Point" in heading and info:
                                result["fp"] = self._parse_temperature(info[0])
                                if "°C" not in result["fp"] and "°F" not in result["fp"]:
                                    result["warnings"].append("Fp aus Freitext geparst – bitte prüfen")

        return result

    def _parse_temperature(self, info_item: Dict) -> Optional[str]:
        """Parse temperature value from PubChem info item."""
        try:
            value = info_item.get("Value", {})
            if isinstance(value, dict):
                string_val = value.get("StringWithMarkup", [{}])[0].get("String", "")
            else:
                string_val = str(value)

            # Clean up and return
            return string_val.strip() if string_val else None
        except Exception:
            return None

    def _extract_ghs(self, sections: List[Dict]) -> Dict[str, Any]:
        """Extract GHS classification (pictograms, H-codes, P-codes)."""
        result = {"ghs": [], "h_codes": [], "p_codes": [], "warnings": []}

        for section in sections:
            if section.get("TOCHeading") == "Safety and Hazards":
                subsections = section.get("Section", [])
                for subsection in subsections:
                    if "GHS Classification" in subsection.get("TOCHeading", ""):
                        info = subsection.get("Information", [])
                        for item in info:
                            value = item.get("Value", {})
                            if isinstance(value, dict):
                                string_val = value.get("StringWithMarkup", [{}])[0].get("String", "")
                            else:
                                string_val = str(value)

                            # Extract GHS pictograms (GHS02, GHS07, etc.)
                            ghs_matches = re.findall(r'GHS\d{2}', string_val)
                            result["ghs"].extend(ghs_matches)

                            # Extract H-codes (including combined like H361d)
                            h_matches = re.findall(r'H\d{3}[a-z]?', string_val)
                            result["h_codes"].extend(h_matches)

                            # Extract P-codes (including combined like P301+P310)
                            p_matches = re.findall(r'P\d{3}(?:\+P\d{3})*', string_val)
                            result["p_codes"].extend(p_matches)

        # Deduplicate
        result["ghs"] = list(set(result["ghs"]))
        result["h_codes"] = list(set(result["h_codes"]))
        result["p_codes"] = list(set(result["p_codes"]))

        if result["ghs"] or result["h_codes"]:
            result["warnings"].append("GHS-Einstufung aus PubChem – bitte mit GESTIS prüfen")

        return result

    def _extract_toxicity(self, sections: List[Dict]) -> Dict[str, Any]:
        """Extract LD50 toxicity values."""
        result = {"ld50": None, "warnings": []}

        for section in sections:
            if section.get("TOCHeading") == "Toxicity":
                subsections = section.get("Section", [])
                for subsection in subsections:
                    info = subsection.get("Information", [])
                    for item in info:
                        value = item.get("Value", {})
                        if isinstance(value, dict):
                            string_val = value.get("StringWithMarkup", [{}])[0].get("String", "")
                        else:
                            string_val = str(value)

                        # Look for oral rat LD50
                        if "LD50" in string_val and "oral" in string_val.lower() and "rat" in string_val.lower():
                            result["ld50"] = string_val.strip()
                            break

                    if result["ld50"]:
                        break

        if result["ld50"] and not re.search(r'\d+\s*mg/kg', result["ld50"]):
            result["warnings"].append("LD50 aus Freitext geparst – bitte prüfen")

        return result


# Global client instance
_client = None


def get_client() -> PubChemClient:
    """Get or create the global PubChem client."""
    global _client
    if _client is None:
        _client = PubChemClient()
    return _client
