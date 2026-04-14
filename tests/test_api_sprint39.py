"""API tests for Sprint 39 — ML Meta-Layer + Trade Signals.

Tests all 8 ML endpoints: surrogate status/predict, early warning,
regime transitions, opportunities, signals, backtest.
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.middleware.rate_limiter import reset_rate_limiter

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_limiter():
    """Reset rate limiter between tests."""
    reset_rate_limiter()
    yield
    reset_rate_limiter()


class TestSurrogateStatus:
    """Tests for surrogate status endpoint."""

    def test_get_status(self):
        resp = client.get("/api/v1/ml/surrogate/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "is_trained" in data
        assert "model_type" in data
        assert "r_squared" in data

    def test_status_trained(self):
        resp = client.get("/api/v1/ml/surrogate/status")
        data = resp.json()
        assert data["is_trained"] is True
        assert data["n_features"] > 0
        assert data["n_outputs"] > 0


class TestSurrogatePredict:
    """Tests for surrogate predict endpoint."""

    def test_predict_default(self):
        resp = client.post("/api/v1/ml/surrogate/predict")
        assert resp.status_code == 200
        data = resp.json()
        assert "metrics" in data
        assert "inference_time_ms" in data
        assert data["inference_time_ms"] > 0
        assert len(data["metrics"]) > 0

    def test_predict_invalid_params(self):
        resp = client.post("/api/v1/ml/surrogate/predict?parameters=abc,def")
        assert resp.status_code == 400

    def test_predict_rate_limited(self):
        """Surrogate predict should be rate-limited (RESTRICTED)."""
        # Hit the endpoint 11 times — should get 429 on the 11th
        for i in range(10):
            resp = client.post("/api/v1/ml/surrogate/predict")
            assert resp.status_code == 200
        resp = client.post("/api/v1/ml/surrogate/predict")
        assert resp.status_code == 429


class TestEarlyWarningOverview:
    """Tests for early warning overview endpoint."""

    def test_overview(self):
        resp = client.get("/api/v1/ml/early-warning/overview")
        assert resp.status_code == 200
        data = resp.json()
        assert data["n_countries"] == 20
        assert len(data["countries"]) == 20
        assert "auroc" in data
        assert "countries_at_risk" in data
        assert "average_crisis_probability" in data

    def test_overview_country_fields(self):
        resp = client.get("/api/v1/ml/early-warning/overview")
        data = resp.json()
        country = data["countries"][0]
        assert "country_code" in country
        assert "country_name" in country
        assert "probabilities" in country
        assert "top_features" in country
        assert "model_type" in country

    def test_overview_probabilities_range(self):
        resp = client.get("/api/v1/ml/early-warning/overview")
        data = resp.json()
        for country in data["countries"]:
            for h, p in country["probabilities"].items():
                assert 0.0 <= p <= 1.0, f"{country['country_code']} {h}: {p}"


class TestEarlyWarningCountry:
    """Tests for single country early warning endpoint."""

    def test_us(self):
        resp = client.get("/api/v1/ml/early-warning/US")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "US"
        assert data["country_name"] == "United States"
        assert len(data["probabilities"]) == 4

    def test_turkey(self):
        resp = client.get("/api/v1/ml/early-warning/TR")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "TR"

    def test_invalid_code(self):
        resp = client.get("/api/v1/ml/early-warning/123")
        assert resp.status_code == 400

    def test_top_features(self):
        resp = client.get("/api/v1/ml/early-warning/US")
        data = resp.json()
        assert len(data["top_features"]) <= 5
        for f in data["top_features"]:
            assert "feature" in f
            assert "importance" in f
            assert "label" in f


class TestRegimeTransitions:
    """Tests for regime transition endpoint."""

    def test_default_regime(self):
        resp = client.get("/api/v1/ml/regime/transitions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["current_regime"] == "low_growth_moderate_credit"
        assert len(data["transitions"]) > 0
        assert "crisis_entry_prob" in data
        assert "most_likely_path" in data

    def test_custom_regime(self):
        resp = client.get(
            "/api/v1/ml/regime/transitions?current_regime=high_growth_credit_boom&horizon=8"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["current_regime"] == "high_growth_credit_boom"
        assert data["horizon_quarters"] == 8

    def test_transition_probabilities_sum(self):
        resp = client.get("/api/v1/ml/regime/transitions")
        data = resp.json()
        total = sum(t["probability"] for t in data["transitions"])
        # Probabilities for displayed transitions should be close to 1
        # (some low-prob transitions are filtered)
        assert total > 0.5

    def test_invalid_regime(self):
        resp = client.get("/api/v1/ml/regime/transitions?current_regime=DROP TABLE")
        assert resp.status_code == 400

    def test_transition_labels(self):
        resp = client.get("/api/v1/ml/regime/transitions")
        data = resp.json()
        for t in data["transitions"]:
            assert "label" in t
            assert len(t["label"]) > 0


class TestOpportunities:
    """Tests for opportunities endpoint."""

    def test_get_opportunities(self):
        resp = client.get("/api/v1/ml/opportunities")
        assert resp.status_code == 200
        data = resp.json()
        assert "opportunities" in data
        assert "n_opportunities" in data
        assert "average_conviction" in data

    def test_opportunity_fields(self):
        resp = client.get("/api/v1/ml/opportunities")
        data = resp.json()
        if data["opportunities"]:
            opp = data["opportunities"][0]
            assert "country_code" in opp
            assert "country_name" in opp
            assert "asset_label" in opp
            assert "direction_label" in opp
            assert "conviction" in opp
            assert "divergence_bps" in opp
            assert "rationale" in opp

    def test_min_conviction_filter(self):
        resp = client.get("/api/v1/ml/opportunities?min_conviction=0.9")
        assert resp.status_code == 200
        data = resp.json()
        for opp in data["opportunities"]:
            assert opp["conviction"] >= 0.9

    def test_sorted_by_conviction(self):
        resp = client.get("/api/v1/ml/opportunities")
        data = resp.json()
        opps = data["opportunities"]
        if len(opps) > 1:
            for i in range(len(opps) - 1):
                assert opps[i]["conviction"] >= opps[i + 1]["conviction"]


class TestTradeSignals:
    """Tests for trade signals endpoint."""

    def test_get_signals(self):
        resp = client.get("/api/v1/ml/signals")
        assert resp.status_code == 200
        data = resp.json()
        assert "signals" in data
        assert "n_signals" in data
        assert "kelly_fraction" in data
        assert data["kelly_fraction"] == 0.5

    def test_signal_fields(self):
        resp = client.get("/api/v1/ml/signals")
        data = resp.json()
        if data["signals"]:
            sig = data["signals"][0]
            assert "country_code" in sig
            assert "position_size" in sig
            assert "position_pct" in sig
            assert "expected_return" in sig
            assert "sharpe_ratio" in sig
            assert "rationale" in sig

    def test_custom_kelly(self):
        resp = client.get("/api/v1/ml/signals?kelly_fraction=0.25&max_position=0.05")
        assert resp.status_code == 200
        data = resp.json()
        assert data["kelly_fraction"] == 0.25
        assert data["max_position"] == 0.05
        for sig in data["signals"]:
            assert sig["position_size"] <= 0.05

    def test_position_sizes_bounded(self):
        resp = client.get("/api/v1/ml/signals")
        data = resp.json()
        for sig in data["signals"]:
            assert 0.0 <= sig["position_size"] <= 0.10


class TestBacktest:
    """Tests for backtest results endpoint."""

    def test_get_backtest(self):
        resp = client.get("/api/v1/ml/backtest")
        assert resp.status_code == 200
        data = resp.json()
        assert "sharpe_ratio" in data
        assert "deflated_sharpe" in data
        assert "pbo" in data
        assert "calmar_ratio" in data
        assert "equity_curve" in data
        assert "is_overfitted" in data

    def test_equity_curve_starts_at_one(self):
        resp = client.get("/api/v1/ml/backtest")
        data = resp.json()
        assert data["equity_curve"][0] == 1.0

    def test_pbo_range(self):
        resp = client.get("/api/v1/ml/backtest")
        data = resp.json()
        assert 0.0 <= data["pbo"] <= 1.0

    def test_win_rate_range(self):
        resp = client.get("/api/v1/ml/backtest")
        data = resp.json()
        assert 0.0 <= data["win_rate"] <= 1.0

    def test_max_drawdown_range(self):
        resp = client.get("/api/v1/ml/backtest")
        data = resp.json()
        assert 0.0 <= data["max_drawdown"] <= 1.0

    def test_overfitting_flag(self):
        resp = client.get("/api/v1/ml/backtest")
        data = resp.json()
        assert data["is_overfitted"] == (data["pbo"] > 0.5)
