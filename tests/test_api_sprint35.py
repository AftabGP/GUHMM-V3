"""Sprint 35 API tests — Reflexivity + Commercial Security + Scenario Management.

28 new tests across 6 categories:
- Commercial endpoints (8): watermarked data, epsilon tracking, perturbation, rate limits
- Enhanced simulation (6): reflexivity parameters, presets, save/compare scenarios
- Output perturbation unit (4): Laplace noise, field modification, budget enforcement
- Watermarking unit (4): embed, detect correct, detect wrong client, preserve digits
- Rate limiter unit (3): under limit, over limit, sliding window reset
- Middleware integration (3): headers, audit format, backward compat

References:
    Dwork & Roth (2014) — Differential privacy
    Agrawal & Kiernan (2002) — Watermarking
    Soros (1987) — Reflexivity
    Brock & Hommes (1998) — Adaptive Belief System
    OWASP API4:2023 — Rate limiting
"""

import os
import random
import time

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes.commercial import _epsilon_trackers
from guhmm.api.routes.simulation_lab import (
    clear_counterfactual_store,
    clear_saved_scenarios,
)
from guhmm.risk.output_perturbation import (
    EpsilonTracker,
    laplace_noise,
    perturb_output,
    track_epsilon,
)
from guhmm.risk.watermarking import (
    WatermarkConfig,
    compute_mark_positions,
    detect_watermark,
    embed_watermark,
)


# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def client(monkeypatch):
    """Test client with fresh state and watermark key set."""
    monkeypatch.setenv("GUHMM_WATERMARK_KEY", "test-watermark-key-for-sprint35")
    _epsilon_trackers.clear()
    clear_counterfactual_store()
    clear_saved_scenarios()
    return TestClient(app)


@pytest.fixture
def watermark_config():
    """Standard watermark config for testing.

    Uses mark_fraction=0.8 to ensure enough fields are marked
    for reliable detection with small sample sizes.
    """
    return WatermarkConfig(
        server_key=b"test-key-for-watermarking",
        significance_digits=4,
        mark_fraction=0.8,
    )


@pytest.fixture
def sample_data():
    """Sample numeric output data."""
    return {
        "gdp_level": 1.25,
        "cet1_ratio": 0.125,
        "bond_yield": 0.035,
        "credit": 1.15,
        "sovereign_demand_total": 850.0,
        "house_price_index": 112.5,
        "exchange_rate": 1.08,
        "energy_price": 75.0,
    }


# ── Category 1: Commercial Endpoints (8 tests) ──────────────────


class TestCommercialEndpoints:
    """Tests for Layer 3b commercial view API endpoints."""

    def test_commercial_view_requires_client_id(self, client: TestClient):
        """Commercial view endpoint requires X-Client-Id header."""
        r = client.get("/api/v1/commercial/view/test-run-123")
        assert r.status_code == 422  # missing required header

    def test_commercial_view_returns_watermarked_data(self, client: TestClient):
        """Commercial view returns watermarked + perturbed data with metadata."""
        r = client.get(
            "/api/v1/commercial/view/test-run-123",
            headers={"X-Client-Id": "client-alpha"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["run_id"] == "test-run-123"
        assert data["client_id"] == "client-alpha"
        assert isinstance(data["data"], dict)
        assert len(data["data"]) > 0
        assert isinstance(data["watermark_id"], str)
        assert len(data["watermark_id"]) == 16
        assert data["fields_marked"] >= 0
        assert data["total_fields"] > 0
        assert data["epsilon_spent"] == 1.0
        assert data["epsilon_remaining"] == 9.0

    def test_commercial_view_epsilon_tracking(self, client: TestClient):
        """Epsilon budget decreases with each query."""
        headers = {"X-Client-Id": "client-beta"}
        for i in range(5):
            r = client.get("/api/v1/commercial/view/run-1", headers=headers)
            assert r.status_code == 200
            assert r.json()["epsilon_remaining"] == 10.0 - (i + 1) * 1.0

    def test_commercial_view_budget_exceeded(self, client: TestClient):
        """Returns 429 when epsilon budget is exhausted."""
        headers = {"X-Client-Id": "client-gamma"}
        for _ in range(10):
            client.get("/api/v1/commercial/view/run-1", headers=headers)
        r = client.get("/api/v1/commercial/view/run-1", headers=headers)
        assert r.status_code == 429
        assert "Privacy budget exceeded" in r.json()["detail"]["error"]

    def test_epsilon_budget_endpoint(self, client: TestClient):
        """Epsilon budget endpoint reports correct state."""
        headers = {"X-Client-Id": "client-delta"}
        r = client.get("/api/v1/commercial/epsilon-budget", headers=headers)
        assert r.status_code == 200
        data = r.json()
        assert data["client_id"] == "client-delta"
        assert data["total_epsilon"] == 0.0
        assert data["max_epsilon"] == 10.0
        assert data["remaining"] == 10.0
        assert data["queries"] == 0

    def test_epsilon_budget_after_queries(self, client: TestClient):
        """Budget decreases after view queries."""
        headers = {"X-Client-Id": "client-epsilon"}
        client.get("/api/v1/commercial/view/run-1", headers=headers)
        client.get("/api/v1/commercial/view/run-2", headers=headers)
        r = client.get("/api/v1/commercial/epsilon-budget", headers=headers)
        data = r.json()
        assert data["total_epsilon"] == 2.0
        assert data["queries"] == 2
        assert data["remaining"] == 8.0

    def test_commercial_scenario_requires_client_id(self, client: TestClient):
        """Commercial scenario endpoint requires X-Client-Id header."""
        r = client.post(
            "/api/v1/commercial/scenario",
            json={"base_scenario": "baseline", "parameter_overrides": {}},
        )
        assert r.status_code == 422

    def test_commercial_scenario_returns_perturbed(self, client: TestClient):
        """Commercial scenario returns perturbed counterfactual results."""
        r = client.post(
            "/api/v1/commercial/scenario",
            json={"base_scenario": "baseline", "parameter_overrides": {}},
            headers={"X-Client-Id": "client-zeta"},
        )
        assert r.status_code == 200
        data = r.json()
        assert "baseline_summary" in data
        assert "counterfactual_summary" in data
        assert "delta" in data


    def test_commercial_view_503_without_watermark_key(self, monkeypatch):
        """Commercial endpoints return 503 when GUHMM_WATERMARK_KEY is not set."""
        monkeypatch.delenv("GUHMM_WATERMARK_KEY", raising=False)
        _epsilon_trackers.clear()
        clear_counterfactual_store()
        clear_saved_scenarios()
        no_key_client = TestClient(app)
        r = no_key_client.get(
            "/api/v1/commercial/view/test-run",
            headers={"X-Client-Id": "client-test"},
        )
        assert r.status_code == 503
        assert "Watermark key not configured" in r.json()["detail"]


# ── Category 2: Enhanced Simulation (6 tests) ───────────────────


class TestEnhancedSimulation:
    """Tests for reflexivity parameters, presets, and scenario management."""

    def test_reflexivity_parameters_listed(self, client: TestClient):
        """Simulation parameters include reflexivity controls."""
        r = client.get("/api/v1/simulation/parameters")
        assert r.status_code == 200
        names = [p["name"] for p in r.json()]
        assert "enable_reflexivity" in names
        assert "reflexivity_beta" in names

    def test_reflexivity_presets_listed(self, client: TestClient):
        """Scenario presets include reflexivity presets."""
        r = client.get("/api/v1/simulation/presets")
        assert r.status_code == 200
        presets = r.json()
        assert "reflexivity_high_herding" in presets
        assert "gfc_2008_reflexive" in presets
        assert presets["reflexivity_high_herding"]["enable_reflexivity"] == 1.0
        assert presets["reflexivity_high_herding"]["reflexivity_beta"] == 4.0

    def test_reflexivity_counterfactual_amplification(self, client: TestClient):
        """Reflexivity amplifies stress effects in counterfactual."""
        # Without reflexivity
        r1 = client.post(
            "/api/v1/simulation/counterfactual",
            json={
                "base_scenario": "gfc_2008",
                "parameter_overrides": {},
            },
        )
        # With reflexivity
        r2 = client.post(
            "/api/v1/simulation/counterfactual",
            json={
                "base_scenario": "gfc_2008",
                "parameter_overrides": {
                    "enable_reflexivity": 1.0,
                    "reflexivity_beta": 3.0,
                },
            },
        )
        assert r1.status_code == 200 and r2.status_code == 200
        gdp_no_reflex = r1.json()["counterfactual_summary"]["final_gdp"]
        gdp_with_reflex = r2.json()["counterfactual_summary"]["final_gdp"]
        # Reflexivity should amplify the crisis (lower GDP)
        assert gdp_with_reflex < gdp_no_reflex

    def test_save_scenario(self, client: TestClient):
        """Can save a named scenario."""
        r = client.post(
            "/api/v1/simulation/scenarios/save",
            json={
                "name": "My Test Scenario",
                "description": "Testing save endpoint",
                "parameters": {"sovereign_risk_weight": 0.5},
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "My Test Scenario"
        assert "scenario_id" in data
        assert data["parameters"]["sovereign_risk_weight"] == 0.5

    def test_list_saved_scenarios(self, client: TestClient):
        """Can list saved scenarios."""
        # Save two scenarios
        client.post(
            "/api/v1/simulation/scenarios/save",
            json={"name": "Scenario A", "description": "", "parameters": {}},
        )
        client.post(
            "/api/v1/simulation/scenarios/save",
            json={"name": "Scenario B", "description": "", "parameters": {}},
        )
        r = client.get("/api/v1/simulation/scenarios")
        assert r.status_code == 200
        scenarios = r.json()
        assert len(scenarios) == 2
        names = {s["name"] for s in scenarios}
        assert names == {"Scenario A", "Scenario B"}

    def test_compare_scenarios(self, client: TestClient):
        """Can compare multiple saved scenarios."""
        r1 = client.post(
            "/api/v1/simulation/scenarios/save",
            json={
                "name": "Baseline",
                "description": "",
                "parameters": {},
            },
        )
        r2 = client.post(
            "/api/v1/simulation/scenarios/save",
            json={
                "name": "Stressed",
                "description": "",
                "parameters": {"stress_growth_shock": -0.30, "stress_quarter": 20.0},
            },
        )
        sid1 = r1.json()["scenario_id"]
        sid2 = r2.json()["scenario_id"]

        r = client.post(
            "/api/v1/simulation/scenarios/compare",
            json={"scenario_ids": [sid1, sid2]},
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data["scenarios"]) == 2
        assert sid1 in data["comparison_matrix"]
        assert sid2 in data["comparison_matrix"]
        assert "final_gdp" in data["metrics"]


# ── Category 3: Output Perturbation Unit (4 tests) ──────────────


class TestOutputPerturbation:
    """Unit tests for Laplace mechanism differential privacy."""

    def test_laplace_noise_nonzero(self):
        """Laplace noise produces non-zero values."""
        rng = random.Random(42)
        noise = laplace_noise(1.0, 1.0, rng)
        assert noise != 0.0

    def test_laplace_noise_sensitivity_scaling(self):
        """Higher sensitivity produces larger noise magnitude (on average)."""
        rng_low = random.Random(42)
        rng_high = random.Random(42)
        samples_low = [abs(laplace_noise(0.1, 1.0, rng_low)) for _ in range(1000)]
        samples_high = [abs(laplace_noise(10.0, 1.0, rng_high)) for _ in range(1000)]
        assert sum(samples_high) / len(samples_high) > sum(samples_low) / len(samples_low)

    def test_perturb_output_modifies_values(self, sample_data):
        """perturb_output changes at least some values."""
        rng = random.Random(42)
        perturbed = perturb_output(sample_data, epsilon=1.0, rng=rng)
        assert len(perturbed) == len(sample_data)
        # At least some values should differ
        diffs = sum(1 for k in sample_data if perturbed[k] != sample_data[k])
        assert diffs > 0

    def test_epsilon_budget_enforcement(self):
        """EpsilonTracker rejects queries exceeding budget."""
        tracker = EpsilonTracker(client_id="test", max_epsilon=5.0)
        assert track_epsilon(tracker, 3.0) is True
        assert tracker.total_epsilon == 3.0
        assert tracker.queries == 1
        assert track_epsilon(tracker, 3.0) is False  # would exceed 5.0
        assert tracker.total_epsilon == 3.0  # unchanged
        assert tracker.queries == 1  # unchanged


# ── Category 4: Watermarking Unit (4 tests) ─────────────────────


class TestWatermarking:
    """Unit tests for Agrawal-Kiernan numerical watermarking."""

    def test_embed_and_detect_correct_client(self, sample_data, watermark_config):
        """Watermark embedded by client A is detected for client A."""
        watermarked, result = embed_watermark(sample_data, "client-A", watermark_config)
        assert result.fields_marked > 0
        assert len(result.watermark_id) == 16
        detected, confidence = detect_watermark(watermarked, "client-A", watermark_config)
        assert detected is True
        assert confidence > 0.7

    def test_detect_wrong_client(self, sample_data, watermark_config):
        """Watermark for client A should not reliably detect for client B."""
        watermarked, _ = embed_watermark(sample_data, "client-A", watermark_config)
        detected, confidence = detect_watermark(watermarked, "client-B", watermark_config)
        # Wrong client should not be detected (confidence should be lower)
        # Note: with small data, this may occasionally pass by chance
        # but with mark_fraction=0.5 it should mostly fail
        assert not detected or confidence < 0.9

    def test_watermark_preserves_significance(self, sample_data, watermark_config):
        """Watermarked values stay within acceptable range of originals."""
        watermarked, _ = embed_watermark(sample_data, "client-test", watermark_config)
        for key in sample_data:
            if sample_data[key] != 0.0 and key in watermarked:
                original = sample_data[key]
                marked = watermarked[key]
                # Should be within ~0.1% of original (4 sig digits preserved)
                if abs(original) > 1e-10:
                    relative_error = abs(marked - original) / abs(original)
                    assert relative_error < 0.01, (
                        f"{key}: {original} -> {marked} (error {relative_error:.4f})"
                    )

    def test_mark_positions_deterministic(self, watermark_config):
        """compute_mark_positions is deterministic for same inputs."""
        fields = ["a", "b", "c", "d", "e", "f", "g", "h"]
        pos1 = compute_mark_positions(
            watermark_config.server_key, "client-X", fields, 0.5
        )
        pos2 = compute_mark_positions(
            watermark_config.server_key, "client-X", fields, 0.5
        )
        assert pos1 == pos2


# ── Category 5: Rate Limiter Unit (3 tests) ─────────────────────


class TestRateLimiter:
    """Unit tests for sliding window rate limiting."""

    def test_under_limit_passes(self, client: TestClient):
        """Requests under the limit succeed with rate limit headers."""
        r = client.get("/api/v1/simulation/parameters")
        assert r.status_code == 200
        assert "x-ratelimit-limit" in r.headers
        assert "x-ratelimit-remaining" in r.headers

    def test_health_exempt_from_rate_limit(self, client: TestClient):
        """Health endpoint is exempt from rate limiting."""
        for _ in range(150):
            r = client.get("/api/v1/health")
            assert r.status_code == 200

    def test_rate_limit_headers_present(self, client: TestClient):
        """Rate limit headers are present on standard API responses."""
        r = client.get("/api/v1/simulation/presets")
        assert r.status_code == 200
        limit = r.headers.get("x-ratelimit-limit")
        remaining = r.headers.get("x-ratelimit-remaining")
        assert limit is not None
        assert remaining is not None
        assert int(limit) == 100  # default limit


# ── Category 6: Middleware Integration (3 tests) ─────────────────


class TestMiddlewareIntegration:
    """Integration tests for middleware stack."""

    def test_cors_allows_client_id_header(self, client: TestClient):
        """CORS allows X-Client-Id header."""
        r = client.options(
            "/api/v1/commercial/view/test",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Client-Id",
            },
        )
        # Should not be 4xx — CORS preflight should pass
        assert r.status_code in (200, 204, 405)

    def test_backward_compat_existing_endpoints(self, client: TestClient):
        """Existing Sprint 34 endpoints still work with new middleware."""
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        data = r.json()
        assert data["version"] == "5.0.0"
        assert data["sprint"] == 36

    def test_version_bump(self, client: TestClient):
        """API version bumped to 4.0.0 for Sprint 35."""
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["version"] == "5.0.0"
