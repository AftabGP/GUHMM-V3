"""Tests for Sprint 54 — Consolidation Metrics.

Tests cover:
    - HHI computation (equal shares, monopoly, realistic distributions)
    - CR-k concentration ratios
    - Theil entropy and decomposition
    - Consolidation ratchet index
    - TBTF subsidy proxy
    - Taxpayer transfer accounting
    - Acquisition probability model
"""

import math

import pytest

from guhmm.consolidation.metrics import (
    ConcentrationTimeSeries,
    compute_cr_k,
    compute_hhi,
    compute_ratchet_index,
    compute_theil,
    compute_theil_decomposition,
)
from guhmm.consolidation.taxpayer import (
    TaxpayerTransferRecord,
    compute_resolution_cost,
    compute_tbtf_subsidy,
    cumulative_taxpayer_burden,
)
from guhmm.consolidation.acquisition import (
    AcquisitionProbability,
    acquisition_eligibility,
    acquisition_score,
    predict_acquirer,
)


# ── HHI Tests ──


class TestHHI:
    def test_equal_shares(self):
        """HHI for N equal firms = 10,000/N."""
        n = 29
        shares = [100.0] * n
        expected = 10_000.0 / n
        assert abs(compute_hhi(shares) - expected) < 1.0

    def test_monopoly(self):
        """HHI for single active firm = 10,000."""
        shares = [1000.0, 0.0, 0.0]
        assert compute_hhi(shares) == pytest.approx(10_000.0)

    def test_duopoly_equal(self):
        """HHI for two equal firms = 5,000."""
        shares = [50.0, 50.0]
        assert compute_hhi(shares) == pytest.approx(5_000.0)

    def test_empty(self):
        """HHI for empty list = 10,000 (degenerate)."""
        assert compute_hhi([]) == 10_000.0

    def test_all_zeros(self):
        """HHI for all-zero shares = 10,000 (degenerate)."""
        assert compute_hhi([0.0, 0.0, 0.0]) == 10_000.0

    def test_realistic_us_banking(self):
        """HHI for realistic US banking market (2006 pre-crisis)."""
        # Top-5 had ~35% share, many small banks
        shares = [10.0, 8.0, 7.0, 5.5, 4.5] + [1.0] * 65
        h = compute_hhi(shares)
        assert 200 < h < 1500  # unconcentrated

    def test_post_crisis_more_concentrated(self):
        """Post-crisis: fewer banks, higher HHI."""
        pre = [10.0, 8.0, 7.0, 5.5, 4.5] + [1.0] * 65
        # Post-crisis: top-5 absorbed ~12pp more share
        post = [16.0, 12.0, 9.0, 6.0, 4.0] + [1.0] * 53
        assert compute_hhi(post) > compute_hhi(pre)


# ── CR-k Tests ──


class TestCRk:
    def test_cr5_sums_top_5(self):
        """CR-5 correctly sums top-5 normalized shares."""
        shares = [30.0, 25.0, 20.0, 15.0, 10.0, 5.0, 3.0, 2.0]
        total = sum(shares)
        expected = (30 + 25 + 20 + 15 + 10) / total
        assert compute_cr_k(shares, k=5) == pytest.approx(expected)

    def test_cr1_is_largest(self):
        """CR-1 is the largest single share."""
        shares = [50.0, 30.0, 20.0]
        assert compute_cr_k(shares, k=1) == pytest.approx(0.5)

    def test_cr_k_larger_than_n(self):
        """CR-k with k > N returns 1.0 (all shares)."""
        shares = [50.0, 50.0]
        assert compute_cr_k(shares, k=5) == pytest.approx(1.0)

    def test_empty(self):
        """CR-k for empty = 1.0."""
        assert compute_cr_k([]) == 1.0


# ── Theil Entropy Tests ──


class TestTheil:
    def test_equal_shares_zero(self):
        """Theil entropy is 0 for perfectly equal shares."""
        shares = [50.0] * 10
        assert abs(compute_theil(shares)) < 1e-10

    def test_single_firm_zero(self):
        """Theil for single firm = 0."""
        assert compute_theil([100.0]) == 0.0

    def test_unequal_positive(self):
        """Theil > 0 for unequal distribution."""
        shares = [100.0, 50.0, 25.0, 12.5]
        assert compute_theil(shares) > 0.0

    def test_more_unequal_higher(self):
        """More unequal distribution → higher Theil."""
        mild = [30.0, 25.0, 25.0, 20.0]
        extreme = [80.0, 10.0, 5.0, 5.0]
        assert compute_theil(extreme) > compute_theil(mild)


class TestTheilDecomposition:
    def test_additivity(self):
        """between + within = total (Cetorelli 1999)."""
        shares = [100.0, 80.0, 60.0, 40.0, 30.0, 20.0]
        groups = [1, 1, 2, 2, 3, 3]
        between, within, total = compute_theil_decomposition(shares, groups)
        assert abs((between + within) - total) < 1e-6

    def test_single_group(self):
        """All same group → between = 0, within = total."""
        shares = [100.0, 50.0, 25.0]
        groups = [1, 1, 1]
        between, within, total = compute_theil_decomposition(shares, groups)
        assert abs(between) < 1e-10
        assert abs(within - total) < 1e-6

    def test_length_mismatch_raises(self):
        """Mismatched lengths raise ValueError."""
        with pytest.raises(ValueError):
            compute_theil_decomposition([1.0, 2.0], [1])


# ── Ratchet Index Tests ──


class TestRatchetIndex:
    def test_ratchet_confirmed(self):
        """Crisis increases HHI, recovery doesn't decrease — ratchet."""
        hhi_series = [500, 500, 600, 700, 700, 700]
        crisis = [(1, 3)]     # HHI: 500 → 700 = +200
        recovery = [(3, 5)]   # HHI: 700 → 700 = 0
        result = compute_ratchet_index(hhi_series, crisis, recovery)
        assert result["mean_delta_crisis"] > 0
        assert abs(result["mean_delta_recovery"]) < 1e-10
        assert result["ratchet_ratio"] == float("inf")

    def test_no_ratchet(self):
        """If recovery deconsolidates equally, ratchet ratio ≈ 1."""
        hhi_series = [500, 600, 700, 600, 500]
        crisis = [(0, 2)]     # +200
        recovery = [(2, 4)]   # -200
        result = compute_ratchet_index(hhi_series, crisis, recovery)
        assert result["ratchet_ratio"] == pytest.approx(1.0)

    def test_empty_windows(self):
        """Empty windows → zero means."""
        result = compute_ratchet_index([500, 600], [], [])
        assert result["mean_delta_crisis"] == 0.0
        assert result["n_crises"] == 0


# ── TBTF Subsidy Tests ──


class TestTBTFSubsidy:
    def test_c6_larger_than_em(self):
        """C6 bank gets larger subsidy than EM bank with same fundamentals."""
        subsidy_c6 = compute_tbtf_subsidy(
            cet1_ratio=0.06, gsib_surcharge=0.02,
            total_liabilities=5000.0, sovereign_gdp=20000.0, is_c6=True,
        )
        subsidy_em = compute_tbtf_subsidy(
            cet1_ratio=0.06, gsib_surcharge=0.02,
            total_liabilities=5000.0, sovereign_gdp=20000.0, is_c6=False,
        )
        assert subsidy_c6 > subsidy_em
        assert subsidy_c6 > 0.0
        assert subsidy_em > 0.0

    def test_well_capitalized_zero_subsidy(self):
        """Bank above all buffers gets zero subsidy."""
        subsidy = compute_tbtf_subsidy(
            cet1_ratio=0.15, gsib_surcharge=0.025,
            total_liabilities=5000.0, sovereign_gdp=20000.0, is_c6=True,
        )
        assert subsidy == 0.0

    def test_too_big_to_save_dampened(self):
        """Bank with liabilities >> sovereign GDP gets reduced subsidy."""
        normal = compute_tbtf_subsidy(
            cet1_ratio=0.05, gsib_surcharge=0.02,
            total_liabilities=5000.0, sovereign_gdp=20000.0, is_c6=True,
        )
        huge = compute_tbtf_subsidy(
            cet1_ratio=0.05, gsib_surcharge=0.02,
            total_liabilities=5000.0, sovereign_gdp=3000.0, is_c6=True,
        )
        assert normal > huge  # too-big-to-save dampener kicks in


# ── Taxpayer Transfer Tests ──


class TestTaxpayerTransfer:
    def test_resolution_cost_identity(self):
        """Total = fire_sale_loss + deposit_insurance."""
        record = compute_resolution_cost(
            failed_assets=1000.0,
            fire_sale_discount=0.80,
            deposit_insurance=50.0,
        )
        assert record.fire_sale_loss == pytest.approx(200.0)
        assert record.total_taxpayer_cost == pytest.approx(250.0)

    def test_no_discount_no_cost(self):
        """With 100% recovery, only deposit insurance matters."""
        record = compute_resolution_cost(
            failed_assets=1000.0,
            fire_sale_discount=1.0,
            deposit_insurance=0.0,
        )
        assert record.total_taxpayer_cost == pytest.approx(0.0)

    def test_loss_rate(self):
        """Loss rate = total_cost / failed_assets."""
        record = compute_resolution_cost(1000.0, 0.80, 50.0)
        assert record.loss_rate == pytest.approx(0.25)

    def test_cumulative_burden(self):
        """Cumulative totals across multiple resolutions."""
        records = [
            compute_resolution_cost(1000.0, 0.80, 0.0),  # 200 loss
            compute_resolution_cost(500.0, 0.70, 25.0),   # 150 + 25 = 175
        ]
        burden = cumulative_taxpayer_burden(records)
        assert burden["total_fire_sale_loss"] == pytest.approx(350.0)
        assert burden["total_deposit_insurance"] == pytest.approx(25.0)
        assert burden["total_taxpayer_cost"] == pytest.approx(375.0)
        assert burden["n_resolutions"] == 2

    def test_empty_burden(self):
        """No resolutions → zero burden."""
        burden = cumulative_taxpayer_burden([])
        assert burden["total_taxpayer_cost"] == 0.0
        assert burden["n_resolutions"] == 0


# ── Acquisition Model Tests ──


class TestAcquisitionEligibility:
    def test_eligible_above_threshold(self):
        """Bank with CET1 > 7% is eligible."""
        assert acquisition_eligibility(0.12, is_active=True) is True

    def test_ineligible_below_threshold(self):
        """Bank with CET1 < 7% is not eligible."""
        assert acquisition_eligibility(0.05, is_active=True) is False

    def test_ineligible_inactive(self):
        """Inactive bank is never eligible."""
        assert acquisition_eligibility(0.15, is_active=False) is False

    def test_boundary_eligible(self):
        """Bank at exactly 7% is eligible."""
        assert acquisition_eligibility(0.07, is_active=True) is True


class TestAcquisitionScore:
    def test_score_formula(self):
        """Score = CET1 × total_assets."""
        assert acquisition_score(0.12, 5000.0) == pytest.approx(600.0)

    def test_higher_cet1_wins(self):
        """Better capitalized bank scores higher (same size)."""
        assert acquisition_score(0.14, 5000.0) > acquisition_score(0.10, 5000.0)


class TestPredictAcquirer:
    def test_selects_strongest(self):
        """Predict acquirer selects bank with highest CET1 × assets."""
        banks = [
            {"code": "FAILED", "cet1_ratio": -0.05, "total_assets": 100.0, "is_active": False},
            {"code": "JPM", "cet1_ratio": 0.13, "total_assets": 4000.0, "is_active": True},
            {"code": "GS", "cet1_ratio": 0.14, "total_assets": 1000.0, "is_active": True},
            {"code": "BAC", "cet1_ratio": 0.11, "total_assets": 3000.0, "is_active": True},
        ]
        result = predict_acquirer(banks, failed_index=0)
        assert result is not None
        assert result.bank_code == "JPM"  # 0.13 × 4000 = 520 > 0.14 × 1000 = 140
        assert result.rank == 1

    def test_no_eligible_returns_none(self):
        """No eligible bank → None."""
        banks = [
            {"code": "FAILED", "cet1_ratio": -0.05, "total_assets": 100.0, "is_active": False},
            {"code": "WEAK1", "cet1_ratio": 0.04, "total_assets": 500.0, "is_active": True},
            {"code": "WEAK2", "cet1_ratio": 0.03, "total_assets": 300.0, "is_active": True},
        ]
        assert predict_acquirer(banks, failed_index=0) is None

    def test_failed_bank_excluded(self):
        """Failed bank is never selected as acquirer."""
        banks = [
            {"code": "BANK_0", "cet1_ratio": 0.15, "total_assets": 9999.0, "is_active": True},
            {"code": "BANK_1", "cet1_ratio": 0.10, "total_assets": 500.0, "is_active": True},
        ]
        result = predict_acquirer(banks, failed_index=0)
        assert result is not None
        assert result.bank_code == "BANK_1"


# ── ConcentrationTimeSeries Tests ──


class TestConcentrationTimeSeries:
    def test_delta_hhi(self):
        """Delta HHI between two quarters."""
        ts = ConcentrationTimeSeries(
            quarters=[1, 2, 3, 4],
            hhi_assets=[500.0, 550.0, 700.0, 700.0],
        )
        assert ts.delta_hhi(0, 2) == pytest.approx(200.0)
        assert ts.delta_hhi(2, 3) == pytest.approx(0.0)

    def test_delta_hhi_out_of_range(self):
        """Out-of-range returns None."""
        ts = ConcentrationTimeSeries(hhi_assets=[500.0, 600.0])
        assert ts.delta_hhi(-1, 1) is None
        assert ts.delta_hhi(0, 5) is None
