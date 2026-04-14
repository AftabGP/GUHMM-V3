"""FRED (Federal Reserve Economic Data) fetcher — Sprint 30.

Requires: fredapi package + FRED API key in FRED_API_KEY env var.
Free registration at https://fred.stlouisfed.org/docs/api/api_key.html
"""

import os
from datetime import date

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata

# Key FRED series for GUHMM calibration
FRED_SERIES = {
    "GDPC1": {"unit": "usd_bn", "freq": "quarterly", "desc": "Real GDP"},
    "FEDFUNDS": {"unit": "pct", "freq": "monthly", "desc": "Fed Funds Rate"},
    "DGS10": {"unit": "pct", "freq": "daily", "desc": "10-Year Treasury Yield"},
    "DGS2": {"unit": "pct", "freq": "daily", "desc": "2-Year Treasury Yield"},
    "CPIAUCSL": {"unit": "index", "freq": "monthly", "desc": "CPI All Urban"},
    "CSUSHPINSA": {"unit": "index", "freq": "monthly", "desc": "Case-Shiller HPI"},
    "UNRATE": {"unit": "pct", "freq": "monthly", "desc": "Unemployment Rate"},
    "TOTALSL": {"unit": "usd_bn", "freq": "quarterly", "desc": "Total Consumer Credit"},
    "BOGZ1FL144104005Q": {"unit": "usd_bn", "freq": "quarterly", "desc": "Total Mortgage Debt"},
    "BAMLH0A0HYM2": {"unit": "pct", "freq": "daily", "desc": "HY OAS Spread"},
    "VIXCLS": {"unit": "index", "freq": "daily", "desc": "VIX Close"},
}


class FREDFetcher(BaseFetcher):
    """Fetch macro data from FRED API.

    Requires FRED_API_KEY environment variable.
    """

    source = "fred"

    def __init__(self) -> None:
        self._api_key = os.environ.get("FRED_API_KEY")

    def _get_fred(self):  # noqa: ANN202
        """Lazy import and init of fredapi."""
        if self._api_key is None:
            raise RuntimeError("FRED_API_KEY not set")
        from fredapi import Fred

        return Fred(api_key=self._api_key)

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        try:
            fred = self._get_fred()
            data = fred.get_series(
                series_id,
                observation_start=start.isoformat(),
                observation_end=end.isoformat(),
            )
            # Drop NaN values
            data = data.dropna()
            if data.empty:
                return FetchResult(success=False, error=f"No data for {series_id}")

            info = FRED_SERIES.get(series_id, {})
            metadata = SeriesMetadata(
                series_id=f"FRED:{series_id}",
                source="fred",
                country=country or "US",
                unit=info.get("unit"),
                frequency=info.get("freq", "quarterly"),
                description=info.get("desc"),
            )
            series = MacroSeries(
                metadata=metadata,
                dates=[d.date() for d in data.index],
                values=[float(v) for v in data.values],
            )
            return FetchResult(success=True, series=series)
        except Exception as e:
            return FetchResult(success=False, error=str(e))

    def available_series(self) -> list[str]:
        return list(FRED_SERIES.keys())
