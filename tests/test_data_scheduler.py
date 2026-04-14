"""Tests for data scheduler — Sprint 38.

Tests scheduled ingestion, run_once, status reporting, graceful degradation.
"""

import pytest

from guhmm.pipeline.data_scheduler import (
    DEFAULT_SCHEDULES,
    DataScheduler,
    IngestionLogEntry,
    IngestionSchedule,
    SourceFrequency,
)


@pytest.fixture
def scheduler():
    return DataScheduler()


class TestDataScheduler:
    """Test scheduled data ingestion."""

    def test_default_schedules(self):
        assert len(DEFAULT_SCHEDULES) == 5
        sources = [s.source for s in DEFAULT_SCHEDULES]
        assert "fred" in sources
        assert "yahoo" in sources
        assert "bis" in sources
        assert "ecb" in sources
        assert "imf" in sources

    def test_run_once_all_sources(self, scheduler):
        # No pipeline configured → simulated fetch
        entries = scheduler.run_once()
        assert len(entries) == 5
        for entry in entries:
            assert entry.success is True
            assert entry.series_fetched > 0

    def test_run_once_single_source(self, scheduler):
        entries = scheduler.run_once(source="fred")
        assert len(entries) == 1
        assert entries[0].source == "fred"
        assert entries[0].success is True

    def test_status_reporting(self, scheduler):
        scheduler.run_once()
        status = scheduler.get_status()
        assert status["running"] is False
        assert len(status["sources"]) == 5
        assert status["sources"]["fred"]["last_success"] is True

    def test_log_entries(self, scheduler):
        scheduler.run_once()
        log = scheduler.get_log()
        assert len(log) == 5  # one per source
        assert all(isinstance(e, IngestionLogEntry) for e in log)

    def test_start_stop(self, scheduler):
        scheduler.start()
        assert scheduler._running is True
        scheduler.stop()
        assert scheduler._running is False
