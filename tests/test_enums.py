"""Tests for enum completeness and Sprint 16 additions."""

import pytest

from guhmm.core.enums import InstitutionType, Jurisdiction, ParameterType, RelationshipType


class TestInstitutionType:
    def test_v1_core_types_present(self):
        required = [
            "g_sib", "d_sib", "central_bank", "ccp", "multilateral_financial_org",
            "standard_setter", "treasury", "debt_management_office",
        ]
        for val in required:
            assert InstitutionType(val), f"Missing InstitutionType: {val}"

    def test_sprint16_types_present(self):
        """Sprint 16 must add these four institution types."""
        assert InstitutionType("swap_dealer") == "swap_dealer"
        assert InstitutionType("derivatives_exchange") == "derivatives_exchange"
        assert InstitutionType("swap_execution_facility") == "swap_execution_facility"
        assert InstitutionType("derivatives_product") == "derivatives_product"

    def test_minimum_count(self):
        # Actual count: 51 V1 types + 4 Sprint 16 = 55
        assert len(InstitutionType) >= 55


class TestParameterType:
    def test_v1_types_present(self):
        required = [
            "capital_ratio", "liquidity_ratio", "leverage_ratio",
            "margin_requirement", "resilience_buffer",
        ]
        for val in required:
            assert ParameterType(val), f"Missing ParameterType: {val}"

    def test_sprint16_types_present(self):
        assert ParameterType("notional_outstanding") == "notional_outstanding"
        assert ParameterType("ccp_default_fund") == "ccp_default_fund"
        assert ParameterType("swap_spread") == "swap_spread"
        assert ParameterType("cds_spread") == "cds_spread"
        assert ParameterType("clearing_threshold") == "clearing_threshold"

    def test_minimum_count(self):
        # V1 had 20 types; Sprint 16 adds 5 → minimum 25
        assert len(ParameterType) >= 25


class TestRelationshipType:
    def test_v1_types_present(self):
        required = [
            "supervises", "parent_of", "clears_for", "is_primary_dealer_for",
            "provides_swap_line_to", "coordinates_with",
        ]
        for val in required:
            assert RelationshipType(val), f"Missing RelationshipType: {val}"

    def test_sprint16_types_present(self):
        assert RelationshipType("trades_derivatives_with") == "trades_derivatives_with"
        assert RelationshipType("clears_derivatives_through") == "clears_derivatives_through"
        assert RelationshipType("posts_margin_to") == "posts_margin_to"
        assert RelationshipType("contributes_default_fund_to") == "contributes_default_fund_to"
        assert RelationshipType("provides_swap_pricing_for") == "provides_swap_pricing_for"
        assert RelationshipType("executes_on") == "executes_on"

    def test_minimum_count(self):
        # Actual count: 38 V1 types + 6 Sprint 16 = 44
        assert len(RelationshipType) >= 44


class TestJurisdiction:
    def test_c6_jurisdictions_present(self):
        for code in ("US", "GB", "EU", "JP", "CA", "CH"):
            assert Jurisdiction(code), f"Missing C6 jurisdiction: {code}"

    def test_intl_and_de_fr_it(self):
        for code in ("INTL", "DE", "FR", "IT"):
            assert Jurisdiction(code), f"Missing jurisdiction: {code}"

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            Jurisdiction("XX")
