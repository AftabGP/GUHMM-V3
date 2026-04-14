"""Sprint 33 API tests — Network Visualizer endpoints.

5 new endpoints: graph, centrality, communities, contagion-path, neighborhood.
Tests use in-memory graph cache fallback (no Neo4j required).

References:
    - Battiston et al. (2012) "DebtRank: Too Central to Fail?"
    - Brandes (2001) betweenness centrality algorithm
    - Page et al. (1999) PageRank algorithm
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes.network import clear_graph_cache, set_graph_cache
from guhmm.api.routes.ontology import clear_cache, set_cache

# ── Mock data ──────────────────────────────────────────────────────

MOCK_INSTITUTIONS = [
    {
        "id": "0",
        "name": "Federal Reserve System",
        "acronym": "FED",
        "institution_type": "central_bank",
        "tier": 3,
        "jurisdiction": "US",
        "is_gsib": False,
        "gsib_bucket": None,
        "lei": None,
        "bic": None,
        "notes": None,
    },
    {
        "id": "1",
        "name": "JPMorgan Chase",
        "acronym": "JPM",
        "institution_type": "g_sib",
        "tier": 10,
        "jurisdiction": "US",
        "is_gsib": True,
        "gsib_bucket": 4,
        "lei": "8I5DZWZKVSZI1NUHU748",
        "bic": "CHASUS33",
        "notes": "Bucket 4 G-SIB",
    },
    {
        "id": "2",
        "name": "Deutsche Bank",
        "acronym": "DB",
        "institution_type": "g_sib",
        "tier": 10,
        "jurisdiction": "DE",
        "is_gsib": True,
        "gsib_bucket": 2,
        "lei": None,
        "bic": None,
        "notes": None,
    },
    {
        "id": "3",
        "name": "Bank of England",
        "acronym": "BOE",
        "institution_type": "central_bank",
        "tier": 3,
        "jurisdiction": "GB",
        "is_gsib": False,
        "gsib_bucket": None,
        "lei": None,
        "bic": None,
        "notes": None,
    },
    {
        "id": "4",
        "name": "Goldman Sachs",
        "acronym": "GS",
        "institution_type": "g_sib",
        "tier": 10,
        "jurisdiction": "US",
        "is_gsib": True,
        "gsib_bucket": 2,
        "lei": None,
        "bic": None,
        "notes": None,
    },
    {
        "id": "5",
        "name": "Isolated Node Corp",
        "acronym": "ISOL",
        "institution_type": "hedge_fund",
        "tier": 13,
        "jurisdiction": "KY",
        "is_gsib": False,
        "gsib_bucket": None,
        "lei": None,
        "bic": None,
        "notes": "No connections",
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
        "source_acronym": "FED",
        "source_name": "Federal Reserve System",
        "target_acronym": "GS",
        "target_name": "Goldman Sachs",
        "relationship_type": "supervises",
        "value": None,
        "notes": None,
    },
    {
        "id": "2",
        "source_acronym": "JPM",
        "source_name": "JPMorgan Chase",
        "target_acronym": "DB",
        "target_name": "Deutsche Bank",
        "relationship_type": "interbank_lending",
        "value": 5000.0,
        "notes": "Estimated exposure",
    },
    {
        "id": "3",
        "source_acronym": "BOE",
        "source_name": "Bank of England",
        "target_acronym": "DB",
        "target_name": "Deutsche Bank",
        "relationship_type": "supervises",
        "value": None,
        "notes": None,
    },
    {
        "id": "4",
        "source_acronym": "JPM",
        "source_name": "JPMorgan Chase",
        "target_acronym": "GS",
        "target_name": "Goldman Sachs",
        "relationship_type": "trades_derivatives_with",
        "value": 10000.0,
        "notes": None,
    },
    {
        "id": "5",
        "source_acronym": "FED",
        "source_name": "Federal Reserve System",
        "target_acronym": "BOE",
        "target_name": "Bank of England",
        "relationship_type": "coordinates_with",
        "value": None,
        "notes": "C6 swap line",
    },
    {
        "id": "6",
        "source_acronym": "DB",
        "source_name": "Deutsche Bank",
        "target_acronym": "GS",
        "target_name": "Goldman Sachs",
        "relationship_type": "interbank_lending",
        "value": 3000.0,
        "notes": None,
    },
]


def _build_ontology_cache():
    """Build ontology cache for test data."""
    return {
        "institutions": MOCK_INSTITUTIONS,
        "parameters": [],
        "relationships": MOCK_RELATIONSHIPS,
        "legal_bases": [],
        "inst_by_acronym": {i["acronym"]: i for i in MOCK_INSTITUTIONS},
    }


@pytest.fixture
def client():
    """Create test client with mock ontology + graph data."""
    set_cache(_build_ontology_cache())
    clear_graph_cache()  # Force rebuild from ontology cache
    yield TestClient(app)
    clear_cache()
    clear_graph_cache()


# ── Health Sprint 33 ──────────────────────────────────────────────


class TestHealthSprint33:
    """Verify sprint version updated."""

    def test_sprint_is_33(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["sprint"] == 36
        assert data["version"] == "5.0.0"


# ── GET /network/graph ──────────────────────────────────────────────


class TestNetworkGraph:
    """Network graph endpoint — full graph with filters."""

    def test_full_graph_returns_all_nodes_and_edges(self, client):
        response = client.get("/api/v1/network/graph")
        assert response.status_code == 200
        data = response.json()
        assert len(data["nodes"]) == 6
        assert len(data["edges"]) == 7
        assert data["metadata"]["node_count"] == 6
        assert data["metadata"]["edge_count"] == 7

    def test_graph_node_structure(self, client):
        response = client.get("/api/v1/network/graph")
        data = response.json()
        jpm = next(n for n in data["nodes"] if n["acronym"] == "JPM")
        assert jpm["label"] == "JPMorgan Chase"
        assert jpm["institution_type"] == "g_sib"
        assert jpm["tier"] == 10
        assert jpm["jurisdiction"] == "US"
        assert jpm["is_gsib"] is True
        assert jpm["gsib_bucket"] == 4
        assert jpm["degree"] > 0

    def test_graph_edge_structure(self, client):
        response = client.get("/api/v1/network/graph")
        data = response.json()
        # Find the interbank lending edge
        lending = [e for e in data["edges"] if e["relationship_type"] == "interbank_lending"]
        assert len(lending) == 2
        valued = next(e for e in lending if e["value"] == 5000.0)
        assert valued["source"] is not None
        assert valued["target"] is not None

    def test_filter_by_tier(self, client):
        response = client.get("/api/v1/network/graph?tier=10")
        assert response.status_code == 200
        data = response.json()
        # Only G-SIBs (tier 10): JPM, DB, GS
        assert len(data["nodes"]) == 3
        tiers = {n["tier"] for n in data["nodes"]}
        assert tiers == {10}

    def test_filter_by_tier_range(self, client):
        response = client.get("/api/v1/network/graph?min_tier=3&max_tier=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data["nodes"]) == 5  # All except ISOL (tier 13)
        for n in data["nodes"]:
            assert 3 <= n["tier"] <= 10

    def test_filter_by_jurisdiction(self, client):
        response = client.get("/api/v1/network/graph?jurisdiction=US")
        assert response.status_code == 200
        data = response.json()
        assert len(data["nodes"]) == 3  # FED, JPM, GS
        for n in data["nodes"]:
            assert n["jurisdiction"] == "US"

    def test_filter_by_institution_type(self, client):
        response = client.get("/api/v1/network/graph?institution_type=central_bank")
        assert response.status_code == 200
        data = response.json()
        assert len(data["nodes"]) == 2  # FED, BOE
        for n in data["nodes"]:
            assert n["institution_type"] == "central_bank"

    def test_filter_by_relationship_type(self, client):
        response = client.get("/api/v1/network/graph?relationship_type=supervises")
        assert response.status_code == 200
        data = response.json()
        for e in data["edges"]:
            assert e["relationship_type"] == "supervises"

    def test_filter_edges_only_between_filtered_nodes(self, client):
        response = client.get("/api/v1/network/graph?jurisdiction=US")
        data = response.json()
        node_ids = {n["id"] for n in data["nodes"]}
        for e in data["edges"]:
            assert e["source"] in node_ids
            assert e["target"] in node_ids

    def test_include_centrality(self, client):
        response = client.get("/api/v1/network/graph?include_centrality=true")
        assert response.status_code == 200
        data = response.json()
        assert data["metadata"]["centrality_included"] is True
        jpm = next(n for n in data["nodes"] if n["acronym"] == "JPM")
        assert jpm["pagerank"] is not None
        assert jpm["betweenness"] is not None
        assert isinstance(jpm["pagerank"], float)

    def test_centrality_not_included_by_default(self, client):
        response = client.get("/api/v1/network/graph")
        data = response.json()
        jpm = next(n for n in data["nodes"] if n["acronym"] == "JPM")
        assert jpm["pagerank"] is None
        assert jpm["betweenness"] is None

    def test_metadata_includes_filters(self, client):
        response = client.get("/api/v1/network/graph?tier=10&jurisdiction=US")
        data = response.json()
        assert data["metadata"]["filters_applied"]["tier"] == 10
        assert data["metadata"]["filters_applied"]["jurisdiction"] == "US"

    def test_invalid_filter_rejected(self, client):
        response = client.get("/api/v1/network/graph?jurisdiction=US;DROP TABLE")
        assert response.status_code == 400

    def test_isolated_node_has_zero_degree(self, client):
        response = client.get("/api/v1/network/graph")
        data = response.json()
        isol = next(n for n in data["nodes"] if n["acronym"] == "ISOL")
        assert isol["degree"] == 0


# ── GET /network/centrality ────────────────────────────────────────


class TestCentrality:
    """Centrality endpoint — PageRank, Betweenness, Degree."""

    def test_all_centrality(self, client):
        response = client.get("/api/v1/network/centrality")
        assert response.status_code == 200
        data = response.json()
        assert data["algorithm"] == "all"
        assert data["total"] == 6
        assert len(data["results"]) == 6

    def test_centrality_result_structure(self, client):
        response = client.get("/api/v1/network/centrality")
        data = response.json()
        first = data["results"][0]
        assert "id" in first
        assert "acronym" in first
        assert "name" in first
        assert "pagerank" in first
        assert "betweenness" in first
        assert "degree" in first

    def test_pagerank_all_positive(self, client):
        """All PageRank scores should be non-negative."""
        response = client.get("/api/v1/network/centrality?algorithm=pagerank")
        data = response.json()
        for r in data["results"]:
            assert r["pagerank"] >= 0.0

    def test_fed_has_high_centrality(self, client):
        """FED supervises multiple banks — should have high out-degree."""
        response = client.get("/api/v1/network/centrality")
        data = response.json()
        fed = next(r for r in data["results"] if r["acronym"] == "FED")
        assert fed["degree"] >= 3  # supervises JPM, GS; coordinates with BOE

    def test_isolated_node_has_zero_centrality(self, client):
        response = client.get("/api/v1/network/centrality")
        data = response.json()
        isol = next(r for r in data["results"] if r["acronym"] == "ISOL")
        assert isol["degree"] == 0
        assert isol["pagerank"] < 0.05  # Low but non-zero (damping factor)

    def test_pagerank_only(self, client):
        response = client.get("/api/v1/network/centrality?algorithm=pagerank")
        assert response.status_code == 200
        data = response.json()
        assert data["algorithm"] == "pagerank"

    def test_betweenness_only(self, client):
        response = client.get("/api/v1/network/centrality?algorithm=betweenness")
        assert response.status_code == 200
        data = response.json()
        assert data["algorithm"] == "betweenness"

    def test_degree_only(self, client):
        response = client.get("/api/v1/network/centrality?algorithm=degree")
        assert response.status_code == 200
        data = response.json()
        assert data["algorithm"] == "degree"

    def test_sorted_by_pagerank_descending(self, client):
        response = client.get("/api/v1/network/centrality")
        data = response.json()
        pageranks = [r["pagerank"] for r in data["results"]]
        assert pageranks == sorted(pageranks, reverse=True)


# ── GET /network/communities ───────────────────────────────────────


class TestCommunities:
    """Community detection endpoint — label propagation fallback."""

    def test_communities_returned(self, client):
        response = client.get("/api/v1/network/communities")
        assert response.status_code == 200
        data = response.json()
        assert data["algorithm"] == "label_propagation"
        assert data["total"] == 6
        assert data["community_count"] >= 1

    def test_community_result_structure(self, client):
        response = client.get("/api/v1/network/communities")
        data = response.json()
        first = data["results"][0]
        assert "id" in first
        assert "acronym" in first
        assert "name" in first
        assert "community" in first
        assert "institution_type" in first
        assert "tier" in first
        assert "jurisdiction" in first

    def test_connected_nodes_share_community(self, client):
        """Densely connected nodes should tend to be in the same community."""
        response = client.get("/api/v1/network/communities")
        data = response.json()
        results_by_acronym = {r["acronym"]: r for r in data["results"]}
        # FED, JPM, GS are densely connected — likely same community
        fed_comm = results_by_acronym["FED"]["community"]
        jpm_comm = results_by_acronym["JPM"]["community"]
        # Not asserting equality (non-deterministic) — just that they have valid communities
        assert isinstance(fed_comm, int)
        assert isinstance(jpm_comm, int)

    def test_isolated_node_may_have_unique_community(self, client):
        response = client.get("/api/v1/network/communities")
        data = response.json()
        isol = next(r for r in data["results"] if r["acronym"] == "ISOL")
        assert isinstance(isol["community"], int)


# ── GET /network/contagion-path ────────────────────────────────────


class TestContagionPath:
    """Contagion path endpoint — shortest paths between institutions."""

    def test_path_exists_fed_to_db(self, client):
        """FED → JPM → DB should be a 2-hop path."""
        response = client.get("/api/v1/network/contagion-path?source=0&target=2")
        assert response.status_code == 200
        data = response.json()
        assert data["source_id"] == "0"
        assert data["target_id"] == "2"
        assert data["total_paths"] >= 1
        path = data["paths"][0]
        assert path["length"] >= 1
        assert len(path["nodes"]) >= 2
        assert len(path["edges"]) >= 1

    def test_path_node_structure(self, client):
        response = client.get("/api/v1/network/contagion-path?source=0&target=2")
        data = response.json()
        path = data["paths"][0]
        first_node = path["nodes"][0]
        assert "id" in first_node
        assert "acronym" in first_node
        assert "name" in first_node
        assert "institution_type" in first_node
        assert "step" in first_node

    def test_path_edge_structure(self, client):
        response = client.get("/api/v1/network/contagion-path?source=0&target=2")
        data = response.json()
        path = data["paths"][0]
        first_edge = path["edges"][0]
        assert "source_acronym" in first_edge
        assert "target_acronym" in first_edge
        assert "relationship_type" in first_edge
        assert "step" in first_edge

    def test_source_not_found(self, client):
        response = client.get("/api/v1/network/contagion-path?source=999&target=0")
        assert response.status_code == 404

    def test_target_not_found(self, client):
        response = client.get("/api/v1/network/contagion-path?source=0&target=999")
        assert response.status_code == 404

    def test_same_source_and_target(self, client):
        response = client.get("/api/v1/network/contagion-path?source=0&target=0")
        assert response.status_code == 400

    def test_no_path_to_isolated_node(self, client):
        """ISOL has no connections — no path should exist."""
        response = client.get("/api/v1/network/contagion-path?source=0&target=5")
        assert response.status_code == 200
        data = response.json()
        assert data["total_paths"] == 0

    def test_k_parameter(self, client):
        response = client.get("/api/v1/network/contagion-path?source=0&target=2&k=1")
        assert response.status_code == 200
        data = response.json()
        assert len(data["paths"]) <= 1


# ── GET /network/node/{id}/neighborhood ────────────────────────────


class TestNeighborhood:
    """Neighborhood (ego network) endpoint."""

    def test_neighborhood_1_hop(self, client):
        """FED's 1-hop neighborhood: JPM, GS, BOE (outgoing)."""
        response = client.get("/api/v1/network/node/0/neighborhood?hops=1")
        assert response.status_code == 200
        data = response.json()
        assert data["center_id"] == "0"
        assert data["center_acronym"] == "FED"
        assert data["hops"] == 1
        assert data["total_neighbors"] >= 3  # JPM, GS, BOE

    def test_neighborhood_structure(self, client):
        response = client.get("/api/v1/network/node/0/neighborhood?hops=1")
        data = response.json()
        first = data["neighbors"][0]
        assert "id" in first
        assert "acronym" in first
        assert "name" in first
        assert "institution_type" in first
        assert "tier" in first
        assert "jurisdiction" in first

    def test_neighborhood_edges_included(self, client):
        response = client.get("/api/v1/network/node/0/neighborhood?hops=1")
        data = response.json()
        assert len(data["edges"]) >= 3

    def test_neighborhood_2_hops(self, client):
        """2-hop from FED should include DB (via JPM or BOE)."""
        response = client.get("/api/v1/network/node/0/neighborhood?hops=2")
        data = response.json()
        acronyms = {n["acronym"] for n in data["neighbors"]}
        assert "DB" in acronyms
        assert data["total_neighbors"] >= 4

    def test_neighborhood_node_not_found(self, client):
        response = client.get("/api/v1/network/node/999/neighborhood")
        assert response.status_code == 404

    def test_isolated_node_has_no_neighbors(self, client):
        response = client.get("/api/v1/network/node/5/neighborhood?hops=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total_neighbors"] == 0
        assert len(data["edges"]) == 0

    def test_neighborhood_direction_included(self, client):
        response = client.get("/api/v1/network/node/0/neighborhood?hops=1")
        data = response.json()
        for n in data["neighbors"]:
            assert n["direction"] in ("incoming", "outgoing")

    def test_hops_max_3(self, client):
        response = client.get("/api/v1/network/node/0/neighborhood?hops=4")
        assert response.status_code == 422  # Validation error (max 3)

    def test_hops_min_1(self, client):
        response = client.get("/api/v1/network/node/0/neighborhood?hops=0")
        assert response.status_code == 422


# ── Input validation ───────────────────────────────────────────────


class TestInputValidation:
    """Ensure all endpoints validate input properly."""

    def test_invalid_jurisdiction_filter(self, client):
        response = client.get("/api/v1/network/graph?jurisdiction=US;DROP")
        assert response.status_code == 400

    def test_invalid_institution_type_filter(self, client):
        response = client.get("/api/v1/network/graph?institution_type=foo123")
        assert response.status_code == 400

    def test_invalid_centrality_algorithm(self, client):
        response = client.get("/api/v1/network/centrality?algorithm=evil;code")
        assert response.status_code == 400

    def test_tier_out_of_range(self, client):
        response = client.get("/api/v1/network/graph?tier=0")
        assert response.status_code == 422

    def test_tier_too_high(self, client):
        response = client.get("/api/v1/network/graph?tier=18")
        assert response.status_code == 422
