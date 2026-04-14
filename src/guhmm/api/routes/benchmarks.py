"""Benchmark comparison routes — Sprint 31.

Serves GUHMM vs DSGE/VAR/observed comparisons from simulation_benchmarks table.
All queries use parameterized SQL.
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import BenchmarkEntry, BenchmarkListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["benchmarks"])

# In-memory store: run_id -> list of benchmark dicts
_benchmark_store: dict[str, list[dict[str, Any]]] = {}


def add_benchmarks_to_store(run_id: str, benchmarks: list[dict[str, Any]]) -> None:
    """Add benchmark data to in-memory store (for testing/dev)."""
    _benchmark_store[run_id] = benchmarks


def clear_store() -> None:
    """Clear in-memory store."""
    _benchmark_store.clear()


@router.get("/{run_id}/benchmarks", response_model=BenchmarkListResponse)
async def list_benchmarks(
    run_id: str,
    metric: str | None = Query(None, description="Filter by metric name"),
) -> BenchmarkListResponse:
    """List benchmark comparisons for a run (Layer 2)."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                if metric:
                    cur.execute(
                        """SELECT benchmark_model, metric_name, guhmm_value,
                                  benchmark_value, difference, source_reference
                           FROM simulation_benchmarks
                           WHERE run_id = %s AND metric_name = %s
                           ORDER BY benchmark_model, metric_name""",
                        (run_id, metric),
                    )
                else:
                    cur.execute(
                        """SELECT benchmark_model, metric_name, guhmm_value,
                                  benchmark_value, difference, source_reference
                           FROM simulation_benchmarks
                           WHERE run_id = %s
                           ORDER BY benchmark_model, metric_name""",
                        (run_id,),
                    )
                rows = cur.fetchall()
        finally:
            conn.close()

        entries = [
            BenchmarkEntry(
                benchmark_model=row[0],
                metric_name=row[1],
                guhmm_value=row[2],
                benchmark_value=row[3],
                difference=row[4],
                source_reference=row[5],
            )
            for row in rows
        ]
        return BenchmarkListResponse(
            run_id=run_id, benchmarks=entries, total=len(entries)
        )

    # Fallback: in-memory store
    if run_id not in _benchmark_store:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    items = _benchmark_store[run_id]
    if metric:
        items = [b for b in items if b.get("metric_name") == metric]

    entries = [BenchmarkEntry(**b) for b in items]
    return BenchmarkListResponse(
        run_id=run_id, benchmarks=entries, total=len(entries)
    )
