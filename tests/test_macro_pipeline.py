"""Tests for macro data pipeline — Sprint 30.

Tests cover models, fetcher interface, pipeline orchestration, and DB write.
Fetcher tests use mocks (no external API calls in CI).
"""

from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata
from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.fred_fetcher import FREDFetcher, FRED_SERIES
from guhmm.macro.bis_fetcher import BISFetcher, BIS_SERIES
from guhmm.macro.ecb_fetcher import ECBFetcher, ECB_SERIES
from guhmm.macro.imf_fetcher import IMFFetcher, IMF_SERIES
from guhmm.macro.yahoo_fetcher import YahooFetcher, YAHOO_SERIES
from guhmm.macro.pipeline import MacroPipeline


class TestModels:
    """T-PY01: Pydantic models for macro data."""

    def test_series_metadata_creation(self) -> None:
        meta = SeriesMetadata(
            series_id="FRED:GDPC1",
            source="fred",
            country="US",
            unit="usd_bn",
        )
        assert meta.series_id == "FRED:GDPC1"
        assert meta.source == "fred"
        assert meta.frequency == "quarterly"

    def test_macro_series_to_records(self) -> None:
        meta = SeriesMetadata(series_id="FRED:GDPC1", source="fred", country="US")
        series = MacroSeries(
            metadata=meta,
            dates=[date(2020, 1, 1), date(2020, 4, 1)],
            values=[20000.0, 19500.0],
        )
        records = series.to_records()
        assert len(records) == 2
        assert records[0]["series_id"] == "FRED:GDPC1"
        assert records[0]["value"] == 20000.0
        assert records[1]["date"] == date(2020, 4, 1)

    def test_fetch_result_success(self) -> None:
        meta = SeriesMetadata(series_id="TEST:X", source="test")
        series = MacroSeries(metadata=meta, dates=[date(2020, 1, 1)], values=[1.0])
        result = FetchResult(success=True, series=series)
        assert result.success
        assert result.series is not None
        assert result.error is None

    def test_fetch_result_failure(self) -> None:
        result = FetchResult(success=False, error="API key missing")
        assert not result.success
        assert result.series is None
        assert "API key" in result.error


class TestFetcherCatalogs:
    """T-PY02: Fetcher series catalogs are populated."""

    def test_fred_catalog(self) -> None:
        fetcher = FREDFetcher()
        assert len(fetcher.available_series()) >= 10
        assert "GDPC1" in fetcher.available_series()
        assert "DGS10" in fetcher.available_series()

    def test_bis_catalog(self) -> None:
        fetcher = BISFetcher()
        assert len(fetcher.available_series()) >= 3
        assert "CREDIT_GAP" in fetcher.available_series()

    def test_ecb_catalog(self) -> None:
        fetcher = ECBFetcher()
        assert len(fetcher.available_series()) >= 4
        assert "MRO_RATE" in fetcher.available_series()

    def test_imf_catalog(self) -> None:
        fetcher = IMFFetcher()
        assert len(fetcher.available_series()) >= 3
        assert "NGDP_R" in fetcher.available_series()

    def test_yahoo_catalog(self) -> None:
        fetcher = YahooFetcher()
        assert len(fetcher.available_series()) >= 5
        assert "^VIX" in fetcher.available_series()


class TestFREDFetcher:
    """T-PY03: FRED fetcher — graceful without API key."""

    def test_fred_no_api_key(self) -> None:
        """Without FRED_API_KEY, fetch should return error gracefully."""
        fetcher = FREDFetcher()
        fetcher._api_key = None
        result = fetcher.fetch_series("GDPC1", date(2020, 1, 1), date(2020, 12, 31))
        assert not result.success
        assert result.error is not None


class TestPipeline:
    """T-PY04: Pipeline orchestration."""

    def test_pipeline_no_fetchers(self) -> None:
        pipeline = MacroPipeline()
        results = pipeline.fetch_all(
            [("fred", "GDPC1")],
            start=date(2020, 1, 1),
            end=date(2020, 12, 31),
        )
        assert len(results) == 1
        assert not results[0].success
        assert "No fetcher" in results[0].error

    def test_pipeline_with_mock_fetcher(self) -> None:
        """Test pipeline with a mock fetcher returning synthetic data."""

        class MockFetcher(BaseFetcher):
            source = "mock"

            def fetch_series(self, series_id, start, end, country=None):
                meta = SeriesMetadata(series_id=f"MOCK:{series_id}", source="mock")
                series = MacroSeries(
                    metadata=meta,
                    dates=[date(2020, 1, 1), date(2020, 4, 1), date(2020, 7, 1)],
                    values=[100.0, 95.0, 98.0],
                )
                return FetchResult(success=True, series=series)

            def available_series(self):
                return ["GDP", "CPI"]

        pipeline = MacroPipeline(fetchers=[MockFetcher()])
        results = pipeline.fetch_all(
            [("mock", "GDP"), ("mock", "CPI")],
            start=date(2020, 1, 1),
            end=date(2020, 12, 31),
        )
        assert len(results) == 2
        assert all(r.success for r in results)
        assert len(pipeline.get_successful_series()) == 2

    def test_pipeline_store_no_db(self) -> None:
        """Without db_url, store should return 0 gracefully."""
        pipeline = MacroPipeline(db_url=None)
        meta = SeriesMetadata(series_id="TEST:X", source="test")
        series = MacroSeries(metadata=meta, dates=[date(2020, 1, 1)], values=[1.0])
        count = pipeline.store_to_db([series])
        assert count == 0


class TestDBWrite:
    """T-PY05: DB write with mock psycopg2."""

    @patch("guhmm.macro.pipeline.psycopg2")
    def test_store_to_db_parameterized(self, mock_psycopg2: MagicMock) -> None:
        """Verify parameterized query format (no string interpolation)."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = lambda s: mock_cursor
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_psycopg2.connect.return_value = mock_conn

        pipeline = MacroPipeline(db_url="postgresql://localhost/test")
        meta = SeriesMetadata(series_id="FRED:GDPC1", source="fred", country="US")
        series = MacroSeries(
            metadata=meta,
            dates=[date(2020, 1, 1)],
            values=[20000.0],
        )
        count = pipeline.store_to_db([series])

        assert count == 1
        # Verify execute was called with %s placeholders (parameterized)
        call_args = mock_cursor.execute.call_args
        query = call_args[0][0]
        assert "%s" in query
        # Verify no f-string or .format patterns
        assert "{" not in query
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()
