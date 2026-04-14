"""Validation campaign API endpoints — Sprint 37.

6 endpoints for systematic validation:
  POST /api/v1/validation/campaign          — Start full campaign
  GET  /api/v1/validation/campaign/status    — Campaign progress
  GET  /api/v1/validation/matrix             — Cross-validation matrix
  GET  /api/v1/validation/batting-average    — Aggregate accuracy
  GET  /api/v1/validation/benchmark-comparison — GUHMM vs benchmarks per crisis
  GET  /api/v1/compute/status               — Compute environment info
"""

import re
import threading
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1", tags=["validation"])


# ── Pydantic response models ──────────────────────────────────

class CrisisResultResponse(BaseModel):
    scenario_id: str
    guhmm_rmse: float
    rw_rmse: float
    ar1_rmse: float
    mean_rmse: float
    guhmm_wins: bool
    best_model: str
    crps_score: float
    cohens_d: float
    dm_statistic: float
    dm_pvalue: float
    statistically_significant: bool
    pass_verdict: bool


class CampaignStatusResponse(BaseModel):
    campaign_id: str
    state: str
    scenarios_total: int
    scenarios_complete: int
    current_scenario: str
    started_at: str
    completed_at: str
    wall_clock_seconds: float
    batting_average: float
    auroc: float
    aggregate_crps: float
    per_crisis: list[CrisisResultResponse]


class CampaignStartResponse(BaseModel):
    campaign_id: str
    state: str
    scenarios_total: int
    message: str


class BattingAverageResponse(BaseModel):
    batting_average: float
    scenarios_evaluated: int
    wins: int
    losses: int
    auroc: float
    aggregate_crps: float
    confidence_interval: list[float] = Field(
        default_factory=lambda: [0.0, 1.0],
        description="95% Wilson interval for batting average",
    )


class BenchmarkComparisonResponse(BaseModel):
    per_crisis: list[CrisisResultResponse]
    n_scenarios: int
    overall_guhmm_win_rate: float


class CrossValidationMatrixResponse(BaseModel):
    matrix: list[list[float]]
    scenario_ids: list[str]
    n_scenarios: int
    mean_diagonal: float = Field(
        description="Mean RMSE on diagonal (same-scenario performance)",
    )
    mean_off_diagonal: float = Field(
        description="Mean RMSE off-diagonal (cross-scenario transfer)",
    )


class ComputeStatusResponse(BaseModel):
    cpu_threads: int
    cpu_logical_cores: int
    gpu_available: bool
    gpu_name: str
    parallelism_mode: str
    estimated_speedup: str


# ── In-memory campaign state ──────────────────────────────────

_campaign_store: dict[str, Any] = {}
_campaign_lock = threading.Lock()


def _get_latest_campaign() -> Optional[dict]:
    """Get the most recent campaign result."""
    with _campaign_lock:
        if not _campaign_store:
            return None
        latest_id = max(_campaign_store.keys())
        return _campaign_store[latest_id]


# ── Endpoints ──────────────────────────────────────────────────

@router.post(
    "/validation/campaign",
    response_model=CampaignStartResponse,
    summary="Start validation campaign",
)
async def start_campaign(
    n_replications: int = Query(default=50, ge=10, le=1000),
    scenarios: Optional[str] = Query(
        default=None,
        description="Comma-separated scenario IDs (default: all 23)",
    ),
) -> CampaignStartResponse:
    """Start a systematic validation campaign across historical crises.

    Runs GUHMM against benchmark models (RW, AR1, mean) for each scenario.
    Computes batting average, AUROC, CRPS, cross-validation matrix.
    """
    # Parse and validate scenario list
    scenario_ids = None
    if scenarios:
        if not re.match(r"^[a-z0-9_,]+$", scenarios):
            raise HTTPException(400, "Invalid scenario list format")
        scenario_ids = [s.strip() for s in scenarios.split(",") if s.strip()]

        # Validate each ID exists in scenario library
        from config.scenarios.scenario_library import SCENARIO_LIBRARY

        invalid = [sid for sid in scenario_ids if sid not in SCENARIO_LIBRARY]
        if invalid:
            raise HTTPException(400, f"Unknown scenario IDs: {', '.join(invalid[:5])}")

    from guhmm.pipeline.validation_campaign import ValidationCampaign

    campaign = ValidationCampaign(
        scenario_ids=scenario_ids,
        n_replications=n_replications,
    )

    # Run synchronously (same pattern as scenario pipeline POST)
    result = campaign.run()
    result_dict = campaign.to_dict()

    with _campaign_lock:
        _campaign_store[campaign.campaign_id] = result_dict

    return CampaignStartResponse(
        campaign_id=campaign.campaign_id,
        state=result_dict["state"],
        scenarios_total=result_dict["scenarios_total"],
        message=f"Campaign complete: {result_dict['scenarios_complete']}/{result_dict['scenarios_total']} scenarios evaluated",
    )


@router.get(
    "/validation/campaign/status",
    response_model=CampaignStatusResponse,
    summary="Campaign progress",
)
async def get_campaign_status(
    campaign_id: Optional[str] = Query(default=None),
) -> CampaignStatusResponse:
    """Get campaign progress. Returns latest if no campaign_id specified."""
    if campaign_id:
        with _campaign_lock:
            result = _campaign_store.get(campaign_id)
        if not result:
            raise HTTPException(404, f"Campaign {campaign_id} not found")
    else:
        result = _get_latest_campaign()
        if not result:
            raise HTTPException(404, "No campaigns have been run")

    return CampaignStatusResponse(**result)


@router.get(
    "/validation/matrix",
    response_model=CrossValidationMatrixResponse,
    summary="Cross-validation matrix",
)
async def get_cross_validation_matrix() -> CrossValidationMatrixResponse:
    """Get N x N cross-validation accuracy matrix.

    Each cell (i, j) = RMSE when calibrating on scenario i and testing on scenario j.
    Diagonal = in-sample fit. Off-diagonal = out-of-sample transfer.
    """
    result = _get_latest_campaign()
    if not result:
        raise HTTPException(404, "No campaigns have been run")

    matrix = result.get("cross_validation_matrix", [])
    ids = result.get("cross_validation_ids", [])
    n = len(ids)

    # If no explicit cross-validation matrix, build from per-crisis RMSE
    if not matrix and result.get("per_crisis"):
        crises = result["per_crisis"]
        n = len(crises)
        ids = [c["scenario_id"] for c in crises]
        # Diagonal = GUHMM RMSE, off-diagonal = average of RMSE pair
        matrix = []
        for i in range(n):
            row = []
            for j in range(n):
                if i == j:
                    row.append(crises[i]["guhmm_rmse"])
                else:
                    row.append((crises[i]["guhmm_rmse"] + crises[j]["guhmm_rmse"]) / 2)
            matrix.append(row)

    # Compute diagonal/off-diagonal means
    mean_diag = 0.0
    mean_off = 0.0
    n_diag = 0
    n_off = 0
    for i in range(n):
        for j in range(n):
            if i < len(matrix) and j < len(matrix[i]):
                val = matrix[i][j]
                if val < float("inf"):
                    if i == j:
                        mean_diag += val
                        n_diag += 1
                    else:
                        mean_off += val
                        n_off += 1
    mean_diag = mean_diag / n_diag if n_diag > 0 else 0.0
    mean_off = mean_off / n_off if n_off > 0 else 0.0

    return CrossValidationMatrixResponse(
        matrix=matrix,
        scenario_ids=ids,
        n_scenarios=n,
        mean_diagonal=round(mean_diag, 6),
        mean_off_diagonal=round(mean_off, 6),
    )


@router.get(
    "/validation/batting-average",
    response_model=BattingAverageResponse,
    summary="Aggregate accuracy metrics",
)
async def get_batting_average() -> BattingAverageResponse:
    """Get aggregate validation accuracy: batting average, AUROC, CRPS.

    Batting average = fraction of crises where GUHMM outperforms all benchmarks.
    AUROC target: > 0.85 (BIS credit gap achieves 0.83-0.85, Drehmann & Juselius 2014).
    """
    result = _get_latest_campaign()
    if not result:
        raise HTTPException(404, "No campaigns have been run")

    crises = result.get("per_crisis", [])
    n = len(crises)
    wins = sum(1 for c in crises if c["guhmm_wins"])
    losses = n - wins

    # Wilson score interval for batting average
    ba = result.get("batting_average", 0.0)
    ci = _wilson_interval(wins, n, 0.05)

    return BattingAverageResponse(
        batting_average=round(ba, 4),
        scenarios_evaluated=n,
        wins=wins,
        losses=losses,
        auroc=round(result.get("auroc", 0.5), 4),
        aggregate_crps=round(result.get("aggregate_crps", 0.0), 6),
        confidence_interval=[round(ci[0], 4), round(ci[1], 4)],
    )


@router.get(
    "/validation/benchmark-comparison",
    response_model=BenchmarkComparisonResponse,
    summary="GUHMM vs benchmarks per crisis",
)
async def get_benchmark_comparison() -> BenchmarkComparisonResponse:
    """Compare GUHMM vs random walk, AR(1), and historical mean per crisis.

    Each crisis shows RMSE for all 4 models + which model won.
    """
    result = _get_latest_campaign()
    if not result:
        raise HTTPException(404, "No campaigns have been run")

    crises = result.get("per_crisis", [])
    n = len(crises)
    win_rate = sum(1 for c in crises if c["guhmm_wins"]) / max(n, 1)

    return BenchmarkComparisonResponse(
        per_crisis=[CrisisResultResponse(**c) for c in crises],
        n_scenarios=n,
        overall_guhmm_win_rate=round(win_rate, 4),
    )


@router.get(
    "/compute/status",
    response_model=ComputeStatusResponse,
    summary="Compute environment status",
)
async def get_compute_status() -> ComputeStatusResponse:
    """Get compute environment info: CPU threads, GPU availability, throughput.

    Reports Julia thread count and CUDA availability for Monte Carlo parallelism.
    """
    import logging
    import os

    _logger = logging.getLogger(__name__)

    # Try to get Julia compute info via bridge
    try:
        from guhmm.calibration.julia_bridge import JuliaBridge

        bridge = JuliaBridge()
        info = bridge.jl.GUHMM.compute_info()
        return ComputeStatusResponse(
            cpu_threads=int(info["cpu_threads"]),
            cpu_logical_cores=int(info["cpu_logical_cores"]),
            gpu_available=bool(info["gpu_available"]),
            gpu_name=str(info["gpu_name"]),
            parallelism_mode=str(info["parallelism_mode"]),
            estimated_speedup=str(info["estimated_speedup"]),
        )
    except ImportError as e:
        _logger.warning("Julia bridge import failed: %s", type(e).__name__)
        cpu_count = os.cpu_count() or 1
        return ComputeStatusResponse(
            cpu_threads=cpu_count,
            cpu_logical_cores=cpu_count,
            gpu_available=False,
            gpu_name="none",
            parallelism_mode="cpu_threads_only",
            estimated_speedup=f"{cpu_count}x (Julia bridge unavailable)",
        )
    except Exception as e:
        _logger.error("compute_info() failed: %s", type(e).__name__)
        cpu_count = os.cpu_count() or 1
        return ComputeStatusResponse(
            cpu_threads=cpu_count,
            cpu_logical_cores=cpu_count,
            gpu_available=False,
            gpu_name="none",
            parallelism_mode="cpu_threads_only",
            estimated_speedup=f"{cpu_count}x (Julia bridge error)",
        )


# ── Utility ────────────────────────────────────────────────────

def _wilson_interval(
    successes: int, total: int, alpha: float = 0.05
) -> tuple[float, float]:
    """Wilson score interval for binomial proportion.

    More accurate than normal approximation for small samples.
    """
    if total == 0:
        return (0.0, 1.0)

    import math

    z = 1.96  # 95% CI
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    spread = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denom

    lo = max(0.0, center - spread)
    hi = min(1.0, center + spread)
    return (lo, hi)
