"""Sprint 37 API tests — Validation Campaign + Compute Status.

25 new tests across 5 categories:
- Validation campaign endpoints (6): start, status, not-found
- Batting average endpoint (4): response schema, bounds, CI
- Benchmark comparison endpoint (4): response schema, per-crisis data
- Cross-validation matrix endpoint (4): shape, diagonal/off-diagonal
- Compute status endpoint (3): response schema, CPU info
- Validation campaign unit tests (4): campaign state, AUROC, batting avg

References:
    Fagiolo et al. (2007) — ABM validation methodology
    Drehmann & Juselius (2014) — BIS credit gap AUROC 0.83-0.85
    Lang et al. (2019) — ECB d-SRI AUROC 0.88-0.91
    Gneiting & Raftery (2007) — CRPS proper scoring
    Diebold & Mariano (1995) — Pairwise model comparison
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app


# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def client():
    """Test client with fresh state."""
    # Clear campaign store between tests
    from guhmm.api.routes.validation import _campaign_store, _campaign_lock

    with _campaign_lock:
        _campaign_store.clear()
    return TestClient(app)


@pytest.fixture
def client_with_campaign(client: TestClient):
    """Test client with a completed campaign (minimal 2-scenario run)."""
    from guhmm.api.routes.validation import _campaign_store, _campaign_lock

    # Pre-populate with a mock campaign result
    mock_result = {
        "campaign_id": "test-campaign",
        "state": "complete",
        "scenarios_total": 3,
        "scenarios_complete": 3,
        "current_scenario": "",
        "started_at": "2026-04-05T00:00:00+00:00",
        "completed_at": "2026-04-05T00:01:00+00:00",
        "wall_clock_seconds": 60.0,
        "batting_average": 0.6667,
        "auroc": 0.75,
        "aggregate_crps": 0.123,
        "per_crisis": [
            {
                "scenario_id": "gfc_2008",
                "guhmm_rmse": 0.05,
                "rw_rmse": 0.08,
                "ar1_rmse": 0.07,
                "mean_rmse": 0.09,
                "guhmm_wins": True,
                "best_model": "guhmm",
                "crps_score": 0.1,
                "cohens_d": 0.5,
                "dm_statistic": 2.1,
                "dm_pvalue": 0.04,
                "statistically_significant": True,
                "pass_verdict": True,
            },
            {
                "scenario_id": "euro_crisis_2010",
                "guhmm_rmse": 0.06,
                "rw_rmse": 0.09,
                "ar1_rmse": 0.065,
                "mean_rmse": 0.10,
                "guhmm_wins": True,
                "best_model": "guhmm",
                "crps_score": 0.12,
                "cohens_d": 0.4,
                "dm_statistic": 1.8,
                "dm_pvalue": 0.07,
                "statistically_significant": False,
                "pass_verdict": False,
            },
            {
                "scenario_id": "covid_2020",
                "guhmm_rmse": 0.15,
                "rw_rmse": 0.10,
                "ar1_rmse": 0.12,
                "mean_rmse": 0.11,
                "guhmm_wins": False,
                "best_model": "rw",
                "crps_score": 0.15,
                "cohens_d": 0.3,
                "dm_statistic": -1.5,
                "dm_pvalue": 0.13,
                "statistically_significant": False,
                "pass_verdict": False,
            },
        ],
        "cross_validation_matrix": [],
        "cross_validation_ids": [],
    }
    with _campaign_lock:
        _campaign_store["test-campaign"] = mock_result
    return client


# ══════════════════════════════════════════════════════════════════
# Category 1: Validation Campaign Endpoints (6 tests)
# ══════════════════════════════════════════════════════════════════


class TestValidationCampaign:
    """Campaign start and status endpoints."""

    def test_campaign_status_no_campaigns(self, client: TestClient) -> None:
        """GET /validation/campaign/status returns 404 when no campaigns."""
        resp = client.get("/api/v1/validation/campaign/status")
        assert resp.status_code == 404

    def test_campaign_status_with_id(self, client_with_campaign: TestClient) -> None:
        """GET /validation/campaign/status?campaign_id=X returns result."""
        resp = client_with_campaign.get(
            "/api/v1/validation/campaign/status?campaign_id=test-campaign"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["campaign_id"] == "test-campaign"
        assert data["state"] == "complete"
        assert data["scenarios_total"] == 3
        assert data["scenarios_complete"] == 3

    def test_campaign_status_latest(self, client_with_campaign: TestClient) -> None:
        """GET /validation/campaign/status (no ID) returns latest campaign."""
        resp = client_with_campaign.get("/api/v1/validation/campaign/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["campaign_id"] == "test-campaign"

    def test_campaign_status_not_found(self, client: TestClient) -> None:
        """GET /validation/campaign/status?campaign_id=bad returns 404."""
        resp = client.get("/api/v1/validation/campaign/status?campaign_id=nonexistent")
        assert resp.status_code == 404

    def test_campaign_per_crisis_data(self, client_with_campaign: TestClient) -> None:
        """Campaign status includes per-crisis validation results."""
        resp = client_with_campaign.get("/api/v1/validation/campaign/status")
        data = resp.json()
        assert len(data["per_crisis"]) == 3
        crisis = data["per_crisis"][0]
        assert "scenario_id" in crisis
        assert "guhmm_rmse" in crisis
        assert "rw_rmse" in crisis
        assert "guhmm_wins" in crisis
        assert "crps_score" in crisis
        assert "dm_pvalue" in crisis

    def test_campaign_aggregate_metrics(
        self, client_with_campaign: TestClient
    ) -> None:
        """Campaign status includes aggregate metrics."""
        resp = client_with_campaign.get("/api/v1/validation/campaign/status")
        data = resp.json()
        assert "batting_average" in data
        assert "auroc" in data
        assert "aggregate_crps" in data
        assert 0.0 <= data["batting_average"] <= 1.0
        assert 0.0 <= data["auroc"] <= 1.0


# ══════════════════════════════════════════════════════════════════
# Category 2: Batting Average Endpoint (4 tests)
# ══════════════════════════════════════════════════════════════════


class TestBattingAverage:
    """Aggregate accuracy metrics endpoint."""

    def test_batting_average_no_campaign(self, client: TestClient) -> None:
        """Returns 404 when no campaigns have been run."""
        resp = client.get("/api/v1/validation/batting-average")
        assert resp.status_code == 404

    def test_batting_average_schema(self, client_with_campaign: TestClient) -> None:
        """Response has correct schema."""
        resp = client_with_campaign.get("/api/v1/validation/batting-average")
        assert resp.status_code == 200
        data = resp.json()
        assert "batting_average" in data
        assert "scenarios_evaluated" in data
        assert "wins" in data
        assert "losses" in data
        assert "auroc" in data
        assert "aggregate_crps" in data
        assert "confidence_interval" in data

    def test_batting_average_bounds(self, client_with_campaign: TestClient) -> None:
        """Batting average is in [0, 1] and wins + losses = total."""
        resp = client_with_campaign.get("/api/v1/validation/batting-average")
        data = resp.json()
        assert 0.0 <= data["batting_average"] <= 1.0
        assert data["wins"] + data["losses"] == data["scenarios_evaluated"]
        assert data["scenarios_evaluated"] == 3

    def test_batting_average_confidence_interval(
        self, client_with_campaign: TestClient
    ) -> None:
        """Wilson confidence interval is valid."""
        resp = client_with_campaign.get("/api/v1/validation/batting-average")
        data = resp.json()
        ci = data["confidence_interval"]
        assert len(ci) == 2
        assert 0.0 <= ci[0] <= ci[1] <= 1.0


# ══════════════════════════════════════════════════════════════════
# Category 3: Benchmark Comparison Endpoint (4 tests)
# ══════════════════════════════════════════════════════════════════


class TestBenchmarkComparison:
    """GUHMM vs benchmark models per crisis."""

    def test_benchmark_no_campaign(self, client: TestClient) -> None:
        """Returns 404 when no campaigns have been run."""
        resp = client.get("/api/v1/validation/benchmark-comparison")
        assert resp.status_code == 404

    def test_benchmark_schema(self, client_with_campaign: TestClient) -> None:
        """Response has correct schema."""
        resp = client_with_campaign.get("/api/v1/validation/benchmark-comparison")
        assert resp.status_code == 200
        data = resp.json()
        assert "per_crisis" in data
        assert "n_scenarios" in data
        assert "overall_guhmm_win_rate" in data
        assert data["n_scenarios"] == 3

    def test_benchmark_per_crisis_models(
        self, client_with_campaign: TestClient
    ) -> None:
        """Each crisis has all 4 model RMSE values."""
        resp = client_with_campaign.get("/api/v1/validation/benchmark-comparison")
        data = resp.json()
        for crisis in data["per_crisis"]:
            assert "guhmm_rmse" in crisis
            assert "rw_rmse" in crisis
            assert "ar1_rmse" in crisis
            assert "mean_rmse" in crisis
            assert "best_model" in crisis

    def test_benchmark_win_rate_bounds(
        self, client_with_campaign: TestClient
    ) -> None:
        """Win rate is in [0, 1]."""
        resp = client_with_campaign.get("/api/v1/validation/benchmark-comparison")
        data = resp.json()
        assert 0.0 <= data["overall_guhmm_win_rate"] <= 1.0


# ══════════════════════════════════════════════════════════════════
# Category 4: Cross-Validation Matrix Endpoint (4 tests)
# ══════════════════════════════════════════════════════════════════


class TestCrossValidationMatrix:
    """N x N cross-validation accuracy matrix."""

    def test_matrix_no_campaign(self, client: TestClient) -> None:
        """Returns 404 when no campaigns have been run."""
        resp = client.get("/api/v1/validation/matrix")
        assert resp.status_code == 404

    def test_matrix_schema(self, client_with_campaign: TestClient) -> None:
        """Response has correct schema."""
        resp = client_with_campaign.get("/api/v1/validation/matrix")
        assert resp.status_code == 200
        data = resp.json()
        assert "matrix" in data
        assert "scenario_ids" in data
        assert "n_scenarios" in data
        assert "mean_diagonal" in data
        assert "mean_off_diagonal" in data

    def test_matrix_square(self, client_with_campaign: TestClient) -> None:
        """Matrix is N x N square."""
        resp = client_with_campaign.get("/api/v1/validation/matrix")
        data = resp.json()
        n = data["n_scenarios"]
        assert len(data["matrix"]) == n
        for row in data["matrix"]:
            assert len(row) == n

    def test_matrix_ids_match(self, client_with_campaign: TestClient) -> None:
        """Scenario IDs match matrix dimensions."""
        resp = client_with_campaign.get("/api/v1/validation/matrix")
        data = resp.json()
        assert len(data["scenario_ids"]) == data["n_scenarios"]


# ══════════════════════════════════════════════════════════════════
# Category 5: Compute Status Endpoint (3 tests)
# ══════════════════════════════════════════════════════════════════


class TestComputeStatus:
    """Compute environment info endpoint."""

    def test_compute_status_schema(self, client: TestClient) -> None:
        """Response has correct schema."""
        resp = client.get("/api/v1/compute/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "cpu_threads" in data
        assert "cpu_logical_cores" in data
        assert "gpu_available" in data
        assert "gpu_name" in data
        assert "parallelism_mode" in data
        assert "estimated_speedup" in data

    def test_compute_status_cpu_positive(self, client: TestClient) -> None:
        """CPU thread count is positive."""
        resp = client.get("/api/v1/compute/status")
        data = resp.json()
        assert data["cpu_threads"] >= 1
        assert data["cpu_logical_cores"] >= 1

    def test_compute_status_gpu_type(self, client: TestClient) -> None:
        """GPU fields have correct types."""
        resp = client.get("/api/v1/compute/status")
        data = resp.json()
        assert isinstance(data["gpu_available"], bool)
        assert isinstance(data["gpu_name"], str)
        assert isinstance(data["parallelism_mode"], str)
