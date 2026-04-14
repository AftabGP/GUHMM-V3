"""BIS (Bank for International Settlements) fetcher — Sprint 30.

Uses sdmx1 package for SDMX REST API. No API key required.
Key series: credit-to-GDP gaps, property prices, debt service ratios.
"""

from datetime import date

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata

# BIS series for GUHMM calibration
BIS_SERIES = {
    "CREDIT_GAP": {"unit": "pct", "freq": "quarterly", "desc": "Credit-to-GDP gap"},
    "PROPERTY_PRICE": {"unit": "index", "freq": "quarterly", "desc": "Residential property price index"},
    "DSR": {"unit": "pct", "freq": "quarterly", "desc": "Debt service ratio"},
    "CREDIT_GDP": {"unit": "pct", "freq": "quarterly", "desc": "Credit to GDP ratio"},
}

# BIS SDMX dataflow mappings
_BIS_DATAFLOWS = {
    "CREDIT_GAP": "BIS:WS_CREDIT_GAP(1.0)",
    "PROPERTY_PRICE": "BIS:WS_SPP(1.0)",
    "DSR": "BIS:WS_DSR(1.0)",
    "CREDIT_GDP": "BIS:WS_TOTAL_CREDIT(1.0)",
}


class BISFetcher(BaseFetcher):
    """Fetch financial stability data from BIS SDMX API."""

    source = "bis"

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        try:
            import sdmx

            client = sdmx.Client("BIS")
            dataflow = _BIS_DATAFLOWS.get(series_id)
            if dataflow is None:
                return FetchResult(success=False, error=f"Unknown BIS series: {series_id}")

            # Query BIS SDMX API
            key = {"REF_AREA": country or "US"}
            params = {
                "startPeriod": start.isoformat(),
                "endPeriod": end.isoformat(),
            }
            resp = client.data(dataflow, key=key, params=params)
            df = sdmx.to_pandas(resp.data[0])

            if df.empty:
                return FetchResult(success=False, error=f"No data for BIS:{series_id}")

            # Flatten multi-index if needed
            if hasattr(df, "droplevel"):
                df = df.droplevel(list(range(df.index.nlevels - 1)))

            info = BIS_SERIES.get(series_id, {})
            metadata = SeriesMetadata(
                series_id=f"BIS:{series_id}",
                source="bis",
                country=country or "US",
                unit=info.get("unit"),
                frequency=info.get("freq", "quarterly"),
                description=info.get("desc"),
            )
            series = MacroSeries(
                metadata=metadata,
                dates=[d.date() if hasattr(d, "date") else d for d in df.index],
                values=[float(v) for v in df.values],
            )
            return FetchResult(success=True, series=series)
        except Exception as e:
            return FetchResult(success=False, error=str(e))

    def available_series(self) -> list[str]:
        return list(BIS_SERIES.keys())
