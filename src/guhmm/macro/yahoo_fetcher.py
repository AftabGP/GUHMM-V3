"""Yahoo Finance fetcher — Sprint 30.

Uses yfinance package. No API key required.
Key series: VIX, S&P 500, FX rates, commodities.
"""

from datetime import date

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata

YAHOO_SERIES = {
    "^VIX": {"unit": "index", "freq": "daily", "desc": "CBOE VIX"},
    "^GSPC": {"unit": "index", "freq": "daily", "desc": "S&P 500"},
    "EURUSD=X": {"unit": "fx_rate", "freq": "daily", "desc": "EUR/USD"},
    "GBPUSD=X": {"unit": "fx_rate", "freq": "daily", "desc": "GBP/USD"},
    "USDJPY=X": {"unit": "fx_rate", "freq": "daily", "desc": "USD/JPY"},
    "CL=F": {"unit": "usd_bbl", "freq": "daily", "desc": "WTI Crude Oil"},
    "GC=F": {"unit": "usd_oz", "freq": "daily", "desc": "Gold"},
}


class YahooFetcher(BaseFetcher):
    """Fetch market data from Yahoo Finance."""

    source = "yahoo"

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        try:
            import yfinance as yf

            ticker = yf.Ticker(series_id)
            hist = ticker.history(
                start=start.isoformat(),
                end=end.isoformat(),
            )
            if hist.empty:
                return FetchResult(success=False, error=f"No data for Yahoo:{series_id}")

            close = hist["Close"].dropna()

            info = YAHOO_SERIES.get(series_id, {})
            metadata = SeriesMetadata(
                series_id=f"YAHOO:{series_id}",
                source="yahoo",
                country=country,
                unit=info.get("unit"),
                frequency=info.get("freq", "daily"),
                description=info.get("desc", series_id),
            )
            series = MacroSeries(
                metadata=metadata,
                dates=[d.date() for d in close.index],
                values=[float(v) for v in close.values],
            )
            return FetchResult(success=True, series=series)
        except Exception as e:
            return FetchResult(success=False, error=str(e))

    def available_series(self) -> list[str]:
        return list(YAHOO_SERIES.keys())
