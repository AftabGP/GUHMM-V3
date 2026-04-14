"""Tests for database loading — verifies counts and tier breakdown via SQLite."""

import pytest

from guhmm.data.loader import OntologyLoader


@pytest.fixture(scope="module")
def loaded_db():
    """Load all ontology data into SQLite in-memory and return the loader."""
    loader = OntologyLoader()  # SQLite in-memory
    loader.load_all()
    yield loader
    loader.close()


class TestDatabaseCounts:
    def test_institution_count(self, loaded_db):
        assert loaded_db._backend.count_institutions() == 767  # 737 S19 + 30 S20

    def test_parameter_count(self, loaded_db):
        assert loaded_db._backend.count_parameters() == 235  # 215 S19 + 20 S20

    def test_relationship_count(self, loaded_db):
        assert loaded_db._backend.count_relationships() == 1840  # 1785 S19 + 55 S20

    def test_tier_6_count(self, loaded_db):
        counts = loaded_db._backend.count_institutions_by_tier()
        assert counts[6] == 84  # 76 V1 + 8 swap dealers

    def test_tier_8_count(self, loaded_db):
        counts = loaded_db._backend.count_institutions_by_tier()
        assert counts[8] == 71  # 45 V1 + 26 derivatives

    def test_all_tiers_present(self, loaded_db):
        counts = loaded_db._backend.count_institutions_by_tier()
        for tier in range(1, 18):  # Updated for S20 tier 17
            assert tier in counts, f"Tier {tier} missing from database"

    def test_tier_counts_sum_to_total(self, loaded_db):
        counts = loaded_db._backend.count_institutions_by_tier()
        total = sum(counts.values())
        assert total == 767  # 737 S19 + 30 S20


class TestSprint16DatabaseVerification:
    """Sprint 16 acceptance criteria from the plan."""

    def test_institutions_gte_454(self, loaded_db):
        assert loaded_db._backend.count_institutions() >= 454

    def test_parameters_gte_157(self, loaded_db):
        assert loaded_db._backend.count_parameters() >= 157

    def test_relationships_gte_898(self, loaded_db):
        assert loaded_db._backend.count_relationships() >= 898

    def test_swap_dealer_acronym_loadable(self, loaded_db):
        """Each swap dealer must be found by acronym lookup."""
        dealers = [
            "JPM_SD", "CITI_SD", "GS_SD", "MS_SD",
            "BARCLAYS_SD", "HSBC_SD", "BNP_SD", "DB_SD",
        ]
        for acronym in dealers:
            inst_id = loaded_db._backend.get_institution_id_by_acronym(acronym)
            assert inst_id is not None, f"Swap dealer not in DB: {acronym}"

    def test_parent_gsib_loadable(self, loaded_db):
        """Parent G-SIBs must be in the database."""
        parents = ["JPM", "CITI", "GS", "MS", "BARCLAYS", "HSBC", "BNP", "DB"]
        for acronym in parents:
            inst_id = loaded_db._backend.get_institution_id_by_acronym(acronym)
            assert inst_id is not None, f"G-SIB not in DB: {acronym}"

    def test_ccps_loadable(self, loaded_db):
        ccps = ["CME_CLEARING", "LCH_LTD", "LCH_SA", "EUREX_CLEARING", "JSCC", "ICE_CLEAR_CREDIT", "CDCC"]
        for acronym in ccps:
            inst_id = loaded_db._backend.get_institution_id_by_acronym(acronym)
            assert inst_id is not None, f"CCP not in DB: {acronym}"

    def test_product_nodes_loadable(self, loaded_db):
        products = ["SOFR_IRS", "ESTR_IRS", "SONIA_IRS", "CDX_NA_IG", "ITRAXX_EUROPE", "SOV_CDS_US"]
        for acronym in products:
            inst_id = loaded_db._backend.get_institution_id_by_acronym(acronym)
            assert inst_id is not None, f"Product node not in DB: {acronym}"
