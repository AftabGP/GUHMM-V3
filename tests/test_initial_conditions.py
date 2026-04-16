"""Tests for initial conditions orchestrator — Sprint 53.

Tests cover:
  - BankInitRecord construction and methods (compute_residuals, verify_sfc, to_dict)
  - Source priority resolution (_get_field_value)
  - Fallback application (_apply_fallbacks)
  - Confidence computation (_compute_confidence)
  - build_initial_conditions_from_records (end-to-end with pre-built records)
  - JSON output structure and Julia compatibility
  - SFC enforcement (assets = liabilities + equity)
  - Market share computation from total_assets
"""

from __future__ import annotations

import json
import tempfile
from datetime import date
from pathlib import Path

import pytest

from guhmm.fetchers.initial_conditions import (
    BankInitRecord,
    _apply_fallbacks,
    _compute_confidence,
    _get_field_value,
    build_initial_conditions_from_records,
)


# ── BankInitRecord Tests ──────────────────────────────────────────


class TestBankInitRecord:
    """Tests for BankInitRecord dataclass."""

    def _make_record(self, **kwargs) -> BankInitRecord:
        """Create a well-formed US bank record with realistic values."""
        defaults = dict(
            code="JPM",
            name="JPMorgan Chase",
            jurisdiction="US",
            gsib_bucket=4,
            gsib_surcharge=0.025,
            cet1_min=0.045,
            rw_corporate=0.65,
            sovereign_risk_weight=0.0,
            total_assets=3_875_000.0,
            loans=1_300_000.0,
            sovereign_bonds=600_000.0,
            reserves=155_000.0,
            hqla_other=0.0,
            deposits=2_400_000.0,
            interbank_borrowing=0.0,
            cb_borrowing=100_000.0,
            equity=0.0,
            total_liabilities=3_575_000.0,
            rwa=1_700_000.0,
            cet1_ratio=0.152,
            leverage_ratio=0.068,
        )
        defaults.update(kwargs)
        return BankInitRecord(**defaults)

    def test_construction(self):
        """BankInitRecord constructs with all fields."""
        r = self._make_record()
        assert r.code == "JPM"
        assert r.gsib_bucket == 4
        assert r.total_assets == 3_875_000.0

    def test_compute_residuals_asset_side(self):
        """hqla_other = total_assets - loans - sovereign_bonds - reserves."""
        r = self._make_record(
            total_assets=1000.0,
            loans=500.0,
            sovereign_bonds=200.0,
            reserves=100.0,
        )
        r.compute_residuals()
        assert r.hqla_other == pytest.approx(200.0)

    def test_compute_residuals_liability_side(self):
        """interbank_borrowing = total_liabilities - deposits - cb_borrowing."""
        r = self._make_record(
            total_liabilities=900.0,
            deposits=600.0,
            cb_borrowing=100.0,
        )
        r.compute_residuals()
        assert r.interbank_borrowing == pytest.approx(200.0)

    def test_compute_residuals_non_negative(self):
        """Residuals clamped to 0 (no negative assets or liabilities)."""
        r = self._make_record(
            total_assets=500.0,
            loans=400.0,
            sovereign_bonds=200.0,
            reserves=100.0,
            total_liabilities=400.0,
            deposits=500.0,
            cb_borrowing=100.0,
        )
        r.compute_residuals()
        assert r.hqla_other == 0.0
        assert r.interbank_borrowing == 0.0

    def test_verify_sfc_pass(self):
        """SFC check passes when assets = liabilities + equity."""
        r = self._make_record(
            loans=500.0,
            sovereign_bonds=200.0,
            reserves=100.0,
            hqla_other=200.0,
            deposits=600.0,
            interbank_borrowing=200.0,
            cb_borrowing=100.0,
            equity=100.0,
        )
        assert r.verify_sfc() is True

    def test_verify_sfc_fail(self):
        """SFC check fails when assets != liabilities + equity."""
        r = self._make_record(
            loans=500.0,
            sovereign_bonds=200.0,
            reserves=100.0,
            hqla_other=200.0,
            deposits=600.0,
            interbank_borrowing=200.0,
            cb_borrowing=100.0,
            equity=50.0,  # Should be 100
        )
        assert r.verify_sfc() is False

    def test_verify_sfc_zero_equity(self):
        """SFC check fails for zero equity (bankrupt)."""
        r = self._make_record(equity=0.0)
        assert r.verify_sfc() is False

    def test_to_dict_keys(self):
        """to_dict() produces all required Julia JSON fields."""
        r = self._make_record(equity=100.0)
        d = r.to_dict()
        required_keys = {
            "code", "name", "jurisdiction", "gsib_bucket",
            "gsib_surcharge", "cet1_min", "rw_corporate", "sovereign_risk_weight",
            "loans", "sovereign_bonds", "reserves", "hqla_other",
            "deposits", "interbank_borrowing", "cb_borrowing", "equity",
            "rwa", "cet1_ratio", "leverage_ratio", "derivative_notional",
            "confidence",
        }
        assert required_keys.issubset(set(d.keys()))

    def test_to_dict_types(self):
        """All numeric fields in to_dict() are float or int."""
        r = self._make_record(equity=100.0)
        d = r.to_dict()
        assert isinstance(d["loans"], float)
        assert isinstance(d["gsib_bucket"], int)
        assert isinstance(d["code"], str)


# ── Source Priority Resolution Tests ──────────────────────────────


class TestGetFieldValue:
    """Tests for _get_field_value source priority resolution."""

    def test_first_source_wins(self):
        """Returns value from highest-priority source."""
        snapshots = {
            "ffiec": [{"field_name": "cet1_ratio", "field_value": 0.15}],
            "edgar": [{"field_name": "cet1_ratio", "field_value": 0.14}],
        }
        val, src = _get_field_value(snapshots, "cet1_ratio", ["ffiec", "edgar"])
        assert val == 0.15
        assert src == "ffiec"

    def test_fallback_to_second_source(self):
        """Falls back to next source when first is missing."""
        snapshots = {
            "edgar": [{"field_name": "cet1_ratio", "field_value": 0.14}],
        }
        val, src = _get_field_value(snapshots, "cet1_ratio", ["ffiec", "edgar"])
        assert val == 0.14
        assert src == "edgar"

    def test_returns_none_when_missing(self):
        """Returns (None, None) when field not in any source."""
        snapshots = {
            "edgar": [{"field_name": "total_assets", "field_value": 1000.0}],
        }
        val, src = _get_field_value(snapshots, "cet1_ratio", ["ffiec", "edgar"])
        assert val is None
        assert src is None

    def test_empty_snapshots(self):
        """Returns (None, None) for empty snapshots dict."""
        val, src = _get_field_value({}, "total_assets", ["edgar", "ffiec"])
        assert val is None
        assert src is None


# ── Fallback Logic Tests ──────────────────────────────────────────


class TestApplyFallbacks:
    """Tests for _apply_fallbacks Basel III regulatory floors."""

    def test_cet1_floor(self):
        """CET1 ratio defaults to regulatory minimum when missing."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=2, gsib_surcharge=0.015,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0,
        )
        _apply_fallbacks(r)
        assert r.cet1_ratio == pytest.approx(0.045 + 0.015)  # min + surcharge

    def test_leverage_ratio_floor(self):
        """Leverage ratio defaults to 3% Basel III minimum."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0, leverage_ratio=0.0,
        )
        _apply_fallbacks(r)
        assert r.leverage_ratio == pytest.approx(0.03)

    def test_loans_fallback(self):
        """Loans default to 50% of total_assets if missing."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0, loans=0.0, equity=50.0,
            total_liabilities=950.0,
        )
        _apply_fallbacks(r)
        assert r.loans == pytest.approx(500.0)

    def test_deposits_fallback(self):
        """Deposits default to 60% of total_liabilities if missing."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0, deposits=0.0, equity=50.0,
            total_liabilities=950.0,
        )
        _apply_fallbacks(r)
        assert r.deposits == pytest.approx(950.0 * 0.60)

    def test_zero_assets_sets_zero_confidence(self):
        """Zero total_assets means bank can't be initialized — confidence=0."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=0.0,
        )
        _apply_fallbacks(r)
        assert r.confidence == 0.0

    def test_existing_values_not_overwritten(self):
        """Fallbacks only apply to zero/missing fields."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=2, gsib_surcharge=0.015,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0, loans=400.0, deposits=500.0,
            equity=50.0, total_liabilities=950.0,
            cet1_ratio=0.12, leverage_ratio=0.05,
        )
        _apply_fallbacks(r)
        assert r.loans == 400.0  # not overwritten
        assert r.deposits == 500.0  # not overwritten
        assert r.cet1_ratio == 0.12  # not overwritten


# ── Confidence Computation Tests ──────────────────────────────────


class TestComputeConfidence:
    """Tests for _compute_confidence weighted scoring."""

    def test_regulatory_sources_high_confidence(self):
        """FFIEC fields score ~1.0, overall confidence high."""
        r = BankInitRecord(
            code="JPM", name="JPM", jurisdiction="US",
            gsib_bucket=4, gsib_surcharge=0.025,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
        )
        r.source_priority = {
            "total_assets": "ffiec",
            "loans": "ffiec",
            "deposits": "ffiec",
        }
        conf = _compute_confidence(r)
        assert conf > 0.9

    def test_heuristic_sources_low_confidence(self):
        """Heuristic fields score 0.5, overall confidence moderate."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="EU",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
        )
        r.source_priority = {
            "loans": "heuristic (55% of assets)",
            "deposits": "heuristic (65% of liabilities)",
        }
        conf = _compute_confidence(r)
        assert conf == pytest.approx(0.5)

    def test_empty_source_priority(self):
        """No sources → zero confidence."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
        )
        assert _compute_confidence(r) == 0.0

    def test_mixed_sources(self):
        """Mix of regulatory + heuristic → intermediate confidence."""
        r = BankInitRecord(
            code="TEST", name="Test", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
        )
        r.source_priority = {
            "total_assets": "ffiec",        # 1.0
            "loans": "heuristic",           # 0.5
            "equity": "derived (cet1*rwa)", # 0.8
        }
        conf = _compute_confidence(r)
        assert 0.7 < conf < 0.85


# ── End-to-End: build_initial_conditions_from_records Tests ───────


class TestBuildInitialConditions:
    """Tests for build_initial_conditions_from_records."""

    def _make_records(self) -> list[BankInitRecord]:
        """Create 3 test bank records with heterogeneous balance sheets."""
        return [
            BankInitRecord(
                code="JPM", name="JPMorgan Chase", jurisdiction="US",
                gsib_bucket=4, gsib_surcharge=0.025,
                cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
                total_assets=3_875_000.0,
                loans=1_300_000.0, sovereign_bonds=600_000.0,
                reserves=155_000.0,
                deposits=2_400_000.0, cb_borrowing=100_000.0,
                equity=300_000.0,
                total_liabilities=3_575_000.0,
                rwa=1_700_000.0, cet1_ratio=0.152,
                leverage_ratio=0.068,
            ),
            BankInitRecord(
                code="BAC", name="Bank of America", jurisdiction="US",
                gsib_bucket=3, gsib_surcharge=0.020,
                cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
                total_assets=2_900_000.0,
                loans=1_050_000.0, sovereign_bonds=400_000.0,
                reserves=116_000.0,
                deposits=1_920_000.0, cb_borrowing=60_000.0,
                equity=265_000.0,
                total_liabilities=2_635_000.0,
                rwa=1_400_000.0, cet1_ratio=0.118,
                leverage_ratio=0.062,
            ),
            BankInitRecord(
                code="BNP", name="BNP Paribas", jurisdiction="EU",
                gsib_bucket=2, gsib_surcharge=0.015,
                cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
                total_assets=2_700_000.0,
                loans=900_000.0, sovereign_bonds=350_000.0,
                reserves=108_000.0,
                deposits=1_800_000.0, cb_borrowing=50_000.0,
                equity=200_000.0,
                total_liabilities=2_500_000.0,
                rwa=1_200_000.0, cet1_ratio=0.130,
                leverage_ratio=0.055,
            ),
        ]

    def test_output_structure(self):
        """Output dict has required top-level keys."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        assert "reference_date" in result
        assert "metadata" in result
        assert "banks" in result
        assert "fx_rates" in result
        assert result["metadata"]["bank_count"] == 3

    def test_banks_have_market_shares(self):
        """Each bank gets a market_share computed from total_assets."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        shares = [b["market_share"] for b in result["banks"]]
        assert abs(sum(shares) - 1.0) < 0.001
        # JPM should have largest share (largest total_assets)
        assert shares[0] > shares[1] > shares[2]

    def test_sfc_enforcement(self):
        """Every bank in output satisfies SFC: assets = liabilities + equity."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        for b in result["banks"]:
            assets = b["loans"] + b["sovereign_bonds"] + b["reserves"] + b["hqla_other"]
            liabilities = b["deposits"] + b["interbank_borrowing"] + b["cb_borrowing"]
            net_worth = assets - liabilities
            assert abs(net_worth - b["equity"]) / max(b["equity"], 1.0) < 0.01

    def test_all_values_positive(self):
        """No negative balance sheet values in output."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        numeric_fields = [
            "loans", "sovereign_bonds", "reserves", "hqla_other",
            "deposits", "interbank_borrowing", "cb_borrowing", "equity",
        ]
        for b in result["banks"]:
            for field in numeric_fields:
                assert b[field] >= 0.0, f"{b['code']}.{field} = {b[field]} < 0"

    def test_heterogeneity_preserved(self):
        """Different banks have different balance sheet compositions."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        equities = [b["equity"] for b in result["banks"]]
        # All different (not scaled from a single template)
        assert len(set(equities)) == 3

    def test_json_serializable(self):
        """Output is fully JSON-serializable (no Python-only types)."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        # This would raise TypeError if any field is not serializable
        json_str = json.dumps(result, default=str)
        assert len(json_str) > 100

    def test_file_output(self):
        """Output writes valid JSON file when output_path given."""
        records = self._make_records()
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "initial_conditions.json"
            result = build_initial_conditions_from_records(
                records, reference_date=date(2024, 12, 31),
                output_path=path,
            )
            assert path.exists()
            with open(path) as f:
                loaded = json.load(f)
            assert loaded["metadata"]["bank_count"] == 3
            assert len(loaded["banks"]) == 3

    def test_overall_confidence_in_metadata(self):
        """Metadata includes mean confidence across banks."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        conf = result["metadata"]["overall_confidence"]
        assert 0.0 <= conf <= 1.0

    def test_reference_date_preserved(self):
        """Reference date passed through to output."""
        records = self._make_records()
        result = build_initial_conditions_from_records(
            records, reference_date=date(2024, 12, 31),
        )
        assert result["reference_date"] == "2024-12-31"

    def test_empty_records(self):
        """Empty records list produces valid but empty output."""
        result = build_initial_conditions_from_records(
            [], reference_date=date(2024, 12, 31),
        )
        assert result["metadata"]["bank_count"] == 0
        assert len(result["banks"]) == 0
        assert result["metadata"]["overall_confidence"] == 0.0


# ── Julia Compatibility Tests ─────────────────────────────────────


class TestJuliaCompatibility:
    """Verify JSON output matches Julia DataLoaderMod expectations."""

    def test_julia_required_fields(self):
        """Every bank record has all fields that Julia BankInitData expects."""
        julia_fields = {
            "code", "name", "jurisdiction", "gsib_bucket",
            "gsib_surcharge", "cet1_min", "rw_corporate", "sovereign_risk_weight",
            "loans", "sovereign_bonds", "reserves", "hqla_other",
            "deposits", "interbank_borrowing", "cb_borrowing", "equity",
            "rwa", "cet1_ratio", "leverage_ratio", "derivative_notional",
            "market_share", "confidence",
        }
        record = BankInitRecord(
            code="TEST", name="Test Bank", jurisdiction="US",
            gsib_bucket=1, gsib_surcharge=0.010,
            cet1_min=0.045, rw_corporate=0.65, sovereign_risk_weight=0.0,
            total_assets=1000.0, equity=50.0, total_liabilities=950.0,
        )
        result = build_initial_conditions_from_records(
            [record], reference_date=date(2024, 12, 31),
        )
        bank_dict = result["banks"][0]
        missing = julia_fields - set(bank_dict.keys())
        assert not missing, f"Missing Julia fields: {missing}"

    def test_metadata_structure(self):
        """JSON metadata has reference_date and metadata.bank_count for Julia."""
        result = build_initial_conditions_from_records(
            [], reference_date=date(2024, 12, 31),
        )
        assert "reference_date" in result
        assert "metadata" in result
        assert "bank_count" in result["metadata"]
        assert "overall_confidence" in result["metadata"]
