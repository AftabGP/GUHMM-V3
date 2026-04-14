"""Tests for institution-level data fetchers — Sprint 50.

Tests cover:
  - Pydantic models (FieldExtraction, FilingRecord, InstitutionFetchResult)
  - Field mappings (XBRL concept → V3 field_dictionary)
  - EDGAR fetcher (mocked edgartools responses)
  - US G-SIB registry
  - Quarterly date generation
  - SHA-256 hashing
  - Value conversion (_to_millions, _safe_float)
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest

from guhmm.fetchers.field_mappings import (
    ALL_MAPPINGS,
    DEFERRED_FIELDS,
    MAPPING_BY_CONCEPT,
    MAPPING_BY_FIELD,
    TIER_1_MAPPINGS,
    TIER_2_MAPPINGS,
    get_all_xbrl_concepts,
    get_mapping,
)
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    US_GSIBS,
)


# ── Model Tests ───────────────────────────────────────────────────


class TestFieldExtraction:
    """Tests for FieldExtraction Pydantic model."""

    def test_valid_extraction(self):
        fe = FieldExtraction(
            field_name="total_assets",
            value=3_742_567.0,
            unit="usd_mn",
            confidence=1.0,
            extraction_method=ExtractionMethod.XBRL_FINANCIALS,
            xbrl_concept="us-gaap:Assets",
        )
        assert fe.field_name == "total_assets"
        assert fe.value == 3_742_567.0
        assert fe.confidence == 1.0
        assert fe.xbrl_concept == "us-gaap:Assets"

    def test_confidence_bounds(self):
        with pytest.raises(Exception):
            FieldExtraction(
                field_name="test",
                value=1.0,
                unit="usd_mn",
                confidence=1.5,  # > 1.0
                extraction_method=ExtractionMethod.MANUAL,
            )

    def test_confidence_lower_bound(self):
        with pytest.raises(Exception):
            FieldExtraction(
                field_name="test",
                value=1.0,
                unit="usd_mn",
                confidence=-0.1,  # < 0.0
                extraction_method=ExtractionMethod.MANUAL,
            )

    def test_optional_fields(self):
        fe = FieldExtraction(
            field_name="total_assets",
            value=100.0,
            unit="usd_mn",
            confidence=0.5,
            extraction_method=ExtractionMethod.PDFPLUMBER,
        )
        assert fe.xbrl_concept is None
        assert fe.ffiec_mdrm is None
        assert fe.notes is None


class TestFilingRecord:
    """Tests for FilingRecord Pydantic model."""

    def test_valid_filing(self):
        fr = FilingRecord(
            filing_id="EDGAR:0000019617-24-000123",
            institution_cik="0000019617",
            institution_name="JPMorgan Chase & Co.",
            source="edgar",
            filing_type="10-K",
            period_end=date(2024, 12, 31),
            filed_date=date(2025, 2, 15),
            sha256="abc123",
            parser_version="edgartools-5.29.0",
        )
        assert fr.source == "edgar"
        assert fr.period_end == date(2024, 12, 31)

    def test_sha256_required(self):
        with pytest.raises(Exception):
            FilingRecord(
                filing_id="test",
                institution_cik="0000019617",
                institution_name="Test",
                source="edgar",
                filing_type="10-K",
                period_end=date(2024, 12, 31),
                parser_version="test",
                # sha256 missing
            )


class TestInstitutionFetchResult:
    """Tests for InstitutionFetchResult Pydantic model."""

    def test_successful_result(self):
        fields = [
            FieldExtraction(
                field_name="total_assets",
                value=3_742_567.0,
                unit="usd_mn",
                confidence=1.0,
                extraction_method=ExtractionMethod.XBRL_FINANCIALS,
            ),
            FieldExtraction(
                field_name="deposits_total",
                value=2_100_000.0,
                unit="usd_mn",
                confidence=0.9,
                extraction_method=ExtractionMethod.XBRL_FINANCIALS,
            ),
        ]
        result = InstitutionFetchResult(success=True, fields=fields)
        assert result.field_count == 2
        assert result.get_field("total_assets") is not None
        assert result.get_field("total_assets").value == 3_742_567.0
        assert result.get_field("nonexistent") is None

    def test_failed_result(self):
        result = InstitutionFetchResult(
            success=False,
            error="No filing found",
        )
        assert result.field_count == 0
        assert result.error == "No filing found"


# ── US G-SIB Registry Tests ──────────────────────────────────────


class TestUSGSIBs:
    """Tests for US G-SIB registry."""

    def test_eight_gsibs(self):
        assert len(US_GSIBS) == 8

    def test_known_ciks(self):
        assert "0000019617" in US_GSIBS  # JPM
        assert "0000070858" in US_GSIBS  # BAC
        assert "0000831001" in US_GSIBS  # C
        assert "0000886982" in US_GSIBS  # GS
        assert "0000895421" in US_GSIBS  # MS
        assert "0000072971" in US_GSIBS  # WFC
        assert "0001390777" in US_GSIBS  # BK
        assert "0000093751" in US_GSIBS  # STT

    def test_fsb_buckets(self):
        buckets = {info["fsb_bucket"] for info in US_GSIBS.values()}
        assert buckets == {1, 2, 3, 4}
        # JPM is Bucket 4 (highest)
        assert US_GSIBS["0000019617"]["fsb_bucket"] == 4

    def test_all_have_tickers(self):
        for cik, info in US_GSIBS.items():
            assert "ticker" in info
            assert "name" in info
            assert len(info["ticker"]) >= 1


# ── Field Mapping Tests ──────────────────────────────────────────


class TestFieldMappings:
    """Tests for XBRL → V3 field_dictionary mappings."""

    def test_tier1_count(self):
        assert len(TIER_1_MAPPINGS) == 8

    def test_tier2_count(self):
        assert len(TIER_2_MAPPINGS) == 4

    def test_all_mappings_combined(self):
        assert len(ALL_MAPPINGS) == 12

    def test_no_duplicate_field_names(self):
        names = [m.field_name for m in ALL_MAPPINGS]
        assert len(names) == len(set(names))

    def test_no_duplicate_primary_concepts(self):
        concepts = [m.xbrl_concept for m in ALL_MAPPINGS]
        assert len(concepts) == len(set(concepts))

    def test_lookup_by_field(self):
        m = get_mapping("total_assets")
        assert m is not None
        assert m.xbrl_concept == "us-gaap:Assets"
        assert m.tier == 1
        assert m.default_confidence == 1.0

    def test_lookup_by_concept(self):
        assert "us-gaap:Assets" in MAPPING_BY_CONCEPT
        assert MAPPING_BY_CONCEPT["us-gaap:Assets"].field_name == "total_assets"

    def test_lookup_nonexistent(self):
        assert get_mapping("nonexistent_field") is None

    def test_all_concepts_list(self):
        concepts = get_all_xbrl_concepts()
        # Should include primary + alternatives
        assert len(concepts) > len(ALL_MAPPINGS)
        assert "us-gaap:Assets" in concepts

    def test_tier1_all_have_extraction_source(self):
        valid_sources = {"balance_sheet", "income_statement"}
        for m in TIER_1_MAPPINGS:
            assert m.extraction_source in valid_sources

    def test_tier2_all_facts_source(self):
        for m in TIER_2_MAPPINGS:
            assert m.extraction_source == "facts"

    def test_deferred_fields_documented(self):
        assert "cet1_ratio" in DEFERRED_FIELDS
        assert "rwa" in DEFERRED_FIELDS
        assert "leverage_ratio" in DEFERRED_FIELDS
        assert "lcr" in DEFERRED_FIELDS
        assert "sovereign_holdings" in DEFERRED_FIELDS

    def test_confidence_ranges(self):
        for m in TIER_1_MAPPINGS:
            assert 0.8 <= m.default_confidence <= 1.0
        for m in TIER_2_MAPPINGS:
            assert 0.5 <= m.default_confidence <= 0.9

    def test_julia_field_mappings(self):
        """Fields with julia_field should map to known BankAgent fields."""
        julia_fields = [m for m in ALL_MAPPINGS if m.julia_field is not None]
        assert len(julia_fields) >= 3  # equity, loans, deposits at minimum
        known_julia = {"equity", "loans", "deposits", "sovereign_bonds",
                       "cet1_ratio", "risk_weighted_assets", "lcr"}
        for m in julia_fields:
            assert m.julia_field in known_julia


# ── EDGAR Fetcher Helper Tests ───────────────────────────────────


class TestEdgarHelpers:
    """Tests for EDGAR fetcher helper functions."""

    def test_quarterly_dates(self):
        from guhmm.fetchers.edgar_fetcher import _quarterly_dates

        dates = _quarterly_dates(date(2024, 1, 1), date(2024, 12, 31))
        assert len(dates) == 4
        assert dates[0] == date(2024, 3, 31)
        assert dates[1] == date(2024, 6, 30)
        assert dates[2] == date(2024, 9, 30)
        assert dates[3] == date(2024, 12, 31)

    def test_quarterly_dates_partial_year(self):
        from guhmm.fetchers.edgar_fetcher import _quarterly_dates

        dates = _quarterly_dates(date(2024, 4, 1), date(2024, 9, 30))
        assert len(dates) == 2
        assert dates[0] == date(2024, 6, 30)
        assert dates[1] == date(2024, 9, 30)

    def test_quarterly_dates_multi_year(self):
        from guhmm.fetchers.edgar_fetcher import _quarterly_dates

        dates = _quarterly_dates(date(2023, 1, 1), date(2024, 6, 30))
        assert len(dates) == 6  # 4 quarters in 2023 + 2 in 2024

    def test_safe_float(self):
        from guhmm.fetchers.edgar_fetcher import _safe_float

        assert _safe_float(42.0) == 42.0
        assert _safe_float(42) == 42.0
        assert _safe_float("42.5") == 42.5
        assert _safe_float(None) is None
        assert _safe_float("not_a_number") is None
        assert _safe_float(float("nan")) is None
        assert _safe_float(float("inf")) is None

    def test_to_millions(self):
        from guhmm.fetchers.edgar_fetcher import _to_millions

        # Raw USD → millions
        assert _to_millions(1_000_000_000.0) == 1_000.0
        # Already in thousands
        assert _to_millions(1_000_000.0, "thousands") == 1_000.0
        # Already in millions
        assert _to_millions(1_000.0, "millions") == 1_000.0
        # In billions
        assert _to_millions(1.0, "billions") == 1_000.0

    def test_hash_content(self):
        from guhmm.fetchers.edgar_fetcher import _hash_content

        h = _hash_content("test content")
        assert len(h) == 64  # SHA-256 hex digest
        assert h == hashlib.sha256(b"test content").hexdigest()

    def test_hash_deterministic(self):
        from guhmm.fetchers.edgar_fetcher import _hash_content

        assert _hash_content("same") == _hash_content("same")
        assert _hash_content("a") != _hash_content("b")


# ── EDGAR Fetcher Integration Tests (Mocked) ─────────────────────


class TestEdgarFetcherMocked:
    """Tests for EDGARFetcher with mocked edgartools."""

    @patch("guhmm.fetchers.edgar_fetcher._init_edgar")
    def test_available_fields(self, mock_init):
        from guhmm.fetchers.edgar_fetcher import EDGARFetcher

        fetcher = EDGARFetcher()
        fields = fetcher.available_fields()
        assert len(fields) == 12
        assert "total_assets" in fields
        assert "net_income" in fields
        assert "trading_assets" in fields

    @patch("guhmm.fetchers.edgar_fetcher._init_edgar")
    def test_fetch_no_filing_found(self, mock_init):
        from guhmm.fetchers.edgar_fetcher import EDGARFetcher

        fetcher = EDGARFetcher()

        # Mock company that returns no filings
        mock_company = MagicMock()
        mock_company.name = "Test Bank"
        mock_company.get_filings.return_value = iter([])
        fetcher._company_cache["TEST"] = mock_company

        result = fetcher.fetch_institution("TEST", date(2024, 12, 31))
        assert not result.success
        assert "No 10-K/10-Q" in result.error

    @patch("guhmm.fetchers.edgar_fetcher._init_edgar")
    def test_source_is_edgar(self, mock_init):
        from guhmm.fetchers.edgar_fetcher import EDGARFetcher

        fetcher = EDGARFetcher()
        assert fetcher.source == "edgar"

    @patch("guhmm.fetchers.edgar_fetcher._init_edgar")
    def test_fetch_history_empty(self, mock_init):
        from guhmm.fetchers.edgar_fetcher import EDGARFetcher

        fetcher = EDGARFetcher()

        # Mock company with no filings
        mock_company = MagicMock()
        mock_company.name = "Test Bank"
        mock_company.get_filings.return_value = iter([])
        fetcher._company_cache["TEST"] = mock_company

        results = fetcher.fetch_history("TEST", date(2024, 1, 1), date(2024, 12, 31))
        assert len(results) == 0

    @patch("guhmm.fetchers.edgar_fetcher._init_edgar")
    def test_fetch_with_mock_filing(self, mock_init):
        """Test extraction with a fully mocked filing and XBRL."""
        from guhmm.fetchers.edgar_fetcher import EDGARFetcher

        fetcher = EDGARFetcher()

        # Create mock filing
        mock_filing = MagicMock()
        mock_filing.accession_no = "0000019617-25-000042"
        mock_filing.form = "10-K"
        mock_filing.filing_date = date(2025, 2, 15)
        mock_filing.period_of_report = date(2024, 12, 31)
        mock_filing.homepage_url = "https://www.sec.gov/example"

        # Create mock XBRL with facts
        mock_xbrl = MagicMock()
        mock_xbrl.statements = None  # No structured statements
        mock_xbrl.facts = MagicMock()
        mock_xbrl.facts.data = None  # No facts data either
        mock_filing.xbrl.return_value = mock_xbrl

        # Mock company
        mock_company = MagicMock()
        mock_company.name = "JPMorgan Chase & Co."
        mock_company.get_filings.return_value = iter([mock_filing])
        mock_company.get_facts.return_value = MagicMock()
        mock_company.get_facts.return_value.to_pandas.return_value = None
        fetcher._company_cache["JPM"] = mock_company

        result = fetcher.fetch_institution("JPM", date(2024, 12, 31))
        # Should succeed even with no extracted fields (filing found)
        assert result.success
        assert result.filing is not None
        assert result.filing.source == "edgar"
        assert result.filing.institution_name == "JPMorgan Chase & Co."
        assert result.filing.filing_type == "10-K"
        assert len(result.filing.sha256) == 64


# ── Extraction Method Enum Tests ─────────────────────────────────


class TestExtractionMethod:
    """Tests for ExtractionMethod enum."""

    def test_all_methods_defined(self):
        assert ExtractionMethod.XBRL_FINANCIALS.value == "xbrl_financials"
        assert ExtractionMethod.XBRL_FACTS.value == "xbrl_facts"
        assert ExtractionMethod.EDGARTOOLS.value == "edgartools"
        assert ExtractionMethod.ARELLE.value == "arelle"
        assert ExtractionMethod.FFIEC_BULK.value == "ffiec_bulk"
        assert ExtractionMethod.PDFPLUMBER.value == "pdfplumber"
        assert ExtractionMethod.CLAUDE_API.value == "claude_api"
        assert ExtractionMethod.MANUAL.value == "manual"
