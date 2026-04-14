"""Tests for Sprint 31 FastAPI endpoints — Full Layer 2 API.

Tests use FastAPI TestClient (httpx) with in-memory stores.
No database required.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes import (
    analysis,
    benchmarks,
    calibration,
    distributions,
    events,
    evidence,
    macro,
    provenance,
    runs,
)


@pytest.fixture(autouse=True)
def _clear_stores():
    """Clear all in-memory stores before and after each test."""
    runs.clear_store()
    analysis.clear_store()
    benchmarks.clear_store()
    distributions.clear_store()
    provenance.clear_store()
    events.clear_store()
    macro.clear_store()
    evidence.clear_store()
    yield
    runs.clear_store()
    analysis.clear_store()
    benchmarks.clear_store()
    distributions.clear_store()
    provenance.clear_store()
    events.clear_store()
    macro.clear_store()
    evidence.clear_store()


@pytest.fixture
def client():
    return TestClient(app)


# ── Fixtures ────────────────────────────────────────────────────

RUN_ID = "abc12345-1234-5678-9abc-def012345678"


@pytest.fixture
def sample_benchmarks():
    return [
        {
            "benchmark_model": "dsge",
            "metric_name": "gdp",
            "guhmm_value": -4.3,
            "benchmark_value": -2.1,
            "difference": -2.2,
            "source_reference": "Smets & Wouters (2007)",
        },
        {
            "benchmark_model": "var",
            "metric_name": "gdp",
            "guhmm_value": -4.3,
            "benchmark_value": -3.8,
            "difference": -0.5,
            "source_reference": "Stock & Watson (2001)",
        },
        {
            "benchmark_model": "dsge",
            "metric_name": "credit",
            "guhmm_value": 15.2,
            "benchmark_value": 10.5,
            "difference": 4.7,
        },
    ]


@pytest.fixture
def sample_distributions():
    return [
        {
            "scenario_name": "baseline",
            "metric_name": "gdp",
            "mean": 2.1,
            "std": 0.5,
            "ci_lower": 1.1,
            "ci_upper": 3.1,
        },
        {
            "scenario_name": "baseline",
            "metric_name": "credit",
            "mean": 5.0,
            "std": 1.2,
            "ci_lower": 2.6,
            "ci_upper": 7.4,
        },
        {
            "scenario_name": "cf_banking",
            "metric_name": "gdp",
            "mean": 1.5,
            "std": 0.8,
            "ci_lower": -0.1,
            "ci_upper": 3.1,
        },
    ]


@pytest.fixture
def sample_provenance():
    return [
        {
            "parameter_name": "alpha1",
            "parameter_value": 0.6,
            "source_type": "literature",
            "source_reference": "Godley & Lavoie (2007), Table 3.2",
        },
        {
            "parameter_name": "r_base",
            "parameter_value": 0.025,
            "source_type": "Black-it",
            "source_reference": "Calibration iteration 3, loss=0.042",
        },
    ]


@pytest.fixture
def sample_events():
    return [
        {
            "quarter": 12,
            "event_type": "stress_trigger",
            "agent_type": "government",
            "agent_id": None,
            "details": {"growth_shock": -0.06},
        },
        {
            "quarter": 15,
            "event_type": "forced_sale",
            "agent_type": "hedge_fund",
            "agent_id": "hf_1",
            "details": {"amount": 500.0, "reason": "margin_call"},
        },
        {
            "quarter": 15,
            "event_type": "regime_change",
            "agent_type": None,
            "agent_id": None,
            "details": {"from": "expansion", "to": "contraction"},
        },
    ]


@pytest.fixture
def sample_evidence():
    return {
        "time_series": {"gdp": [100.0, 101.0, 99.5], "omega": [0.6, 0.62, 0.58]},
        "final_state": {"omega": 0.58, "gdp_level": 99.5, "growth_rate": -0.015},
        "statistical_tests": {"granger": {"p_value": 0.01, "f_stat": 6.2}},
        "provenance": [
            {
                "parameter_name": "alpha1",
                "parameter_value": 0.6,
                "source_type": "literature",
                "source_reference": "Godley & Lavoie (2007)",
            }
        ],
        "benchmarks": [
            {
                "benchmark_model": "dsge",
                "metric_name": "gdp",
                "guhmm_value": -4.3,
                "benchmark_value": -2.1,
                "difference": -2.2,
            }
        ],
        "uncertainty": {"confidence_level": "95%", "distributions": []},
        "reproducibility": {
            "run_id": RUN_ID,
            "julia_version": "1.12.5",
            "seed": 42,
            "sha256": "a" * 64,
        },
    }


# ── Health (Sprint 31 bump) ────────────────────────────────────


class TestHealthUpdated:
    """Verify sprint number was bumped to 32."""

    def test_sprint_is_33(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json()["sprint"] == 36


# ── Benchmark Endpoints ─────────────────────────────────────────


class TestBenchmarkEndpoints:
    """Tests for /api/v1/runs/{run_id}/benchmarks."""

    def test_list_benchmarks_not_found(self, client):
        response = client.get(f"/api/v1/runs/{RUN_ID}/benchmarks")
        assert response.status_code == 404

    def test_list_benchmarks_with_data(self, client, sample_benchmarks):
        benchmarks.add_benchmarks_to_store(RUN_ID, sample_benchmarks)
        response = client.get(f"/api/v1/runs/{RUN_ID}/benchmarks")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["benchmarks"]) == 3
        assert data["benchmarks"][0]["benchmark_model"] == "dsge"

    def test_filter_by_metric(self, client, sample_benchmarks):
        benchmarks.add_benchmarks_to_store(RUN_ID, sample_benchmarks)
        response = client.get(f"/api/v1/runs/{RUN_ID}/benchmarks?metric=credit")
        data = response.json()
        assert data["total"] == 1
        assert data["benchmarks"][0]["metric_name"] == "credit"

    def test_filter_no_match(self, client, sample_benchmarks):
        benchmarks.add_benchmarks_to_store(RUN_ID, sample_benchmarks)
        response = client.get(f"/api/v1/runs/{RUN_ID}/benchmarks?metric=nonexistent")
        data = response.json()
        assert data["total"] == 0


# ── Distribution Endpoints ──────────────────────────────────────


class TestDistributionEndpoints:
    """Tests for /api/v1/runs/{run_id}/distributions."""

    def test_list_distributions_not_found(self, client):
        response = client.get(f"/api/v1/runs/{RUN_ID}/distributions")
        assert response.status_code == 404

    def test_list_distributions_with_data(self, client, sample_distributions):
        distributions.add_distributions_to_store(RUN_ID, sample_distributions)
        response = client.get(f"/api/v1/runs/{RUN_ID}/distributions")
        data = response.json()
        assert data["total"] == 3
        assert data["distributions"][0]["scenario_name"] == "baseline"

    def test_filter_by_scenario(self, client, sample_distributions):
        distributions.add_distributions_to_store(RUN_ID, sample_distributions)
        response = client.get(f"/api/v1/runs/{RUN_ID}/distributions?scenario=cf_banking")
        data = response.json()
        assert data["total"] == 1
        assert data["distributions"][0]["metric_name"] == "gdp"
        assert data["distributions"][0]["mean"] == 1.5


# ── Provenance Endpoints ────────────────────────────────────────


class TestProvenanceEndpoints:
    """Tests for /api/v1/runs/{run_id}/provenance."""

    def test_list_provenance_not_found(self, client):
        response = client.get(f"/api/v1/runs/{RUN_ID}/provenance")
        assert response.status_code == 404

    def test_list_provenance_with_data(self, client, sample_provenance):
        provenance.add_provenance_to_store(RUN_ID, sample_provenance)
        response = client.get(f"/api/v1/runs/{RUN_ID}/provenance")
        data = response.json()
        assert data["total"] == 2
        assert data["provenance"][0]["parameter_name"] == "alpha1"
        assert data["provenance"][0]["source_type"] == "literature"
        assert "Godley" in data["provenance"][0]["source_reference"]


# ── Event Endpoints ─────────────────────────────────────────────


class TestEventEndpoints:
    """Tests for /api/v1/runs/{run_id}/events."""

    def test_list_events_not_found(self, client):
        response = client.get(f"/api/v1/runs/{RUN_ID}/events")
        assert response.status_code == 404

    def test_list_events_with_data(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(f"/api/v1/runs/{RUN_ID}/events")
        data = response.json()
        assert data["total"] == 3
        assert data["events"][0]["event_type"] == "stress_trigger"

    def test_filter_by_type(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(f"/api/v1/runs/{RUN_ID}/events?event_type=forced_sale")
        data = response.json()
        assert data["total"] == 1
        assert data["events"][0]["agent_type"] == "hedge_fund"

    def test_filter_by_quarter(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(f"/api/v1/runs/{RUN_ID}/events?quarter=15")
        data = response.json()
        assert data["total"] == 2  # forced_sale + regime_change

    def test_filter_combined(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(
            f"/api/v1/runs/{RUN_ID}/events?event_type=forced_sale&quarter=15"
        )
        data = response.json()
        assert data["total"] == 1


# ── Macro Endpoints ─────────────────────────────────────────────


class TestMacroEndpoints:
    """Tests for /api/v1/macro/sources and /api/v1/macro/series."""

    def test_list_sources(self, client):
        response = client.get("/api/v1/macro/sources")
        assert response.status_code == 200
        sources = response.json()
        assert len(sources) == 5
        source_names = [s["source"] for s in sources]
        assert "fred" in source_names
        assert "bis" in source_names
        assert "ecb" in source_names
        assert "imf" in source_names
        assert "yahoo" in source_names

    def test_fred_source_has_11_series(self, client):
        response = client.get("/api/v1/macro/sources")
        sources = {s["source"]: s for s in response.json()}
        assert sources["fred"]["series_count"] == 11
        assert "GDPC1" in sources["fred"]["series_ids"]
        assert "FEDFUNDS" in sources["fred"]["series_ids"]

    def test_query_series_not_found(self, client):
        response = client.get(
            "/api/v1/macro/series?source=fred&series_id=GDPC1"
        )
        assert response.status_code == 404

    def test_query_series_with_data(self, client):
        macro.add_series_to_store("fred:GDPC1", {
            "series_id": "GDPC1",
            "source": "fred",
            "country": "US",
            "dates": [date(2020, 1, 1), date(2020, 4, 1), date(2020, 7, 1)],
            "values": [21726.0, 19520.0, 21170.0],
            "unit": "billions",
            "frequency": "quarterly",
        })
        response = client.get(
            "/api/v1/macro/series?source=fred&series_id=GDPC1"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["series_id"] == "GDPC1"
        assert data["source"] == "fred"
        assert len(data["dates"]) == 3
        assert len(data["values"]) == 3

    def test_query_series_date_filter(self, client):
        macro.add_series_to_store("fred:FEDFUNDS", {
            "series_id": "FEDFUNDS",
            "source": "fred",
            "country": "US",
            "dates": [date(2020, 1, 1), date(2020, 4, 1), date(2020, 7, 1)],
            "values": [1.55, 0.05, 0.09],
            "unit": "percent",
            "frequency": "quarterly",
        })
        response = client.get(
            "/api/v1/macro/series?source=fred&series_id=FEDFUNDS"
            "&start=2020-04-01&end=2020-07-01"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["dates"]) == 2
        assert data["values"][0] == 0.05


# ── Calibration Endpoints ───────────────────────────────────────


class TestCalibrationEndpoints:
    """Tests for /api/v1/calibration/classify, classify-sequence, thresholds."""

    def test_get_thresholds(self, client):
        response = client.get("/api/v1/calibration/thresholds")
        assert response.status_code == 200
        data = response.json()
        assert data["gdp_contraction"] == 0.0
        assert data["gdp_high_growth"] == 2.0
        assert data["cpi_deflation"] == 1.0
        assert data["cpi_high_inflation"] == 3.0
        assert data["credit_deleveraging"] == 0.0
        assert data["credit_boom"] == 5.0

    def test_classify_single_expansion(self, client):
        response = client.post("/api/v1/calibration/classify", json={
            "country": "US",
            "quarter_date": "2006-01-01",
            "gdp_growth": 2.5,
            "cpi_inflation": 2.0,
            "credit_gap": 3.0,
        })
        assert response.status_code == 200
        data = response.json()
        assert data["country"] == "US"
        assert data["gdp_regime"] == "high_growth"
        assert data["inflation_regime"] == "low_inflation"
        assert data["credit_regime"] == "moderate_credit"
        assert data["is_crisis"] is False

    def test_classify_crisis(self, client):
        response = client.post("/api/v1/calibration/classify", json={
            "country": "US",
            "quarter_date": "2008-10-01",
            "gdp_growth": -2.1,
            "cpi_inflation": 3.8,
            "credit_gap": 8.5,
        })
        assert response.status_code == 200
        data = response.json()
        assert data["gdp_regime"] == "contraction"
        assert data["credit_regime"] == "credit_boom"
        assert data["is_crisis"] is True
        assert "contraction" in data["composite_code"]

    def test_classify_sequence(self, client):
        response = client.post("/api/v1/calibration/classify-sequence", json={
            "country": "US",
            "quarters": ["2007-01-01", "2008-01-01", "2009-01-01"],
            "gdp_values": [2.5, -0.5, -2.8],
            "cpi_values": [2.8, 3.8, -0.4],
            "credit_values": [6.0, 8.5, -1.0],
        })
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        # 2007: expansion
        assert data[0]["gdp_regime"] == "high_growth"
        assert data[0]["is_crisis"] is False
        # 2008: contraction + credit boom
        assert data[1]["gdp_regime"] == "contraction"
        assert data[1]["is_crisis"] is True
        # 2009: contraction + deleveraging
        assert data[2]["gdp_regime"] == "contraction"
        assert data[2]["credit_regime"] == "deleveraging"

    def test_custom_thresholds(self, client):
        response = client.post(
            "/api/v1/calibration/classify?gdp_high_growth=3.0",
            json={
                "country": "US",
                "quarter_date": "2006-01-01",
                "gdp_growth": 2.5,
                "cpi_inflation": 2.0,
                "credit_gap": 3.0,
            },
        )
        assert response.status_code == 200
        data = response.json()
        # With threshold at 3.0, 2.5% is now low_growth (not high_growth)
        assert data["gdp_regime"] == "low_growth"


# ── Academic View (Layer 3a) ────────────────────────────────────


class TestAcademicViewEndpoint:
    """Tests for /api/v1/evidence/academic-view/{run_id}."""

    def test_academic_view_not_found(self, client):
        response = client.get(f"/api/v1/evidence/academic-view/{RUN_ID}")
        assert response.status_code == 404

    def test_academic_view_full(self, client, sample_evidence):
        evidence.add_evidence_to_store(RUN_ID, sample_evidence)
        response = client.get(f"/api/v1/evidence/academic-view/{RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == RUN_ID

        # Methodology present (ODD protocol)
        assert "protocol" in data["methodology"]
        assert "ODD" in data["methodology"]["protocol"]
        assert "entities" in data["methodology"]
        assert data["methodology"]["entities"]["agent_types"] == 16

        # Results present
        assert "time_series" in data["results"]
        assert "final_state" in data["results"]

        # Provenance present
        assert len(data["calibration_provenance"]) == 1
        assert data["calibration_provenance"][0]["parameter_name"] == "alpha1"

        # Benchmarks present
        assert len(data["benchmarks"]) == 1
        assert data["benchmarks"][0]["benchmark_model"] == "dsge"

    def test_academic_view_excludes_internals(self, client, sample_evidence):
        """Layer 3a must rename internal variables to domain terms."""
        evidence.add_evidence_to_store(RUN_ID, sample_evidence)
        response = client.get(f"/api/v1/evidence/academic-view/{RUN_ID}")
        data = response.json()

        # Internal name "omega" should be renamed to "wage_share"
        ts_keys = list(data["results"]["time_series"].keys())
        assert "omega" not in ts_keys
        assert "wage_share" in ts_keys

        fs_keys = list(data["results"]["final_state"].keys())
        assert "omega" not in fs_keys
        assert "wage_share" in fs_keys
        assert "gdp_level" not in fs_keys
        assert "real_output" in fs_keys

    def test_reproducibility_metadata(self, client, sample_evidence):
        evidence.add_evidence_to_store(RUN_ID, sample_evidence)
        response = client.get(f"/api/v1/evidence/academic-view/{RUN_ID}")
        data = response.json()
        assert data["reproducibility"]["seed"] == 42
        assert data["reproducibility"]["julia_version"] == "1.12.5"


# ── CORS POST Support ──────────────────────────────────────────


class TestInputValidation:
    """Tests for input validation on query parameters."""

    def test_invalid_event_type_rejected(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(f"/api/v1/runs/{RUN_ID}/events?event_type='; DROP TABLE--")
        assert response.status_code == 400

    def test_quarter_out_of_range(self, client, sample_events):
        events.add_events_to_store(RUN_ID, sample_events)
        response = client.get(f"/api/v1/runs/{RUN_ID}/events?quarter=999")
        assert response.status_code == 422  # FastAPI validation (ge=0, le=400)

    def test_invalid_macro_source_rejected(self, client):
        response = client.get("/api/v1/macro/series?source=evil&series_id=GDPC1")
        assert response.status_code == 400

    def test_invalid_series_id_rejected(self, client):
        response = client.get("/api/v1/macro/series?source=fred&series_id='; DROP TABLE--")
        assert response.status_code == 400

    def test_invalid_country_code_rejected(self, client):
        response = client.get(
            "/api/v1/macro/series?source=fred&series_id=GDPC1&country=INVALID"
        )
        assert response.status_code == 400


class TestCORSPost:
    """Verify CORS allows POST for calibration endpoints."""

    def test_cors_post_allowed(self, client):
        response = client.options(
            "/api/v1/calibration/classify",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert response.status_code == 200
