"""Sprint 34 API tests — Risk Analytics + Regulatory Exporters + Simulation Lab.

12 new endpoints: options pricing (2), VaR (1), systemic risk (2),
regulatory exports (5), simulation lab (3).
Tests use in-memory stores (no database required).

References:
    - Black & Scholes (1973) option pricing
    - Jorion (2006) VaR, Rockafellar & Uryasev (2002) CVaR
    - Brownlees & Engle (2017) SRISK
    - Adrian & Brunnermeier (2016) CoVaR
    - Acharya et al. (2017) MES
    - EBA (2023) stress test methodology
    - Federal Reserve (2023) DFAST methodology
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.api.routes.exports import clear_run_data_store, set_run_data_store
from guhmm.api.routes.risk import clear_var_store, set_var_store
from guhmm.api.routes.simulation_lab import clear_counterfactual_store


# ── Mock data ──────────────────────────────────────────────────────

MOCK_RUN_ID = "12345678-1234-1234-1234-123456789abc"

MOCK_RUN_DATA = {
    "time_series": {
        "gdp_level": [100.0 + i * 0.3 for i in range(20)],
        "growth_rate": [0.015 + i * 0.001 for i in range(20)],
        "cet1_ratio": [0.125 - i * 0.0005 for i in range(20)],
        "credit": [50.0 + i * 0.5 for i in range(20)],
        "bond_yield": [0.03 + i * 0.0002 for i in range(20)],
        "house_price_index": [100.0 + i * 0.8 for i in range(20)],
        "mortgage_delinquency": [0.02 + i * 0.0003 for i in range(20)],
        "swap_rate": [0.035 + i * 0.0001 for i in range(20)],
        "exchange_rate": [1.0 + i * 0.005 for i in range(20)],
        "energy_price": [80.0 + i * 0.5 for i in range(20)],
        "sovereign_bonds_total": [800.0 + i * 2.0 for i in range(20)],
        "sovereign_bonds_bank": [500.0 + i * 1.5 for i in range(20)],
    },
    "config": {
        "quarters": 20,
        "sovereign_risk_weight": 0.0,
        "insurance_spread_charge": 0.0,
        "pension_haircut": 0.0,
        "stress_growth_shock": 0.0,
        "dti_limit": 0.43,
    },
    "final_state": {
        "gdp_level": 105.7,
        "cet1_ratio": 0.115,
        "credit": 59.5,
        "bond_yield": 0.0338,
        "sovereign_bonds_total": 838.0,
    },
    "sfc_verification": {
        "all_steps_passed": True,
        "max_imbalance": 0.0,
    },
    "integrity": {
        "sha256": "a" * 64,
        "rfc3161_timestamp": None,
    },
}

MOCK_VAR_DATA = {
    "var_95": 0.0329,
    "var_99": 0.0465,
    "cvar_95": 0.0412,
    "cvar_99": 0.0587,
    "method": "historical_simulation",
}


@pytest.fixture
def client():
    """Create test client with mock run data."""
    set_run_data_store({MOCK_RUN_ID: MOCK_RUN_DATA})
    set_var_store({MOCK_RUN_ID: MOCK_VAR_DATA})
    yield TestClient(app)
    clear_run_data_store()
    clear_var_store()
    clear_counterfactual_store()


# ── Health Sprint 34 ──────────────────────────────────────────────


class TestHealthSprint34:
    """Verify sprint version updated."""

    def test_sprint_is_current(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["sprint"] == 36
        assert data["version"] == "5.0.0"


# ── GET /risk/options/price ───────────────────────────────────────


class TestOptionsPrice:
    """Black-Scholes option pricing endpoint."""

    def test_call_price_positive(self, client):
        response = client.get(
            "/api/v1/risk/options/price",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "risk_free_rate": 0.05, "volatility": 0.2, "option_type": "call"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["price"] > 0
        assert data["option_type"] == "call"
        # ATM call ~10.45
        assert abs(data["price"] - 10.45) < 0.5

    def test_put_price_positive(self, client):
        response = client.get(
            "/api/v1/risk/options/price",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "risk_free_rate": 0.05, "volatility": 0.2, "option_type": "put"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["price"] > 0
        assert data["option_type"] == "put"

    def test_put_call_parity(self, client):
        S, K, T, r = 100.0, 110.0, 0.5, 0.03
        call_resp = client.get(
            "/api/v1/risk/options/price",
            params={"spot": S, "strike": K, "time_to_expiry": T,
                     "risk_free_rate": r, "volatility": 0.25, "option_type": "call"},
        )
        put_resp = client.get(
            "/api/v1/risk/options/price",
            params={"spot": S, "strike": K, "time_to_expiry": T,
                     "risk_free_rate": r, "volatility": 0.25, "option_type": "put"},
        )
        import math
        call = call_resp.json()["price"]
        put = put_resp.json()["price"]
        parity = call - put - (S - K * math.exp(-r * T))
        assert abs(parity) < 0.01

    def test_invalid_option_type(self, client):
        response = client.get(
            "/api/v1/risk/options/price",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "volatility": 0.2, "option_type": "straddle"},
        )
        assert response.status_code == 400


# ── GET /risk/options/greeks ──────────────────────────────────────


class TestOptionsGreeks:
    """Greeks computation endpoint."""

    def test_call_greeks_signs(self, client):
        response = client.get(
            "/api/v1/risk/options/greeks",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "risk_free_rate": 0.05, "volatility": 0.2, "option_type": "call"},
        )
        assert response.status_code == 200
        data = response.json()
        assert 0 < data["delta"] < 1  # call delta in (0,1)
        assert data["gamma"] > 0
        assert data["vega"] > 0
        assert data["theta"] < 0  # time decay
        assert data["rho"] > 0

    def test_put_greeks_signs(self, client):
        response = client.get(
            "/api/v1/risk/options/greeks",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "risk_free_rate": 0.05, "volatility": 0.2, "option_type": "put"},
        )
        assert response.status_code == 200
        data = response.json()
        assert -1 < data["delta"] < 0  # put delta in (-1,0)
        assert data["gamma"] > 0
        assert data["rho"] < 0

    def test_greeks_response_structure(self, client):
        response = client.get(
            "/api/v1/risk/options/greeks",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "volatility": 0.2},
        )
        data = response.json()
        for field in ["delta", "gamma", "vega", "theta", "rho"]:
            assert field in data


# ── GET /risk/var/{run_id} ────────────────────────────────────────


class TestVaR:
    """Value-at-Risk endpoint."""

    def test_var_for_known_run(self, client):
        response = client.get(f"/api/v1/risk/var/{MOCK_RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == MOCK_RUN_ID
        assert data["var_95"] > 0
        assert data["var_99"] > data["var_95"]
        assert data["cvar_95"] >= data["var_95"]
        assert data["method"] == "historical_simulation"

    def test_var_not_found(self, client):
        response = client.get("/api/v1/risk/var/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404

    def test_var_invalid_run_id(self, client):
        response = client.get("/api/v1/risk/var/invalid-id")
        assert response.status_code == 400


# ── GET /risk/systemic ────────────────────────────────────────────


class TestSystemicRisk:
    """Systemic risk indicators (SRISK, CoVaR, MES)."""

    def test_systemic_risk_response_structure(self, client):
        response = client.get("/api/v1/risk/systemic")
        assert response.status_code == 200
        data = response.json()
        assert "srisk" in data
        assert "covar" in data
        assert "mes" in data
        assert data["total_srisk"] > 0
        assert data["system_var_95"] > 0

    def test_srisk_entries_have_required_fields(self, client):
        response = client.get("/api/v1/risk/systemic")
        data = response.json()
        assert len(data["srisk"]) > 0
        first = data["srisk"][0]
        for field in ["institution_id", "institution_name", "jurisdiction",
                       "equity", "debt", "lrmes", "srisk", "srisk_pct"]:
            assert field in first

    def test_srisk_sorted_descending(self, client):
        response = client.get("/api/v1/risk/systemic")
        data = response.json()
        values = [r["srisk"] for r in data["srisk"]]
        assert values == sorted(values, reverse=True)

    def test_srisk_pct_sums_to_100(self, client):
        response = client.get("/api/v1/risk/systemic")
        data = response.json()
        total_pct = sum(r["srisk_pct"] for r in data["srisk"])
        assert abs(total_pct - 100.0) < 1.0  # within 1% rounding

    def test_covar_entries_structure(self, client):
        response = client.get("/api/v1/risk/systemic")
        data = response.json()
        assert len(data["covar"]) > 0
        first = data["covar"][0]
        assert "covar_95" in first
        assert "delta_covar_95" in first
        assert first["delta_covar_95"] > 0

    def test_mes_entries_structure(self, client):
        response = client.get("/api/v1/risk/systemic")
        data = response.json()
        assert len(data["mes"]) > 0
        first = data["mes"][0]
        assert "mes" in first
        assert first["mes"] < 0  # MES is negative (loss)

    def test_single_institution_systemic(self, client):
        response = client.get("/api/v1/risk/systemic/JPM")
        assert response.status_code == 200
        data = response.json()
        assert data["institution_id"] == "JPM"
        assert data["srisk"] > 0

    def test_single_institution_not_found(self, client):
        response = client.get("/api/v1/risk/systemic/FAKE")
        assert response.status_code == 404

    def test_single_institution_invalid_id(self, client):
        response = client.get("/api/v1/risk/systemic/invalid;drop")
        assert response.status_code == 400


# ── GET /export/eba/{run_id} ──────────────────────────────────────


class TestEBAExport:
    """EBA stress test CSV export."""

    def test_eba_export_metadata(self, client):
        response = client.get(f"/api/v1/export/eba/{MOCK_RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["format_name"] == "EBA EU-wide Stress Test"
        assert data["row_count"] == 20
        assert data["content_type"] == "text/csv"
        assert MOCK_RUN_ID in data["filename"]

    def test_eba_export_not_found(self, client):
        response = client.get("/api/v1/export/eba/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


# ── GET /export/dfast/{run_id} ────────────────────────────────────


class TestDFASTExport:
    """DFAST/CCAR format export."""

    def test_dfast_export_metadata(self, client):
        response = client.get(f"/api/v1/export/dfast/{MOCK_RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["format_name"] == "Fed DFAST/CCAR"
        assert data["row_count"] <= 14  # 14-quarter horizon
        assert MOCK_RUN_ID in data["filename"]

    def test_dfast_export_not_found(self, client):
        response = client.get("/api/v1/export/dfast/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


# ── GET /export/fsb/{run_id} ──────────────────────────────────────


class TestFSBExport:
    """FSB systemic risk indicators export."""

    def test_fsb_export_metadata(self, client):
        response = client.get(f"/api/v1/export/fsb/{MOCK_RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["format_name"] == "FSB Systemic Risk Indicators"
        assert data["row_count"] > 0  # at least some banks


# ── GET /export/government/{run_id} ──────────────────────────────


class TestGovernmentView:
    """Layer 3c government view."""

    def test_government_view_structure(self, client):
        response = client.get(f"/api/v1/export/government/{MOCK_RUN_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["classification"] == "OFFICIAL"
        assert data["run_id"] == MOCK_RUN_ID
        assert "policy_inputs" in data
        assert "policy_outputs" in data
        assert "time_series" in data
        assert "integrity" in data
        assert "limitations" in data

    def test_government_view_tamper_evidence(self, client):
        response = client.get(f"/api/v1/export/government/{MOCK_RUN_ID}")
        data = response.json()
        integrity = data["integrity"]
        assert "sha256" in integrity
        assert "view_sha256" in integrity
        assert len(integrity["view_sha256"]) == 64

    def test_government_view_policy_labels(self, client):
        response = client.get(f"/api/v1/export/government/{MOCK_RUN_ID}")
        data = response.json()
        ts = data["time_series"]
        # Should use policy-readable labels, not internal names
        assert "gdp_level" not in ts
        assert any("GDP" in k for k in ts)

    def test_government_view_not_found(self, client):
        response = client.get("/api/v1/export/government/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


# ── GET /export/open-data/{run_id} ───────────────────────────────


class TestOpenDataExport:
    """Open data export (CSV/JSON)."""

    def test_open_data_json(self, client):
        response = client.get(f"/api/v1/export/open-data/{MOCK_RUN_ID}?format=json")
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == MOCK_RUN_ID
        assert "time_series" in data

    def test_open_data_csv(self, client):
        response = client.get(f"/api/v1/export/open-data/{MOCK_RUN_ID}?format=csv")
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]

    def test_open_data_invalid_format(self, client):
        response = client.get(f"/api/v1/export/open-data/{MOCK_RUN_ID}?format=xml")
        assert response.status_code == 400


# ── GET /simulation/parameters ───────────────────────────────────


class TestSimulationParameters:
    """Parameter listing for frontend sliders."""

    def test_parameters_list(self, client):
        response = client.get("/api/v1/simulation/parameters")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 5
        first = data[0]
        for field in ["name", "label", "description", "default",
                       "min_value", "max_value", "step", "unit"]:
            assert field in first

    def test_sovereign_risk_weight_bounds(self, client):
        response = client.get("/api/v1/simulation/parameters")
        data = response.json()
        srw = next(p for p in data if p["name"] == "sovereign_risk_weight")
        assert srw["min_value"] == 0.0
        assert srw["max_value"] == 1.0
        assert srw["default"] == 0.0


# ── GET /simulation/presets ──────────────────────────────────────


class TestScenarioPresets:
    """Scenario preset listing."""

    def test_presets_available(self, client):
        response = client.get("/api/v1/simulation/presets")
        assert response.status_code == 200
        data = response.json()
        assert "baseline" in data
        assert "remove_all_privileges" in data
        assert "gfc_2008" in data


# ── POST /simulation/counterfactual ──────────────────────────────


class TestCounterfactual:
    """Counterfactual simulation comparison."""

    def test_baseline_counterfactual(self, client):
        response = client.post(
            "/api/v1/simulation/counterfactual",
            json={"base_scenario": "baseline", "parameter_overrides": {}},
        )
        assert response.status_code == 200
        data = response.json()
        assert "baseline_summary" in data
        assert "counterfactual_summary" in data
        assert "delta" in data

    def test_remove_privilege_counterfactual(self, client):
        response = client.post(
            "/api/v1/simulation/counterfactual",
            json={
                "base_scenario": "baseline",
                "parameter_overrides": {"sovereign_risk_weight": 1.0},
            },
        )
        assert response.status_code == 200
        data = response.json()
        # Removing privilege should reduce sovereign demand
        assert data["delta"]["sovereign_demand_total"] < 0

    def test_stress_shock_counterfactual(self, client):
        response = client.post(
            "/api/v1/simulation/counterfactual",
            json={
                "base_scenario": "baseline",
                "parameter_overrides": {"stress_growth_shock": -0.30},
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["delta"]["final_gdp"] < 0

    def test_preset_counterfactual(self, client):
        response = client.post(
            "/api/v1/simulation/counterfactual",
            json={"base_scenario": "remove_all_privileges"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["delta"]["sovereign_demand_total"] < 0


# ── Input Validation ──────────────────────────────────────────────


class TestInputValidation:
    """Ensure all Sprint 34 endpoints validate input properly."""

    def test_options_zero_volatility(self, client):
        response = client.get(
            "/api/v1/risk/options/price",
            params={"spot": 100, "strike": 100, "time_to_expiry": 1.0,
                     "volatility": 0},
        )
        assert response.status_code == 422

    def test_options_negative_spot(self, client):
        response = client.get(
            "/api/v1/risk/options/price",
            params={"spot": -100, "strike": 100, "time_to_expiry": 1.0,
                     "volatility": 0.2},
        )
        assert response.status_code == 422

    def test_var_sql_injection(self, client):
        response = client.get("/api/v1/risk/var/'; DROP TABLE--")
        assert response.status_code == 400

    def test_systemic_injection(self, client):
        response = client.get("/api/v1/risk/systemic/;DROP")
        assert response.status_code == 400

    def test_export_invalid_run_id(self, client):
        response = client.get("/api/v1/export/eba/not-a-uuid")
        assert response.status_code == 400
