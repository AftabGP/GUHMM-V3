"""Simulation runs routes — Sprint 30.

Read-only access to Layer 4 registry (simulation_runs table).
All queries use parameterized SQL.
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import RunDetail, RunListResponse, RunSummary

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

# In-memory store for when DB is not available (development mode)
_run_store: list[dict[str, Any]] = []


def add_run_to_store(run: dict[str, Any]) -> None:
    """Add a run to the in-memory store (for testing/dev)."""
    _run_store.append(run)


def clear_store() -> None:
    """Clear the in-memory store."""
    _run_store.clear()


def _get_runs_from_db(
    conn: Any, offset: int, limit: int, run_type: str | None
) -> tuple[list[dict], int]:
    """Query simulation_runs table with parameterized SQL."""
    with conn.cursor() as cur:
        # Count total
        if run_type:
            cur.execute(
                "SELECT COUNT(*) FROM simulation_runs WHERE run_type = %s",
                (run_type,),
            )
        else:
            cur.execute("SELECT COUNT(*) FROM simulation_runs")
        total = cur.fetchone()[0]

        # Fetch page
        if run_type:
            cur.execute(
                """SELECT run_id, timestamp_utc, run_type, config, sha256_hash,
                          wall_clock_seconds
                   FROM simulation_runs
                   WHERE run_type = %s
                   ORDER BY timestamp_utc DESC
                   OFFSET %s LIMIT %s""",
                (run_type, offset, limit),
            )
        else:
            cur.execute(
                """SELECT run_id, timestamp_utc, run_type, config, sha256_hash,
                          wall_clock_seconds
                   FROM simulation_runs
                   ORDER BY timestamp_utc DESC
                   OFFSET %s LIMIT %s""",
                (offset, limit),
            )
        rows = cur.fetchall()

    runs = []
    for row in rows:
        config = row[3] if isinstance(row[3], dict) else json.loads(row[3] or "{}")
        runs.append({
            "run_id": row[0],
            "timestamp_utc": str(row[1]),
            "run_type": row[2],
            "quarters": config.get("quarters", 0),
            "seed": config.get("seed", 0),
            "sha256": row[4],
            "wall_clock_seconds": float(row[5] or 0),
        })
    return runs, total


@router.get("", response_model=RunListResponse)
async def list_runs(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    run_type: str | None = Query(None),
) -> RunListResponse:
    """List simulation runs from Layer 4 registry."""
    conn = get_db_connection()
    if conn is not None:
        try:
            runs, total = _get_runs_from_db(conn, offset, limit, run_type)
            return RunListResponse(runs=runs, total=total, offset=offset, limit=limit)
        finally:
            conn.close()

    # Fallback: in-memory store
    filtered = _run_store
    if run_type:
        filtered = [r for r in _run_store if r.get("run_type") == run_type]

    total = len(filtered)
    page = filtered[offset : offset + limit]
    summaries = [
        RunSummary(
            run_id=r.get("run_id", ""),
            timestamp_utc=r.get("timestamp_utc", ""),
            run_type=r.get("run_type", ""),
            quarters=r.get("quarters", 0),
            seed=r.get("seed", 0),
            sha256=r.get("sha256", ""),
            wall_clock_seconds=r.get("wall_clock_seconds", 0.0),
        )
        for r in page
    ]
    return RunListResponse(runs=summaries, total=total, offset=offset, limit=limit)


@router.get("/{run_id}")
async def get_run(run_id: str) -> dict[str, Any]:
    """Get details of a specific run."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT run_id, timestamp_utc, run_type, config,
                              sha256_hash, wall_clock_seconds
                       FROM simulation_runs WHERE run_id = %s""",
                    (run_id,),
                )
                row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Run not found")
            config = row[3] if isinstance(row[3], dict) else json.loads(row[3] or "{}")
            return {
                "run_id": row[0],
                "timestamp_utc": str(row[1]),
                "run_type": row[2],
                "config": config,
                "sha256": row[4],
                "wall_clock_seconds": float(row[5] or 0),
            }
        finally:
            conn.close()

    # Fallback: in-memory store
    for r in _run_store:
        if r.get("run_id") == run_id:
            return r
    raise HTTPException(status_code=404, detail="Run not found")
