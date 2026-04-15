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


# 8 US G-SIBs targeted in Sprint 50 (keyed by SEC CIK)
# RSSD IDs added Sprint 51 for FFIEC Call Report lookup.
# rssd_bank = bank subsidiary (Call Reports, FFIEC 031)
# rssd_bhc = holding company (FR Y-9C, deferred to Sprint 52)
US_GSIBS: dict[str, dict] = {
    "0000019617": {
        "name": "JPMorgan Chase & Co.",
        "ticker": "JPM",
        "fsb_bucket": 4,
        "rssd_bank": "852218",
        "rssd_bhc": "1039502",
        "bank_name": "JPMorgan Chase Bank, National Association",
    },
    "0000070858": {
        "name": "Bank of America Corporation",
        "ticker": "BAC",
        "fsb_bucket": 3,
        "rssd_bank": "480228",
        "rssd_bhc": "1073757",
        "bank_name": "Bank of America, National Association",
    },
    "0000831001": {
        "name": "Citigroup Inc.",
        "ticker": "C",
        "fsb_bucket": 3,
        "rssd_bank": "476810",
        "rssd_bhc": "1951350",
        "bank_name": "Citibank, National Association",
    },
    "0000886982": {
        "name": "The Goldman Sachs Group, Inc.",
        "ticker": "GS",
        "fsb_bucket": 2,
        "rssd_bank": "2182786",
        "rssd_bhc": "2380443",
        "bank_name": "Goldman Sachs Bank USA",
    },
    "0000895421": {
        "name": "Morgan Stanley",
        "ticker": "MS",
        "fsb_bucket": 2,
        "rssd_bank": "1456501",
        "rssd_bhc": "2162966",
        "bank_name": "Morgan Stanley Bank, National Association",
    },
    "0000072971": {
        "name": "Wells Fargo & Company",
        "ticker": "WFC",
        "fsb_bucket": 2,
        "rssd_bank": "451965",
        "rssd_bhc": "1120754",
        "bank_name": "Wells Fargo Bank, National Association",
    },
    "0001390777": {
        "name": "The Bank of New York Mellon Corporation",
        "ticker": "BK",
        "fsb_bucket": 1,
        "rssd_bank": "541101",
        "rssd_bhc": "3587146",
        "bank_name": "The Bank of New York Mellon",
    },
    "0000093751": {
        "name": "State Street Corporation",
        "ticker": "STT",
        "fsb_bucket": 1,
        "rssd_bank": "35301",
        "rssd_bhc": "1111435",
        "bank_name": "State Street Bank and Trust Company",
    },
}

# Reverse lookup: RSSD bank ID → CIK
RSSD_TO_CIK: dict[str, str] = {
    v["rssd_bank"]: cik for cik, v in US_GSIBS.items()
}

# 7 EU-headquartered G-SIBs (FSB 2025 list), keyed by LEI — Sprint 51
EU_GSIBS: dict[str, dict] = {
    "R0MUWSFPU8MPRO8K5P83": {
        "name": "BNP Paribas",
        "country": "FR",
        "fsb_bucket": 2,
    },
    "969500TJ5KRTCJQWXH05": {
        "name": "Groupe Credit Agricole",
        "country": "FR",
        "fsb_bucket": 2,
    },
    "O2RNE8IBXP4R0TD8PU41": {
        "name": "Societe Generale",
        "country": "FR",
        "fsb_bucket": 1,
    },
    "9695005MSX1OYEMGDF46": {
        "name": "Groupe BPCE",
        "country": "FR",
        "fsb_bucket": 1,
    },
    "7LTWFZYICNSX8D621K86": {
        "name": "Deutsche Bank",
        "country": "DE",
        "fsb_bucket": 1,
    },
    "549300NYKK9MWM7GGW15": {
        "name": "ING Groep",
        "country": "NL",
        "fsb_bucket": 1,
    },
    "5493006QMFDDMYWIAM13": {
        "name": "Banco Santander",
        "country": "ES",
        "fsb_bucket": 1,
    },
}

# Non-EU European G-SIBs in EBA data (UK + Switzerland), keyed by LEI — Sprint 51
UK_CH_GSIBS: dict[str, dict] = {
    "MLU0ZO3ML4LN2LL2TL39": {
        "name": "HSBC Holdings",
        "country": "GB",
        "fsb_bucket": 3,
    },
    "G5GSEF7VJP5I7OUK5573": {
        "name": "Barclays",
        "country": "GB",
        "fsb_bucket": 2,
    },
    "U4LOSYZ7YG4W3S5F2G91": {
        "name": "Standard Chartered",
        "country": "GB",
        "fsb_bucket": 1,
    },
    "BFM8T61CT2L1QCEMIK50": {
        "name": "UBS Group",
        "country": "CH",
        "fsb_bucket": 2,
    },
}

# Combined EU + UK/CH G-SIBs for EBA fetcher
ALL_EBA_GSIBS: dict[str, dict] = {**EU_GSIBS, **UK_CH_GSIBS}
