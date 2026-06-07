"""Pydantic models for API requests and responses."""
from typing import List, Optional, Dict
from pydantic import BaseModel, Field


class LookupRequest(BaseModel):
    """Request model for chemical lookup."""
    stoffe: List[str] = Field(..., description="List of chemical names or CAS numbers")


class ChemicalResult(BaseModel):
    """Result model for a single chemical."""
    eingabe: str = Field(..., description="Original input string")
    treffer: bool = Field(..., description="Whether the chemical was found")
    cas: Optional[str] = Field(None, description="CAS number")
    name_de: Optional[str] = Field(None, description="German name")
    name_iupac: Optional[str] = Field(None, description="IUPAC name")
    mg: Optional[str] = Field(None, description="Molecular weight (g/mol)")
    sdp: Optional[str] = Field(None, description="Boiling point")
    smp: Optional[str] = Field(None, description="Melting point")
    fp: Optional[str] = Field(None, description="Flash point")
    ghs: List[str] = Field(default_factory=list, description="GHS pictogram codes")
    h_codes: List[str] = Field(default_factory=list, description="H-statement codes")
    p_codes: List[str] = Field(default_factory=list, description="P-statement codes")
    ld50: Optional[str] = Field(None, description="LD50 toxicity value")
    mak: Optional[str] = Field(None, description="MAK value")
    wgk: Optional[str] = Field(None, description="Water hazard class")
    gestis_url: Optional[str] = Field(None, description="GESTIS verification link")
    warnungen: List[str] = Field(default_factory=list, description="Warnings about data quality")


class LookupResponse(BaseModel):
    """Response model for chemical lookup."""
    results: List[ChemicalResult] = Field(..., description="Results for each input chemical")
    h_p_wortlaut: Dict[str, str] = Field(default_factory=dict, description="German text for H/P codes (deduplicated)")
