"""Tests for Sprint 51 — FFIEC + EBA Fetchers + Cross-Source Validation.

Tests cover:
  - FFIEC fetcher (bulk TSV parsing, MDRM extraction, unit conversion)
  - EBA fetcher (CSV parsing, LEI lookup, sovereign exposures)
  - Cross-source validation (EDGAR vs FFIEC consistency checks)
  - New model registries (EU_GSIBS, RSSD mappings, ALL_EBA_GSIBS)
  - New field mappings (FFIEC_MAPPINGS, EBA_MAPPINGS)

References:
  - Kashyap & Stein (2000): Call Report extraction gold standard
  - Den Haan (2006): RCFD/RCON mapping manual
  - Poledna et al. (2019): ABM calibrated from EBA data
"""

from __future__ import annotations

from datetime import date

import pytest

from guhmm.fetchers.cross_validator import (
    CrossValidationReport,
    FieldComparison,
    compute_discrepancy,
    validate_cross_source,
)
from guhmm.fetchers.eba_fetcher import (
    EBA_EXERCISE_METADATA,
    EBAFetcher,
    _find_column,
    _safe_float as eba_safe_float,
)
from guhmm.fetchers.ffiec_fetcher import (
    FFIECFetcher,
    _date_to_quarter,
    _is_ratio_field,
    _quarter_end,
    _quarter_label,
    _safe_float as ffiec_safe_float,
    _thousands_to_millions,
)
from guhmm.fetchers.field_mappings import (
    EBA_MAPPING_BY_FIELD,
    EBA_MAPPINGS,
    FFIEC_MAPPING_BY_FIELD,
    FFIEC_MAPPING_BY_MDRM,
    FFIEC_MAPPINGS,
    FieldMapping,
)
from guhmm.fetchers.models import (
    ALL_EBA_GSIBS,
    EU_GSIBS,
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    RSSD_TO_CIK,
    UK_CH_GSIBS,
    US_GSIBS,
)


# ── FFIEC Helper Function Tests ─────────────────────────────────


class TestFFIECHelpers:
    """Tests for FFIEC fetcher helper functions."""

    def test_quarter_end_q1(self):
        assert _quarter_end(2024, 1) == date(2024, 3, 31)

    def test_quarter_end_q2(self):
        assert _quarter_end(2024, 2) == date(2024, 6, 30)

    def test_quarter_end_q3(self):
        assert _quarter_end(2024, 3) == date(2024, 9, 30)

    def test_quarter_end_q4(self):
        assert _quarter_end(2024, 4) == date(2024, 12, 31)

    def test_date_to_quarter_jan(self):
        assert _date_to_quarter(date(2024, 1, 15)) == (2024, 1)

    def test_date_to_quarter_apr(self):
        assert _date_to_quarter(date(2024, 4, 1)) == (2024, 2)

    def test_date_to_quarter_oct(self):
        assert _date_to_quarter(date(2024, 10, 31)) == (2024, 4)

    def test_quarter_label_format(self):
        assert _quarter_label(date(2024, 12, 31)) == "12312024"
        assert _quarter_label(date(2024, 3, 31)) == "03312024"

    def test_thousands_to_millions(self):
        assert _thousands_to_millions(1_000.0) == 1.0
        assert _thousands_to_millions(3_742_567_000.0) == 3_742_567.0
        assert _thousands_to_millions(0.0) == 0.0

    def test_is_ratio_field_true(self):
        assert _is_ratio_field("RCON7273") is True  # CET1 ratio
        assert _is_ratio_field("RCON7274") is True  # Tier 1 ratio
        assert _is_ratio_field("RCON7275") is True  # Total capital ratio
        assert _is_ratio_field("RCON7204") is True  # Leverage ratio
        assert _is_ratio_field("RCFD7204") is True  # Leverage ratio (consolidated)

    def test_is_ratio_field_false(self):
        assert _is_ratio_field("RCFD2170") is False  # Total assets
        assert _is_ratio_field("RCFAP742") is False  # CET1 capital (dollar amount)
        assert _is_ratio_field("RCFD2122") is False  # Loans

    def test_safe_float_basic(self):
        assert ffiec_safe_float(42.0) == 42.0
        assert ffiec_safe_float("42.5") == 42.5
        assert ffiec_safe_float(0) == 0.0

    def test_safe_float_missing(self):
        assert ffiec_safe_float(None) is None
        assert ffiec_safe_float("") is None
        assert ffiec_safe_float("nan") is None
        assert ffiec_safe_float("n/a") is None
        assert ffiec_safe_float("--") is None

    def test_safe_float_nan(self):
        assert ffiec_safe_float(float("nan")) is None

    def test_safe_float_invalid_string(self):
        assert ffiec_safe_float("not_a_number") is None


# ── FFIEC Fetcher Construction and Basic Tests ───────────────────


class TestFFIECFetcher:
    """Tests for FFIECFetcher class."""

    def test_source_is_ffiec(self, tmp_path):
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        assert fetcher.source == "ffiec"

    def test_available_fields(self, tmp_path):
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        fields = fetcher.available_fields()
        assert len(fields) == 21
        assert "cet1_ratio" in fields
        assert "total_assets" in fields
        assert "leverage_ratio" in fields
        assert "us_treasury_htm" in fields

    def test_fetch_no_data_returns_error(self, tmp_path):
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        result = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert not result.success
        assert "No FFIEC bulk data" in result.error

    def test_load_tsv_and_fetch(self, tmp_path):
        """Load synthetic TSV data and extract fields for one bank."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)

        # Synthetic TSV for Schedule RC (balance sheet)
        tsv_rc = (
            "IDRSSD\tRCFD2170\tRCFD2948\tRCFD3210\tRCFD3545\n"
            "852218\t3742567000\t3400000000\t342567000\t500000000\n"
            "480228\t2500000000\t2300000000\t200000000\t300000000\n"
        )
        fetcher.load_tsv_data(tsv_rc, "RC", date(2024, 12, 31))

        result = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert result.success
        assert result.filing is not None
        assert result.filing.source == "ffiec"
        assert "852218" in result.filing.filing_id

        # Check total assets extracted and converted from thousands to millions
        ta = result.get_field("total_assets")
        assert ta is not None
        assert ta.value == 3_742_567.0  # 3,742,567,000 thousands / 1000
        assert ta.unit == "usd_mn"
        assert ta.extraction_method == ExtractionMethod.FFIEC_BULK

    def test_ratio_fields_pass_through(self, tmp_path):
        """Capital ratios stored as decimal fractions should NOT be divided."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)

        tsv_rcr = (
            "IDRSSD\tRCON7273\tRCON7274\tRCON7275\tRCON7204\n"
            "852218\t0.152\t0.167\t0.189\t0.081\n"
        )
        fetcher.load_tsv_data(tsv_rcr, "RC-R", date(2024, 12, 31))

        result = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert result.success

        cet1 = result.get_field("cet1_ratio")
        assert cet1 is not None
        assert cet1.value == 0.152  # Pass-through, not divided
        assert cet1.unit == "ratio"
        assert cet1.ffiec_mdrm == "RCON7273"

        lev = result.get_field("leverage_ratio")
        assert lev is not None
        assert lev.value == 0.081

    def test_rssd_not_found(self, tmp_path):
        """Unknown RSSD ID returns failure."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        tsv = "IDRSSD\tRCFD2170\n852218\t1000000\n"
        fetcher.load_tsv_data(tsv, "RC", date(2024, 12, 31))

        result = fetcher.fetch_institution("999999", date(2024, 12, 31))
        assert not result.success
        assert "not found" in result.error

    def test_multiple_schedules(self, tmp_path):
        """Data from multiple schedules (RC + RC-R) should merge."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)

        tsv_rc = "IDRSSD\tRCFD2170\n852218\t3742567000\n"
        tsv_rcr = "IDRSSD\tRCON7273\n852218\t0.152\n"
        fetcher.load_tsv_data(tsv_rc, "RC", date(2024, 12, 31))
        fetcher.load_tsv_data(tsv_rcr, "RC-R", date(2024, 12, 31))

        result = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert result.success
        assert result.get_field("total_assets") is not None
        assert result.get_field("cet1_ratio") is not None

    def test_fetch_history(self, tmp_path):
        """fetch_history returns multiple quarters when data available."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)

        for q_end in [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30)]:
            tsv = "IDRSSD\tRCFD2170\n852218\t3000000000\n"
            fetcher.load_tsv_data(tsv, "RC", q_end)

        results = fetcher.fetch_history("852218", date(2024, 1, 1), date(2024, 12, 31))
        assert len(results) == 3

    def test_sha256_deterministic(self, tmp_path):
        """Filing SHA-256 should be deterministic for same inputs."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        tsv = "IDRSSD\tRCFD2170\n852218\t1000000\n"
        fetcher.load_tsv_data(tsv, "RC", date(2024, 12, 31))

        r1 = fetcher.fetch_institution("852218", date(2024, 12, 31))
        r2 = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert r1.filing.sha256 == r2.filing.sha256

    def test_securities_fields(self, tmp_path):
        """Sovereign holdings fields from Schedule RC-B."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)

        tsv_rcb = (
            "IDRSSD\tRCFD0211\tRCFD1287\tRCFD1754\tRCFD1773\n"
            "852218\t50000000\t30000000\t120000000\t200000000\n"
        )
        fetcher.load_tsv_data(tsv_rcb, "RC-B", date(2024, 12, 31))

        result = fetcher.fetch_institution("852218", date(2024, 12, 31))
        assert result.success

        htm = result.get_field("us_treasury_htm")
        assert htm is not None
        assert htm.value == 50_000.0  # 50,000,000 thousands / 1000
        assert htm.ffiec_mdrm == "RCFD0211"

    def test_schedule_detection(self, tmp_path):
        """_detect_schedule correctly identifies schedule from filename."""
        fetcher = FFIECFetcher(cache_dir=tmp_path)
        assert fetcher._detect_schedule("FFIEC_CDR_Call_Schedule_RC_20241231.txt") == "RC"
        assert fetcher._detect_schedule("FFIEC_CDR_Call_Schedule_RC-R_20241231.txt") == "RC-R"
        assert fetcher._detect_schedule("FFIEC_CDR_Call_Schedule_RC-B_20241231.txt") == "RC-B"
        assert fetcher._detect_schedule("FFIEC_CDR_Call_Schedule_RI_20241231.txt") == "RI"
        assert fetcher._detect_schedule("README.txt") is None


# ── EBA Fetcher Tests ────────────────────────────────────────────


class TestEBAHelpers:
    """Tests for EBA fetcher helper functions."""

    def test_safe_float_with_comma(self):
        """EBA CSVs may have comma-separated thousands."""
        assert eba_safe_float("1,234,567") == 1_234_567.0

    def test_safe_float_missing(self):
        assert eba_safe_float(None) is None
        assert eba_safe_float("") is None
        assert eba_safe_float("null") is None

    def test_find_column_case_insensitive(self):
        cols = ["LEI_CODE", "Country_Code", "CET1_Ratio", "Total_Assets"]
        assert _find_column(cols, ("lei_code", "lei")) == "LEI_CODE"
        assert _find_column(cols, ("country_code",)) == "Country_Code"
        assert _find_column(cols, ("nonexistent",)) is None

    def test_find_column_partial_match(self):
        cols = ["Bank_LEI_Code_2024", "CET1_Capital_Ratio_Dec"]
        assert _find_column(cols, ("lei",)) == "Bank_LEI_Code_2024"
        assert _find_column(cols, ("cet1",)) == "CET1_Capital_Ratio_Dec"

    def test_exercise_metadata(self):
        assert 2024 in EBA_EXERCISE_METADATA
        assert 2018 in EBA_EXERCISE_METADATA
        assert "asset_id" in EBA_EXERCISE_METADATA[2024]
        assert "reference_dates" in EBA_EXERCISE_METADATA[2024]


class TestEBAFetcher:
    """Tests for EBAFetcher class."""

    def test_source_is_eba(self, tmp_path):
        fetcher = EBAFetcher(cache_dir=tmp_path)
        assert fetcher.source == "eba"

    def test_available_fields(self, tmp_path):
        fetcher = EBAFetcher(cache_dir=tmp_path)
        fields = fetcher.available_fields()
        assert len(fields) == 15
        assert "cet1_ratio" in fields
        assert "sovereign_exposure_carrying" in fields
        assert "npl_ratio" in fields

    def test_no_data_returns_error(self, tmp_path):
        fetcher = EBAFetcher(cache_dir=tmp_path)
        result = fetcher.fetch_institution(
            "R0MUWSFPU8MPRO8K5P83",  # BNP Paribas
            date(2024, 6, 30),
        )
        assert not result.success
        assert "not found" in result.error

    def test_load_oth_csv_and_fetch(self, tmp_path):
        """Load synthetic tr_oth.csv and extract capital fields."""
        fetcher = EBAFetcher(cache_dir=tmp_path)

        csv_oth = (
            "LEI_CODE,Country_Code,CET1_Ratio,Tier1_Ratio,Total_Capital_Ratio,"
            "Total_REA,Leverage_Ratio,Total_Assets,CET1_Capital,Total_Own_Funds,"
            "Net_Income,NPL_Ratio,Period\n"
            "R0MUWSFPU8MPRO8K5P83,FR,13.8,15.2,17.4,"
            "643000,5.1,2591000,88734,111882,"
            "9400,2.3,2024-06\n"
        )
        fetcher.load_csv_data(csv_oth, "tr_oth", 2024)

        result = fetcher.fetch_institution(
            "R0MUWSFPU8MPRO8K5P83", date(2024, 6, 30)
        )
        assert result.success
        assert result.filing is not None
        assert result.filing.source == "eba"
        assert "R0MUWSFPU8MPRO8K5P83" in result.filing.filing_id

        cet1 = result.get_field("cet1_ratio")
        assert cet1 is not None
        assert cet1.value == 13.8  # Percentage format
        assert cet1.unit == "pct"

        ta = result.get_field("total_assets")
        assert ta is not None
        assert ta.value == 2_591_000.0  # Already in millions EUR

    def test_load_sov_csv_and_fetch(self, tmp_path):
        """Load synthetic tr_sov.csv and extract sovereign exposures."""
        fetcher = EBAFetcher(cache_dir=tmp_path)

        # First load tr_oth so the bank is found
        csv_oth = (
            "LEI_CODE,CET1_Ratio,Period\n"
            "R0MUWSFPU8MPRO8K5P83,13.8,2024-06\n"
        )
        fetcher.load_csv_data(csv_oth, "tr_oth", 2024)

        csv_sov = (
            "LEI_CODE,Counterparty_Country,Carrying_Amount,Net_Direct_Position,"
            "Risk_Exposure_Amount,Period\n"
            "R0MUWSFPU8MPRO8K5P83,FR,42000,38000,0,2024-06\n"
            "R0MUWSFPU8MPRO8K5P83,DE,15000,13000,750,2024-06\n"
            "R0MUWSFPU8MPRO8K5P83,IT,8000,7500,3000,2024-06\n"
        )
        fetcher.load_csv_data(csv_sov, "tr_sov", 2024)

        result = fetcher.fetch_institution(
            "R0MUWSFPU8MPRO8K5P83", date(2024, 6, 30)
        )
        assert result.success

        # Sovereign fields appended with country code
        fr_carry = result.get_field("sovereign_exposure_carrying_FR")
        assert fr_carry is not None
        assert fr_carry.value == 42_000.0

        de_carry = result.get_field("sovereign_exposure_carrying_DE")
        assert de_carry is not None
        assert de_carry.value == 15_000.0

        it_rwa = result.get_field("sovereign_exposure_rwa_IT")
        assert it_rwa is not None
        assert it_rwa.value == 3_000.0

    def test_lei_not_found(self, tmp_path):
        """Unknown LEI returns failure."""
        fetcher = EBAFetcher(cache_dir=tmp_path)
        csv_oth = "LEI_CODE,CET1_Ratio\nOTHERLEI12345678901,13.8\n"
        fetcher.load_csv_data(csv_oth, "tr_oth", 2024)

        result = fetcher.fetch_institution(
            "R0MUWSFPU8MPRO8K5P83", date(2024, 6, 30)
        )
        assert not result.success
        assert "not found" in result.error

    def test_fetch_history(self, tmp_path):
        """fetch_history iterates through exercise years."""
        fetcher = EBAFetcher(cache_dir=tmp_path)

        # Load data for 2 exercise years
        for year in (2023, 2024):
            csv_oth = (
                f"LEI_CODE,CET1_Ratio,Period\n"
                f"R0MUWSFPU8MPRO8K5P83,13.8,{year}-06\n"
            )
            fetcher.load_csv_data(csv_oth, "tr_oth", year)

        results = fetcher.fetch_history(
            "R0MUWSFPU8MPRO8K5P83",
            date(2023, 1, 1),
            date(2024, 12, 31),
        )
        assert len(results) >= 1  # At least one match


# ── Cross-Source Validation Tests ────────────────────────────────


class TestComputeDiscrepancy:
    """Tests for the discrepancy computation function."""

    def test_identical_values(self):
        assert compute_discrepancy(100.0, 100.0) == 0.0

    def test_both_zero(self):
        assert compute_discrepancy(0.0, 0.0) == 0.0

    def test_symmetric(self):
        """Discrepancy should be symmetric (order doesn't matter)."""
        d1 = compute_discrepancy(100.0, 110.0)
        d2 = compute_discrepancy(110.0, 100.0)
        assert abs(d1 - d2) < 1e-10

    def test_known_discrepancy(self):
        """10% difference between 100 and 110: avg=105, diff=10, pct=9.52%."""
        d = compute_discrepancy(100.0, 110.0)
        expected = 10.0 / 105.0 * 100.0  # ~9.524%
        assert abs(d - expected) < 0.01

    def test_one_zero_one_positive(self):
        """One value zero, one positive: should return 200%."""
        # avg = 50, diff = 100 => 100/50*100 = 200%
        assert compute_discrepancy(0.0, 100.0) == 200.0

    def test_negative_values(self):
        """Discrepancy works with negative values (net income can be negative)."""
        d = compute_discrepancy(-50.0, -55.0)
        assert d > 0.0


class TestFieldComparison:
    """Tests for FieldComparison dataclass."""

    def test_basic_comparison(self):
        fc = FieldComparison(
            field_name="total_assets",
            source_a_value=3_742_567.0,
            source_b_value=3_750_000.0,
            discrepancy_pct=0.2,
            within_tolerance=True,
            tolerance_pct=5.0,
        )
        assert fc.within_tolerance is True
        assert fc.discrepancy_pct < 5.0
        # Backward-compatible property aliases
        assert fc.edgar_value == 3_742_567.0
        assert fc.ffiec_value == 3_750_000.0

    def test_missing_source(self):
        fc = FieldComparison(
            field_name="total_assets",
            source_a_value=3_742_567.0,
            source_b_value=None,
        )
        assert fc.within_tolerance is None
        assert fc.discrepancy_pct is None


class TestCrossValidationReport:
    """Tests for CrossValidationReport."""

    def test_overall_pass_all_within(self):
        report = CrossValidationReport(
            institution_id="852218",
            period="2024-12-31",
            comparisons=[
                FieldComparison(
                    field_name="total_assets",
                    discrepancy_pct=1.0,
                    within_tolerance=True,
                ),
                FieldComparison(
                    field_name="deposits",
                    discrepancy_pct=2.0,
                    within_tolerance=True,
                ),
            ],
        )
        assert report.overall_pass is True
        assert report.fields_compared == 2
        assert report.confidence_score == 1.0

    def test_overall_fail_one_outside(self):
        report = CrossValidationReport(
            institution_id="852218",
            period="2024-12-31",
            comparisons=[
                FieldComparison(
                    field_name="total_assets",
                    discrepancy_pct=1.0,
                    within_tolerance=True,
                ),
                FieldComparison(
                    field_name="loans",
                    discrepancy_pct=15.0,
                    within_tolerance=False,
                ),
            ],
        )
        assert report.overall_pass is False
        assert report.confidence_score == 0.5

    def test_no_comparisons(self):
        report = CrossValidationReport(
            institution_id="852218",
            period="2024-12-31",
        )
        assert report.overall_pass is False
        assert report.confidence_score == 0.0
        assert report.fields_compared == 0


class TestValidateCrossSource:
    """Tests for the full cross-source validation function."""

    def test_matching_results(self):
        """EDGAR and FFIEC results that agree should pass validation."""
        edgar = InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id="EDGAR:test",
                institution_cik="852218",
                institution_name="JPMorgan Chase",
                source="edgar",
                filing_type="10-K",
                period_end=date(2024, 12, 31),
                sha256="a" * 64,
                parser_version="test",
            ),
            fields=[
                FieldExtraction(
                    field_name="total_assets",
                    value=3_742_567.0,
                    unit="usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.XBRL_FINANCIALS,
                ),
                FieldExtraction(
                    field_name="net_income",
                    value=48_334.0,
                    unit="usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.XBRL_FINANCIALS,
                ),
            ],
        )
        ffiec = InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id="FFIEC:test",
                institution_cik="852218",
                institution_name="RSSD-852218",
                source="ffiec",
                filing_type="Call Report (031)",
                period_end=date(2024, 12, 31),
                sha256="b" * 64,
                parser_version="test",
            ),
            fields=[
                FieldExtraction(
                    field_name="total_assets",
                    value=3_750_000.0,  # ~0.2% difference
                    unit="usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.FFIEC_BULK,
                ),
                FieldExtraction(
                    field_name="net_income",
                    value=48_500.0,  # ~0.3% difference
                    unit="usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.FFIEC_BULK,
                ),
            ],
        )

        report = validate_cross_source(edgar, ffiec)
        assert report.institution_id == "852218"
        assert report.period == "2024-12-31"

        # total_assets and net_income should be within tolerance
        ta_comp = next(
            (c for c in report.comparisons if c.field_name == "total_assets"), None
        )
        assert ta_comp is not None
        assert ta_comp.within_tolerance is True
        assert ta_comp.discrepancy_pct < 5.0

    def test_missing_fields_noted(self):
        """When one source lacks a field, it should be noted (not fail)."""
        edgar = InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id="EDGAR:test",
                institution_cik="852218",
                institution_name="Test",
                source="edgar",
                filing_type="10-K",
                period_end=date(2024, 12, 31),
                sha256="a" * 64,
                parser_version="test",
            ),
            fields=[
                FieldExtraction(
                    field_name="total_assets",
                    value=3_742_567.0,
                    unit="usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.XBRL_FINANCIALS,
                ),
            ],
        )
        ffiec = InstitutionFetchResult(
            success=True,
            fields=[],  # No fields extracted
        )

        report = validate_cross_source(edgar, ffiec)
        # total_assets should note missing FFIEC
        ta_comp = next(
            (c for c in report.comparisons if c.field_name == "total_assets"), None
        )
        assert ta_comp is not None
        assert ta_comp.within_tolerance is None
        assert "FFIEC" in ta_comp.notes


# ── Model Registry Tests ─────────────────────────────────────────


class TestEUGSIBs:
    """Tests for EU G-SIB registry."""

    def test_seven_eu_gsibs(self):
        assert len(EU_GSIBS) == 7

    def test_known_leis(self):
        assert "R0MUWSFPU8MPRO8K5P83" in EU_GSIBS  # BNP Paribas
        assert "7LTWFZYICNSX8D621K86" in EU_GSIBS  # Deutsche Bank
        assert "5493006QMFDDMYWIAM13" in EU_GSIBS  # Santander

    def test_all_have_country(self):
        for lei, info in EU_GSIBS.items():
            assert "country" in info
            assert "name" in info
            assert "fsb_bucket" in info

    def test_french_banks_count(self):
        french = [v for v in EU_GSIBS.values() if v["country"] == "FR"]
        assert len(french) == 4


class TestUKCHGSIBs:
    """Tests for UK/CH G-SIB registry."""

    def test_four_uk_ch_gsibs(self):
        assert len(UK_CH_GSIBS) == 4

    def test_known_leis(self):
        assert "MLU0ZO3ML4LN2LL2TL39" in UK_CH_GSIBS  # HSBC
        assert "BFM8T61CT2L1QCEMIK50" in UK_CH_GSIBS  # UBS


class TestAllEBAGSIBs:
    """Tests for combined EU + UK/CH registry."""

    def test_eleven_total(self):
        assert len(ALL_EBA_GSIBS) == 11

    def test_superset(self):
        for lei in EU_GSIBS:
            assert lei in ALL_EBA_GSIBS
        for lei in UK_CH_GSIBS:
            assert lei in ALL_EBA_GSIBS


class TestRSSDMapping:
    """Tests for RSSD ID <-> CIK mapping."""

    def test_all_us_gsibs_have_rssd(self):
        for cik, info in US_GSIBS.items():
            assert "rssd_bank" in info
            assert "rssd_bhc" in info
            assert info["rssd_bank"].isdigit()

    def test_reverse_lookup(self):
        assert RSSD_TO_CIK["852218"] == "0000019617"  # JPM
        assert RSSD_TO_CIK["480228"] == "0000070858"  # BAC
        assert RSSD_TO_CIK["476810"] == "0000831001"  # C

    def test_eight_entries(self):
        assert len(RSSD_TO_CIK) == 8


# ── Field Mapping Tests ──────────────────────────────────────────


class TestFFIECMappings:
    """Tests for FFIEC field mapping registry."""

    def test_ffiec_mapping_count(self):
        assert len(FFIEC_MAPPINGS) == 21

    def test_no_duplicate_field_names(self):
        names = [m.field_name for m in FFIEC_MAPPINGS]
        assert len(names) == len(set(names))

    def test_all_have_mdrm(self):
        for m in FFIEC_MAPPINGS:
            assert m.mdrm_code is not None
            assert len(m.mdrm_code) >= 7  # e.g., RCFD2170

    def test_all_have_schedule(self):
        for m in FFIEC_MAPPINGS:
            assert m.ffiec_schedule is not None
            assert m.ffiec_schedule in ("RC", "RC-R", "RC-B", "RC-C", "RC-E", "RC-L", "RI")

    def test_mdrm_lookup(self):
        m = FFIEC_MAPPING_BY_MDRM.get("RCFD2170")
        assert m is not None
        assert m.field_name == "total_assets"

    def test_field_lookup(self):
        m = FFIEC_MAPPING_BY_FIELD.get("cet1_ratio")
        assert m is not None
        assert m.mdrm_code == "RCON7273"

    def test_extraction_source(self):
        for m in FFIEC_MAPPINGS:
            assert m.extraction_source == "ffiec_bulk"

    def test_ratio_fields_have_ratio_unit(self):
        ratio_fields = ["cet1_ratio", "tier1_ratio", "total_capital_ratio", "leverage_ratio"]
        for name in ratio_fields:
            m = FFIEC_MAPPING_BY_FIELD.get(name)
            assert m is not None
            assert m.unit == "ratio"

    def test_dollar_fields_have_usd_mn_unit(self):
        dollar_fields = ["total_assets", "cet1_capital", "rwa", "total_loans_gross"]
        for name in dollar_fields:
            m = FFIEC_MAPPING_BY_FIELD.get(name)
            assert m is not None
            assert m.unit == "usd_mn"


class TestEBAMappings:
    """Tests for EBA field mapping registry."""

    def test_eba_mapping_count(self):
        assert len(EBA_MAPPINGS) == 15

    def test_no_duplicate_field_names(self):
        names = [m.field_name for m in EBA_MAPPINGS]
        assert len(names) == len(set(names))

    def test_all_have_eba_csv_file(self):
        for m in EBA_MAPPINGS:
            assert m.eba_csv_file is not None
            assert m.eba_csv_file in ("tr_oth", "tr_sov")

    def test_field_lookup(self):
        m = EBA_MAPPING_BY_FIELD.get("cet1_ratio")
        assert m is not None
        assert m.unit == "pct"
        assert m.eba_csv_file == "tr_oth"

    def test_sovereign_fields(self):
        sov_fields = [m for m in EBA_MAPPINGS if m.eba_csv_file == "tr_sov"]
        assert len(sov_fields) == 3
        for m in sov_fields:
            assert "sovereign" in m.field_name

    def test_extraction_source(self):
        for m in EBA_MAPPINGS:
            assert m.extraction_source == "eba_csv"

    def test_ratio_fields_have_pct_unit(self):
        """EBA ratios are in percentage format (not decimal)."""
        ratio_fields = ["cet1_ratio", "tier1_ratio", "total_capital_ratio",
                        "leverage_ratio", "npl_ratio"]
        for name in ratio_fields:
            m = EBA_MAPPING_BY_FIELD.get(name)
            assert m is not None
            assert m.unit == "pct"

    def test_monetary_fields_have_eur_mn_unit(self):
        money_fields = ["rwa", "total_assets", "cet1_capital", "total_own_funds"]
        for name in money_fields:
            m = EBA_MAPPING_BY_FIELD.get(name)
            assert m is not None
            assert m.unit == "eur_mn"
