"""Macro data pipeline routes — Sprint 31.

Serves stored macro time series from macro_series table and
fetcher catalog metadata. Read-only — no external API calls.
All queries use parameterized SQL.
"""

import logging
import re
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import MacroSeriesResponse, MacroSourceInfo

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/macro", tags=["macro"])

# Whitelists for input validation
_VALID_SOURCES = {"fred", "bis", "ecb", "imf", "yahoo"}
_VALID_SERIES_ID_PATTERN = re.compile(r"^[A-Za-z0-9_^=.]{1,64}$")
_VALID_COUNTRY_PATTERN = re.compile(r"^[A-Z]{2,3}$")

# In-memory store: "source:series_id" -> list of {date, value} dicts
_macro_store: dict[str, dict[str, Any]] = {}

# Static catalog of available macro data sources
_SOURCE_CATALOG: list[MacroSourceInfo] = [
    MacroSourceInfo(
        source="fred",
        series_count=11,
        series_ids=[
            "GDPC1", "FEDFUNDS", "DGS10", "DGS2", "CPIAUCSL",
            "CSUSHPINSA", "UNRATE", "TOTALSL", "MDOAH",
            "BAMLH0A0HYM2", "VIXCLS",
        ],
    ),
    MacroSourceInfo(
        source="bis",
        series_count=4,
        series_ids=["CREDIT_GAP", "PROPERTY_PRICE", "DSR", "CREDIT_GDP"],
    ),
    MacroSourceInfo(
        source="ecb",
        series_count=5,
        series_ids=["MRO_RATE", "EONIA", "HICP", "M3", "CREDIT_PRIV"],
    ),
    MacroSourceInfo(
        source="imf",
        series_count=4,
        series_ids=["NGDP_R", "PCPIPCH", "GGXWDG_NGDP", "BCA_NGDPD"],
    ),
    MacroSourceInfo(
        source="yahoo",
        series_count=7,
        series_ids=[
            "^VIX", "^GSPC", "EURUSD=X", "GBPUSD=X",
            "USDJPY=X", "CL=F", "GC=F",
        ],
    ),
]


def add_series_to_store(key: str, series_data: dict[str, Any]) -> None:
    """Add macro series to in-memory store (for testing/dev).

    Args:
        key: Format "source:series_id" (e.g., "fred:GDPC1").
        series_data: Dict with series_id, source, country, dates, values, etc.
    """
    _macro_store[key] = series_data


def clear_store() -> None:
    """Clear in-memory store."""
    _macro_store.clear()


@router.get("/sources", response_model=list[MacroSourceInfo])
async def list_sources() -> list[MacroSourceInfo]:
    """List available macro data sources and their series catalogs."""
    return _SOURCE_CATALOG


@router.get("/series", response_model=MacroSeriesResponse)
async def query_series(
    source: str = Query(..., description="Data source (fred, bis, ecb, imf, yahoo)"),
    series_id: str = Query(..., description="Series identifier (e.g., GDPC1)"),
    start: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    country: str | None = Query(None, description="ISO country code"),
) -> MacroSeriesResponse:
    """Query stored macro series from the macro_series table."""
    if source.lower() not in _VALID_SOURCES:
        raise HTTPException(status_code=400, detail=f"Invalid source: {source}")
    if not _VALID_SERIES_ID_PATTERN.match(series_id):
        raise HTTPException(status_code=400, detail="Invalid series_id format")
    if country and not _VALID_COUNTRY_PATTERN.match(country):
        raise HTTPException(status_code=400, detail="Invalid country code format")

    conn = get_db_connection()
    if conn is not None:
        try:
            conditions = ["series_id = %s", "source = %s"]
            params: list[Any] = [f"{source.upper()}:{series_id}", source]
            if start:
                conditions.append("date >= %s")
                params.append(start)
            if end:
                conditions.append("date <= %s")
                params.append(end)
            if country:
                conditions.append("country = %s")
                params.append(country)

            where = " AND ".join(conditions)
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT date, value, unit, frequency, country
                       FROM macro_series
                       WHERE {where}
                       ORDER BY date""",
                    tuple(params),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=f"No data found for {source}:{series_id}",
            )

        return MacroSeriesResponse(
            series_id=series_id,
            source=source,
            country=rows[0][4],
            dates=[row[0] for row in rows],
            values=[float(row[1]) for row in rows],
            unit=rows[0][2],
            frequency=rows[0][3],
        )

    # Fallback: in-memory store
    key = f"{source}:{series_id}"
    if key not in _macro_store:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for {source}:{series_id}",
        )

    data = _macro_store[key]
    dates = data.get("dates", [])
    values = data.get("values", [])

    # Apply date filters on in-memory data
    if start or end:
        filtered = [
            (d, v) for d, v in zip(dates, values)
            if (start is None or d >= start) and (end is None or d <= end)
        ]
        dates = [d for d, _ in filtered]
        values = [v for _, v in filtered]

    return MacroSeriesResponse(
        series_id=series_id,
        source=source,
        country=data.get("country"),
        dates=dates,
        values=values,
        unit=data.get("unit"),
        frequency=data.get("frequency"),
    )
