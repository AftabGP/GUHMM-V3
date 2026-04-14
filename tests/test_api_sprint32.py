"""Sprint 32 API tests — Ontology Explorer endpoints.

8 new endpoints: summary, institutions (list/detail), parameters (list/detail),
relationships (list), legal-bases (list/detail). Tests use in-memory cache fallback.
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes.ontology import clear_cache, set_cache

# ── Fixtures ───────────────────────────────────────────────────────

MOCK_INSTITUTIONS = [
    {
        "id": "0",
        "name": "JPMorgan Chase",
        "acronym": "JPM",
        "institution_type": "commercial_bank",
        "tier": 1,
        "jurisdiction": "US",
        "is_gsib": True,
        "gsib_bucket": 4,
        "lei": "8I5DZWZKVSZI1NUHU748",
        "bic": "CHASUS33",
        "notes": "Bucket 4 G-SIB",
    },
    {
        "id": "1",
        "name": "Deutsche Bank",
        "acronym": "DB",
        "institution_type": "commercial_bank",
        "tier": 1,
        "jurisdiction": "EU",
        "is_gsib": True,
        "gsib_bucket": 2,
        "lei": "7LTWFZYICNSX8D621K86",
        "bic": "DEUTDEFF",
        "notes": None,
    },
    {
        "id": "2",
        "name": "Federal Reserve System",
        "acronym": "FED",
        "institution_type": "central_bank",
        "tier": 2,
        "jurisdiction": "US",
        "is_gsib": False,
        "gsib_bucket": None,
        "lei": None,
        "bic": None,
        "notes": None,
    },
]

MOCK_LEGAL_BASES = [
    {
        "id": "0",
        "name": "Basel III CRR",
        "citation": "EU Reg 575/2013",
        "document_type": "regulation",
        "jurisdiction": "EU",
        "effective_date": "2014-01-01",
        "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex:32013R0575",
    },
    {
        "id": "1",
        "name": "Dodd-Frank Act",
        "citation": "Pub.L. 111-203",
        "document_type": "legislation",
        "jurisdiction": "US",
        "effective_date": "2010-07-21",
        "url": None,
    },
]

MOCK_PARAMETERS = [
    {
        "id": "0",
        "name": "CET1 minimum ratio",
        "value": 0.045,
        "unit": "ratio",
        "parameter_type": "regulatory",
        "jurisdiction": "EU",
        "legal_basis_name": "Basel III CRR",
        "legal_basis_id": "0",
        "legal_basis_citation": "EU Reg 575/2013",
        "legal_basis_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex:32013R0575",
        "notes": None,
    },
    {
        "id": "1",
        "name": "Fed Funds target",
        "value": 0.055,
        "unit": "rate",
        "parameter_type": "policy",
        "jurisdiction": "US",
        "legal_basis_name": None,
        "legal_basis_id": None,
        "legal_basis_citation": None,
        "legal_basis_url": None,
        "notes": None,
    },
]

MOCK_RELATIONSHIPS = [
    {
        "id": "0",
        "source_acronym": "FED",
        "source_name": "Federal Reserve System",
        "target_acronym": "JPM",
        "target_name": "JPMorgan Chase",
        "relationship_type": "supervises",
        "value": None,
        "notes": None,
    },
    {
        "id": "1",
        "source_acronym": "JPM",
        "source_name": "JPMorgan Chase",
        "target_acronym": "DB",
        "target_name": "Deutsche Bank",
        "relationship_type": "interbank_lending",
        "value": 5000.0,
        "notes": "Estimated exposure",
    },
]


@pytest.fixture
def client():
    set_cache({
        "institutions": MOCK_INSTITUTIONS,
        "parameters": MOCK_PARAMETERS,
        "relationships": MOCK_RELATIONSHIPS,
        "legal_bases": MOCK_LEGAL_BASES,
        "inst_by_acronym": {i["acronym"]: i for i in MOCK_INSTITUTIONS},
    })
    yield TestClient(app)
    clear_cache()


# ── Health Sprint 32 ──────────────────────────────────────────────


class TestHealthSprint32:
    """Verify sprint 32."""

    def test_sprint_is_33(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json()["sprint"] == 36


# ── Ontology Summary ──────────────────────────────────────────────


class TestOntologySummary:
    """Tests for /api/v1/ontology/summary."""

    def test_summary_counts(self, client):
        response = client.get("/api/v1/ontology/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["total_institutions"] == 3
        assert data["total_parameters"] == 2
        assert data["total_relationships"] == 2
        assert data["total_legal_bases"] == 2
        assert data["gsib_count"] == 2

    def test_summary_breakdowns(self, client):
        response = client.get("/api/v1/ontology/summary")
        data = response.json()
        assert data["institutions_by_tier"]["1"] == 2
        assert data["institutions_by_tier"]["2"] == 1
        assert data["institutions_by_type"]["commercial_bank"] == 2
        assert data["institutions_by_type"]["central_bank"] == 1
        assert data["institutions_by_jurisdiction"]["US"] == 2
        assert data["institutions_by_jurisdiction"]["EU"] == 1


# ── Institution Endpoints ─────────────────────────────────────────


class TestInstitutionEndpoints:
    """Tests for /api/v1/ontology/institutions."""

    def test_list_all(self, client):
        response = client.get("/api/v1/ontology/institutions")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["institutions"]) == 3

    def test_filter_by_tier(self, client):
        response = client.get("/api/v1/ontology/institutions?tier=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for inst in data["institutions"]:
            assert inst["tier"] == 1

    def test_filter_by_jurisdiction(self, client):
        response = client.get("/api/v1/ontology/institutions?jurisdiction=US")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for inst in data["institutions"]:
            assert inst["jurisdiction"] == "US"

    def test_filter_by_type(self, client):
        response = client.get(
            "/api/v1/ontology/institutions?institution_type=central_bank"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["institutions"][0]["acronym"] == "FED"

    def test_filter_gsib(self, client):
        response = client.get("/api/v1/ontology/institutions?is_gsib=true")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for inst in data["institutions"]:
            assert inst["is_gsib"] is True

    def test_search(self, client):
        response = client.get("/api/v1/ontology/institutions?search=JPMorgan")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["institutions"][0]["acronym"] == "JPM"

    def test_search_by_acronym(self, client):
        response = client.get("/api/v1/ontology/institutions?search=DB")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["institutions"][0]["name"] == "Deutsche Bank"

    def test_pagination(self, client):
        response = client.get("/api/v1/ontology/institutions?offset=1&limit=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["institutions"]) == 1
        assert data["offset"] == 1
        assert data["limit"] == 1

    def test_detail(self, client):
        response = client.get("/api/v1/ontology/institutions/0")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "JPMorgan Chase"
        assert data["lei"] == "8I5DZWZKVSZI1NUHU748"
        assert data["bic"] == "CHASUS33"
        assert data["gsib_bucket"] == 4

    def test_detail_not_found(self, client):
        response = client.get("/api/v1/ontology/institutions/999")
        assert response.status_code == 404


# ── Parameter Endpoints ───────────────────────────────────────────


class TestParameterEndpoints:
    """Tests for /api/v1/ontology/parameters."""

    def test_list_all(self, client):
        response = client.get("/api/v1/ontology/parameters")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["parameters"]) == 2

    def test_filter_by_type(self, client):
        response = client.get("/api/v1/ontology/parameters?parameter_type=regulatory")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["parameters"][0]["name"] == "CET1 minimum ratio"

    def test_filter_by_jurisdiction(self, client):
        response = client.get("/api/v1/ontology/parameters?jurisdiction=US")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["parameters"][0]["name"] == "Fed Funds target"

    def test_detail_with_legal_basis(self, client):
        response = client.get("/api/v1/ontology/parameters/0")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "CET1 minimum ratio"
        assert data["value"] == 0.045
        assert data["legal_basis_name"] == "Basel III CRR"
        assert data["legal_basis_citation"] == "EU Reg 575/2013"

    def test_detail_not_found(self, client):
        response = client.get("/api/v1/ontology/parameters/999")
        assert response.status_code == 404


# ── Relationship Endpoints ────────────────────────────────────────


class TestRelationshipEndpoints:
    """Tests for /api/v1/ontology/relationships."""

    def test_list_all(self, client):
        response = client.get("/api/v1/ontology/relationships")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["relationships"]) == 2

    def test_filter_by_type(self, client):
        response = client.get(
            "/api/v1/ontology/relationships?relationship_type=supervises"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["relationships"][0]["source_acronym"] == "FED"
        assert data["relationships"][0]["target_acronym"] == "JPM"

    def test_pagination(self, client):
        response = client.get("/api/v1/ontology/relationships?offset=0&limit=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["relationships"]) == 1


# ── Legal Basis Endpoints ─────────────────────────────────────────


class TestLegalBasisEndpoints:
    """Tests for /api/v1/ontology/legal-bases."""

    def test_list_all(self, client):
        response = client.get("/api/v1/ontology/legal-bases")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["legal_bases"]) == 2

    def test_filter_by_jurisdiction(self, client):
        response = client.get("/api/v1/ontology/legal-bases?jurisdiction=US")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["legal_bases"][0]["name"] == "Dodd-Frank Act"

    def test_filter_by_document_type(self, client):
        response = client.get("/api/v1/ontology/legal-bases?document_type=regulation")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["legal_bases"][0]["name"] == "Basel III CRR"

    def test_detail_with_linked_params(self, client):
        response = client.get("/api/v1/ontology/legal-bases/0")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Basel III CRR"
        assert data["citation"] == "EU Reg 575/2013"
        assert len(data["parameters"]) == 1
        assert data["parameters"][0]["name"] == "CET1 minimum ratio"

    def test_detail_not_found(self, client):
        response = client.get("/api/v1/ontology/legal-bases/999")
        assert response.status_code == 404


# ── Input Validation ──────────────────────────────────────────────


class TestOntologyInputValidation:
    """Input validation for ontology endpoints."""

    def test_invalid_search_rejected(self, client):
        response = client.get(
            "/api/v1/ontology/institutions?search='; DROP TABLE institutions;--"
        )
        assert response.status_code == 400

    def test_invalid_filter_rejected(self, client):
        response = client.get(
            "/api/v1/ontology/institutions?jurisdiction=US' OR '1'='1"
        )
        assert response.status_code == 400

    def test_invalid_institution_type_rejected(self, client):
        response = client.get(
            "/api/v1/ontology/institutions?institution_type=<script>alert(1)</script>"
        )
        assert response.status_code == 400

    def test_tier_out_of_range(self, client):
        response = client.get("/api/v1/ontology/institutions?tier=99")
        assert response.status_code == 422

    def test_limit_too_large(self, client):
        response = client.get("/api/v1/ontology/institutions?limit=500")
        assert response.status_code == 422
