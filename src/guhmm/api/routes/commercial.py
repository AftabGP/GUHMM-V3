"""Commercial view routes (Layer 3b) — Sprint 35, hardened Sprint 50.

3 endpoints: watermarked view, epsilon budget, custom scenario.
IP-protected: output perturbation (differential privacy) + watermarking.

Sprint 50: watermark key loaded from GUHMM_WATERMARK_KEY env var.
Missing key → 503 Service Unavailable (fail-closed).

References:
    Dwork & Roth (2014) — Differential privacy (Laplace mechanism)
    Agrawal & Kiernan (2002) — Numerical watermarking
    OWASP API4:2023 — Rate limiting for sensitive endpoints
"""

import logging
import os
from typing import Any

from fastapi import APIRouter, Header, HTTPException

from guhmm.api.models import (
    CommercialViewResponse,
    CounterfactualRequest,
    CounterfactualResponse,
    EpsilonBudgetResponse,
)
from guhmm.risk.output_perturbation import (
    EpsilonTracker,
    perturb_output,
    track_epsilon,
)
from guhmm.risk.watermarking import (
    WatermarkConfig,
    embed_watermark,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/commercial", tags=["commercial"])

# ── In-memory state (production: PostgreSQL) ────────────────────

# Per-client epsilon trackers
_epsilon_trackers: dict[str, EpsilonTracker] = {}


def _get_watermark_key() -> bytes:
    """Load watermark key from environment. Fail-closed if missing.

    Raises:
        HTTPException: 503 if GUHMM_WATERMARK_KEY is not set.
    """
    key = os.environ.get("GUHMM_WATERMARK_KEY")
    if not key:
        logger.error("GUHMM_WATERMARK_KEY not set — commercial endpoints unavailable")
        raise HTTPException(
            status_code=503,
            detail="Watermark key not configured. Set GUHMM_WATERMARK_KEY env var.",
        )
    return key.encode("utf-8")


def _get_tracker(client_id: str) -> EpsilonTracker:
    """Get or create epsilon tracker for a client."""
    if client_id not in _epsilon_trackers:
        _epsilon_trackers[client_id] = EpsilonTracker(client_id=client_id)
    return _epsilon_trackers[client_id]


def _get_watermark_config() -> WatermarkConfig:
    """Get watermark configuration from environment."""
    return WatermarkConfig(server_key=_get_watermark_key())


# ── Illustrative Layer 2 data (production: from database) ──────

def _get_run_data(run_id: str) -> dict[str, float]:
    """Get simulation output data for a run (illustrative)."""
    return {
        "gdp_level": 1.25,
        "final_gdp": 1.25,
        "cet1_ratio": 0.125,
        "final_cet1_ratio": 0.125,
        "bond_yield": 0.035,
        "swap_rate": 0.038,
        "credit": 1.15,
        "final_credit": 1.15,
        "sovereign_demand_total": 850.0,
        "house_price_index": 112.5,
        "sentiment_index": 0.12,
        "hierarchy_tax_bps": 726.0,
        "srisk": 45.2,
        "covar_95": -0.082,
        "mes": -0.045,
        "exchange_rate": 1.08,
        "energy_price": 75.0,
        "repo_rate": 0.042,
    }


@router.get("/view/{run_id}", response_model=CommercialViewResponse)
async def get_commercial_view(
    run_id: str,
    x_client_id: str = Header(..., alias="X-Client-Id"),
) -> CommercialViewResponse:
    """Watermarked + perturbed Layer 3b commercial view.

    Applies differential privacy (Laplace mechanism) and client-specific
    watermarking to protect IP while preserving decision-making value.
    Requires X-Client-Id header.
    """
    # Check epsilon budget (1.0 per view query)
    epsilon_per_query = 1.0
    tracker = _get_tracker(x_client_id)

    if not track_epsilon(tracker, epsilon_per_query):
        raise HTTPException(
            status_code=429,
            detail={
                "error": "Privacy budget exceeded",
                "total_epsilon": tracker.total_epsilon,
                "max_epsilon": tracker.max_epsilon,
                "queries": tracker.queries,
            },
        )

    # Get raw data
    data = _get_run_data(run_id)

    # Apply differential privacy (Laplace mechanism)
    perturbed = perturb_output(data, epsilon=epsilon_per_query)

    # Apply watermarking
    wm_config = _get_watermark_config()
    watermarked, wm_result = embed_watermark(perturbed, x_client_id, wm_config)

    return CommercialViewResponse(
        run_id=run_id,
        client_id=x_client_id,
        data=watermarked,
        watermark_id=wm_result.watermark_id,
        fields_marked=wm_result.fields_marked,
        total_fields=wm_result.total_fields,
        epsilon_spent=epsilon_per_query,
        epsilon_remaining=tracker.max_epsilon - tracker.total_epsilon,
    )


@router.get("/epsilon-budget", response_model=EpsilonBudgetResponse)
async def get_epsilon_budget(
    x_client_id: str = Header(..., alias="X-Client-Id"),
) -> EpsilonBudgetResponse:
    """Get remaining privacy budget for a client.

    Sequential composition theorem: total epsilon = sum of per-query epsilons.
    Budget capped at max_epsilon (default 10.0).
    """
    tracker = _get_tracker(x_client_id)
    return EpsilonBudgetResponse(
        client_id=x_client_id,
        total_epsilon=tracker.total_epsilon,
        max_epsilon=tracker.max_epsilon,
        queries=tracker.queries,
        remaining=tracker.max_epsilon - tracker.total_epsilon,
    )


@router.post("/scenario", response_model=CounterfactualResponse)
async def run_commercial_scenario(
    request: CounterfactualRequest,
    x_client_id: str = Header(..., alias="X-Client-Id"),
) -> CounterfactualResponse:
    """Rate-limited custom scenario (10/hr cap via middleware).

    Same counterfactual logic as simulation lab, but rate-limited
    to prevent differential analysis / boundary probing.
    """
    # Epsilon cost for scenario queries is higher (2.0)
    epsilon_per_query = 2.0
    tracker = _get_tracker(x_client_id)

    if not track_epsilon(tracker, epsilon_per_query):
        raise HTTPException(
            status_code=429,
            detail={
                "error": "Privacy budget exceeded",
                "total_epsilon": tracker.total_epsilon,
                "max_epsilon": tracker.max_epsilon,
            },
        )

    # Reuse counterfactual logic from simulation_lab
    from guhmm.api.routes.simulation_lab import SCENARIO_PRESETS

    if request.base_scenario in SCENARIO_PRESETS:
        preset_params = SCENARIO_PRESETS[request.base_scenario]
    else:
        preset_params = {}

    modified = {**preset_params, **request.parameter_overrides}

    baseline: dict[str, float] = {
        "final_gdp": 1.25,
        "final_credit": 1.15,
        "final_cet1_ratio": 0.125,
        "hierarchy_tax_bps": 726.0,
        "sovereign_demand_total": 850.0,
    }

    cf = dict(baseline)
    if "sovereign_risk_weight" in modified and modified["sovereign_risk_weight"] > 0:
        rw_effect = modified["sovereign_risk_weight"]
        cf["sovereign_demand_total"] *= (1.0 - 0.35 * rw_effect)
        cf["final_cet1_ratio"] *= (1.0 - 0.15 * rw_effect)
    if "stress_growth_shock" in modified and modified["stress_growth_shock"] < 0:
        shock = modified["stress_growth_shock"]
        cf["final_gdp"] *= (1.0 + shock * 0.8)
        cf["final_credit"] *= (1.0 + shock * 0.5)

    # Perturb commercial outputs
    baseline_perturbed = perturb_output(baseline, epsilon=epsilon_per_query)
    cf_perturbed = perturb_output(cf, epsilon=epsilon_per_query)

    delta = {k: round(cf_perturbed[k] - baseline_perturbed[k], 4) for k in baseline}

    return CounterfactualResponse(
        base_scenario=request.base_scenario,
        modified_parameters=modified,
        baseline_summary={k: round(v, 4) for k, v in baseline_perturbed.items()},
        counterfactual_summary={k: round(v, 4) for k, v in cf_perturbed.items()},
        delta=delta,
    )
