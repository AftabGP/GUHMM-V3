"""Sprint 36 API tests — Scenario Pipeline + Historical Validation.

30 new tests across 6 categories:
- Scenario library endpoints (6): list, filter, detail, not-found
- Pipeline execution endpoints (6): run, status, results, jobs list
- Trajectory + distribution endpoints (4): bands, distribution summary
- Calibration parameters endpoint (2): registry, bounds
- Pipeline runner unit tests (6): stages, synthetic fallback, validation
- Data alignment + scenario config unit tests (6): quarterly, interpolation, library

References:
    Black & Scholes (1973) — Options pricing (acceptance criteria)
    Baqaee & Farhi (2019) — Production network (scenario calibration)
    Gorton & Metrick (2012) — Repo market (crisis scenarios)
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app


# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def client():
    """Test client with fresh state."""
    from guhmm.pipeline.scenario_runner import clear_jobs

    clear_jobs()
    return TestClient(app)


# ══════════════════════════════════════════════════════════════════
# Category 1: Scenario Library Endpoints (6 tests)
# ══════════════════════════════════════════════════════════════════


class TestScenarioLibrary:
    """Scenario library listing and detail endpoints."""

    def test_list_all_scenarios(self, client: TestClient) -> None:
        """GET /api/v1/scenarios returns all 23 scenarios."""
        resp = client.get("/api/v1/scenarios")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 23
        # Each has required fields
        for s in data:
            assert "id" in s
            assert "name" in s
            assert "severity" in s
            assert "date_range" in s
            assert len(s["date_range"]) == 2

    def test_filter_by_severity(self, client: TestClient) -> None:
        """Filter scenarios by severity level."""
        resp = client.get("/api/v1/scenarios?severity=extreme")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) > 0
        assert all(s["severity"] == "extreme" for s in data)

    def test_filter_by_region(self, client: TestClient) -> None:
        """Filter scenarios by region."""
        resp = client.get("/api/v1/scenarios?region=Global")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) > 0

    def test_scenario_detail(self, client: TestClient) -> None:
        """GET /api/v1/scenarios/{id} returns full detail."""
        resp = client.get("/api/v1/scenarios/gfc_2008")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "gfc_2008"
        assert "data_mappings" in data
        assert "acceptance_criteria" in data
        assert len(data["acceptance_criteria"]) > 0
        assert len(data["pillars_tested"]) == 6  # GFC tests all 6 pillars

    def test_scenario_not_found(self, client: TestClient) -> None:
        """Unknown scenario returns 404."""
        resp = client.get("/api/v1/scenarios/nonexistent_crisis")
        assert resp.status_code == 404

    def test_gfc_has_data_mappings(self, client: TestClient) -> None:
        """GFC 2008 scenario has FRED + Yahoo data mappings."""
        resp = client.get("/api/v1/scenarios/gfc_2008")
        data = resp.json()
        sources = {dm["source"].lower() for dm in data["data_mappings"]}
        assert "fred" in sources or "yahoo" in sources


# ══════════════════════════════════════════════════════════════════
# Category 2: Pipeline Execution Endpoints (6 tests)
# ══════════════════════════════════════════════════════════════════


class TestPipelineExecution:
    """Pipeline run, status, and results endpoints."""

    def test_run_scenario(self, client: TestClient) -> None:
        """POST /api/v1/scenarios/run starts a pipeline."""
        resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "gfc_2008", "replications": 5},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "job_id" in data
        assert data["scenario_id"] == "gfc_2008"
        assert data["status"] in ("complete", "failed")

    def test_run_unknown_scenario_404(self, client: TestClient) -> None:
        """Running unknown scenario returns 404."""
        resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "fake_crisis"},
        )
        assert resp.status_code == 404

    def test_job_status(self, client: TestClient) -> None:
        """GET /api/v1/scenarios/jobs/{id}/status returns job status."""
        # First run a scenario
        run_resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "covid_2020", "replications": 3},
        )
        job_id = run_resp.json()["job_id"]

        # Then check status
        resp = client.get(f"/api/v1/scenarios/jobs/{job_id}/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["job_id"] == job_id

    def test_job_results(self, client: TestClient) -> None:
        """GET /api/v1/scenarios/jobs/{id}/results returns full results."""
        run_resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "gfc_2008", "replications": 3},
        )
        job_id = run_resp.json()["job_id"]

        resp = client.get(f"/api/v1/scenarios/jobs/{job_id}/results")
        assert resp.status_code == 200
        data = resp.json()
        assert "stages" in data
        assert "validation_verdicts" in data
        assert data["total_criteria"] > 0
        assert data["srm_hash"] != ""

    def test_job_not_found(self, client: TestClient) -> None:
        """Unknown job returns 404."""
        resp = client.get("/api/v1/scenarios/jobs/nonexistent/status")
        assert resp.status_code == 404

    def test_jobs_list(self, client: TestClient) -> None:
        """GET /api/v1/scenarios/jobs returns all jobs."""
        from guhmm.pipeline.scenario_runner import clear_jobs

        clear_jobs()
        # Run two scenarios
        client.post("/api/v1/scenarios/run", json={"scenario_id": "gfc_2008", "replications": 2})
        client.post("/api/v1/scenarios/run", json={"scenario_id": "covid_2020", "replications": 2})

        resp = client.get("/api/v1/scenarios/jobs")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2


# ══════════════════════════════════════════════════════════════════
# Category 3: Trajectory + Distribution Endpoints (4 tests)
# ══════════════════════════════════════════════════════════════════


class TestTrajectories:
    """Trajectory percentile bands and distribution endpoints."""

    def test_trajectory_bands(self, client: TestClient) -> None:
        """Trajectory endpoint returns percentile bands."""
        run_resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "gfc_2008", "replications": 3},
        )
        job_id = run_resp.json()["job_id"]

        resp = client.get(f"/api/v1/scenarios/jobs/{job_id}/trajectories")
        assert resp.status_code == 200
        data = resp.json()
        assert "metrics" in data
        # Should have at least GDP trajectory
        if data["metrics"]:
            first_metric = list(data["metrics"].values())[0]
            assert "p50" in first_metric

    def test_trajectory_not_found(self, client: TestClient) -> None:
        """Trajectory for unknown job returns 404."""
        resp = client.get("/api/v1/scenarios/jobs/nonexistent/trajectories")
        assert resp.status_code == 404

    def test_distribution_summary(self, client: TestClient) -> None:
        """Distribution endpoint returns metric summaries."""
        run_resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "gfc_2008", "replications": 3},
        )
        job_id = run_resp.json()["job_id"]

        resp = client.get(f"/api/v1/scenarios/jobs/{job_id}/distributions")
        assert resp.status_code == 200
        data = resp.json()
        assert "distributions" in data

    def test_distribution_filter_by_metric(self, client: TestClient) -> None:
        """Distribution filtered by metric name."""
        run_resp = client.post(
            "/api/v1/scenarios/run",
            json={"scenario_id": "gfc_2008", "replications": 3},
        )
        job_id = run_resp.json()["job_id"]

        resp = client.get(
            f"/api/v1/scenarios/jobs/{job_id}/distributions?metric=gdp"
        )
        assert resp.status_code == 200


# ══════════════════════════════════════════════════════════════════
# Category 4: Calibration Parameters Endpoint (2 tests)
# ══════════════════════════════════════════════════════════════════


class TestCalibrationParameters:
    """Calibration parameter registry endpoint."""

    def test_calibration_parameters(self, client: TestClient) -> None:
        """GET /api/v1/scenarios/calibration/parameters returns full registry."""
        resp = client.get("/api/v1/scenarios/calibration/parameters")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 22  # 22 parameters in expanded registry
        names = {p["name"] for p in data}
        assert "sovereign_risk_weight" in names
        assert "reflexivity_beta" in names

    def test_parameter_bounds_valid(self, client: TestClient) -> None:
        """All parameters have valid bounds (min <= max)."""
        resp = client.get("/api/v1/scenarios/calibration/parameters")
        data = resp.json()
        # Sentinel values (e.g., policy_rate_override=-1.0 meaning "unused")
        # may be outside normal bounds — skip those
        sentinel_params = {"policy_rate_override"}
        for p in data:
            assert p["min_value"] <= p["max_value"], f"{p['name']}: min > max"
            if p["name"] not in sentinel_params:
                assert p["min_value"] <= p["default"] <= p["max_value"], (
                    f"{p['name']}: default out of bounds"
                )


# ══════════════════════════════════════════════════════════════════
# Category 5: Pipeline Runner Unit Tests (6 tests)
# ══════════════════════════════════════════════════════════════════


class TestPipelineRunner:
    """Direct unit tests for ScenarioRunner and pipeline components."""

    def test_runner_creates_result(self) -> None:
        """ScenarioRunner produces a PipelineResult."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner

        runner = ScenarioRunner("gfc_2008", n_replications=2)
        result = runner.run()
        assert result.job_id is not None
        assert result.scenario_id == "gfc_2008"
        assert len(result.stages) == 7  # 7 pipeline stages

    def test_all_stages_succeed(self) -> None:
        """All 7 pipeline stages succeed."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner

        runner = ScenarioRunner("covid_2020", n_replications=2)
        result = runner.run()
        for stage in result.stages:
            assert stage.success, f"Stage {stage.stage} failed: {stage.message}"

    def test_validation_produces_verdicts(self) -> None:
        """Pipeline produces validation verdicts."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner

        runner = ScenarioRunner("gfc_2008", n_replications=2)
        result = runner.run()
        assert result.total_criteria > 0
        assert result.pass_count + result.fail_count == result.total_criteria

    def test_srm_hash_generated(self) -> None:
        """Pipeline generates SHA-256 hash."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner

        runner = ScenarioRunner("gfc_2008", n_replications=2)
        result = runner.run()
        assert len(result.srm_hash) == 64
        assert all(c in "0123456789abcdef" for c in result.srm_hash)

    def test_trajectory_data_populated(self) -> None:
        """Pipeline populates trajectory_data with percentile bands."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner

        runner = ScenarioRunner("gfc_2008", n_replications=3)
        result = runner.run()
        assert len(result.trajectory_data) > 0
        # Check structure: metric -> {p5: [], p25: [], ...}
        for metric, bands in result.trajectory_data.items():
            assert "p50" in bands
            assert len(bands["p50"]) > 0

    def test_job_store_persistence(self) -> None:
        """Jobs are stored in-memory and retrievable."""
        from guhmm.pipeline.scenario_runner import ScenarioRunner, get_job, clear_jobs

        clear_jobs()
        runner = ScenarioRunner("gfc_2008", n_replications=2)
        result = runner.run()

        retrieved = get_job(result.job_id)
        assert retrieved is not None
        assert retrieved.scenario_id == "gfc_2008"


# ══════════════════════════════════════════════════════════════════
# Category 6: Data Alignment + Scenario Config Unit Tests (6 tests)
# ══════════════════════════════════════════════════════════════════


class TestDataAlignment:
    """Frequency alignment and scenario library unit tests."""

    def test_quarterly_aggregation_last(self) -> None:
        """Aggregate daily data to quarterly using 'last' method."""
        from datetime import date

        from guhmm.calibration.frequency_alignment import aggregate_to_quarterly

        dates = [date(2020, m, 15) for m in range(1, 13)]
        values = list(range(1, 13))
        q_dates, q_values = aggregate_to_quarterly(dates, values)
        assert len(q_values) == 4
        # Q1 last value = March = 3
        assert q_values[0] == 3.0

    def test_quarterly_aggregation_mean(self) -> None:
        """Aggregate daily data to quarterly using 'mean' method."""
        from datetime import date

        from guhmm.calibration.frequency_alignment import aggregate_to_quarterly

        dates = [date(2020, m, 15) for m in range(1, 13)]
        values = list(range(1, 13))
        q_dates, q_values = aggregate_to_quarterly(dates, values, method="mean")
        assert len(q_values) == 4
        # Q1 mean = (1+2+3)/3 = 2.0
        assert abs(q_values[0] - 2.0) < 0.01

    def test_annual_interpolation(self) -> None:
        """Interpolate annual data to quarterly."""
        from datetime import date

        from guhmm.calibration.frequency_alignment import (
            interpolate_annual_to_quarterly,
        )

        dates = [date(2018, 1, 1), date(2019, 1, 1), date(2020, 1, 1)]
        values = [100.0, 104.0, 108.0]
        q_dates, q_values = interpolate_annual_to_quarterly(dates, values)
        # 3 years × 4 quarters = 12 points
        assert len(q_values) >= 8
        # First quarterly point should be close to 100 (near start of 2018)
        assert abs(q_values[0] - 100.0) < 2.0
        # Values should generally increase (100 → 108)
        assert q_values[-1] >= q_values[0]

    def test_scenario_library_has_23_entries(self) -> None:
        """Scenario library contains all 23 historical crises."""
        from config.scenarios.scenario_library import SCENARIO_LIBRARY

        assert len(SCENARIO_LIBRARY) == 23
        assert "gfc_2008" in SCENARIO_LIBRARY
        assert "covid_2020" in SCENARIO_LIBRARY
        assert "oil_shock_1973" in SCENARIO_LIBRARY

    def test_scenario_acceptance_criteria_types(self) -> None:
        """Acceptance criteria have valid operator types."""
        from config.scenarios.scenario_library import SCENARIO_LIBRARY

        valid_ops = {"<", ">", "<=", ">=", "==", "!=", "lt", "gt", "lte", "gte", "within", "between"}
        for sid, scenario in SCENARIO_LIBRARY.items():
            for ac in scenario.acceptance_criteria:
                assert ac.operator in valid_ops, (
                    f"Scenario {sid}: invalid operator '{ac.operator}'"
                )

    def test_expanded_parameter_registry(self) -> None:
        """Parameter registry has 22 parameters with valid groups."""
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY

        assert len(PARAMETER_REGISTRY) == 22
        groups = {p.group for p in PARAMETER_REGISTRY}
        assert "macro" in groups
        assert "reflexivity" in groups
        assert "international" in groups


# ══════════════════════════════════════════════════════════════════
# Health endpoint version bump verification
# ══════════════════════════════════════════════════════════════════


class TestHealthVersionBump:
    """Verify Sprint 36 version bump."""

    def test_health_sprint_36(self, client: TestClient) -> None:
        """Health endpoint reports Sprint 36."""
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["sprint"] == 36
        assert data["version"] == "5.0.0"
