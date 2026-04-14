"""Data integrity tests — counts, uniqueness, referential integrity.

All tests run against in-memory data lists (no database required).
These catch regressions in the raw data files before any DB load.
"""

from __future__ import annotations

import re

import pytest

# ── Collect all raw data ───────────────────────────────────────────────────────

def _institutions() -> list[dict]:
    from guhmm.data.tier_01_treaty_bodies import TIER_01
    from guhmm.data.tier_02_standard_setters import TIER_02
    from guhmm.data.tier_03_central_banks import TIER_03
    from guhmm.data.tier_04_regulators import TIER_04
    from guhmm.data.tier_05_treasuries import TIER_05
    from guhmm.data.tier_06_banks import TIER_06
    from guhmm.data.tier_07_dev_banks import TIER_07
    from guhmm.data.tier_08_market_infra import TIER_08
    from guhmm.data.tier_09_nbfi import TIER_09
    from guhmm.data.tier_10_legal import TIER_10
    from guhmm.data.tier_11_data import TIER_11
    from guhmm.data.tier_derivatives import TIER_DERIVATIVES
    from guhmm.data.tier_12_institutional_investors import TIER_12
    from guhmm.data.tier_13_shadow_banking import TIER_13
    from guhmm.data.tier_14_real_estate import TIER_14
    from guhmm.data.tier_15_fx import TIER_15
    from guhmm.data.tier_16_production import TIER_16
    from guhmm.data.tier_17_climate_geopolitical import TIER_17
    return (
        TIER_01 + TIER_02 + TIER_03 + TIER_04 + TIER_05
        + TIER_06 + TIER_07 + TIER_08 + TIER_09 + TIER_10
        + TIER_11 + TIER_DERIVATIVES + TIER_12 + TIER_13
        + TIER_14 + TIER_15 + TIER_16 + TIER_17
    )


def _relationships() -> list[dict]:
    from guhmm.data.relationships_v1 import RELATIONSHIPS_V1
    from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
    from guhmm.data.relationships_nbfi import RELATIONSHIPS_NBFI
    from guhmm.data.relationships_re_fx import RELATIONSHIPS_RE_FX
    from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
    from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
    return RELATIONSHIPS_V1 + RELATIONSHIPS_DERIVATIVES + RELATIONSHIPS_NBFI + RELATIONSHIPS_RE_FX + RELATIONSHIPS_PRODUCTION + RELATIONSHIPS_CLIMATE_GEO


def _parameters() -> list[dict]:
    from guhmm.data.parameters_v1 import PARAMETERS_V1
    from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
    from guhmm.data.parameters_nbfi import PARAMETERS_NBFI
    from guhmm.data.parameters_re_fx import PARAMETERS_RE_FX
    from guhmm.data.parameters_production import PARAMETERS_PRODUCTION
    from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
    return PARAMETERS_V1 + PARAMETERS_DERIVATIVES + PARAMETERS_NBFI + PARAMETERS_RE_FX + PARAMETERS_PRODUCTION + PARAMETERS_CLIMATE_GEO


def _legal_bases() -> list[dict]:
    from guhmm.data.legal_bases_v1 import LEGAL_BASES_V1
    from guhmm.data.legal_bases_nbfi import LEGAL_BASES_NBFI
    from guhmm.data.legal_bases_re_fx import LEGAL_BASES_RE_FX
    from guhmm.data.legal_bases_production import LEGAL_BASES_PRODUCTION
    from guhmm.data.legal_bases_climate_geo import LEGAL_BASES_CLIMATE_GEO
    from guhmm.data.legal_bases_data_sources import LEGAL_BASES_DATA_SOURCES
    return LEGAL_BASES_V1 + LEGAL_BASES_NBFI + LEGAL_BASES_RE_FX + LEGAL_BASES_PRODUCTION + LEGAL_BASES_CLIMATE_GEO + LEGAL_BASES_DATA_SOURCES


# ── Institution tests ─────────────────────────────────────────────────────────

class TestInstitutionCounts:
    def test_total_count(self):
        assert len(_institutions()) == 767  # 737 S19 + 30 S20 (climate + geopolitical)

    def test_tier_counts(self):
        from collections import Counter
        counts = Counter(i["tier"] for i in _institutions())
        assert counts[1] == 20
        assert counts[2] == 21
        assert counts[3] == 38
        assert counts[4] == 24
        assert counts[5] == 11
        assert counts[6] == 84   # 76 V1 + 8 swap dealers
        assert counts[7] == 12
        assert counts[8] == 71   # 45 V1 + 26 derivatives
        assert counts[9] == 32
        assert counts[10] == 97
        assert counts[11] == 44
        assert counts[12] == 38  # S17: 18 AM + 12 SWF + 8 ETF
        assert counts[13] == 41  # S17: 14 HF + 5 PB + 10 MMF + 8 PC + 4 GSE
        assert counts[14] == 32  # S18: 7 MI + 16 REIT + 5 servicers + 2 agencies + 2 data (FHFA in T4)
        assert counts[15] == 32  # S18: 14 FX dealers + 3 platforms + 3 benchmarks + 2 CCP + 6 XCCY + 2 gov + 2 settlement
        assert counts[16] == 140  # S19: 20 ISIC sectors × 7 jurisdictions
        assert counts[17] == 30   # S20: 4 climate + 8 carbon + 4 registry + 8 OFC + 6 sanctions

    def test_no_duplicate_acronyms(self):
        acronyms = [i["acronym"] for i in _institutions()]
        duplicates = [a for a in set(acronyms) if acronyms.count(a) > 1]
        assert duplicates == [], f"Duplicate acronyms: {duplicates}"

    def test_all_have_required_fields(self):
        required = {"name", "acronym", "institution_type", "tier", "jurisdiction"}
        for inst in _institutions():
            missing = required - inst.keys()
            assert not missing, f"{inst['acronym']} missing fields: {missing}"

    def test_lei_format(self):
        lei_pattern = re.compile(r"^[A-Z0-9]{20}$")
        for inst in _institutions():
            lei = inst.get("lei")
            if lei is not None:
                assert lei_pattern.match(lei), (
                    f"{inst['acronym']} has invalid LEI: {lei!r}"
                )

    def test_gsib_has_bucket(self):
        for inst in _institutions():
            if inst.get("is_gsib"):
                assert inst.get("gsib_bucket") is not None, (
                    f"G-SIB {inst['acronym']} missing gsib_bucket"
                )

    def test_gsib_bucket_range(self):
        for inst in _institutions():
            bucket = inst.get("gsib_bucket")
            if bucket is not None:
                assert 1 <= bucket <= 5, (
                    f"{inst['acronym']} gsib_bucket={bucket} out of range"
                )


class TestSprint16Institutions:
    def test_eight_swap_dealers_present(self):
        insts = _institutions()
        dealers = [i for i in insts if i.get("institution_type") == "swap_dealer"]
        assert len(dealers) == 8

    def test_swap_dealer_acronyms(self):
        insts = _institutions()
        dealer_acronyms = {
            i["acronym"] for i in insts
            if i.get("institution_type") == "swap_dealer"
        }
        expected = {
            "JPM_SD", "CITI_SD", "GS_SD", "MS_SD",
            "BARCLAYS_SD", "HSBC_SD", "BNP_SD", "DB_SD",
        }
        assert dealer_acronyms == expected

    def test_cdcc_ccp_present(self):
        insts = _institutions()
        cdcc = next((i for i in insts if i["acronym"] == "CDCC"), None)
        assert cdcc is not None
        assert cdcc["institution_type"] == "ccp"

    def test_four_sefs_present(self):
        insts = _institutions()
        sefs = [i for i in insts if i.get("institution_type") == "swap_execution_facility"]
        assert len(sefs) == 4

    def test_five_exchanges_present(self):
        insts = _institutions()
        exchanges = [
            i for i in insts if i.get("institution_type") == "derivatives_exchange"
        ]
        assert len(exchanges) == 5

    def test_sixteen_product_nodes(self):
        insts = _institutions()
        products = [
            i for i in insts if i.get("institution_type") == "derivatives_product"
        ]
        assert len(products) >= 16  # 16 S16 + 6 XCCY S18

    def test_sofr_irs_present(self):
        insts = _institutions()
        sofr = next((i for i in insts if i["acronym"] == "SOFR_IRS"), None)
        assert sofr is not None
        assert sofr["jurisdiction"] == "US"


# ── Relationship tests ────────────────────────────────────────────────────────

class TestRelationshipCounts:
    def test_total_count(self):
        assert len(_relationships()) == 1840  # 1785 S19 + 55 S20

    def test_v1_count(self):
        from guhmm.data.relationships_v1 import RELATIONSHIPS_V1
        assert len(RELATIONSHIPS_V1) == 774

    def test_derivatives_count(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        assert len(RELATIONSHIPS_DERIVATIVES) == 124

    def test_no_self_loops(self):
        for rel in _relationships():
            assert rel["source_acronym"] != rel["target_acronym"], (
                f"Self-loop: {rel['source_acronym']}"
            )

    def test_no_duplicate_directed_edges(self):
        edges = [
            (r["source_acronym"], r["target_acronym"], r["relationship_type"])
            for r in _relationships()
        ]
        seen: set[tuple[str, str, str]] = set()
        duplicates = []
        for edge in edges:
            if edge in seen:
                duplicates.append(edge)
            seen.add(edge)
        assert duplicates == [], f"Duplicate edges: {duplicates[:5]}"

    def test_all_acronyms_exist(self):
        known = {i["acronym"] for i in _institutions()}
        missing_sources = set()
        missing_targets = set()
        for rel in _relationships():
            if rel["source_acronym"] not in known:
                missing_sources.add(rel["source_acronym"])
            if rel["target_acronym"] not in known:
                missing_targets.add(rel["target_acronym"])
        assert not missing_sources, f"Unknown source acronyms: {missing_sources}"
        assert not missing_targets, f"Unknown target acronyms: {missing_targets}"


class TestSprint16Relationships:
    def test_eight_parent_of_edges(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        parent_edges = [
            r for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "parent_of"
        ]
        assert len(parent_edges) == 8

    def test_twenty_eight_bilateral_trading(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        bilateral = [
            r for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "trades_derivatives_with"
        ]
        assert len(bilateral) == 28  # 8C2

    def test_forty_eight_clearing(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        clearing = [
            r for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "clears_derivatives_through"
        ]
        assert len(clearing) == 48  # 8 dealers × 6 CCPs

    def test_thirty_two_sef_execution(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        sef = [
            r for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "executes_on"
        ]
        assert len(sef) == 32  # 8 dealers × 4 SEFs

    def test_eight_swap_pricing(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        pricing = [
            r for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "provides_swap_pricing_for"
        ]
        assert len(pricing) == 8

    def test_all_dealers_clear_all_six_ccps(self):
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        dealers = {
            "JPM_SD", "CITI_SD", "GS_SD", "MS_SD",
            "BARCLAYS_SD", "HSBC_SD", "BNP_SD", "DB_SD",
        }
        ccps = {
            "CME_CLEARING", "LCH_LTD", "LCH_SA",
            "EUREX_CLEARING", "JSCC", "ICE_CLEAR_CREDIT",
        }
        clearing_edges = {
            (r["source_acronym"], r["target_acronym"])
            for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "clears_derivatives_through"
        }
        for dealer in dealers:
            for ccp in ccps:
                assert (dealer, ccp) in clearing_edges, (
                    f"Missing clearing edge: {dealer} -> {ccp}"
                )

    def test_bilateral_trading_no_reverse_duplicates(self):
        """trades_derivatives_with should be stored once per pair (directed)."""
        from guhmm.data.relationships_derivatives import RELATIONSHIPS_DERIVATIVES
        bilateral = [
            (r["source_acronym"], r["target_acronym"])
            for r in RELATIONSHIPS_DERIVATIVES
            if r["relationship_type"] == "trades_derivatives_with"
        ]
        # Check no (A, B) and (B, A) both exist
        for src, tgt in bilateral:
            assert (tgt, src) not in bilateral, (
                f"Reverse duplicate: ({src},{tgt}) and ({tgt},{src}) both present"
            )


# ── Parameter tests ───────────────────────────────────────────────────────────

class TestParameterCounts:
    def test_total_count(self):
        assert len(_parameters()) == 235  # 215 S19 + 20 S20

    def test_v1_count(self):
        from guhmm.data.parameters_v1 import PARAMETERS_V1
        assert len(PARAMETERS_V1) == 113

    def test_derivatives_count(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        assert len(PARAMETERS_DERIVATIVES) == 44

    def test_all_have_required_fields(self):
        required = {"name", "value", "parameter_type", "jurisdiction"}
        for param in _parameters():
            missing = required - param.keys()
            assert not missing, f"Parameter '{param.get('name')}' missing: {missing}"

    def test_values_are_non_empty(self):
        """Parameter values may be numeric strings, floats, or categorical strings."""
        for param in _parameters():
            val = param["value"]
            assert val is not None and str(val).strip() != "", (
                f"Parameter '{param['name']}' has empty value"
            )


class TestSprint16Parameters:
    def test_bis_notional_outstanding(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        notionals = [
            p for p in PARAMETERS_DERIVATIVES
            if p["parameter_type"] == "notional_outstanding"
        ]
        assert len(notionals) == 6

    def test_irs_notional_is_532_trillion(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        irs = next(
            p for p in PARAMETERS_DERIVATIVES
            if "Interest Rate" in p["name"] and p["parameter_type"] == "notional_outstanding"
        )
        assert float(irs["value"]) == pytest.approx(532000.0)

    def test_six_ccp_default_fund_params(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        df = [
            p for p in PARAMETERS_DERIVATIVES
            if p["parameter_type"] == "ccp_default_fund"
        ]
        assert len(df) == 6

    def test_twenty_four_swap_spreads(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        spreads = [
            p for p in PARAMETERS_DERIVATIVES
            if p["parameter_type"] == "swap_spread"
        ]
        assert len(spreads) == 24  # 4 tenors × 6 C6 jurisdictions

    def test_six_sovereign_cds_spreads(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        cds = [
            p for p in PARAMETERS_DERIVATIVES
            if p["parameter_type"] == "cds_spread"
        ]
        assert len(cds) == 6  # US, GB, DE, JP, FR, IT

    def test_two_clearing_thresholds(self):
        from guhmm.data.parameters_derivatives import PARAMETERS_DERIVATIVES
        thresholds = [
            p for p in PARAMETERS_DERIVATIVES
            if p["parameter_type"] == "clearing_threshold"
        ]
        assert len(thresholds) == 2  # EMIR + Dodd-Frank


# ── Legal basis tests ─────────────────────────────────────────────────────────

class TestLegalBases:
    def test_count(self):
        assert len(_legal_bases()) == 120  # 111 S20 + 9 S21 data sources

    def test_all_have_required_fields(self):
        required = {"name", "document_type", "jurisdiction"}
        for lb in _legal_bases():
            missing = required - lb.keys()
            assert not missing, f"Legal basis '{lb.get('name')}' missing: {missing}"

    def test_no_duplicate_names(self):
        names = [lb["name"] for lb in _legal_bases()]
        duplicates = [n for n in set(names) if names.count(n) > 1]
        assert duplicates == [], f"Duplicate legal basis names: {duplicates}"


# ── Sprint 17 tests ──────────────────────────────────────────────────────────

class TestSprint17Institutions:
    """Validate Sprint 17 NBFI Deep Build entities."""

    def test_tier_12_count(self):
        from guhmm.data.tier_12_institutional_investors import TIER_12
        assert len(TIER_12) == 38

    def test_tier_13_count(self):
        from guhmm.data.tier_13_shadow_banking import TIER_13
        assert len(TIER_13) == 41

    def test_tier_12_asset_manager_count(self):
        from guhmm.data.tier_12_institutional_investors import _ASSET_MANAGERS
        assert len(_ASSET_MANAGERS) == 18

    def test_tier_12_swf_count(self):
        from guhmm.data.tier_12_institutional_investors import _SWFS
        assert len(_SWFS) == 12

    def test_tier_12_etf_issuer_count(self):
        from guhmm.data.tier_12_institutional_investors import _ETF_ISSUERS
        assert len(_ETF_ISSUERS) == 8

    def test_tier_13_hedge_fund_count(self):
        from guhmm.data.tier_13_shadow_banking import _HEDGE_FUNDS
        assert len(_HEDGE_FUNDS) == 14

    def test_tier_13_prime_broker_count(self):
        from guhmm.data.tier_13_shadow_banking import _PRIME_BROKERS
        assert len(_PRIME_BROKERS) == 5

    def test_tier_13_mmf_count(self):
        from guhmm.data.tier_13_shadow_banking import _MMFS
        assert len(_MMFS) == 10

    def test_tier_13_private_credit_count(self):
        from guhmm.data.tier_13_shadow_banking import _PRIVATE_CREDIT
        assert len(_PRIVATE_CREDIT) == 8

    def test_tier_13_gse_count(self):
        from guhmm.data.tier_13_shadow_banking import _GSES
        assert len(_GSES) == 4

    def test_gpfg_reclassified_as_swf(self):
        """GPFG must be sovereign_wealth_fund, not pension_fund (S17 change)."""
        insts = _institutions()
        gpfg = next(i for i in insts if i["acronym"] == "GPFG")
        assert gpfg["institution_type"] == "sovereign_wealth_fund"

    def test_five_prime_broker_acronyms(self):
        insts = _institutions()
        pbs = {i["acronym"] for i in insts if i["institution_type"] == "prime_broker"}
        assert pbs == {"GS_PB", "MS_PB", "JPM_PB", "BARCLAYS_PB", "BNP_PB"}

    def test_new_institution_types_present(self):
        """All five new S17 InstitutionType values must appear in data."""
        types = {i["institution_type"] for i in _institutions()}
        assert "sovereign_wealth_fund" in types
        assert "money_market_fund" in types
        assert "prime_broker" in types
        assert "etf_issuer" in types
        assert "private_credit" in types


class TestSprint17Relationships:
    """Validate Sprint 17 NBFI relationship edges."""

    def test_nbfi_relationship_count(self):
        from guhmm.data.relationships_nbfi import RELATIONSHIPS_NBFI
        assert len(RELATIONSHIPS_NBFI) == 304

    def test_sovereign_bond_holding_edges_exist(self):
        rels = _relationships()
        sov_edges = [r for r in rels if r["relationship_type"] == "holds_sovereign_bonds_of"]
        assert len(sov_edges) == 175

    def test_prime_brokerage_edges_exist(self):
        rels = _relationships()
        pb_edges = [r for r in rels if r["relationship_type"] == "provides_prime_brokerage_to"]
        assert len(pb_edges) == 64

    def test_repo_funding_edges_exist(self):
        rels = _relationships()
        repo_edges = [r for r in rels if r["relationship_type"] == "provides_repo_funding_to"]
        assert len(repo_edges) == 30

    def test_parent_edges_for_prime_brokers(self):
        """Each PB desk must have a parent_of edge from its G-SIB."""
        from guhmm.data.relationships_nbfi import RELATIONSHIPS_NBFI
        parent_edges = {
            (r["source_acronym"], r["target_acronym"])
            for r in RELATIONSHIPS_NBFI
            if r["relationship_type"] == "parent_of"
        }
        assert ("GS", "GS_PB") in parent_edges
        assert ("MS", "MS_PB") in parent_edges
        assert ("JPM", "JPM_PB") in parent_edges
        assert ("BARCLAYS", "BARCLAYS_PB") in parent_edges
        assert ("BNP", "BNP_PB") in parent_edges

    def test_etf_tracks_index_edges(self):
        rels = _relationships()
        idx_edges = [r for r in rels if r["relationship_type"] == "tracks_index_of"]
        assert len(idx_edges) == 7

    def test_all_pbs_serve_bridgewater(self):
        """Bridgewater (T9 baseline HF) should be served by all top-3 PBs."""
        rels = _relationships()
        bw_pbs = {
            r["source_acronym"]
            for r in rels
            if r["relationship_type"] == "provides_prime_brokerage_to"
            and r["target_acronym"] == "BRIDGEWATER"
        }
        assert "GS_PB" in bw_pbs
        assert "MS_PB" in bw_pbs
        assert "JPM_PB" in bw_pbs


class TestSprint17Parameters:
    """Validate Sprint 17 NBFI parameters."""

    def test_nbfi_parameter_count(self):
        from guhmm.data.parameters_nbfi import PARAMETERS_NBFI
        assert len(PARAMETERS_NBFI) == 18

    def test_nbfi_legal_bases_count(self):
        from guhmm.data.legal_bases_nbfi import LEGAL_BASES_NBFI
        assert len(LEGAL_BASES_NBFI) == 16

    def test_mmf_liquidity_params_present(self):
        from guhmm.data.parameters_nbfi import PARAMETERS_NBFI
        liq = [p for p in PARAMETERS_NBFI if p["parameter_type"] == "liquidity_requirement"]
        assert len(liq) >= 3  # US daily, US weekly, EU CNAV weekly

    def test_aum_params_present(self):
        from guhmm.data.parameters_nbfi import PARAMETERS_NBFI
        aum = [p for p in PARAMETERS_NBFI if p["parameter_type"] == "aum"]
        assert len(aum) >= 5  # HF, PC, MMF, SWF, ETF, GSE


# ── Sprint 18 tests ──────────────────────────────────────────────────────────

class TestSprint18Institutions:
    """Validate Sprint 18 Real Estate + FX entities."""

    def test_tier_14_count(self):
        from guhmm.data.tier_14_real_estate import TIER_14
        assert len(TIER_14) == 32  # FHFA already in T4

    def test_tier_15_count(self):
        from guhmm.data.tier_15_fx import TIER_15
        assert len(TIER_15) == 32

    def test_mortgage_insurer_count(self):
        from guhmm.data.tier_14_real_estate import _MORTGAGE_INSURERS
        assert len(_MORTGAGE_INSURERS) == 7

    def test_equity_reit_count(self):
        from guhmm.data.tier_14_real_estate import _EQUITY_REITS
        assert len(_EQUITY_REITS) == 8

    def test_mortgage_reit_count(self):
        from guhmm.data.tier_14_real_estate import _MORTGAGE_REITS
        assert len(_MORTGAGE_REITS) == 4

    def test_international_reit_count(self):
        from guhmm.data.tier_14_real_estate import _INTERNATIONAL_REITS
        assert len(_INTERNATIONAL_REITS) == 4

    def test_mortgage_servicer_count(self):
        from guhmm.data.tier_14_real_estate import _MORTGAGE_SERVICERS
        assert len(_MORTGAGE_SERVICERS) == 5

    def test_g10_fx_dealer_count(self):
        from guhmm.data.tier_15_fx import _G10_FX_DEALERS
        assert len(_G10_FX_DEALERS) == 10

    def test_xccy_product_count(self):
        from guhmm.data.tier_15_fx import _XCCY_PRODUCTS
        assert len(_XCCY_PRODUCTS) == 6

    def test_fx_dealer_acronyms(self):
        insts = _institutions()
        fx_dealers = {i["acronym"] for i in insts if i["institution_type"] == "fx_dealer"}
        expected = {
            "JPM_FX", "CITI_FX", "GS_FX", "MS_FX", "BARCLAYS_FX",
            "HSBC_FX", "DB_FX", "UBS_FX", "BNP_FX", "SOCGEN_FX",
            "STAN_FX", "CITI_EM_FX", "HSBC_EM_FX", "JPM_EM_FX",
        }
        assert fx_dealers == expected

    def test_new_institution_types_present(self):
        """All five new S18 InstitutionType values must appear in data."""
        types = {i["institution_type"] for i in _institutions()}
        assert "reit" in types
        assert "fx_dealer" in types
        assert "mortgage_insurer" in types
        assert "mortgage_servicer" in types
        assert "fx_benchmark" in types

    def test_housing_agencies_are_regulators(self):
        """HUD, CFPB use existing prudential_regulator type; FHFA already in T4."""
        insts = _institutions()
        for acr in ("HUD", "CFPB"):
            inst = next(i for i in insts if i["acronym"] == acr)
            assert inst["institution_type"] == "prudential_regulator"

    def test_xccy_products_are_derivatives(self):
        """Cross-currency basis products use derivatives_product type."""
        insts = _institutions()
        for acr in ("XCCY_USD_EUR", "XCCY_USD_JPY", "XCCY_USD_GBP"):
            inst = next(i for i in insts if i["acronym"] == acr)
            assert inst["institution_type"] == "derivatives_product"


class TestSprint18Relationships:
    """Validate Sprint 18 Real Estate + FX relationship edges."""

    def test_re_fx_relationship_count(self):
        from guhmm.data.relationships_re_fx import RELATIONSHIPS_RE_FX
        assert len(RELATIONSHIPS_RE_FX) == 275

    def test_mortgage_insurance_edges(self):
        rels = _relationships()
        mi_edges = [r for r in rels if r["relationship_type"] == "insures_mortgages_for"]
        assert len(mi_edges) == 14

    def test_mbs_holding_edges(self):
        rels = _relationships()
        mbs_edges = [r for r in rels if r["relationship_type"] == "holds_mbs_of"]
        assert len(mbs_edges) == 32

    def test_fx_bilateral_edges(self):
        rels = _relationships()
        fx_edges = [r for r in rels if r["relationship_type"] == "trades_fx_with"]
        assert len(fx_edges) == 45  # C(10,2)

    def test_fx_settlement_edges(self):
        rels = _relationships()
        settle_edges = [r for r in rels if r["relationship_type"] == "settles_fx_through"]
        assert len(settle_edges) == 14

    def test_fx_pricing_edges(self):
        rels = _relationships()
        pricing_edges = [r for r in rels if r["relationship_type"] == "provides_fx_pricing_for"]
        assert len(pricing_edges) == 70  # 10 desks × 7 DMOs

    def test_parent_edges_for_fx_desks(self):
        """Each G10 FX desk must have a parent_of edge from its G-SIB."""
        from guhmm.data.relationships_re_fx import RELATIONSHIPS_RE_FX
        parent_edges = {
            (r["source_acronym"], r["target_acronym"])
            for r in RELATIONSHIPS_RE_FX
            if r["relationship_type"] == "parent_of"
        }
        assert ("JPM", "JPM_FX") in parent_edges
        assert ("CITI", "CITI_FX") in parent_edges
        assert ("DB", "DB_FX") in parent_edges
        assert ("UBS", "UBS_FX") in parent_edges
        assert ("STAN", "STAN_FX") in parent_edges

    def test_fhfa_supervises_gses(self):
        rels = _relationships()
        fhfa_edges = [
            r for r in rels
            if r["source_acronym"] == "FHFA" and r["relationship_type"] == "supervises"
        ]
        targets = {r["target_acronym"] for r in fhfa_edges}
        assert "FANNIE_MAE" in targets
        assert "FREDDIE_MAC" in targets
        assert "FHLB" in targets


class TestSprint18Parameters:
    """Validate Sprint 18 Real Estate + FX parameters."""

    def test_re_fx_parameter_count(self):
        from guhmm.data.parameters_re_fx import PARAMETERS_RE_FX
        assert len(PARAMETERS_RE_FX) == 15

    def test_re_fx_legal_bases_count(self):
        from guhmm.data.legal_bases_re_fx import LEGAL_BASES_RE_FX
        assert len(LEGAL_BASES_RE_FX) == 12

    def test_ltv_params_present(self):
        from guhmm.data.parameters_re_fx import PARAMETERS_RE_FX
        ltv = [p for p in PARAMETERS_RE_FX if p["parameter_type"] == "ltv_limit"]
        assert len(ltv) >= 3  # FHA, VA, conforming, PMI

    def test_guarantee_fee_params_present(self):
        from guhmm.data.parameters_re_fx import PARAMETERS_RE_FX
        gfee = [p for p in PARAMETERS_RE_FX if p["parameter_type"] == "guarantee_fee"]
        assert len(gfee) == 3  # Fannie, Freddie, Ginnie

    def test_fx_turnover_params_present(self):
        from guhmm.data.parameters_re_fx import PARAMETERS_RE_FX
        fx = [p for p in PARAMETERS_RE_FX if p["parameter_type"] == "fx_turnover"]
        assert len(fx) >= 3  # BIS daily, USD share, CLS, dealer concentration


# ── Sprint 19 tests ──────────────────────────────────────────────────────────

class TestSprint19Institutions:
    """Validate Sprint 19 Production Network entities."""

    def test_tier_16_count(self):
        from guhmm.data.tier_16_production import TIER_16
        assert len(TIER_16) == 140  # 20 sectors × 7 jurisdictions

    def test_all_are_production_sector(self):
        from guhmm.data.tier_16_production import TIER_16
        for entity in TIER_16:
            assert entity["institution_type"] == "production_sector"
            assert entity["tier"] == 16

    def test_seven_jurisdictions_present(self):
        from guhmm.data.tier_16_production import TIER_16
        jurisdictions = {e["jurisdiction"] for e in TIER_16}
        assert jurisdictions == {"US", "GB", "DE", "FR", "JP", "CN", "CA"}

    def test_twenty_sectors_per_jurisdiction(self):
        from collections import Counter
        from guhmm.data.tier_16_production import TIER_16
        counts = Counter(e["jurisdiction"] for e in TIER_16)
        for jur in ("US", "GB", "DE", "FR", "JP", "CN", "CA"):
            assert counts[jur] == 20, f"{jur} has {counts[jur]} sectors, expected 20"

    def test_acronym_format(self):
        from guhmm.data.tier_16_production import TIER_16
        for entity in TIER_16:
            parts = entity["acronym"].split("_", 1)
            assert len(parts) == 2, f"Bad acronym format: {entity['acronym']}"
            assert parts[0] in ("US", "GB", "DE", "FR", "JP", "CN", "CA")

    def test_no_lei_or_bic(self):
        """Production sectors are statistical aggregates — no legal identifiers."""
        from guhmm.data.tier_16_production import TIER_16
        for entity in TIER_16:
            assert entity.get("lei") is None, f"{entity['acronym']} has LEI"
            assert entity.get("bic") is None, f"{entity['acronym']} has BIC"

    def test_notable_sectors_have_distinctive_notes(self):
        from guhmm.data.tier_16_production import TIER_16
        notable = {e["acronym"]: e["notes"] for e in TIER_16}
        assert "G-SIBs" in notable["US_FINANCE"]
        assert "export engine" in notable["DE_MACHINERY"]
        assert "largest global" in notable["CN_ELECTRONICS"]

    def test_production_sector_type_in_enum(self):
        from guhmm.core.enums import InstitutionType
        assert InstitutionType("production_sector") == InstitutionType.PRODUCTION_SECTOR


class TestSprint19Relationships:
    """Validate Sprint 19 Production Network relationship edges."""

    def test_production_relationship_count(self):
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        assert len(RELATIONSHIPS_PRODUCTION) == 308  # 280 IO + 14 trade + 14 credit

    def test_domestic_io_edge_count(self):
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        io_edges = [r for r in RELATIONSHIPS_PRODUCTION if r["relationship_type"] == "supplies_input_to"]
        assert len(io_edges) == 280  # 40 per jurisdiction × 7

    def test_trade_edge_count(self):
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        trade = [r for r in RELATIONSHIPS_PRODUCTION if r["relationship_type"] == "exports_to"]
        assert len(trade) == 14

    def test_credit_edge_count(self):
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        credit = [r for r in RELATIONSHIPS_PRODUCTION if r["relationship_type"] == "provides_credit_to"]
        assert len(credit) == 14

    def test_io_edges_have_value(self):
        """All supplies_input_to edges must carry a Leontief coefficient."""
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        for rel in RELATIONSHIPS_PRODUCTION:
            if rel["relationship_type"] == "supplies_input_to":
                assert rel.get("value") is not None, f"Missing value: {rel['source_acronym']} → {rel['target_acronym']}"
                assert 0 < rel["value"] < 1.0, f"Coefficient out of range: {rel['value']}"

    def test_io_edges_no_self_loops(self):
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        for rel in RELATIONSHIPS_PRODUCTION:
            if rel["relationship_type"] == "supplies_input_to":
                assert rel["source_acronym"] != rel["target_acronym"]

    def test_trade_edges_cross_jurisdiction(self):
        """All exports_to edges must cross jurisdictions."""
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        for rel in RELATIONSHIPS_PRODUCTION:
            if rel["relationship_type"] == "exports_to":
                src_jur = rel["source_acronym"].split("_")[0]
                tgt_jur = rel["target_acronym"].split("_")[0]
                assert src_jur != tgt_jur, f"Same-jurisdiction trade: {rel['source_acronym']} → {rel['target_acronym']}"

    def test_credit_edges_link_banks_to_sectors(self):
        """provides_credit_to edges must go from T6 banks to T16 sectors."""
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        bank_acronyms = {"JPM", "BARCLAYS", "DB", "BNP", "MUFG", "ICBC", "RBC"}
        for rel in RELATIONSHIPS_PRODUCTION:
            if rel["relationship_type"] == "provides_credit_to":
                assert rel["source_acronym"] in bank_acronyms, f"Non-bank credit source: {rel['source_acronym']}"
                assert "_" in rel["target_acronym"], f"Non-sector credit target: {rel['target_acronym']}"

    def test_io_uniform_across_jurisdictions(self):
        """Each jurisdiction must have exactly 40 IO edges (20 sectors × 2 suppliers)."""
        from collections import Counter
        from guhmm.data.relationships_production import RELATIONSHIPS_PRODUCTION
        io_edges = [r for r in RELATIONSHIPS_PRODUCTION if r["relationship_type"] == "supplies_input_to"]
        jur_counts = Counter(r["source_acronym"].split("_")[0] for r in io_edges)
        for jur in ("US", "GB", "DE", "FR", "JP", "CN", "CA"):
            assert jur_counts[jur] == 40, f"{jur} has {jur_counts[jur]} IO source edges, expected 40"


class TestSprint19Parameters:
    """Validate Sprint 19 Production Network parameters."""

    def test_production_parameter_count(self):
        from guhmm.data.parameters_production import PARAMETERS_PRODUCTION
        assert len(PARAMETERS_PRODUCTION) == 25

    def test_production_legal_bases_count(self):
        from guhmm.data.legal_bases_production import LEGAL_BASES_PRODUCTION
        assert len(LEGAL_BASES_PRODUCTION) == 8

    def test_gdp_share_params(self):
        from guhmm.data.parameters_production import PARAMETERS_PRODUCTION
        gdp = [p for p in PARAMETERS_PRODUCTION if p["parameter_type"] == "gdp_share"]
        assert len(gdp) == 14  # 7 manufacturing + 7 services

    def test_io_concentration_params(self):
        from guhmm.data.parameters_production import PARAMETERS_PRODUCTION
        hhi = [p for p in PARAMETERS_PRODUCTION if p["parameter_type"] == "io_concentration"]
        assert len(hhi) == 10  # 7 HHI + 3 network topology

    def test_employment_share_params(self):
        from guhmm.data.parameters_production import PARAMETERS_PRODUCTION
        emp = [p for p in PARAMETERS_PRODUCTION if p["parameter_type"] == "employment_share"]
        assert len(emp) == 1  # G7 agriculture

    def test_new_parameter_types_in_enum(self):
        from guhmm.core.enums import ParameterType
        assert ParameterType("gdp_share") == ParameterType.GDP_SHARE
        assert ParameterType("employment_share") == ParameterType.EMPLOYMENT_SHARE
        assert ParameterType("io_concentration") == ParameterType.IO_CONCENTRATION

    def test_new_relationship_types_in_enum(self):
        from guhmm.core.enums import RelationshipType
        assert RelationshipType("supplies_input_to") == RelationshipType.SUPPLIES_INPUT_TO
        assert RelationshipType("exports_to") == RelationshipType.EXPORTS_TO
        assert RelationshipType("employs_labor_from") == RelationshipType.EMPLOYS_LABOR_FROM


# ── Sprint 20 tests ──────────────────────────────────────────────────────────

class TestSprint20Institutions:
    """Validate Sprint 20 Climate + Geopolitical entities."""

    def test_tier_17_count(self):
        from guhmm.data.tier_17_climate_geopolitical import TIER_17
        assert len(TIER_17) == 30

    def test_all_are_tier_17(self):
        from guhmm.data.tier_17_climate_geopolitical import TIER_17
        for entity in TIER_17:
            assert entity["tier"] == 17

    def test_climate_standards_count(self):
        from guhmm.data.tier_17_climate_geopolitical import _CLIMATE_STANDARDS
        assert len(_CLIMATE_STANDARDS) == 4

    def test_carbon_markets_count(self):
        from guhmm.data.tier_17_climate_geopolitical import _CARBON_MARKETS
        assert len(_CARBON_MARKETS) == 8

    def test_voluntary_registries_count(self):
        from guhmm.data.tier_17_climate_geopolitical import _VOLUNTARY_REGISTRIES
        assert len(_VOLUNTARY_REGISTRIES) == 4

    def test_ofc_authorities_count(self):
        from guhmm.data.tier_17_climate_geopolitical import _OFC_AUTHORITIES
        assert len(_OFC_AUTHORITIES) == 8

    def test_sanctions_programs_count(self):
        from guhmm.data.tier_17_climate_geopolitical import _SANCTIONS_PROGRAMS
        assert len(_SANCTIONS_PROGRAMS) == 6

    def test_no_duplicate_with_existing_entities(self):
        """FATF, OFAC, OFSI must NOT be recreated in T17."""
        from guhmm.data.tier_17_climate_geopolitical import TIER_17
        t17_acronyms = {e["acronym"] for e in TIER_17}
        assert "FATF" not in t17_acronyms, "FATF already exists in T2"
        assert "OFAC" not in t17_acronyms, "OFAC already exists in T4"
        assert "OFSI" not in t17_acronyms, "OFSI already exists in T4"
        assert "CBI" not in t17_acronyms, "CBI is Central Bank of Ireland in T3"

    def test_cbi_climate_avoids_conflict(self):
        """Climate Bonds Initiative uses CBI_CLIMATE, not CBI."""
        from guhmm.data.tier_17_climate_geopolitical import TIER_17
        cbi = next((e for e in TIER_17 if "Climate Bonds" in e["name"]), None)
        assert cbi is not None
        assert cbi["acronym"] == "CBI_CLIMATE"

    def test_new_institution_types_present(self):
        """All three new S20 InstitutionType values must appear in data."""
        types = {i["institution_type"] for i in _institutions()}
        assert "carbon_market" in types
        assert "ofc_authority" in types
        assert "sanctions_program" in types

    def test_ofc_jurisdictions_valid(self):
        """OFC authorities use correct jurisdiction codes."""
        from guhmm.data.tier_17_climate_geopolitical import _OFC_AUTHORITIES
        ofc_jurs = {e["jurisdiction"] for e in _OFC_AUTHORITIES}
        assert ofc_jurs == {"KY", "VG", "BM", "JE", "GG", "IM", "AE", "MY"}


class TestSprint20Relationships:
    """Validate Sprint 20 Climate + Geopolitical relationship edges."""

    def test_climate_geo_relationship_count(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        assert len(RELATIONSHIPS_CLIMATE_GEO) == 55

    def test_ngfs_coordination_count(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        ngfs = [r for r in RELATIONSHIPS_CLIMATE_GEO
                if r["target_acronym"] == "NGFS" and r["relationship_type"] == "coordinates_with"]
        assert len(ngfs) == 7

    def test_carbon_pricing_edge_count(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        carbon = [r for r in RELATIONSHIPS_CLIMATE_GEO
                  if r["relationship_type"] == "subject_to_carbon_pricing"]
        assert len(carbon) == 18

    def test_fatf_ofc_edges(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        fatf = [r for r in RELATIONSHIPS_CLIMATE_GEO
                if r["source_acronym"] == "FATF" and r["relationship_type"] == "issues_standards_for"]
        assert len(fatf) == 8

    def test_issb_regulator_edges(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        issb = [r for r in RELATIONSHIPS_CLIMATE_GEO
                if r["source_acronym"] == "ISSB" and r["relationship_type"] == "issues_standards_for"]
        assert len(issb) == 5

    def test_issb_parent_edge(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        parent = [r for r in RELATIONSHIPS_CLIMATE_GEO
                  if r["source_acronym"] == "IFRS_FOUNDATION" and r["target_acronym"] == "ISSB"]
        assert len(parent) == 1
        assert parent[0]["relationship_type"] == "parent_of"

    def test_sanctions_oversight_edges(self):
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        ofac_reg = [r for r in RELATIONSHIPS_CLIMATE_GEO
                    if r["source_acronym"] == "OFAC" and r["relationship_type"] == "regulates"]
        ofsi_reg = [r for r in RELATIONSHIPS_CLIMATE_GEO
                    if r["source_acronym"] == "OFSI" and r["relationship_type"] == "regulates"]
        assert len(ofac_reg) == 4
        assert len(ofsi_reg) == 4

    def test_carbon_pricing_targets_production_sectors(self):
        """subject_to_carbon_pricing edges must target T16 production sectors."""
        from guhmm.data.relationships_climate_geo import RELATIONSHIPS_CLIMATE_GEO
        for rel in RELATIONSHIPS_CLIMATE_GEO:
            if rel["relationship_type"] == "subject_to_carbon_pricing":
                assert "_" in rel["target_acronym"], (
                    f"Non-sector carbon pricing target: {rel['target_acronym']}"
                )

    def test_new_relationship_type_in_enum(self):
        from guhmm.core.enums import RelationshipType
        assert RelationshipType("subject_to_carbon_pricing") == RelationshipType.SUBJECT_TO_CARBON_PRICING


class TestSprint20Parameters:
    """Validate Sprint 20 Climate + Geopolitical parameters."""

    def test_climate_geo_parameter_count(self):
        from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
        assert len(PARAMETERS_CLIMATE_GEO) == 20

    def test_climate_geo_legal_bases_count(self):
        from guhmm.data.legal_bases_climate_geo import LEGAL_BASES_CLIMATE_GEO
        assert len(LEGAL_BASES_CLIMATE_GEO) == 10

    def test_carbon_price_params(self):
        from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
        cp = [p for p in PARAMETERS_CLIMATE_GEO if p["parameter_type"] == "carbon_price"]
        assert len(cp) == 8

    def test_climate_target_params(self):
        from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
        ct = [p for p in PARAMETERS_CLIMATE_GEO if p["parameter_type"] == "climate_target"]
        assert len(ct) == 8

    def test_financial_secrecy_params(self):
        from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
        fs = [p for p in PARAMETERS_CLIMATE_GEO if p["parameter_type"] == "financial_secrecy"]
        assert len(fs) == 2

    def test_sanctions_scope_params(self):
        from guhmm.data.parameters_climate_geo import PARAMETERS_CLIMATE_GEO
        ss = [p for p in PARAMETERS_CLIMATE_GEO if p["parameter_type"] == "sanctions_scope"]
        assert len(ss) == 2

    def test_new_parameter_types_in_enum(self):
        from guhmm.core.enums import ParameterType
        assert ParameterType("carbon_price") == ParameterType.CARBON_PRICE
        assert ParameterType("climate_target") == ParameterType.CLIMATE_TARGET
        assert ParameterType("financial_secrecy") == ParameterType.FINANCIAL_SECRECY
        assert ParameterType("sanctions_scope") == ParameterType.SANCTIONS_SCOPE

    def test_new_jurisdictions_in_enum(self):
        from guhmm.core.enums import Jurisdiction
        assert Jurisdiction("KY") == Jurisdiction.KY
        assert Jurisdiction("VG") == Jurisdiction.VG
        assert Jurisdiction("BM") == Jurisdiction.BM
        assert Jurisdiction("JE") == Jurisdiction.JE
        assert Jurisdiction("GG") == Jurisdiction.GG
        assert Jurisdiction("IM") == Jurisdiction.IM
