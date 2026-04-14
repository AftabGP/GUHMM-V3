"""Evidence view routes — Sprint 31.

Generates Layer 3a academic view: publishable, no source code or agent internals.
Aggregates data from simulation_runs, simulation_analysis, simulation_benchmarks,
simulation_provenance, and simulation_distributions.

Filtering rules per docs/claude/validation-framework.md:
- INCLUDE: ODD methodology, calibration provenance, results with uncertainty,
  benchmark comparisons, falsifiability evidence, reproducibility metadata
- EXCLUDE: agent internal variable names, source code, proprietary algorithms,
  numerical precision > 4 significant figures
"""

import json
import logging
import math
from typing import Any

from fastapi import APIRouter, HTTPException

from guhmm.api.deps import get_db_connection
from guhmm.api.models import (
    AcademicViewResponse,
    BenchmarkEntry,
    ProvenanceEntry,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])

# In-memory store: run_id -> complete academic view data
_evidence_store: dict[str, dict[str, Any]] = {}

# Map internal variable names to domain terms (Layer 3a filtering)
_VARIABLE_LABELS = {
    "omega": "wage_share",
    "lambda": "employment_rate",
    "debt_ratio": "private_debt_to_gdp",
    "gdp_level": "real_output",
    "growth_rate": "gdp_growth_rate",
    "cb_policy_rate": "policy_interest_rate",
    "cet1_ratio": "bank_capital_ratio",
    "swap_rate": "interest_rate_swap",
    "bond_yield": "government_bond_yield",
    "repo_rate": "repo_funding_rate",
    "house_price_index": "house_price_index",
    "exchange_rate": "exchange_rate",
    "energy_price": "commodity_price_index",
    "aggregate_output_multiplier": "supply_chain_multiplier",
}

# ODD Protocol methodology (static, version-stamped)
_ODD_METHODOLOGY = {
    "protocol": "ODD (Grimm et al. 2006, 2010, 2020)",
    "purpose": (
        "Investigate compound interactions of sovereign debt privilege, "
        "primary dealer oligopoly, OTC derivatives price discovery, "
        "central bank swap line hierarchy, and endogenous credit-money "
        "dynamics in the post-1971 international monetary system."
    ),
    "entities": {
        "agent_types": 16,
        "countries": 20,
        "sectors": 20,
        "institutions": "~1,200 (ontology-sourced)",
    },
    "process_overview": (
        "20-step quarterly simulation loop with SFC-verified double-entry "
        "accounting. Keen-Goodwin ODE for macro dynamics, heterogeneous "
        "agents with bounded rationality, endogenous money creation."
    ),
    "design_concepts": [
        "Stock-flow consistency (every asset is a liability)",
        "Endogenous money creation (BoE 2014)",
        "Minsky financial instability hypothesis",
        "Post-Keynesian demand-driven dynamics",
        "Bounded rationality (no rational expectations)",
    ],
    "evaluation_standards": [
        "TRACE (Schmolke et al. 2010)",
        "FAIR Data Principles (Wilkinson et al. 2016)",
        "AER Replication Package standards",
        "GLP tamper-evident records (OECD 1998)",
    ],
}


def add_evidence_to_store(run_id: str, data: dict[str, Any]) -> None:
    """Add evidence data to in-memory store (for testing/dev)."""
    _evidence_store[run_id] = data


def clear_store() -> None:
    """Clear in-memory store."""
    _evidence_store.clear()


def _round_sig(value: float, sig: int = 4) -> float:
    """Round to N significant figures (Layer 3a: max 4)."""
    if value == 0 or not math.isfinite(value):
        return value
    magnitude = math.floor(math.log10(abs(value)))
    return round(value, sig - 1 - magnitude)


def _filter_results(results: dict[str, Any]) -> dict[str, Any]:
    """Apply Layer 3a filtering to simulation results.

    Renames internal variable names to domain terms,
    rounds to 4 significant figures.
    """
    filtered: dict[str, Any] = {}

    # Filter time series
    if "time_series" in results:
        ts = {}
        for key, values in results["time_series"].items():
            label = _VARIABLE_LABELS.get(key, key)
            if isinstance(values, list):
                ts[label] = [_round_sig(v) if isinstance(v, (int, float)) else v for v in values]
            else:
                ts[label] = values
        filtered["time_series"] = ts

    # Filter final state
    if "final_state" in results:
        fs = {}
        for key, value in results["final_state"].items():
            label = _VARIABLE_LABELS.get(key, key)
            if isinstance(value, (int, float)):
                fs[label] = _round_sig(value)
            else:
                fs[label] = value
        filtered["final_state"] = fs

    # Statistical tests pass through (already domain-level)
    if "statistical_tests" in results:
        filtered["statistical_tests"] = results["statistical_tests"]

    # Acceptance criteria pass through
    if "acceptance_criteria" in results:
        filtered["acceptance_criteria"] = results["acceptance_criteria"]

    return filtered


@router.get("/academic-view/{run_id}", response_model=AcademicViewResponse)
async def get_academic_view(run_id: str) -> AcademicViewResponse:
    """Generate Layer 3a academic view for a simulation run.

    Aggregates Layer 2 data with ODD/TRACE/FAIR filtering.
    Publishable — no source code, no agent internal variable names.
    """
    conn = get_db_connection()
    if conn is not None:
        try:
            # 1. Run metadata (reproducibility)
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT run_id, timestamp_utc, run_type, git_commit,
                              julia_version, seed, quarters, sha256_hash,
                              config_json, wall_clock_seconds
                       FROM simulation_runs WHERE run_id = %s""",
                    (run_id,),
                )
                run_row = cur.fetchone()

            if run_row is None:
                raise HTTPException(status_code=404, detail="Run not found")

            reproducibility = {
                "run_id": run_row[0],
                "timestamp_utc": str(run_row[1]),
                "run_type": run_row[2],
                "git_commit": run_row[3],
                "julia_version": run_row[4],
                "seed": run_row[5],
                "quarters": run_row[6],
                "sha256": run_row[7],
                "wall_clock_seconds": float(run_row[9] or 0),
            }

            # 2. Analysis results (filtered)
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT time_series_json, final_state_json,
                              statistical_tests_json
                       FROM simulation_analysis WHERE run_id = %s""",
                    (run_id,),
                )
                analysis_row = cur.fetchone()

            raw_results: dict[str, Any] = {}
            if analysis_row:
                raw_results["time_series"] = (
                    analysis_row[0] if isinstance(analysis_row[0], dict)
                    else json.loads(analysis_row[0] or "{}")
                )
                raw_results["final_state"] = (
                    analysis_row[1] if isinstance(analysis_row[1], dict)
                    else json.loads(analysis_row[1] or "{}")
                )
                if analysis_row[2]:
                    raw_results["statistical_tests"] = (
                        analysis_row[2] if isinstance(analysis_row[2], dict)
                        else json.loads(analysis_row[2])
                    )

            results = _filter_results(raw_results)

            # 3. Benchmarks
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT benchmark_model, metric_name, guhmm_value,
                              benchmark_value, difference, source_reference
                       FROM simulation_benchmarks WHERE run_id = %s
                       ORDER BY benchmark_model, metric_name""",
                    (run_id,),
                )
                benchmark_rows = cur.fetchall()

            benchmarks = [
                BenchmarkEntry(
                    benchmark_model=r[0], metric_name=r[1], guhmm_value=r[2],
                    benchmark_value=r[3], difference=r[4], source_reference=r[5],
                )
                for r in benchmark_rows
            ]

            # 4. Provenance
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT parameter_name, parameter_value,
                              source_type, source_reference
                       FROM simulation_provenance WHERE run_id = %s
                       ORDER BY parameter_name""",
                    (run_id,),
                )
                prov_rows = cur.fetchall()

            provenance = [
                ProvenanceEntry(
                    parameter_name=r[0], parameter_value=r[1],
                    source_type=r[2], source_reference=r[3],
                )
                for r in prov_rows
            ]

            # 5. Uncertainty (from distributions)
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT scenario_name, metric_name, mean, std,
                              ci_lower, ci_upper
                       FROM simulation_distributions WHERE run_id = %s""",
                    (run_id,),
                )
                dist_rows = cur.fetchall()

            uncertainty = {
                "distributions": [
                    {
                        "scenario": r[0], "metric": r[1],
                        "mean": r[2], "std": r[3],
                        "ci_lower_95": r[4], "ci_upper_95": r[5],
                    }
                    for r in dist_rows
                ],
                "confidence_level": "95%",
                "method": "Monte Carlo simulation",
            }

        finally:
            conn.close()

        return AcademicViewResponse(
            run_id=run_id,
            methodology=_ODD_METHODOLOGY,
            calibration_provenance=provenance,
            results=results,
            benchmarks=benchmarks,
            uncertainty=uncertainty,
            reproducibility=reproducibility,
        )

    # Fallback: in-memory store
    if run_id not in _evidence_store:
        raise HTTPException(status_code=404, detail="Run not found")

    data = _evidence_store[run_id]
    raw_results = {}
    if "time_series" in data:
        raw_results["time_series"] = data["time_series"]
    if "final_state" in data:
        raw_results["final_state"] = data["final_state"]
    if "statistical_tests" in data:
        raw_results["statistical_tests"] = data["statistical_tests"]

    return AcademicViewResponse(
        run_id=run_id,
        methodology=_ODD_METHODOLOGY,
        calibration_provenance=[
            ProvenanceEntry(**p) for p in data.get("provenance", [])
        ],
        results=_filter_results(raw_results),
        benchmarks=[
            BenchmarkEntry(**b) for b in data.get("benchmarks", [])
        ],
        uncertainty=data.get("uncertainty", {}),
        reproducibility=data.get("reproducibility", {}),
    )
