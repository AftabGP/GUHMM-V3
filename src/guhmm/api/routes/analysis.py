"""Analysis routes — Sprint 30.

Serves Layer 2 analysis data and SRM exports.
Read-only. All queries parameterized.
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from guhmm.api.deps import get_db_connection

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["analysis"])

# In-memory analysis store (development mode)
_analysis_store: dict[str, dict[str, Any]] = {}


def add_analysis_to_store(run_id: str, analysis: dict[str, Any]) -> None:
    """Add analysis data to in-memory store (for testing/dev)."""
    _analysis_store[run_id] = analysis


def clear_store() -> None:
    """Clear in-memory store."""
    _analysis_store.clear()


@router.get("/{run_id}/analysis")
async def get_analysis(run_id: str) -> dict[str, Any]:
    """Get analysis results for a specific run (Layer 2)."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT time_series, final_state, statistical_tests
                       FROM simulation_analysis WHERE run_id = %s""",
                    (run_id,),
                )
                row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Analysis not found")
            return {
                "run_id": run_id,
                "time_series": row[0] if isinstance(row[0], dict) else json.loads(row[0] or "{}"),
                "final_state": row[1] if isinstance(row[1], dict) else json.loads(row[1] or "{}"),
                "statistical_tests": row[2] if isinstance(row[2], dict) else json.loads(row[2] or "{}"),
            }
        finally:
            conn.close()

    # Fallback: in-memory store
    if run_id in _analysis_store:
        return {"run_id": run_id, **_analysis_store[run_id]}
    raise HTTPException(status_code=404, detail="Analysis not found")


@router.get("/{run_id}/srm")
async def get_srm(run_id: str) -> dict[str, Any]:
    """Export full SRM for a specific run."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT sr.run_id, sr.timestamp_utc, sr.run_type,
                              sr.config, sr.sha256_hash, sr.wall_clock_seconds,
                              sa.time_series, sa.final_state, sa.sfc_summary
                       FROM simulation_runs sr
                       LEFT JOIN simulation_analysis sa ON sr.run_id = sa.run_id
                       WHERE sr.run_id = %s""",
                    (run_id,),
                )
                row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")

            config = row[3] if isinstance(row[3], dict) else json.loads(row[3] or "{}")
            return {
                "srm_version": "1.0",
                "run_id": row[0],
                "timestamp_utc": str(row[1]),
                "run_type": row[2],
                "configuration": config,
                "results": {
                    "time_series": row[6] if isinstance(row[6], dict) else json.loads(row[6] or "{}"),
                    "final_state": row[7] if isinstance(row[7], dict) else json.loads(row[7] or "{}"),
                },
                "sfc_verification": row[8] if isinstance(row[8], dict) else json.loads(row[8] or "{}"),
                "integrity": {
                    "sha256": row[4],
                },
                "wall_clock_seconds": float(row[5] or 0),
            }
        finally:
            conn.close()

    # Fallback: in-memory
    if run_id in _analysis_store:
        data = _analysis_store[run_id]
        return {
            "srm_version": "1.0",
            "run_id": run_id,
            **data,
        }
    raise HTTPException(status_code=404, detail="Run not found")
