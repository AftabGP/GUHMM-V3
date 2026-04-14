"""Scenario pipeline API — Sprint 36.

8 endpoints for the automated historical scenario pipeline:
- Library listing and detail
- Run, status, results
- Calibration parameters
- Trajectory percentile bands
- Distribution data
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Path, Query

from guhmm.api.models import (
    CalibrationParameterResponse,
    PipelineJobSummary,
    PipelineResultResponse,
    PipelineStageResponse,
    ScenarioDetailResponse,
    ScenarioLibraryEntry,
    ScenarioRunRequest,
    TrajectoryResponse,
    ValidationVerdictResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["scenarios"])


# ── Scenario Library ─────────────────────────────────────────────


@router.get(
    "/api/v1/scenarios",
    response_model=list[ScenarioLibraryEntry],
)
async def list_scenarios(
    severity: Optional[str] = Query(None, pattern=r"^(low|medium|high|extreme)$"),
    region: Optional[str] = Query(None, pattern=r"^[A-Za-z\s]{1,50}$"),
) -> list[ScenarioLibraryEntry]:
    """List all available historical scenarios."""
    from config.scenarios.scenario_library import list_scenarios as _list

    scenarios = _list()

    if severity:
        scenarios = [s for s in scenarios if s["severity"] == severity]
    if region:
        scenarios = [s for s in scenarios if s["region"].lower() == region.lower()]

    return [
        ScenarioLibraryEntry(
            id=s["id"],
            name=s["name"],
            description=s.get("description", ""),
            date_range=s["date_range"],
            severity=s["severity"],
            region=s["region"],
            pillars_tested=len(s["pillars_tested"]) if isinstance(s["pillars_tested"], list) else s["pillars_tested"],
            acceptance_criteria_count=s["acceptance_criteria_count"],
        )
        for s in scenarios
    ]


# ── Pipeline Execution ───────────────────────────────────────────


@router.post(
    "/api/v1/scenarios/run",
    response_model=PipelineJobSummary,
)
async def run_scenario(request: ScenarioRunRequest) -> PipelineJobSummary:
    """Start a scenario pipeline execution.

    Runs synchronously (for now). Returns job summary with status.
    """
    from config.scenarios.scenario_library import SCENARIO_LIBRARY
    from guhmm.pipeline.scenario_runner import ScenarioRunner

    if request.scenario_id not in SCENARIO_LIBRARY:
        raise HTTPException(
            status_code=404,
            detail="Scenario not found",
        )

    runner = ScenarioRunner(
        scenario_id=request.scenario_id,
        n_replications=request.replications,
        quarters=request.quarters,
    )
    result = runner.run()

    return PipelineJobSummary(
        job_id=result.job_id,
        scenario_id=result.scenario_id,
        scenario_name=result.scenario_name,
        status=result.status.value,
        overall_verdict=result.overall_verdict,
        wall_clock_seconds=result.wall_clock_seconds,
        started_at=result.started_at,
        completed_at=result.completed_at,
    )


@router.get(
    "/api/v1/scenarios/jobs/{job_id}/status",
    response_model=PipelineJobSummary,
)
async def get_job_status(job_id: str) -> PipelineJobSummary:
    """Get current status of a pipeline job."""
    from guhmm.pipeline.scenario_runner import get_job

    result = get_job(job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return PipelineJobSummary(
        job_id=result.job_id,
        scenario_id=result.scenario_id,
        scenario_name=result.scenario_name,
        status=result.status.value,
        overall_verdict=result.overall_verdict,
        wall_clock_seconds=result.wall_clock_seconds,
        started_at=result.started_at,
        completed_at=result.completed_at,
    )


@router.get(
    "/api/v1/scenarios/jobs/{job_id}/results",
    response_model=PipelineResultResponse,
)
async def get_job_results(job_id: str) -> PipelineResultResponse:
    """Get full results of a completed pipeline job."""
    from guhmm.pipeline.scenario_runner import get_job

    result = get_job(job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return PipelineResultResponse(
        job_id=result.job_id,
        scenario_id=result.scenario_id,
        scenario_name=result.scenario_name,
        status=result.status.value,
        started_at=result.started_at,
        completed_at=result.completed_at,
        wall_clock_seconds=result.wall_clock_seconds,
        stages=[
            PipelineStageResponse(
                stage=s.stage.value,
                success=s.success,
                duration_seconds=s.duration_seconds,
                message=s.message,
            )
            for s in result.stages
        ],
        calibrated_params=result.calibrated_params,
        simulation_summary=result.simulation_summary,
        validation_verdicts=[
            ValidationVerdictResponse(
                criterion=v.criterion,
                metric=v.metric,
                expected=v.expected,
                actual=v.actual,
                passed=v.passed,
                description=v.description,
            )
            for v in result.validation_verdicts
        ],
        overall_verdict=result.overall_verdict,
        pass_count=result.pass_count,
        fail_count=result.fail_count,
        total_criteria=result.total_criteria,
        srm_hash=result.srm_hash,
        error=result.error,
    )


# ── Trajectories & Distributions ─────────────────────────────────


@router.get(
    "/api/v1/scenarios/jobs/{job_id}/trajectories",
    response_model=TrajectoryResponse,
)
async def get_job_trajectories(job_id: str) -> TrajectoryResponse:
    """Get percentile trajectory bands for a completed job.

    Returns p5/p25/p50/p75/p95 bands per metric.
    """
    from guhmm.pipeline.scenario_runner import get_job

    result = get_job(job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if not result.trajectory_data:
        raise HTTPException(
            status_code=400,
            detail="No trajectory data available — job may not be complete",
        )

    # trajectory_data already has the right structure: {metric: {p5:[],p25:[],...}}
    return TrajectoryResponse(
        job_id=result.job_id,
        scenario_id=result.scenario_id,
        quarters=len(next(iter(next(iter(result.trajectory_data.values())).values())))
        if result.trajectory_data
        else 0,
        metrics=result.trajectory_data,
    )


@router.get(
    "/api/v1/scenarios/jobs/{job_id}/distributions",
)
async def get_job_distributions(
    job_id: str,
    metric: Optional[str] = Query(None, pattern=r"^[a-z_]{1,50}$"),
    quarter: Optional[int] = Query(None, ge=1, le=200),
) -> dict:
    """Get distribution summary for a specific metric/quarter.

    Returns summary statistics for the Monte Carlo distribution.
    """
    from guhmm.pipeline.scenario_runner import get_job

    result = get_job(job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if not result.trajectory_data:
        return {"job_id": job_id, "distributions": {}}

    distributions = {}
    for m, bands in result.trajectory_data.items():
        if metric and m != metric:
            continue
        dist = {
            "metric": m,
            "p5_final": bands["p5"][-1] if bands.get("p5") else None,
            "p50_final": bands["p50"][-1] if bands.get("p50") else None,
            "p95_final": bands["p95"][-1] if bands.get("p95") else None,
        }
        if quarter and "p50" in bands and quarter <= len(bands["p50"]):
            dist["p50_at_quarter"] = bands["p50"][quarter - 1]
            dist["p5_at_quarter"] = bands["p5"][quarter - 1]
            dist["p95_at_quarter"] = bands["p95"][quarter - 1]
        distributions[m] = dist

    return {"job_id": job_id, "distributions": distributions}


# ── Calibration Parameters ───────────────────────────────────────


@router.get(
    "/api/v1/scenarios/calibration/parameters",
    response_model=list[CalibrationParameterResponse],
)
async def get_calibration_parameters() -> list[CalibrationParameterResponse]:
    """Get all calibratable parameters with bounds.

    Returns the 22-parameter registry used by the scenario pipeline.
    """
    from guhmm.calibration.param_registry import PARAMETER_REGISTRY

    return [
        CalibrationParameterResponse(
            name=p.name,
            description=p.description,
            group=p.group,
            default=p.default,
            min_value=p.lower,
            max_value=p.upper,
            unit=p.unit,
        )
        for p in PARAMETER_REGISTRY
    ]


# ── Jobs List ────────────────────────────────────────────────────


@router.get(
    "/api/v1/scenarios/jobs",
    response_model=list[PipelineJobSummary],
)
async def list_jobs() -> list[PipelineJobSummary]:
    """List all pipeline jobs."""
    from guhmm.pipeline.scenario_runner import list_jobs as _list_jobs

    return [
        PipelineJobSummary(
            job_id=j["job_id"],
            scenario_id=j["scenario_id"],
            scenario_name=j["scenario_name"],
            status=j["status"],
            overall_verdict=j["overall_verdict"],
            wall_clock_seconds=j["wall_clock_seconds"],
            started_at=j["started_at"],
            completed_at=j.get("completed_at"),
        )
        for j in _list_jobs()
    ]


# ── Scenario Detail (MUST be last — {scenario_id} is a catch-all) ──


@router.get(
    "/api/v1/scenarios/{scenario_id}",
    response_model=ScenarioDetailResponse,
)
async def get_scenario_detail(
    scenario_id: str = Path(..., pattern=r"^[a-z0-9_]{3,50}$"),
) -> ScenarioDetailResponse:
    """Get full detail for a specific scenario."""
    from config.scenarios.scenario_library import SCENARIO_LIBRARY

    if scenario_id not in SCENARIO_LIBRARY:
        raise HTTPException(status_code=404, detail="Scenario not found")

    s = SCENARIO_LIBRARY[scenario_id]
    return ScenarioDetailResponse(
        id=s.id,
        name=s.name,
        description=s.description,
        date_range=list(s.date_range),
        pre_crisis_end=s.pre_crisis_end,
        crisis_peak=s.crisis_peak,
        severity=s.severity,
        region=s.region,
        pillars_tested=list(s.pillars_tested),
        data_mappings=[
            {
                "model_variable": dm.model_variable,
                "source": dm.source,
                "series_id": dm.series_id,
                "frequency": dm.frequency,
                "transform": dm.transform,
            }
            for dm in s.data_mappings
        ],
        initial_conditions=dict(s.initial_conditions),
        acceptance_criteria=[
            {
                "metric": ac.metric,
                "operator": ac.operator,
                "value": ac.value,
                "tolerance": ac.tolerance,
                "description": ac.description,
            }
            for ac in s.acceptance_criteria
        ],
        calibration_targets=dict(s.calibration_targets),
        notes=s.notes,
    )
