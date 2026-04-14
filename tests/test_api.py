"""Tests for GUHMM FastAPI application — Sprint 31.

Tests use FastAPI TestClient (httpx) with in-memory stores.
No database required.
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes import analysis, runs


@pytest.fixture(autouse=True)
def _clear_stores():
    """Clear in-memory stores before each test."""
    runs.clear_store()
    analysis.clear_store()
    yield
    runs.clear_store()
    analysis.clear_store()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_run():
    """A sample run record for testing."""
    return {
        "run_id": "abc12345-1234-5678-9abc-def012345678",
        "timestamp_utc": "2026-04-03T12:00:00Z",
        "run_type": "single",
        "quarters": 40,
        "seed": 42,
        "sha256": "a" * 64,
        "wall_clock_seconds": 5.0,
    }


@pytest.fixture
def sample_analysis():
    """Sample analysis data for testing."""
    return {
        "time_series": {"gdp": [100.0, 101.0, 102.0]},
        "final_state": {"omega": 0.65},
        "statistical_tests": {"granger": {"p_value": 0.01}},
    }


class TestHealthEndpoint:
    """Tests for /api/v1/health."""

    def test_health_returns_ok(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["version"] == "5.0.0"
        assert data["sprint"] == 36


class TestRunsEndpoints:
    """Tests for /api/v1/runs."""

    def test_list_runs_empty(self, client):
        response = client.get("/api/v1/runs")
        assert response.status_code == 200
        data = response.json()
        assert data["runs"] == []
        assert data["total"] == 0

    def test_list_runs_with_data(self, client, sample_run):
        runs.add_run_to_store(sample_run)
        response = client.get("/api/v1/runs")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["runs"]) == 1
        assert data["runs"][0]["run_id"] == sample_run["run_id"]

    def test_list_runs_filter_by_type(self, client, sample_run):
        runs.add_run_to_store(sample_run)
        runs.add_run_to_store({**sample_run, "run_id": "xyz", "run_type": "validation"})

        # Filter for validation
        response = client.get("/api/v1/runs?run_type=validation")
        data = response.json()
        assert data["total"] == 1
        assert data["runs"][0]["run_type"] == "validation"

        # Filter for single
        response = client.get("/api/v1/runs?run_type=single")
        data = response.json()
        assert data["total"] == 1
        assert data["runs"][0]["run_type"] == "single"

    def test_get_run_found(self, client, sample_run):
        runs.add_run_to_store(sample_run)
        response = client.get(f"/api/v1/runs/{sample_run['run_id']}")
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == sample_run["run_id"]

    def test_get_run_not_found(self, client):
        response = client.get("/api/v1/runs/nonexistent-id")
        assert response.status_code == 404

    def test_list_runs_pagination(self, client, sample_run):
        for i in range(5):
            runs.add_run_to_store({**sample_run, "run_id": f"run-{i}"})
        response = client.get("/api/v1/runs?offset=2&limit=2")
        data = response.json()
        assert data["total"] == 5
        assert len(data["runs"]) == 2
        assert data["offset"] == 2
        assert data["limit"] == 2


class TestAnalysisEndpoints:
    """Tests for /api/v1/runs/{run_id}/analysis and /srm."""

    def test_get_analysis(self, client, sample_analysis):
        run_id = "test-run-001"
        analysis.add_analysis_to_store(run_id, sample_analysis)
        response = client.get(f"/api/v1/runs/{run_id}/analysis")
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == run_id
        assert "time_series" in data
        assert "gdp" in data["time_series"]

    def test_get_analysis_not_found(self, client):
        response = client.get("/api/v1/runs/nonexistent/analysis")
        assert response.status_code == 404

    def test_get_srm_export(self, client, sample_analysis):
        run_id = "test-run-002"
        analysis.add_analysis_to_store(run_id, sample_analysis)
        response = client.get(f"/api/v1/runs/{run_id}/srm")
        assert response.status_code == 200
        data = response.json()
        assert data["srm_version"] == "1.0"
        assert data["run_id"] == run_id

    def test_get_srm_not_found(self, client):
        response = client.get("/api/v1/runs/nonexistent/srm")
        assert response.status_code == 404


class TestCORS:
    """Test CORS configuration."""

    def test_cors_headers_present(self, client):
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        # CORS preflight should succeed
        assert response.status_code == 200
