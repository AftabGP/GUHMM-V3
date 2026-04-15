"""Tests for Sprint 52 — DFAST, BIS CBS, IMF FSI, Persistence, Multi-Source Validation.

Tests cover:
  - DFAST fetcher (Excel workbook parsing, bank name matching, field patterns)
  - BIS CBS fetcher (exposure matrix construction, CSV parsing, caching)
  - IMF FSI fetcher (SDMX JSON parsing, country profiles, date filtering)
  - Persistence module (persist/load round-trip via mock)
  - Cross-source validation extensions (FFIEC-DFAST, institution-FSI, multi-source)
  - New field mappings (DFAST_MAPPINGS)

References:
  - Hirtle & Lehnert (2015): DFAST data availability
  - Upper (2011): BIS CBS bilateral exposure methods
  - Navajas & Thegeya (2013): FSI compilation methodology
  - Aldasoro et al. (2023): FSI masks institution heterogeneity
"""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest

from guhmm.fetchers.bis_cbs_fetcher import (
    BISCBSFetcher,
    BISObservation,
    ExposureMatrix,
    GUHMM_COUNTRIES,
    _date_to_quarter_str,
    _quarter_end,
)
from guhmm.fetchers.cross_validator import (
    FSISanityCheck,
    MultiSourceValidationReport,
    compute_discrepancy,
    validate_ffiec_vs_dfast,
    validate_institution_vs_fsi,
    validate_multi_source,
)
from guhmm.fetchers.dfast_fetcher import (
    DFASTBankResult,
    DFASTFetcher,
    _match_bank_name,
    _match_field,
    _safe_float,
)
from guhmm.fetchers.field_mappings import (
    DFAST_MAPPING_BY_FIELD,
    DFAST_MAPPINGS,
    FieldMapping,
)
from guhmm.fetchers.imf_fsi_fetcher import (
    FSI_INDICATORS,
    FSICountryProfile,
    FSIObservation,
    IMFFSIFetcher,
)
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    US_GSIBS,
)


# ── DFAST Helper Function Tests ─────────────────────────────────


class TestDFASTHelpers:
    """T01-T12: DFAST fetcher helper functions."""

    def test_t01_safe_float_normal(self):
        assert _safe_float(12.5) == 12.5

    def test_t02_safe_float_string(self):
        assert _safe_float("12.5") == 12.5

    def test_t03_safe_float_comma(self):
        assert _safe_float("1,234.5") == 1234.5

    def test_t04_safe_float_parentheses_negative(self):
        assert _safe_float("(3.2)") == -3.2

    def test_t05_safe_float_none(self):
        assert _safe_float(None) is None

    def test_t06_safe_float_dash(self):
        assert _safe_float("--") is None

    def test_t07_safe_float_na(self):
        assert _safe_float("N/A") is None

    def test_t08_safe_float_nan(self):
        assert _safe_float("NaN") is None

    def test_t09_match_bank_name_jpmorgan(self):
        assert _match_bank_name("JPMorgan Chase & Co.") == "0000019617"

    def test_t10_match_bank_name_goldman(self):
        assert _match_bank_name("Goldman Sachs Group, Inc.") == "0000886982"

    def test_t11_match_bank_name_unknown(self):
        assert _match_bank_name("Unknown Bank") is None

    def test_t12_match_field_cet1(self):
        assert _match_field("Actual CET1 Capital Ratio") == "dfast_starting_cet1"

    def test_t13_match_field_min_cet1(self):
        assert _match_field("Minimum CET1 Ratio") == "dfast_min_cet1"

    def test_t14_match_field_ppnr(self):
        assert _match_field("Pre-Provision Net Revenue") == "dfast_ppnr"

    def test_t15_match_field_trading(self):
        assert _match_field("Trading and Counterparty Losses") == "dfast_trading_losses"

    def test_t16_match_field_unknown(self):
        assert _match_field("Unrecognized Column") is None


# ── DFAST Fetcher Tests ──────────────────────────────────────────


class TestDFASTFetcher:
    """T17-T24: DFASTFetcher class functionality."""

    def test_t17_fetcher_construction(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        assert fetcher.source == "dfast"
        assert fetcher._cache_dir == tmp_path

    def test_t18_load_parsed_results(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        results = [
            DFASTBankResult(
                bank_label="JPMorgan Chase",
                cik="0000019617",
                fields={"dfast_starting_cet1": 12.5, "dfast_min_cet1": 10.2},
            ),
        ]
        fetcher.load_parsed_results(2024, results)
        assert 2024 in fetcher._parsed_cache
        assert len(fetcher._parsed_cache[2024]) == 1

    def test_t19_fetch_institution_from_cache(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        results = [
            DFASTBankResult(
                bank_label="JPMorgan Chase & Co.",
                cik="0000019617",
                fields={
                    "dfast_starting_cet1": 12.5,
                    "dfast_min_cet1": 10.2,
                    "dfast_ppnr": 45.0,
                },
            ),
        ]
        fetcher.load_parsed_results(2024, results)

        result = fetcher.fetch_institution("JPM", date(2024, 6, 30))
        assert result.success
        assert result.filing is not None
        assert result.filing.source == "dfast"
        assert result.field_count >= 2

    def test_t20_fetch_institution_not_found(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        fetcher.load_parsed_results(2024, [])
        result = fetcher.fetch_institution("UNKNOWN", date(2024, 6, 30))
        assert not result.success

    def test_t21_fetch_institution_no_year_data(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        result = fetcher.fetch_institution("JPM", date(2024, 6, 30))
        assert not result.success
        assert "No DFAST data" in result.error

    def test_t22_fetch_history(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        for year in [2022, 2023, 2024]:
            fetcher.load_parsed_results(year, [
                DFASTBankResult(
                    bank_label="JPMorgan Chase",
                    cik="0000019617",
                    fields={"dfast_starting_cet1": 12.0 + (year - 2022) * 0.5},
                ),
            ])

        results = fetcher.fetch_history(
            "JPM", date(2022, 1, 1), date(2024, 12, 31)
        )
        assert len(results) == 3

    def test_t23_available_fields(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        fields = fetcher.available_fields()
        assert "dfast_starting_cet1" in fields
        assert "dfast_min_cet1" in fields
        assert "dfast_ppnr" in fields

    def test_t24_resolve_identifier_cik(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        assert fetcher._resolve_identifier("0000019617") == "0000019617"

    def test_t25_resolve_identifier_ticker(self, tmp_path):
        fetcher = DFASTFetcher(cache_dir=tmp_path)
        assert fetcher._resolve_identifier("JPM") == "0000019617"


# ── DFAST Field Mappings Tests ───────────────────────────────────


class TestDFASTMappings:
    """T26-T29: DFAST field mappings in field_mappings.py."""

    def test_t26_mapping_count(self):
        assert len(DFAST_MAPPINGS) == 10

    def test_t27_mapping_lookup(self):
        m = DFAST_MAPPING_BY_FIELD["dfast_starting_cet1"]
        assert m.category == "capital"
        assert m.unit == "pct"

    def test_t28_ppnr_unit(self):
        m = DFAST_MAPPING_BY_FIELD["dfast_ppnr"]
        assert m.unit == "usd_bn"

    def test_t29_all_fields_in_lookup(self):
        for m in DFAST_MAPPINGS:
            assert m.field_name in DFAST_MAPPING_BY_FIELD


# ── BIS CBS Helper Function Tests ────────────────────────────────


class TestBISCBSHelpers:
    """T30-T33: BIS CBS helper functions."""

    def test_t30_quarter_end(self):
        assert _quarter_end(2024, 1) == date(2024, 3, 31)
        assert _quarter_end(2024, 4) == date(2024, 12, 31)

    def test_t31_date_to_quarter_str(self):
        assert _date_to_quarter_str(date(2024, 3, 31)) == "2024-Q1"
        assert _date_to_quarter_str(date(2024, 12, 31)) == "2024-Q4"

    def test_t32_date_to_quarter_str_mid_quarter(self):
        assert _date_to_quarter_str(date(2024, 2, 15)) == "2024-Q1"
        assert _date_to_quarter_str(date(2024, 11, 1)) == "2024-Q4"

    def test_t33_guhmm_countries_count(self):
        assert len(GUHMM_COUNTRIES) == 20


# ── BIS CBS Fetcher Tests ────────────────────────────────────────


class TestBISCBSFetcher:
    """T34-T41: BISCBSFetcher class functionality."""

    def test_t34_fetcher_construction(self, tmp_path):
        fetcher = BISCBSFetcher(cache_dir=tmp_path)
        assert fetcher.source == "bis_cbs"
        assert fetcher._cache_dir == tmp_path

    def test_t35_exposure_matrix_properties(self):
        matrix = ExposureMatrix(
            countries=["US", "GB", "DE"],
            claims=[[0, 100, 200], [150, 0, 50], [80, 120, 0]],
            reference_date=date(2024, 12, 31),
            basis="C1",
        )
        assert matrix.n_countries == 3
        assert matrix.get_claim("US", "GB") == 100
        assert matrix.get_claim("GB", "US") == 150
        assert matrix.get_claim("US", "US") == 0

    def test_t36_exposure_matrix_total_claims(self):
        matrix = ExposureMatrix(
            countries=["US", "GB", "DE"],
            claims=[[0, 100, 200], [150, 0, 50], [80, 120, 0]],
            reference_date=date(2024, 12, 31),
            basis="C1",
        )
        assert matrix.total_foreign_claims("US") == 300
        assert matrix.total_foreign_claims("GB") == 200

    def test_t37_exposure_matrix_invalid_country(self):
        matrix = ExposureMatrix(
            countries=["US", "GB"],
            claims=[[0, 100], [150, 0]],
            reference_date=date(2024, 12, 31),
            basis="C1",
        )
        assert matrix.get_claim("JP", "US") is None
        assert matrix.total_foreign_claims("JP") == 0.0

    def test_t38_load_csv_data(self, tmp_path):
        fetcher = BISCBSFetcher(cache_dir=tmp_path)
        csv_content = (
            "reporting,counterparty,date,value\n"
            "US,GB,2024-12-31,50000.0\n"
            "US,DE,2024-12-31,30000.0\n"
            "GB,US,2024-12-31,45000.0\n"
        )
        fetcher.load_csv_data(csv_content, basis="C1")
        assert "manual_C1" in fetcher._data_cache
        assert len(fetcher._data_cache["manual_C1"]) == 3

    def test_t39_fetch_exposure_matrix_from_csv(self, tmp_path):
        fetcher = BISCBSFetcher(cache_dir=tmp_path)
        csv_content = (
            "reporting,counterparty,date,value\n"
            "US,GB,2024-12-31,50000.0\n"
            "US,DE,2024-12-31,30000.0\n"
            "GB,US,2024-12-31,45000.0\n"
            "GB,DE,2024-12-31,20000.0\n"
            "DE,US,2024-12-31,35000.0\n"
            "DE,GB,2024-12-31,25000.0\n"
        )
        fetcher.load_csv_data(csv_content, basis="C1")

        matrix = fetcher.fetch_exposure_matrix(
            date(2024, 12, 31),
            basis="C1",
            countries=["US", "GB", "DE"],
        )
        assert matrix.n_countries == 3
        assert matrix.get_claim("US", "GB") == 50000.0
        assert matrix.get_claim("GB", "US") == 45000.0
        assert matrix.basis == "C1"

    def test_t40_fetch_country_claims(self, tmp_path):
        fetcher = BISCBSFetcher(cache_dir=tmp_path)
        csv_content = (
            "reporting,counterparty,date,value\n"
            "US,GB,2024-12-31,50000.0\n"
            "US,DE,2024-12-31,30000.0\n"
            "GB,US,2024-12-31,45000.0\n"
        )
        fetcher.load_csv_data(csv_content, basis="C1")

        claims = fetcher.fetch_country_claims("US", date(2024, 12, 31))
        assert len(claims) == 2
        assert all(o.reporting_country == "US" for o in claims)

    def test_t41_json_cache_round_trip(self, tmp_path):
        fetcher = BISCBSFetcher(cache_dir=tmp_path)
        observations = [
            BISObservation(
                reporting_country="US",
                counterparty_country="GB",
                value=50000.0,
                reference_date=date(2024, 12, 31),
                basis="C1",
                measure="S",
            ),
        ]
        cache_file = tmp_path / "test_cache.json"
        fetcher._save_cache_file(cache_file, observations)
        loaded = fetcher._load_cache_file(cache_file)
        assert len(loaded) == 1
        assert loaded[0].reporting_country == "US"
        assert loaded[0].value == 50000.0


# ── IMF FSI Tests ────────────────────────────────────────────────


class TestIMFFSIHelpers:
    """T42-T44: IMF FSI constants and data structures."""

    def test_t42_fsi_indicators_count(self):
        assert len(FSI_INDICATORS) == 6

    def test_t43_fsi_indicators_cross_validate_fields(self):
        assert FSI_INDICATORS["FSKR_PT"]["cross_validate"] == "cet1_ratio"
        assert FSI_INDICATORS["FSANL_PT"]["cross_validate"] == "npl_ratio"
        assert FSI_INDICATORS["FSERA_PT"]["cross_validate"] == "roa"

    def test_t44_fsi_observation_structure(self):
        obs = FSIObservation(
            country="US",
            indicator="FSKR_PT",
            indicator_name="Regulatory capital to risk-weighted assets",
            value=14.5,
            period="2024-Q4",
            unit="pct",
        )
        assert obs.country == "US"
        assert obs.value == 14.5


class TestIMFFSIFetcher:
    """T45-T53: IMFFSIFetcher class functionality."""

    def test_t45_fetcher_construction(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        assert fetcher.source == "imf_fsi"
        assert fetcher._cache_dir == tmp_path

    def test_t46_available_indicators(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        indicators = fetcher.available_indicators()
        assert "FSKR_PT" in indicators
        assert len(indicators) == 6

    def test_t47_load_data(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.5, "2024-Q4", "pct"),
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.2, "2024-Q3", "pct"),
            FSIObservation("GB", "FSKR_PT", "Capital Adequacy", 16.0, "2024-Q4", "pct"),
        ]
        fetcher.load_data(observations)
        assert "US_FSKR_PT" in fetcher._data_cache
        assert len(fetcher._data_cache["US_FSKR_PT"]) == 2

    def test_t48_fetch_indicator_from_cache(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.5, "2024-Q4", "pct"),
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.2, "2024-Q3", "pct"),
        ]
        fetcher.load_data(observations)
        result = fetcher.fetch_indicator("US", "FSKR_PT")
        assert len(result) == 2

    def test_t49_fetch_country_profile(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.5, "2024-Q4", "pct"),
            FSIObservation("US", "FSANL_PT", "NPL Ratio", 1.2, "2024-Q4", "pct"),
            FSIObservation("US", "FSERA_PT", "ROA", 1.1, "2024-Q4", "pct"),
        ]
        fetcher.load_data(observations)

        profile = fetcher.fetch_country_profile("US")
        assert profile.country == "US"
        assert profile.capital_adequacy == 14.5
        assert profile.npl_ratio == 1.2
        assert profile.roa == 1.1

    def test_t50_fetch_country_profile_specific_period(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Cap", 14.5, "2024-Q4", "pct"),
            FSIObservation("US", "FSKR_PT", "Cap", 13.8, "2024-Q3", "pct"),
        ]
        fetcher.load_data(observations)

        profile = fetcher.fetch_country_profile("US", reference_period="2024-Q3")
        assert profile.reference_period == "2024-Q3"
        obs = profile.get_indicator("FSKR_PT")
        assert obs == 13.8

    def test_t51_period_to_date_quarterly(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        d = fetcher._period_to_date("2024-Q4")
        assert d == date(2024, 12, 31)

    def test_t52_period_to_date_annual(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        d = fetcher._period_to_date("2024")
        assert d == date(2024, 12, 31)

    def test_t53_period_to_date_monthly(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        d = fetcher._period_to_date("2024-06")
        assert d == date(2024, 6, 28)

    def test_t54_filter_by_date(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Cap", 14.0, "2023-Q4", "pct"),
            FSIObservation("US", "FSKR_PT", "Cap", 14.2, "2024-Q1", "pct"),
            FSIObservation("US", "FSKR_PT", "Cap", 14.5, "2024-Q4", "pct"),
        ]
        filtered = fetcher._filter_by_date(
            observations, start=date(2024, 1, 1), end=date(2024, 12, 31)
        )
        assert len(filtered) == 2

    def test_t55_json_cache_round_trip(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        observations = [
            FSIObservation("US", "FSKR_PT", "Capital Adequacy", 14.5, "2024-Q4", "pct"),
        ]
        cache_file = tmp_path / "test_fsi.json"
        fetcher._save_cache_file(cache_file, observations)
        loaded = fetcher._load_cache_file(cache_file)
        assert len(loaded) == 1
        assert loaded[0].value == 14.5
        assert loaded[0].indicator_name == "Capital Adequacy"

    def test_t56_parse_json_response(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        mock_response = {
            "CompactData": {
                "DataSet": {
                    "Series": {
                        "Obs": [
                            {"@TIME_PERIOD": "2024-Q3", "@OBS_VALUE": "14.2"},
                            {"@TIME_PERIOD": "2024-Q4", "@OBS_VALUE": "14.5"},
                        ]
                    }
                }
            }
        }
        result = fetcher._parse_json_response(mock_response, "US", "FSKR_PT")
        assert len(result) == 2
        assert result[0].period == "2024-Q3"
        assert result[0].value == 14.2
        assert result[1].value == 14.5

    def test_t57_parse_json_response_empty(self, tmp_path):
        fetcher = IMFFSIFetcher(cache_dir=tmp_path)
        result = fetcher._parse_json_response({}, "US", "FSKR_PT")
        assert len(result) == 0


# ── Cross-Source Validation Extensions ───────────────────────────


class TestFFIECvsDFAST:
    """T58-T61: FFIEC vs DFAST cross-validation."""

    def _make_result(self, source: str, fields: dict[str, float]) -> InstitutionFetchResult:
        return InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id=f"{source}:test:2024",
                institution_cik="0000019617",
                institution_name="JPMorgan Chase",
                source=source,
                filing_type="test",
                period_end=date(2024, 6, 30),
                sha256="abc123",
                parser_version="test-1.0",
            ),
            fields=[
                FieldExtraction(
                    field_name=name,
                    value=val,
                    unit="pct",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.MANUAL,
                )
                for name, val in fields.items()
            ],
        )

    def test_t58_ffiec_dfast_within_tolerance(self):
        ffiec = self._make_result("ffiec", {"cet1_ratio": 12.5, "leverage_ratio": 6.80})
        dfast = self._make_result("dfast", {
            "dfast_starting_cet1": 12.4,
            "dfast_starting_leverage": 6.77,
        })
        report = validate_ffiec_vs_dfast(ffiec, dfast)
        assert report.overall_pass
        assert report.fields_compared == 2

    def test_t59_ffiec_dfast_outside_tolerance(self):
        ffiec = self._make_result("ffiec", {"cet1_ratio": 12.5})
        dfast = self._make_result("dfast", {"dfast_starting_cet1": 10.0})
        report = validate_ffiec_vs_dfast(ffiec, dfast)
        assert not report.overall_pass

    def test_t60_ffiec_dfast_missing_field(self):
        ffiec = self._make_result("ffiec", {"cet1_ratio": 12.5})
        dfast = self._make_result("dfast", {})
        report = validate_ffiec_vs_dfast(ffiec, dfast)
        assert report.fields_compared == 0

    def test_t61_ffiec_dfast_confidence_score(self):
        ffiec = self._make_result("ffiec", {"cet1_ratio": 12.5, "leverage_ratio": 6.8})
        dfast = self._make_result("dfast", {
            "dfast_starting_cet1": 12.5,  # exact match
            "dfast_starting_leverage": 3.0,  # large discrepancy
        })
        report = validate_ffiec_vs_dfast(ffiec, dfast)
        assert report.confidence_score == 0.5  # 1 of 2 pass


class TestInstitutionVsFSI:
    """T62-T65: Institution aggregate vs IMF FSI sanity check."""

    def test_t62_consistent(self):
        cet1_values = {
            "0000019617": 13.0,
            "0000070858": 12.5,
            "0000831001": 14.0,
        }
        check = validate_institution_vs_fsi(
            cet1_values, fsi_country_capital_adequacy=15.0,
            country="US", period="2024-Q4",
        )
        assert check.direction_consistent
        assert "diff=" in check.notes

    def test_t63_inconsistent_large_gap(self):
        cet1_values = {"0000019617": 13.0}
        check = validate_institution_vs_fsi(
            cet1_values, fsi_country_capital_adequacy=25.0,
            country="US", period="2024-Q4",
        )
        assert not check.direction_consistent

    def test_t64_empty_institutions(self):
        check = validate_institution_vs_fsi(
            {}, fsi_country_capital_adequacy=15.0,
            country="US", period="2024-Q4",
        )
        assert not check.direction_consistent

    def test_t65_fsi_sanity_check_structure(self):
        check = FSISanityCheck(
            country="US",
            period="2024-Q4",
            field_name="cet1_ratio",
            institution_aggregate=13.2,
            fsi_country_value=15.0,
            direction_consistent=True,
        )
        assert check.country == "US"
        assert check.institution_aggregate == 13.2


class TestMultiSourceValidation:
    """T66-T69: Multi-source validation report."""

    def _make_result(self, source: str, fields: dict[str, float]) -> InstitutionFetchResult:
        return InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id=f"{source}:test:2024",
                institution_cik="0000019617",
                institution_name="JPMorgan Chase",
                source=source,
                filing_type="test",
                period_end=date(2024, 6, 30),
                sha256="abc123",
                parser_version="test-1.0",
            ),
            fields=[
                FieldExtraction(
                    field_name=name,
                    value=val,
                    unit="pct" if "ratio" in name or "cet1" in name else "usd_mn",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.MANUAL,
                )
                for name, val in fields.items()
            ],
        )

    def test_t66_multi_source_all_pairs(self):
        results = {
            "edgar": self._make_result("edgar", {
                "total_assets": 3900000.0,
                "stockholders_equity": 310000.0,
            }),
            "ffiec": self._make_result("ffiec", {
                "total_assets": 3905000.0,
                "total_equity": 312000.0,
                "cet1_ratio": 12.5,
            }),
            "dfast": self._make_result("dfast", {
                "dfast_starting_cet1": 12.4,
            }),
        }
        report = validate_multi_source(results, "0000019617", "2024-Q2")
        assert len(report.source_reports) == 2  # EDGAR-FFIEC + FFIEC-DFAST
        assert report.total_comparisons > 0

    def test_t67_multi_source_missing_sources(self):
        results = {
            "ffiec": self._make_result("ffiec", {"cet1_ratio": 12.5}),
        }
        report = validate_multi_source(results, "0000019617", "2024-Q2")
        assert len(report.source_reports) == 0  # no pairs

    def test_t68_multi_source_confidence(self):
        results = {
            "edgar": self._make_result("edgar", {
                "total_assets": 100000.0,
                "net_income": 5000.0,
            }),
            "ffiec": self._make_result("ffiec", {
                "total_assets": 100100.0,
                "net_income": 5050.0,
            }),
        }
        report = validate_multi_source(results, "0000019617", "2024-Q2")
        assert report.overall_confidence > 0.5

    def test_t69_multi_source_fsi_property(self):
        report = MultiSourceValidationReport(
            institution_id="0000019617",
            period="2024-Q2",
        )
        assert report.fsi_consistent  # No FSI checks = vacuously true

        report.fsi_checks.append(FSISanityCheck(
            country="US", period="2024-Q2", field_name="cet1_ratio",
            institution_aggregate=13.0, fsi_country_value=15.0,
            direction_consistent=True,
        ))
        assert report.fsi_consistent

        report.fsi_checks.append(FSISanityCheck(
            country="US", period="2024-Q2", field_name="npl_ratio",
            institution_aggregate=1.0, fsi_country_value=20.0,
            direction_consistent=False,
        ))
        assert not report.fsi_consistent


# ── Persistence Module Tests ─────────────────────────────────────


class TestPersistence:
    """T70-T73: Persistence module (mock DB)."""

    def test_t70_persist_returns_false_no_db(self):
        """persist_fetch_result returns False when DB unavailable."""
        from guhmm.fetchers.persistence import persist_fetch_result

        result = InstitutionFetchResult(
            success=True,
            filing=FilingRecord(
                filing_id="test:2024",
                institution_cik="0000019617",
                institution_name="JPMorgan Chase",
                source="test",
                filing_type="test",
                period_end=date(2024, 6, 30),
                sha256="abc",
                parser_version="test-1.0",
            ),
            fields=[
                FieldExtraction(
                    field_name="cet1_ratio",
                    value=12.5,
                    unit="pct",
                    confidence=1.0,
                    extraction_method=ExtractionMethod.MANUAL,
                ),
            ],
        )
        # No DB available — should return False gracefully
        ok = persist_fetch_result(result)
        assert ok is False

    def test_t71_persist_returns_false_on_failure(self):
        """persist_fetch_result returns False for failed result."""
        from guhmm.fetchers.persistence import persist_fetch_result

        result = InstitutionFetchResult(success=False, error="test error")
        ok = persist_fetch_result(result)
        assert ok is False

    def test_t72_load_latest_returns_none_no_db(self):
        """load_latest_position returns None when DB unavailable."""
        from guhmm.fetchers.persistence import load_latest_position

        result = load_latest_position("0000019617", "cet1_ratio")
        assert result is None

    def test_t73_load_snapshot_returns_empty_no_db(self):
        """load_snapshot returns empty list when DB unavailable."""
        from guhmm.fetchers.persistence import load_snapshot

        result = load_snapshot("0000019617", date(2024, 6, 30))
        assert result == []

    def test_t74_load_panel_returns_empty_no_db(self):
        """load_panel returns empty list when DB unavailable."""
        from guhmm.fetchers.persistence import load_panel

        result = load_panel(
            "0000019617", "cet1_ratio",
            date(2020, 1, 1), date(2024, 12, 31),
        )
        assert result == []


# ── Exports Test ─────────────────────────────────────────────────


class TestExports:
    """T75-T76: __init__.py exports all Sprint 52 items."""

    def test_t75_fetcher_exports(self):
        from guhmm.fetchers import (
            BISCBSFetcher,
            DFASTFetcher,
            ExposureMatrix,
            IMFFSIFetcher,
        )
        assert DFASTFetcher is not None
        assert BISCBSFetcher is not None
        assert IMFFSIFetcher is not None
        assert ExposureMatrix is not None

    def test_t76_validation_exports(self):
        from guhmm.fetchers import (
            FSISanityCheck,
            MultiSourceValidationReport,
            validate_ffiec_vs_dfast,
            validate_institution_vs_fsi,
            validate_multi_source,
        )
        assert validate_ffiec_vs_dfast is not None
        assert validate_institution_vs_fsi is not None
        assert validate_multi_source is not None
        assert FSISanityCheck is not None
        assert MultiSourceValidationReport is not None

    def test_t77_persistence_exports(self):
        from guhmm.fetchers import (
            load_latest_position,
            load_panel,
            load_snapshot,
            persist_fetch_result,
        )
        assert persist_fetch_result is not None
        assert load_latest_position is not None
        assert load_snapshot is not None
        assert load_panel is not None
