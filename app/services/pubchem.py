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
                props_warnings = props.pop("warnings", [])
                result.update(props)
                result["warnings"].extend(props_warnings)

                # Parse GHS classification
                ghs_data = self._extract_ghs(sections)
                ghs_warnings = ghs_data.pop("warnings", [])
                result.update(ghs_data)
                result["warnings"].extend(ghs_warnings)

                # Parse toxicity
                toxicity = self._extract_toxicity(sections)
                tox_warnings = toxicity.pop("warnings", [])
                result.update(toxicity)
                result["warnings"].extend(tox_warnings)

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
        """Parse temperature value from PubChem info item and convert to Celsius."""
        try:
            value = info_item.get("Value", {})
            if isinstance(value, dict):
                string_val = value.get("StringWithMarkup", [{}])[0].get("String", "")
            else:
                string_val = str(value)

            if not string_val:
                return None

            string_val = string_val.strip()

            # Try to extract Fahrenheit temperature and convert to Celsius
            # Pattern: number followed by °F or F
            match_f = re.search(r'(-?\d+(?:\.\d+)?)\s*°?F', string_val, re.IGNORECASE)
            if match_f:
                fahrenheit = float(match_f.group(1))
                celsius = (fahrenheit - 32) * 5 / 9
                # Return both for reference
                return f"{celsius:.1f} °C ({fahrenheit:.1f} °F)"

            # If already in Celsius or no conversion needed, return as-is
            return string_val

        except Exception:
            return None

    def _extract_ghs(self, sections: List[Dict]) -> Dict[str, Any]:
        """Extract GHS classification (pictograms, H-codes, P-codes)."""
        result = {"ghs": [], "h_codes": [], "p_codes": [], "warnings": []}

        for section in sections:
            if section.get("TOCHeading") == "Safety and Hazards":
                # Navigate to Hazards Identification subsection
                for hazards_subsection in section.get("Section", []):
                    if hazards_subsection.get("TOCHeading") == "Hazards Identification":
                        # Now look for GHS Classification within Hazards Identification
                        for ghs_section in hazards_subsection.get("Section", []):
                            if "GHS" in ghs_section.get("TOCHeading", ""):
                                info_items = ghs_section.get("Information", [])

                                for item in info_items:
                                    name = item.get("Name", "")
                                    value = item.get("Value", {})

                                    if isinstance(value, dict):
                                        string_list = value.get("StringWithMarkup", [])
                                        if string_list:
                                            string_val = string_list[0].get("String", "")
                                        else:
                                            string_val = ""
                                    else:
                                        string_val = str(value)

                                    # Extract H-codes from "GHS Hazard Statements"
                                    if "Hazard" in name and string_val:
                                        h_matches = re.findall(r'H\d{3}[a-z]?[i]?', string_val)
                                        result["h_codes"].extend(h_matches)

                                    # Extract P-codes from "Precautionary Statement Codes"
                                    if "Precautionary" in name and string_val:
                                        # Split by comma and "and" to get individual codes
                                        p_matches = re.findall(r'P\d{3}(?:\+P\d{3})*', string_val)
                                        result["p_codes"].extend(p_matches)

                                    # Extract GHS pictograms
                                    if "Pictogram" in name and string_val:
                                        ghs_matches = re.findall(r'GHS\d{2}', string_val)
                                        result["ghs"].extend(ghs_matches)

        # Deduplicate and sort
        result["ghs"] = sorted(list(set(result["ghs"])))
        result["h_codes"] = sorted(list(set(result["h_codes"])))
        result["p_codes"] = sorted(list(set(result["p_codes"])))

        if result["h_codes"]:
            result["warnings"].append("GHS-Einstufung aus PubChem – bitte mit GESTIS prüfen")

        return result

    def _extract_toxicity(self, sections: List[Dict]) -> Dict[str, Any]:
        """Extract LD50 toxicity values."""
        result = {"ld50": None, "warnings": []}

        def search_for_ld50(items):
            """Recursively search for LD50 in information items."""
            for item in items:
                value = item.get("Value", {})
                if isinstance(value, dict):
                    string_list = value.get("StringWithMarkup", [])
                    if string_list:
                        string_val = string_list[0].get("String", "")
                    else:
                        string_val = ""
                else:
                    string_val = str(value)

                # Look for oral rat LD50
                if "LD50" in string_val or "LD 50" in string_val:
                    if ("oral" in string_val.lower() and "rat" in string_val.lower()) or \
                       ("rat" in string_val.lower() and "oral" in string_val.lower()):
                        # Extract just the LD50 value portion
                        # Try to find pattern like "LD50 = 5000 mg/kg" or "5000 mg/kg (oral, rat)"
                        match = re.search(r'(\d+[\s,\.]*\d*\s*(?:mg|g)/kg)', string_val, re.IGNORECASE)
                        if match:
                            return match.group(1) + " (oral, rat)"
                        # If no clean match, return truncated text
                        if len(string_val) > 200:
                            return string_val[:200] + "..."
                        return string_val.strip()
            return None

        for section in sections:
            if section.get("TOCHeading") == "Toxicity":
                # Try direct information items first
                info = section.get("Information", [])
                ld50_value = search_for_ld50(info)
                if ld50_value:
                    result["ld50"] = ld50_value
                    break

                # Search in subsections
                for subsection in section.get("Section", []):
                    # Look in Toxicological Information
                    if "Toxicological" in subsection.get("TOCHeading", ""):
                        info = subsection.get("Information", [])
                        ld50_value = search_for_ld50(info)
                        if ld50_value:
                            result["ld50"] = ld50_value
                            break

                    # Also check in sub-subsections
                    for subsubsection in subsection.get("Section", []):
                        info = subsubsection.get("Information", [])
                        ld50_value = search_for_ld50(info)
                        if ld50_value:
                            result["ld50"] = ld50_value
                            break

                    if result["ld50"]:
                        break

                if result["ld50"]:
                    break

        if result["ld50"] and not re.search(r'\d+\s*(?:mg|g)/kg', result["ld50"]):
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
