"""ECB (European Central Bank) Statistical Data Warehouse fetcher — Sprint 30.

Uses SDMX REST API via sdmx1 package. No API key required.
Key series: policy rates, sovereign yields, credit aggregates.
"""

from datetime import date

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata

ECB_SERIES = {
    "MRO_RATE": {"unit": "pct", "freq": "daily", "desc": "Main refinancing operations rate"},
    "EONIA": {"unit": "pct", "freq": "daily", "desc": "Euro overnight index average"},
    "HICP": {"unit": "index", "freq": "monthly", "desc": "Harmonised CPI"},
    "M3": {"unit": "eur_bn", "freq": "monthly", "desc": "Monetary aggregate M3"},
    "CREDIT_PRIV": {"unit": "eur_bn", "freq": "monthly", "desc": "Credit to private sector"},
}

# ECB SDMX series keys
_ECB_KEYS = {
    "MRO_RATE": "FM/B.U2.EUR.4F.KR.MRR_FR.LEV",
    "EONIA": "FM/B.U2.EUR.4F.KR.EONIA.CON",
    "HICP": "ICP/M.U2.N.000000.4.ANR",
    "M3": "BSI/M.U2.Y.V.M30.A.1.U2.2300.Z01.E",
    "CREDIT_PRIV": "BSI/M.U2.Y.U.A20.A.1.U2.2250.Z01.E",
}


class ECBFetcher(BaseFetcher):
    """Fetch monetary and financial data from ECB SDW."""

    source = "ecb"

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        try:
            import sdmx

            client = sdmx.Client("ECB")
            key = _ECB_KEYS.get(series_id)
            if key is None:
                return FetchResult(success=False, error=f"Unknown ECB series: {series_id}")

            # Parse dataflow and key from combined string
            parts = key.split("/", 1)
            dataflow = parts[0]
            series_key = parts[1] if len(parts) > 1 else ""

            params = {
                "startPeriod": start.isoformat(),
                "endPeriod": end.isoformat(),
            }
            resp = client.data(dataflow, key=series_key, params=params)
            df = sdmx.to_pandas(resp.data[0])

            if df.empty:
                return FetchResult(success=False, error=f"No data for ECB:{series_id}")

            info = ECB_SERIES.get(series_id, {})
            metadata = SeriesMetadata(
                series_id=f"ECB:{series_id}",
                source="ecb",
                country=country or "EU",
                unit=info.get("unit"),
                frequency=info.get("freq", "monthly"),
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
        return list(ECB_SERIES.keys())
