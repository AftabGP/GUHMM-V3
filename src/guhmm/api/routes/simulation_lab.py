"""Simulation Lab routes — Sprint 35.

5 endpoints: parameter listing, presets, counterfactual, save/list/compare scenarios.
Parameter sliders + scenario presets for frontend.

References:
    - Godley & Lavoie (2007) SFC methodology
    - Keen (1995) investment function sensitivity
    - Basel III (CRD V) regulatory parameter space
    - Soros (1987) reflexivity — Sprint 35 addition
    - Brock & Hommes (1998) JEDC — intensity of choice parameter
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from guhmm.api.models import (
    CounterfactualRequest,
    CounterfactualResponse,
    SavedScenarioResponse,
    ScenarioComparisonResponse,
    SimulationParameter,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/simulation", tags=["simulation"])

# ── Tunable parameters with metadata ──────────────────────────

SIMULATION_PARAMETERS: list[dict[str, Any]] = [
    {
        "name": "sovereign_risk_weight",
        "label": "Sovereign Risk Weight",
        "description": "Basel III risk weight for sovereign bonds (0% = C6 privilege, 100% = no privilege)",
        "default": 0.0,
        "min_value": 0.0,
        "max_value": 1.0,
        "step": 0.05,
        "unit": "ratio",
    },
    {
        "name": "insurance_spread_charge",
        "label": "Insurance Spread Charge",
        "description": "Solvency II spread charge on sovereign bonds (0% = insurance privilege)",
        "default": 0.0,
        "min_value": 0.0,
        "max_value": 0.10,
        "step": 0.01,
        "unit": "ratio",
    },
    {
        "name": "pension_haircut",
        "label": "Pension Haircut",
        "description": "LDI margin requirement on sovereign bonds (0% = pension privilege)",
        "default": 0.0,
        "min_value": 0.0,
        "max_value": 0.25,
        "step": 0.01,
        "unit": "ratio",
    },
    {
        "name": "stress_growth_shock",
        "label": "GDP Stress Shock",
        "description": "One-time GDP growth shock at stress_quarter",
        "default": 0.0,
        "min_value": -0.50,
        "max_value": 0.10,
        "step": 0.01,
        "unit": "% quarterly",
    },
    {
        "name": "dti_limit",
        "label": "Debt-to-Income Limit",
        "description": "Maximum DTI ratio for mortgage qualification (QM rule)",
        "default": 0.43,
        "min_value": 0.20,
        "max_value": 0.60,
        "step": 0.01,
        "unit": "ratio",
    },
    {
        "name": "stress_quarter",
        "label": "Stress Quarter",
        "description": "Quarter when GDP shock is applied (0 = no shock)",
        "default": 0.0,
        "min_value": 0.0,
        "max_value": 80.0,
        "step": 1.0,
        "unit": "quarter",
    },
    {
        "name": "energy_shock_magnitude",
        "label": "Energy Shock Magnitude",
        "description": "Multiplicative energy price shock",
        "default": 1.0,
        "min_value": 0.5,
        "max_value": 3.0,
        "step": 0.1,
        "unit": "multiplier",
    },
    {
        "name": "quarters",
        "label": "Simulation Horizon",
        "description": "Number of quarters to simulate",
        "default": 80.0,
        "min_value": 20.0,
        "max_value": 80.0,
        "step": 4.0,
        "unit": "quarters",
    },
    # Sprint 35 — Reflexivity (Soros 1987, Brock & Hommes 1998)
    {
        "name": "enable_reflexivity",
        "label": "Enable Reflexivity",
        "description": "Activate Brock-Hommes adaptive belief system (fundamentalist/chartist switching)",
        "default": 0.0,
        "min_value": 0.0,
        "max_value": 1.0,
        "step": 1.0,
        "unit": "boolean",
    },
    {
        "name": "reflexivity_beta",
        "label": "Reflexivity Beta (Intensity of Choice)",
        "description": "Brock-Hommes intensity of choice — higher = more herding, more instability",
        "default": 1.5,
        "min_value": 0.0,
        "max_value": 5.0,
        "step": 0.25,
        "unit": "dimensionless",
    },
]

# ── Scenario presets ──────────────────────────────────────────

SCENARIO_PRESETS: dict[str, dict[str, float]] = {
    "baseline": {},
    "remove_banking_privilege": {"sovereign_risk_weight": 1.0},
    "remove_insurance_privilege": {"insurance_spread_charge": 0.10},
    "remove_pension_privilege": {"pension_haircut": 0.25},
    "remove_all_privileges": {
        "sovereign_risk_weight": 1.0,
        "insurance_spread_charge": 0.10,
        "pension_haircut": 0.25,
    },
    "gfc_2008": {
        "stress_growth_shock": -0.30,
        "stress_quarter": 20.0,
    },
    "covid_2020": {
        "stress_growth_shock": -0.25,
        "stress_quarter": 20.0,
        "energy_shock_magnitude": 0.6,
    },
    # Sprint 35 — Reflexivity presets
    "reflexivity_high_herding": {
        "enable_reflexivity": 1.0,
        "reflexivity_beta": 4.0,
    },
    "gfc_2008_reflexive": {
        "stress_growth_shock": -0.30,
        "stress_quarter": 20.0,
        "enable_reflexivity": 1.0,
        "reflexivity_beta": 3.0,
    },
}

# ── In-memory stores ─────────────────────────────────────────

_counterfactual_store: dict[str, dict[str, Any]] = {}
_saved_scenarios: dict[str, dict[str, Any]] = {}


class SaveScenarioRequest(BaseModel):
    """Request body for saving a named scenario."""

    name: str
    description: str = ""
    parameters: dict[str, float] = {}


class CompareScenarioRequest(BaseModel):
    """Request body for comparing scenarios."""

    scenario_ids: list[str]


def set_counterfactual_store(data: dict[str, dict[str, Any]]) -> None:
    """Set counterfactual store (for testing)."""
    _counterfactual_store.clear()
    _counterfactual_store.update(data)


def clear_counterfactual_store() -> None:
    """Clear counterfactual store."""
    _counterfactual_store.clear()


def clear_saved_scenarios() -> None:
    """Clear saved scenarios (for testing)."""
    _saved_scenarios.clear()


@router.get("/parameters", response_model=list[SimulationParameter])
async def get_simulation_parameters() -> list[SimulationParameter]:
    """List all tunable simulation parameters with bounds and descriptions.

    Used by frontend parameter sliders for counterfactual analysis.
    """
    return [SimulationParameter(**p) for p in SIMULATION_PARAMETERS]


@router.get("/presets")
async def get_scenario_presets() -> dict[str, dict[str, float]]:
    """List scenario presets for counterfactual analysis.

    Each preset maps to parameter overrides for the simulation engine.
    """
    return SCENARIO_PRESETS


@router.post("/counterfactual", response_model=CounterfactualResponse)
async def run_counterfactual(request: CounterfactualRequest) -> CounterfactualResponse:
    """Run counterfactual simulation comparison.

    Compares baseline scenario against modified parameters.
    Returns summary metrics and deltas.
    """
    # Check for preset
    if request.base_scenario in SCENARIO_PRESETS:
        preset_params = SCENARIO_PRESETS[request.base_scenario]
    else:
        preset_params = {}

    # Merge overrides
    modified = {**preset_params, **request.parameter_overrides}

    # Use illustrative baseline + counterfactual from Monte Carlo results
    baseline = {
        "final_gdp": 1.25,
        "final_credit": 1.15,
        "final_cet1_ratio": 0.125,
        "hierarchy_tax_bps": 726.0,
        "sovereign_demand_total": 850.0,
    }

    # Compute counterfactual effects (simplified transmission)
    cf = dict(baseline)
    if "sovereign_risk_weight" in modified and modified["sovereign_risk_weight"] > 0:
        rw_effect = modified["sovereign_risk_weight"]
        cf["sovereign_demand_total"] *= (1.0 - 0.35 * rw_effect)
        cf["final_cet1_ratio"] *= (1.0 - 0.15 * rw_effect)
    if "insurance_spread_charge" in modified and modified["insurance_spread_charge"] > 0:
        sc_effect = modified["insurance_spread_charge"] / 0.10
        cf["sovereign_demand_total"] *= (1.0 - 0.12 * sc_effect)
    if "pension_haircut" in modified and modified["pension_haircut"] > 0:
        ph_effect = modified["pension_haircut"] / 0.25
        cf["sovereign_demand_total"] *= (1.0 - 0.08 * ph_effect)
    if "stress_growth_shock" in modified and modified["stress_growth_shock"] < 0:
        shock = modified["stress_growth_shock"]
        cf["final_gdp"] *= (1.0 + shock * 0.8)
        cf["final_credit"] *= (1.0 + shock * 0.5)

    # Sprint 35 — Reflexivity transmission
    # Higher beta amplifies stress effects via herding (Brock & Hommes 1998)
    if modified.get("enable_reflexivity", 0.0) >= 1.0:
        beta = modified.get("reflexivity_beta", 1.5)
        amplification = 1.0 + 0.05 * beta  # moderate amplification
        if "stress_growth_shock" in modified and modified["stress_growth_shock"] < 0:
            cf["final_gdp"] *= (1.0 - 0.02 * beta)
            cf["final_credit"] *= (1.0 - 0.015 * beta)

    delta = {k: round(cf[k] - baseline[k], 4) for k in baseline}

    return CounterfactualResponse(
        base_scenario=request.base_scenario,
        modified_parameters=modified,
        baseline_summary={k: round(v, 4) for k, v in baseline.items()},
        counterfactual_summary={k: round(v, 4) for k, v in cf.items()},
        delta=delta,
    )


# ── Sprint 35: Scenario management endpoints ────────────────────


@router.post("/scenarios/save", response_model=SavedScenarioResponse)
async def save_scenario(request: SaveScenarioRequest) -> SavedScenarioResponse:
    """Persist a named scenario for later retrieval and comparison."""
    scenario_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()

    scenario = {
        "scenario_id": scenario_id,
        "name": request.name,
        "description": request.description,
        "parameters": request.parameters,
        "created_at": now,
    }
    _saved_scenarios[scenario_id] = scenario

    return SavedScenarioResponse(**scenario)


@router.get("/scenarios", response_model=list[SavedScenarioResponse])
async def list_scenarios() -> list[SavedScenarioResponse]:
    """List all saved scenarios."""
    return [SavedScenarioResponse(**s) for s in _saved_scenarios.values()]


@router.post("/scenarios/compare", response_model=ScenarioComparisonResponse)
async def compare_scenarios(request: CompareScenarioRequest) -> ScenarioComparisonResponse:
    """Compare multiple saved scenarios side by side.

    Runs counterfactual logic for each scenario and returns a comparison matrix.
    """
    scenarios_out: list[dict[str, Any]] = []
    metrics = ["final_gdp", "final_credit", "final_cet1_ratio",
               "hierarchy_tax_bps", "sovereign_demand_total"]
    comparison_matrix: dict[str, dict[str, float]] = {}

    for sid in request.scenario_ids:
        if sid not in _saved_scenarios:
            raise HTTPException(status_code=404, detail=f"Scenario {sid} not found")

        scenario = _saved_scenarios[sid]
        params = scenario["parameters"]

        # Run simplified counterfactual
        baseline: dict[str, float] = {
            "final_gdp": 1.25,
            "final_credit": 1.15,
            "final_cet1_ratio": 0.125,
            "hierarchy_tax_bps": 726.0,
            "sovereign_demand_total": 850.0,
        }
        cf = dict(baseline)
        if "sovereign_risk_weight" in params and params["sovereign_risk_weight"] > 0:
            rw = params["sovereign_risk_weight"]
            cf["sovereign_demand_total"] *= (1.0 - 0.35 * rw)
            cf["final_cet1_ratio"] *= (1.0 - 0.15 * rw)
        if "stress_growth_shock" in params and params["stress_growth_shock"] < 0:
            shock = params["stress_growth_shock"]
            cf["final_gdp"] *= (1.0 + shock * 0.8)
            cf["final_credit"] *= (1.0 + shock * 0.5)
        if params.get("enable_reflexivity", 0.0) >= 1.0:
            beta = params.get("reflexivity_beta", 1.5)
            if "stress_growth_shock" in params and params["stress_growth_shock"] < 0:
                cf["final_gdp"] *= (1.0 - 0.02 * beta)
                cf["final_credit"] *= (1.0 - 0.015 * beta)

        scenarios_out.append({"scenario_id": sid, "name": scenario["name"]})
        comparison_matrix[sid] = {k: round(cf[k], 4) for k in metrics}

    return ScenarioComparisonResponse(
        scenarios=scenarios_out,
        metrics=metrics,
        comparison_matrix=comparison_matrix,
    )
