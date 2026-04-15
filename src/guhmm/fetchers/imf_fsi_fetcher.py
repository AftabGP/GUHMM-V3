"""IMF Financial Soundness Indicators fetcher via SDMX JSON API — Sprint 52.

Retrieves country-level banking system aggregates for cross-validating
institution-level G-SIB data. If GUHMM's G-SIB CET1 ratios aggregate
consistently with FSI country figures, that increases confidence in the
extraction pipeline.

Key indicators: regulatory capital/RWA, NPL ratio, ROA, ROE, liquidity.

NOT a primary calibration source — used as directional sanity check.
Country-level aggregates mask institution-level heterogeneity
(Danielsson et al. 2022, Aldasoro et al. 2023).

References:
  - Navajas & Thegeya (2013): FSI compilation methodology
  - Kinda, Lenain & Rescu (2018): FSI for bank resilience
  - Nyman, Kapadia & Sheridan (2021): FSI-based early warning models
  - Aldasoro, Gambacorta et al. (2023): FSI masks institution heterogeneity
  - Danielsson, Macrae et al. (2022): aggregate indicators mask tail risk
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

_PARSER_VERSION = "imf-fsi-sdmx-1.0"

_DEFAULT_CACHE_DIR = Path("data/imf_cache")

# IMF SDMX JSON API endpoint
_IMF_API_BASE = "http://dataservices.imf.org/REST/SDMX_JSON.svc"

# Rate limit: 10 req/5sec
_REQUEST_DELAY = 0.6

# Core FSI indicators for cross-validation
FSI_INDICATORS: dict[str, dict[str, str]] = {
    "FSKR_PT": {
        "name": "Regulatory capital to risk-weighted assets",
        "unit": "pct",
        "cross_validate": "cet1_ratio",
    },
    "FSANL_PT": {
        "name": "Non-performing loans to total gross loans",
        "unit": "pct",
        "cross_validate": "npl_ratio",
    },
    "FSERA_PT": {
        "name": "Return on assets",
        "unit": "pct",
        "cross_validate": "roa",
    },
    "FSERE_PT": {
        "name": "Return on equity",
        "unit": "pct",
        "cross_validate": "roe",
    },
    "FSLAL_PT": {
        "name": "Liquid assets to total assets",
        "unit": "pct",
        "cross_validate": "liquid_assets_ratio",
    },
    "FSLTSD_PT": {
        "name": "Liquid assets to short-term liabilities",
        "unit": "pct",
        "cross_validate": "liquidity_ratio",
    },
}

# IMF uses ISO2 country codes (same as GUHMM)
GUHMM_IMF_COUNTRIES: dict[str, str] = {
    "US": "US", "GB": "GB", "DE": "DE", "FR": "FR",
    "JP": "JP", "CA": "CA", "CH": "CH", "CN": "CN",
    "IN": "IN", "BR": "BR", "RU": "RU", "MX": "MX",
    "KR": "KR", "AU": "AU", "IT": "IT", "ES": "ES",
    "NL": "NL", "SE": "SE", "SG": "SG", "ZA": "ZA",
}


@dataclass
class FSIObservation:
    """Single IMF FSI data point."""

    country: str  # ISO2
    indicator: str  # e.g. "FSKR_PT"
    indicator_name: str
    value: float
    period: str  # "2024-Q4" or "2024"
    unit: str  # "pct"


@dataclass
class FSICountryProfile:
    """All FSI indicators for one country at one point in time."""

    country: str
    reference_period: str
    observations: list[FSIObservation]

    def get_indicator(self, code: str) -> Optional[float]:
        """Get a specific indicator value."""
        for obs in self.observations:
            if obs.indicator == code:
                return obs.value
        return None

    @property
    def capital_adequacy(self) -> Optional[float]:
        return self.get_indicator("FSKR_PT")

    @property
    def npl_ratio(self) -> Optional[float]:
        return self.get_indicator("FSANL_PT")

    @property
    def roa(self) -> Optional[float]:
        return self.get_indicator("FSERA_PT")


class IMFFSIFetcher:
    """Fetch country-level Financial Soundness Indicators from IMF API.

    Used for cross-validating institution-level G-SIB data against
    country-level banking system aggregates.
    """

    source = "imf_fsi"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        # Cache: {cache_key: list[FSIObservation]}
        self._data_cache: dict[str, list[FSIObservation]] = {}

    def fetch_indicator(
        self,
        country_code: str,
        indicator_code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> list[FSIObservation]:
        """Fetch one indicator time series for one country.

        Args:
            country_code: ISO2 country code (e.g., "US").
            indicator_code: FSI indicator code (e.g., "FSKR_PT").
            start: Start date (optional).
            end: End date (optional).

        Returns:
            List of FSIObservation for the time series.
        """
        cache_key = f"{country_code}_{indicator_code}"

        # Check cache
        if cache_key in self._data_cache:
            return self._filter_by_date(self._data_cache[cache_key], start, end)

        # Check disk cache
        cache_file = self._cache_dir / f"fsi_{cache_key}.json"
        if cache_file.exists():
            try:
                data = self._load_cache_file(cache_file)
                self._data_cache[cache_key] = data
                return self._filter_by_date(data, start, end)
            except Exception:
                pass

        # Fetch from API
        data = self._query_api(country_code, indicator_code)
        if data:
            self._data_cache[cache_key] = data
            self._save_cache_file(cache_file, data)

        return self._filter_by_date(data, start, end)

    def fetch_country_profile(
        self,
        country_code: str,
        reference_period: Optional[str] = None,
    ) -> FSICountryProfile:
        """Fetch all core FSI indicators for one country.

        Args:
            country_code: ISO2 country code.
            reference_period: Target period (e.g., "2024-Q4"). If None, uses latest.

        Returns:
            FSICountryProfile with all available indicators.
        """
        observations: list[FSIObservation] = []
        for indicator_code in FSI_INDICATORS:
            data = self.fetch_indicator(country_code, indicator_code)
            if reference_period:
                matched = [o for o in data if o.period == reference_period]
                if matched:
                    observations.append(matched[-1])
                elif data:
                    # Take closest
                    observations.append(data[-1])
            elif data:
                observations.append(data[-1])

        period = reference_period or (
            observations[0].period if observations else "unknown"
        )
        return FSICountryProfile(
            country=country_code,
            reference_period=period,
            observations=observations,
        )

    def fetch_cross_country(
        self,
        indicator_code: str,
        reference_period: Optional[str] = None,
    ) -> list[FSIObservation]:
        """Fetch one indicator across all GUHMM countries.

        Args:
            indicator_code: FSI indicator code.
            reference_period: Target period (if None, uses latest per country).

        Returns:
            List with one FSIObservation per country (latest available).
        """
        results: list[FSIObservation] = []
        for country in GUHMM_IMF_COUNTRIES:
            data = self.fetch_indicator(country, indicator_code)
            if reference_period:
                matched = [o for o in data if o.period == reference_period]
                if matched:
                    results.append(matched[-1])
                elif data:
                    results.append(data[-1])
            elif data:
                results.append(data[-1])
        return results

    def load_data(
        self,
        observations: list[FSIObservation],
    ) -> None:
        """Load pre-built observations directly (for testing).

        Groups by country+indicator and caches.
        """
        grouped: dict[str, list[FSIObservation]] = {}
        for obs in observations:
            key = f"{obs.country}_{obs.indicator}"
            if key not in grouped:
                grouped[key] = []
            grouped[key].append(obs)

        self._data_cache.update(grouped)
        logger.info("Loaded IMF FSI data: %d observations", len(observations))

    def available_indicators(self) -> list[str]:
        """Return list of supported indicator codes."""
        return list(FSI_INDICATORS.keys())

    @staticmethod
    def _validate_country(code: str) -> bool:
        """Validate country code against whitelist (SSRF prevention)."""
        import re
        return bool(re.match(r"^[A-Z]{2}$", code))

    @staticmethod
    def _validate_indicator(code: str) -> bool:
        """Validate indicator code against whitelist (SSRF prevention)."""
        return code in FSI_INDICATORS

    def _query_api(
        self,
        country_code: str,
        indicator_code: str,
    ) -> list[FSIObservation]:
        """Query IMF SDMX JSON API for FSI data."""
        if not self._validate_country(country_code):
            logger.error("Invalid country code: %s", country_code)
            return []
        if not self._validate_indicator(indicator_code):
            logger.error("Invalid indicator code: %s", indicator_code)
            return []

        try:
            import requests
        except ImportError:
            logger.error("requests not installed")
            return []

        url = (
            f"{_IMF_API_BASE}/CompactData/FSI/"
            f"Q.{country_code}.{indicator_code}"
        )

        try:
            resp = requests.get(url, timeout=30)
            time.sleep(_REQUEST_DELAY)

            if resp.status_code != 200:
                logger.warning(
                    "IMF API returned %d for %s/%s",
                    resp.status_code, country_code, indicator_code,
                )
                return []

            return self._parse_json_response(
                resp.json(), country_code, indicator_code
            )

        except Exception as e:
            logger.warning(
                "IMF API request failed for %s/%s: %s",
                country_code, indicator_code, e,
            )
            return []

    def _parse_json_response(
        self,
        data: dict[str, Any],
        country_code: str,
        indicator_code: str,
    ) -> list[FSIObservation]:
        """Parse IMF SDMX JSON response into observations."""
        observations: list[FSIObservation] = []
        indicator_info = FSI_INDICATORS.get(indicator_code, {})
        indicator_name = indicator_info.get("name", indicator_code)
        unit = indicator_info.get("unit", "pct")

        try:
            # Navigate SDMX JSON structure
            dataset = data.get("CompactData", {}).get("DataSet", {})
            series = dataset.get("Series", {})

            # Series can be a dict (single) or list (multiple)
            if isinstance(series, dict):
                series_list = [series]
            elif isinstance(series, list):
                series_list = series
            else:
                return observations

            for s in series_list:
                obs = s.get("Obs", [])
                if isinstance(obs, dict):
                    obs = [obs]
                for o in obs:
                    period = o.get("@TIME_PERIOD", "")
                    value_str = o.get("@OBS_VALUE", "")
                    if not value_str:
                        continue
                    try:
                        value = float(value_str)
                    except (TypeError, ValueError):
                        continue

                    observations.append(FSIObservation(
                        country=country_code,
                        indicator=indicator_code,
                        indicator_name=indicator_name,
                        value=value,
                        period=period,
                        unit=unit,
                    ))

        except Exception as e:
            logger.debug("Failed to parse IMF response: %s", e)

        return observations

    def _filter_by_date(
        self,
        observations: list[FSIObservation],
        start: Optional[date],
        end: Optional[date],
    ) -> list[FSIObservation]:
        """Filter observations by date range."""
        if start is None and end is None:
            return observations

        filtered: list[FSIObservation] = []
        for obs in observations:
            # Parse period string to approximate date
            obs_date = self._period_to_date(obs.period)
            if obs_date is None:
                continue
            if start and obs_date < start:
                continue
            if end and obs_date > end:
                continue
            filtered.append(obs)

        return filtered

    @staticmethod
    def _period_to_date(period: str) -> Optional[date]:
        """Convert IMF period string to date.

        Formats: "2024-Q4", "2024", "2024-12", "2024-Q1"
        """
        try:
            if "-Q" in period:
                year_str, q_str = period.split("-Q")
                year, q = int(year_str), int(q_str)
                month_day = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
                m, d = month_day[q]
                return date(year, m, d)
            elif "-" in period:
                parts = period.split("-")
                return date(int(parts[0]), int(parts[1]), 28)
            else:
                return date(int(period), 12, 31)
        except (TypeError, ValueError):
            return None

    def _save_cache_file(
        self, path: Path, data: list[FSIObservation]
    ) -> None:
        """Save observations to JSON cache file."""
        try:
            records = [
                {
                    "country": o.country,
                    "indicator": o.indicator,
                    "indicator_name": o.indicator_name,
                    "value": o.value,
                    "period": o.period,
                    "unit": o.unit,
                }
                for o in data
            ]
            path.write_text(json.dumps(records, indent=2))
        except Exception as e:
            logger.debug("Cache save failed: %s", e)

    def _load_cache_file(self, path: Path) -> list[FSIObservation]:
        """Load observations from JSON cache file."""
        records = json.loads(path.read_text())
        if not isinstance(records, list):
            raise ValueError("FSI cache file is not a JSON array")
        result: list[FSIObservation] = []
        for r in records:
            if not isinstance(r, dict):
                continue
            # Validate required keys exist
            if not all(k in r for k in ("country", "indicator", "value", "period")):
                continue
            result.append(FSIObservation(
                country=str(r["country"]),
                indicator=str(r["indicator"]),
                indicator_name=str(r.get("indicator_name", r["indicator"])),
                value=float(r["value"]),
                period=str(r["period"]),
                unit=str(r.get("unit", "pct")),
            ))
        return result
