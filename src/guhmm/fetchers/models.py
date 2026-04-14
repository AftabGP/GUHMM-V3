"""Pydantic models for institution-level data fetchers — Sprint 50.

Separate from macro/models.py: institution fetchers return multi-field
records per filing, not single time series.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ExtractionMethod(str, Enum):
    """How a field value was extracted from its source."""

    XBRL_FINANCIALS = "xbrl_financials"  # edgartools get_financials()
    XBRL_FACTS = "xbrl_facts"  # edgartools get_facts()
    EDGARTOOLS = "edgartools"  # edgartools generic
    ARELLE = "arelle"  # arelle XBRL parser (EBA)
    FFIEC_BULK = "ffiec_bulk"  # FFIEC CDR bulk CSV
    PDFPLUMBER = "pdfplumber"  # PDF table extraction
    CLAUDE_API = "claude_api"  # LLM fallback for complex PDFs
    MANUAL = "manual"  # Manual data entry


class FieldExtraction(BaseModel):
    """A single extracted field value with provenance."""

    field_name: str = Field(..., description="Canonical field name from field_dictionary")
    value: float = Field(..., description="Extracted numeric value")
    unit: str = Field(..., description="Unit: 'usd_mn', 'pct', 'ratio', 'count'")
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Extraction confidence (1.0=XBRL, 0.5=PDF)"
    )
    extraction_method: ExtractionMethod
    xbrl_concept: Optional[str] = Field(
        None, description="Original XBRL concept (e.g., 'us-gaap:Assets')"
    )
    ffiec_mdrm: Optional[str] = Field(
        None, description="FFIEC MDRM code (e.g., 'RCFD2170')"
    )
    notes: Optional[str] = None


class FilingRecord(BaseModel):
    """Metadata for one regulatory filing."""

    filing_id: str = Field(
        ..., description="Source-specific ID (EDGAR accession number)"
    )
    institution_cik: str = Field(..., description="SEC CIK or equivalent identifier")
    institution_name: str = Field(..., description="Institution display name")
    source: str = Field(..., description="'edgar', 'ffiec', 'eba', etc.")
    filing_type: str = Field(..., description="'10-K', '10-Q', 'Y-9C', etc.")
    period_end: date = Field(..., description="Reporting period end date")
    filed_date: Optional[date] = Field(None, description="Date filed with regulator")
    url: Optional[str] = Field(None, description="Source URL")
    sha256: str = Field(..., description="SHA-256 of source document content")
    parser_version: str = Field(
        ..., description="Version of parser used for reproducibility"
    )


class InstitutionFetchResult(BaseModel):
    """Result of fetching one institution's data for one filing period."""

    success: bool
    filing: Optional[FilingRecord] = None
    fields: list[FieldExtraction] = Field(default_factory=list)
    error: Optional[str] = None
    fetch_time: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def field_count(self) -> int:
        return len(self.fields)

    def get_field(self, name: str) -> Optional[FieldExtraction]:
        """Get a specific field extraction by canonical name."""
        for f in self.fields:
            if f.field_name == name:
                return f
        return None


# 8 US G-SIBs targeted in Sprint 50
US_GSIBS: dict[str, dict] = {
    "0000019617": {
        "name": "JPMorgan Chase & Co.",
        "ticker": "JPM",
        "fsb_bucket": 4,
    },
    "0000070858": {
        "name": "Bank of America Corporation",
        "ticker": "BAC",
        "fsb_bucket": 3,
    },
    "0000831001": {
        "name": "Citigroup Inc.",
        "ticker": "C",
        "fsb_bucket": 3,
    },
    "0000886982": {
        "name": "The Goldman Sachs Group, Inc.",
        "ticker": "GS",
        "fsb_bucket": 2,
    },
    "0000895421": {
        "name": "Morgan Stanley",
        "ticker": "MS",
        "fsb_bucket": 2,
    },
    "0000072971": {
        "name": "Wells Fargo & Company",
        "ticker": "WFC",
        "fsb_bucket": 2,
    },
    "0001390777": {
        "name": "The Bank of New York Mellon Corporation",
        "ticker": "BK",
        "fsb_bucket": 1,
    },
    "0000093751": {
        "name": "State Street Corporation",
        "ticker": "STT",
        "fsb_bucket": 1,
    },
}
