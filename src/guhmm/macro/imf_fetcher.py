"""IMF (International Monetary Fund) IFS fetcher — Sprint 30.

Uses IMF JSON REST API. No API key required.
Key series: GDP by country, trade balance, debt/GDP.
"""

from datetime import date

import requests

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries, SeriesMetadata

IMF_BASE_URL = "http://dataservices.imf.org/REST/SDMX_JSON.svc"

IMF_SERIES = {
    "NGDP_R": {"unit": "lcu_bn", "freq": "annual", "desc": "Real GDP (national currency)"},
    "PCPIPCH": {"unit": "pct", "freq": "annual", "desc": "CPI inflation rate"},
    "GGXWDG_NGDP": {"unit": "pct", "freq": "annual", "desc": "Gross govt debt / GDP"},
    "BCA_NGDPD": {"unit": "pct", "freq": "annual", "desc": "Current account / GDP"},
}

# IMF IFS indicator codes
_IMF_INDICATORS = {
    "NGDP_R": "NGDP_R",
    "PCPIPCH": "PCPI_PC_CP_A_PT",
    "GGXWDG_NGDP": "GGXWDG_NGDP",
    "BCA_NGDPD": "BCA_NGDPD",
}


class IMFFetcher(BaseFetcher):
    """Fetch macro data from IMF IFS/WEO REST API."""

    source = "imf"

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        try:
            indicator = _IMF_INDICATORS.get(series_id)
            if indicator is None:
                return FetchResult(success=False, error=f"Unknown IMF series: {series_id}")

            iso2 = country or "US"
            url = (
                f"{IMF_BASE_URL}/CompactData/IFS/"
                f"A.{iso2}.{indicator}"
                f"?startPeriod={start.year}&endPeriod={end.year}"
            )
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            data = resp.json()

            # Navigate IMF JSON structure
            dataset = data.get("CompactData", {}).get("DataSet", {})
            series_data = dataset.get("Series", {})
            obs = series_data.get("Obs", [])
            if isinstance(obs, dict):
                obs = [obs]
            if not obs:
                return FetchResult(success=False, error=f"No data for IMF:{series_id}")

            dates_list = []
            values_list = []
            for o in obs:
                period = o.get("@TIME_PERIOD", "")
                value = o.get("@OBS_VALUE")
                if period and value is not None:
                    try:
                        dates_list.append(date(int(period), 1, 1))
                        values_list.append(float(value))
                    except (ValueError, TypeError):
                        continue

            if not dates_list:
                return FetchResult(success=False, error=f"No parseable data for IMF:{series_id}")

            info = IMF_SERIES.get(series_id, {})
            metadata = SeriesMetadata(
                series_id=f"IMF:{series_id}",
                source="imf",
                country=iso2,
                unit=info.get("unit"),
                frequency=info.get("freq", "annual"),
                description=info.get("desc"),
            )
            series = MacroSeries(
                metadata=metadata,
                dates=dates_list,
                values=values_list,
            )
            return FetchResult(success=True, series=series)
        except Exception as e:
            return FetchResult(success=False, error=str(e))

    def available_series(self) -> list[str]:
        return list(IMF_SERIES.keys())
