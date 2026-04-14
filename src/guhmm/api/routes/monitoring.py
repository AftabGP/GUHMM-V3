"""Live monitoring API routes — Sprint 38.

10 endpoints for real-time financial monitoring:
- Current state (all countries + single country)
- Traffic lights (grid + detail)
- Alert feed
- Forward projection
- Pattern matching
- Ingestion status + manual trigger
- SSE real-time stream

Zone 1 (pre-processing) + Zone 3 (post-processing). Zero SFC risk.
"""

import asyncio
import json
import re
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from guhmm.pipeline.data_scheduler import DataScheduler
from guhmm.pipeline.early_warning import EarlyWarningSystem
from guhmm.pipeline.live_monitor import (
    COUNTRY_NAMES,
    COUNTRY_TIERS,
    MONITORED_COUNTRIES,
    LiveMonitor,
)

router = APIRouter(prefix="/api/v1", tags=["monitoring"])

# ── Module-level singletons (lazy init, following established pattern) ──

_monitor: LiveMonitor | None = None
_scheduler: DataScheduler | None = None
_init_lock = threading.Lock()


def _get_monitor() -> LiveMonitor:
    global _monitor
    if _monitor is None:
        with _init_lock:
            if _monitor is None:
                _monitor = LiveMonitor()
                _monitor.update_all()
    return _monitor


def _get_scheduler() -> DataScheduler:
    global _scheduler
    if _scheduler is None:
        with _init_lock:
            if _scheduler is None:
                _scheduler = DataScheduler()
    return _scheduler


# ── Regex validators ──

_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def _valid_country(code: str) -> bool:
    return bool(_COUNTRY_RE.match(code)) and code in MONITORED_COUNTRIES


# ── Pydantic response models ──


class EWSIndicatorResponse(BaseModel):
    credit_gap: float = Field(description="Credit-to-GDP gap (pp above trend)")
    dsr: float = Field(description="Debt service ratio (% of income)")
    hpi_deviation: float = Field(description="House price index deviation (%)")
    srisk_share: float = Field(description="SRISK as share of GDP (%)")
    minsky_stage: str = Field(description="Minsky stage: hedge/speculative/ponzi")
    vix: float = Field(description="VIX index level")
    gar_5th: float = Field(description="Growth-at-Risk 5th percentile (%)")


class TrafficLightResponse(BaseModel):
    composite: str = Field(description="Composite light: green/amber/red")
    credit_gap: str = ""
    dsr: str = ""
    hpi_deviation: str = ""
    srisk_share: str = ""
    minsky: str = ""
    vix: str = ""
    n_red: int = 0
    n_amber: int = 0
    n_green: int = 0


class RegimeResponse(BaseModel):
    gdp_regime: str = ""
    inflation_regime: str = ""
    credit_regime: str = ""
    composite_code: str = ""
    is_crisis: bool = False


class PatternMatchResponse(BaseModel):
    crisis_id: str
    crisis_name: str
    similarity: float
    dtw_distance: float
    rank: int


class CountryMonitoringResponse(BaseModel):
    country_code: str
    country_name: str
    tier: str
    timestamp: str
    regime: RegimeResponse
    ews_indicators: EWSIndicatorResponse
    traffic_light: TrafficLightResponse
    pattern_matches: list[PatternMatchResponse]
    forward_projection: dict


class MonitoringOverviewResponse(BaseModel):
    countries: list[CountryMonitoringResponse]
    last_update: str | None
    total_countries: int
    countries_red: int
    countries_amber: int
    countries_green: int


class TrafficLightGridEntry(BaseModel):
    country_code: str
    country_name: str
    tier: str
    composite: str
    credit_gap: str = ""
    dsr: str = ""
    hpi_deviation: str = ""
    srisk_share: str = ""
    minsky: str = ""
    vix: str = ""


class TrafficLightGridResponse(BaseModel):
    countries: list[TrafficLightGridEntry]
    indicators: list[str] = [
        "credit_gap", "dsr", "hpi_deviation", "srisk_share", "minsky", "vix"
    ]


class AlertResponse(BaseModel):
    alert_id: str
    timestamp: str
    country_code: str
    level: str
    indicator: str
    message: str
    previous_light: str
    current_light: str
    value: float


class AlertListResponse(BaseModel):
    alerts: list[AlertResponse]
    total: int


class ForwardProjectionResponse(BaseModel):
    country_code: str
    horizon_quarters: int
    metrics: dict


class IngestionSourceStatus(BaseModel):
    frequency: str
    interval_seconds: int
    series_count: int
    last_fetch: str | None
    last_success: bool | None
    last_duration_seconds: float | None


class IngestionStatusResponse(BaseModel):
    running: bool
    sources: dict[str, IngestionSourceStatus]
    total_log_entries: int


class IngestionTriggerResponse(BaseModel):
    triggered: bool
    sources_fetched: int
    results: list[dict]


class ComputeStatusResponse(BaseModel):
    monitoring_countries: int
    last_update: str | None
    scheduler_running: bool


# ── Helper to convert MonitoringState to response ──

def _state_to_response(state) -> CountryMonitoringResponse:
    return CountryMonitoringResponse(
        country_code=state.country_code,
        country_name=state.country_name,
        tier=state.tier,
        timestamp=state.timestamp,
        regime=RegimeResponse(**state.regime),
        ews_indicators=EWSIndicatorResponse(**state.ews_indicators),
        traffic_light=TrafficLightResponse(**state.traffic_light),
        pattern_matches=[PatternMatchResponse(**pm) for pm in state.pattern_matches],
        forward_projection=state.forward_projection,
    )


# ── Endpoint 1: GET /monitoring/state — All countries ──

@router.get("/monitoring/state", response_model=MonitoringOverviewResponse)
async def get_monitoring_state():
    """Get monitoring state for all 20 countries."""
    monitor = _get_monitor()
    states = monitor.get_all_states()

    countries = [_state_to_response(s) for s in states.values()]
    n_red = sum(1 for c in countries if c.traffic_light.composite == "red")
    n_amber = sum(1 for c in countries if c.traffic_light.composite == "amber")
    n_green = sum(1 for c in countries if c.traffic_light.composite == "green")

    return MonitoringOverviewResponse(
        countries=countries,
        last_update=monitor.get_last_update(),
        total_countries=len(countries),
        countries_red=n_red,
        countries_amber=n_amber,
        countries_green=n_green,
    )


# ── Endpoint 2: GET /monitoring/state/{country_code} — Single country ──

@router.get("/monitoring/state/{country_code}", response_model=CountryMonitoringResponse)
async def get_country_state(country_code: str):
    """Get detailed monitoring state for a single country."""
    if not _valid_country(country_code):
        return CountryMonitoringResponse(
            country_code=country_code,
            country_name="Unknown",
            tier="em",
            timestamp=datetime.now(timezone.utc).isoformat(),
            regime=RegimeResponse(),
            ews_indicators=EWSIndicatorResponse(
                credit_gap=0, dsr=15, hpi_deviation=0, srisk_share=3,
                minsky_stage="hedge", vix=15, gar_5th=1.0
            ),
            traffic_light=TrafficLightResponse(composite="green"),
            pattern_matches=[],
            forward_projection={},
        )

    monitor = _get_monitor()
    state = monitor.get_state(country_code)

    if state is None:
        state = monitor.update_country(country_code)

    return _state_to_response(state)


# ── Endpoint 3: GET /monitoring/traffic-lights — Grid ──

@router.get("/monitoring/traffic-lights", response_model=TrafficLightGridResponse)
async def get_traffic_light_grid():
    """Get traffic light grid for all 20 countries."""
    monitor = _get_monitor()
    ews = monitor.get_ews()
    lights = ews.get_all_traffic_lights()

    entries = []
    for code in MONITORED_COUNTRIES:
        tl = lights.get(code)
        if tl:
            entries.append(TrafficLightGridEntry(
                country_code=code,
                country_name=COUNTRY_NAMES.get(code, code),
                tier=COUNTRY_TIERS.get(code, "em"),
                composite=tl.composite_light,
                credit_gap=tl.credit_gap_light,
                dsr=tl.dsr_light,
                hpi_deviation=tl.hpi_light,
                srisk_share=tl.srisk_light,
                minsky=tl.minsky_light,
                vix=tl.vix_light,
            ))
        else:
            entries.append(TrafficLightGridEntry(
                country_code=code,
                country_name=COUNTRY_NAMES.get(code, code),
                tier=COUNTRY_TIERS.get(code, "em"),
                composite="green",
            ))

    return TrafficLightGridResponse(countries=entries)


# ── Endpoint 4: GET /monitoring/traffic-lights/{country_code} ──

@router.get("/monitoring/traffic-lights/{country_code}")
async def get_traffic_light_detail(country_code: str):
    """Get traffic light detail for a single country."""
    if not _valid_country(country_code):
        return {"error": "Invalid country code", "valid_codes": MONITORED_COUNTRIES}

    monitor = _get_monitor()
    ews = monitor.get_ews()
    tl = ews.get_traffic_light(country_code)

    if tl is None:
        monitor.update_country(country_code)
        tl = ews.get_traffic_light(country_code)

    if tl is None:
        return {"country_code": country_code, "composite": "green"}

    return {
        "country_code": country_code,
        "country_name": COUNTRY_NAMES.get(country_code, country_code),
        "timestamp": tl.timestamp,
        "composite": tl.composite_light,
        "credit_gap": tl.credit_gap_light,
        "dsr": tl.dsr_light,
        "hpi_deviation": tl.hpi_light,
        "srisk_share": tl.srisk_light,
        "minsky": tl.minsky_light,
        "vix": tl.vix_light,
        "n_red": tl.n_red,
        "n_amber": tl.n_amber,
        "n_green": tl.n_green,
        "indicators": tl.indicators,
    }


# ── Endpoint 5: GET /monitoring/alerts ──

@router.get("/monitoring/alerts", response_model=AlertListResponse)
async def get_alerts(
    country_code: str | None = Query(None, pattern=r"^[A-Z]{2}$"),
    level: str | None = Query(None, pattern=r"^(info|warning|critical)$"),
    limit: int = Query(100, ge=1, le=500),
):
    """Get filtered alert feed (newest first)."""
    monitor = _get_monitor()
    ews = monitor.get_ews()
    alerts = ews.get_alerts(country_code=country_code, level=level, limit=limit)

    return AlertListResponse(
        alerts=[
            AlertResponse(
                alert_id=a.alert_id,
                timestamp=a.timestamp,
                country_code=a.country_code,
                level=a.level,
                indicator=a.indicator,
                message=a.message,
                previous_light=a.previous_light,
                current_light=a.current_light,
                value=a.value,
            )
            for a in alerts
        ],
        total=len(alerts),
    )


# ── Endpoint 6: GET /monitoring/forward/{country_code} ──

@router.get("/monitoring/forward/{country_code}", response_model=ForwardProjectionResponse)
async def get_forward_projection(
    country_code: str,
    horizon: int = Query(20, ge=4, le=80),
):
    """Get forward projection percentile bands for a country."""
    if not _valid_country(country_code):
        return ForwardProjectionResponse(
            country_code=country_code, horizon_quarters=horizon, metrics={}
        )

    monitor = _get_monitor()
    state = monitor.get_state(country_code)

    if state is None or not state.forward_projection:
        state = monitor.update_country(country_code)

    fwd = state.forward_projection if state else {}

    return ForwardProjectionResponse(
        country_code=country_code,
        horizon_quarters=fwd.get("horizon_quarters", horizon),
        metrics=fwd.get("metrics", {}),
    )


# ── Endpoint 7: GET /monitoring/pattern-match/{country_code} ──

@router.get("/monitoring/pattern-match/{country_code}")
async def get_pattern_match(country_code: str):
    """Get historical pattern matches for a country."""
    if not _valid_country(country_code):
        return {"country_code": country_code, "matches": []}

    monitor = _get_monitor()
    state = monitor.get_state(country_code)

    if state is None:
        state = monitor.update_country(country_code)

    return {
        "country_code": country_code,
        "matches": state.pattern_matches if state else [],
    }


# ── Endpoint 8: GET /monitoring/ingestion/status ──

@router.get("/monitoring/ingestion/status", response_model=IngestionStatusResponse)
async def get_ingestion_status():
    """Get data ingestion status per source."""
    scheduler = _get_scheduler()
    status = scheduler.get_status()

    sources = {}
    for source, info in status.get("sources", {}).items():
        sources[source] = IngestionSourceStatus(**info)

    return IngestionStatusResponse(
        running=status.get("running", False),
        sources=sources,
        total_log_entries=status.get("total_log_entries", 0),
    )


# ── Endpoint 9: POST /monitoring/ingestion/trigger ──

@router.post("/monitoring/ingestion/trigger", response_model=IngestionTriggerResponse)
async def trigger_ingestion(
    source: str | None = Query(None, pattern=r"^(fred|yahoo|bis|ecb|imf)$"),
):
    """Manually trigger a one-time data fetch."""
    scheduler = _get_scheduler()
    entries = scheduler.run_once(source=source)

    # After fetching, refresh monitoring state
    monitor = _get_monitor()
    monitor.update_all()

    return IngestionTriggerResponse(
        triggered=True,
        sources_fetched=len(entries),
        results=[
            {
                "source": e.source,
                "success": e.success,
                "series_fetched": e.series_fetched,
                "duration_seconds": e.duration_seconds,
            }
            for e in entries
        ],
    )


# ── Endpoint 10: GET /monitoring/stream — SSE ──

@router.get("/monitoring/stream")
async def monitoring_stream(
    interval: int = Query(30, ge=5, le=300),
    country_code: str | None = Query(None, pattern=r"^[A-Z]{2}$"),
    max_events: int = Query(0, ge=0, le=1000),
):
    """Server-Sent Events stream for real-time monitoring updates.

    Pushes JSON events at configurable intervals (default 30s).
    Filter by country_code to receive only that country's updates.
    Set max_events > 0 to limit the stream (useful for testing).
    """

    async def event_generator():
        monitor = _get_monitor()
        count = 0

        while True:
            try:
                if country_code and _valid_country(country_code):
                    state = monitor.get_state(country_code)
                    if state:
                        payload = {
                            "type": "country_update",
                            "country_code": state.country_code,
                            "composite_light": state.traffic_light.get("composite", "green"),
                            "n_red": state.traffic_light.get("n_red", 0),
                            "n_amber": state.traffic_light.get("n_amber", 0),
                            "timestamp": state.timestamp,
                        }
                    else:
                        payload = {"type": "no_data", "country_code": country_code}
                else:
                    states = monitor.get_all_states()
                    summary = {
                        "type": "overview",
                        "total": len(states),
                        "red": sum(1 for s in states.values()
                                   if s.traffic_light.get("composite") == "red"),
                        "amber": sum(1 for s in states.values()
                                     if s.traffic_light.get("composite") == "amber"),
                        "green": sum(1 for s in states.values()
                                     if s.traffic_light.get("composite") == "green"),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    payload = summary

                # SSE format: data: {json}\n\n
                yield f"data: {json.dumps(payload)}\n\n"

                count += 1
                if max_events > 0 and count >= max_events:
                    return

            except Exception:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Internal monitoring error'})}\n\n"

            await asyncio.sleep(interval)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
