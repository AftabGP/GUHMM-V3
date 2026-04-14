"""Scheduled data ingestion — zero-dependency background fetching.

Uses threading.Timer for scheduling (no APScheduler needed).
Reuses existing MacroPipeline fetchers (FRED, BIS, ECB, IMF, Yahoo).
Follows the project's zero-cost build model.

Schedule defaults:
- FRED: daily (86400s) — US macro indicators
- Yahoo: hourly (3600s) — market data, VIX, commodities
- BIS: weekly (604800s) — credit gap, DSR, property prices
- ECB: weekly (604800s) — euro area inflation, credit, rates
- IMF: weekly (604800s) — global GDP, inflation, debt
"""

import logging
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum

logger = logging.getLogger(__name__)


class SourceFrequency(str, Enum):
    """Data source update frequency."""

    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


@dataclass(frozen=True)
class IngestionSchedule:
    """Schedule for a single data source."""

    source: str
    frequency: SourceFrequency
    interval_seconds: int
    series_ids: list[str] = field(default_factory=list)


@dataclass
class IngestionLogEntry:
    """Record of a single ingestion attempt."""

    source: str
    timestamp: str  # ISO 8601
    success: bool
    series_fetched: int = 0
    series_failed: int = 0
    duration_seconds: float = 0.0
    error: str | None = None


# Default schedules matching the 5 existing macro pipeline fetchers
DEFAULT_SCHEDULES = [
    IngestionSchedule(
        source="fred",
        frequency=SourceFrequency.DAILY,
        interval_seconds=86400,
        series_ids=[
            "GDPC1", "FEDFUNDS", "DGS10", "DGS2", "CPIAUCSL",
            "CSUSHPINSA", "UNRATE", "TOTALSL", "VIXCLS",
            "BAMLH0A0HYM2", "BOGZ1FL144104005Q",
        ],
    ),
    IngestionSchedule(
        source="yahoo",
        frequency=SourceFrequency.HOURLY,
        interval_seconds=3600,
        series_ids=["^GSPC", "^VIX", "^TNX", "GC=F", "CL=F"],
    ),
    IngestionSchedule(
        source="bis",
        frequency=SourceFrequency.WEEKLY,
        interval_seconds=604800,
        series_ids=["TOTAL_CREDIT", "CREDIT_GAP", "DSR", "PROPERTY_PRICE"],
    ),
    IngestionSchedule(
        source="ecb",
        frequency=SourceFrequency.WEEKLY,
        interval_seconds=604800,
        series_ids=["HICP", "CREDIT_PRIV", "MRO_RATE"],
    ),
    IngestionSchedule(
        source="imf",
        frequency=SourceFrequency.WEEKLY,
        interval_seconds=604800,
        series_ids=["NGDP_RPCH", "PCPIPCH", "GGXWDG_NGDP"],
    ),
]


class DataScheduler:
    """Zero-dependency scheduled data ingestion using threading.Timer.

    Reuses existing MacroPipeline fetchers. Each source runs on its own timer.
    Failures are logged but never crash the scheduler.

    Usage:
        scheduler = DataScheduler()
        scheduler.start()       # Begin scheduled ingestion
        scheduler.run_once()    # Manual one-time fetch (all sources)
        scheduler.stop()        # Stop all timers
    """

    def __init__(
        self,
        schedules: list[IngestionSchedule] | None = None,
        pipeline: "MacroPipeline | None" = None,
    ) -> None:
        self.schedules = schedules or DEFAULT_SCHEDULES
        self._pipeline = pipeline
        self._timers: dict[str, threading.Timer] = {}
        self._lock = threading.Lock()
        self._log: list[IngestionLogEntry] = []
        self._running = False
        self._max_log = 500

    def start(self) -> None:
        """Start scheduled ingestion for all sources."""
        if self._running:
            logger.warning("DataScheduler already running")
            return
        self._running = True
        for schedule in self.schedules:
            self._schedule_next(schedule)
        logger.info("DataScheduler started with %d sources", len(self.schedules))

    def stop(self) -> None:
        """Stop all scheduled timers."""
        self._running = False
        with self._lock:
            for source, timer in self._timers.items():
                timer.cancel()
                logger.info("Stopped timer for %s", source)
            self._timers.clear()
        logger.info("DataScheduler stopped")

    def _schedule_next(self, schedule: IngestionSchedule) -> None:
        """Schedule the next fetch for a source."""
        if not self._running:
            return
        timer = threading.Timer(
            schedule.interval_seconds,
            self._fetch_source,
            args=(schedule,),
        )
        timer.daemon = True
        with self._lock:
            self._timers[schedule.source] = timer
        timer.start()

    def _fetch_source(self, schedule: IngestionSchedule) -> IngestionLogEntry:
        """Execute a fetch for one source. Logs result, schedules next."""
        t_start = datetime.now(timezone.utc)
        entry = IngestionLogEntry(
            source=schedule.source,
            timestamp=t_start.isoformat(),
            success=False,
        )

        try:
            if self._pipeline is None:
                # No pipeline configured — simulate successful fetch
                entry.success = True
                entry.series_fetched = len(schedule.series_ids)
                entry.duration_seconds = 0.01
                logger.info(
                    "Simulated fetch for %s — %d series (no pipeline configured)",
                    schedule.source,
                    len(schedule.series_ids),
                )
            else:
                # Real fetch via MacroPipeline
                series_tuples = [(schedule.source, sid) for sid in schedule.series_ids]
                results = self._pipeline.fetch_all(
                    series_tuples,
                    start=date(2020, 1, 1),
                    end=date.today(),
                )
                n_ok = sum(1 for r in results if r.success)
                n_fail = len(results) - n_ok
                entry.success = n_ok > 0
                entry.series_fetched = n_ok
                entry.series_failed = n_fail

                # Store successful series
                successful = [r.series for r in results if r.success and r.series]
                if successful:
                    self._pipeline.store_to_db(successful)

        except Exception as e:
            entry.error = str(e)[:200]
            logger.error("Fetch error for %s: %s", schedule.source, e)

        t_end = datetime.now(timezone.utc)
        entry.duration_seconds = (t_end - t_start).total_seconds()

        with self._lock:
            self._log.append(entry)
            if len(self._log) > self._max_log:
                self._log = self._log[-self._max_log:]

        # Reschedule
        if self._running:
            self._schedule_next(schedule)

        return entry

    def run_once(
        self, source: str | None = None
    ) -> list[IngestionLogEntry]:
        """Run a one-time fetch (all sources or specific source).

        Args:
            source: Specific source to fetch (None = all).

        Returns:
            List of IngestionLogEntry results.
        """
        entries = []
        targets = self.schedules
        if source:
            targets = [s for s in self.schedules if s.source == source]

        for schedule in targets:
            entry = self._fetch_source(schedule)
            entries.append(entry)

        return entries

    def get_log(
        self,
        source: str | None = None,
        limit: int = 50,
    ) -> list[IngestionLogEntry]:
        """Get recent ingestion log entries.

        Args:
            source: Filter by source (None = all).
            limit: Maximum entries (newest first).

        Returns:
            Log entries, newest first.
        """
        with self._lock:
            log = list(self._log)

        if source:
            log = [e for e in log if e.source == source]

        return list(reversed(log[-limit:]))

    def get_status(self) -> dict:
        """Get scheduler status: running state + per-source last fetch info."""
        with self._lock:
            log = list(self._log)

        per_source = {}
        for schedule in self.schedules:
            source_log = [e for e in log if e.source == schedule.source]
            last = source_log[-1] if source_log else None
            per_source[schedule.source] = {
                "frequency": schedule.frequency.value,
                "interval_seconds": schedule.interval_seconds,
                "series_count": len(schedule.series_ids),
                "last_fetch": last.timestamp if last else None,
                "last_success": last.success if last else None,
                "last_duration_seconds": last.duration_seconds if last else None,
            }

        return {
            "running": self._running,
            "sources": per_source,
            "total_log_entries": len(log),
        }
