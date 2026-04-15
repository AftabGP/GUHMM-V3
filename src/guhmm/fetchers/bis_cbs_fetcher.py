"""BIS Consolidated Banking Statistics fetcher via SDMX API — Sprint 52.

Retrieves cross-border bank claims data from the BIS statistical warehouse.
Produces bilateral exposure matrices for the GUHMM contagion engine.

Key tables:
  C1 (ultimate risk basis) — preferred for contagion modeling
  B4 (immediate counterparty basis) — comparison/validation

Data is COUNTRY-AGGREGATED, not bank-level. To estimate bank-level bilateral
exposures, apply maximum entropy / RAS biproportional fitting (Upper 2011).
That disaggregation step is deferred to Sprint 53.

References:
  - Upper (2011): Maximum entropy methods for bilateral matrix estimation
  - Minoiu & Reyes (2013): BIS CBS network analysis of global banking
  - Cerutti, Claessens & McGuire (2012): B4 vs C1 basis comparison
  - Espinosa-Vega & Sole (2010): bilateral exposure matrices for contagion
  - Degryse, Elahi & Penas (2010): cross-border contagion from BIS data
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

_PARSER_VERSION = "bis-cbs-sdmx-1.0"

_DEFAULT_CACHE_DIR = Path("data/bis_cache")

# BIS SDMX API endpoint
_BIS_API_BASE = "https://data.bis.org/api/v1"

# Rate limit: 1 req/sec (conservative — BIS has no documented limit)
_REQUEST_DELAY = 1.0

# GUHMM 20-country set (ISO2 codes)
GUHMM_COUNTRIES: list[str] = [
    "US", "GB", "DE", "FR", "JP", "CA", "CH",  # C6 + CH
    "CN", "IN", "BR", "RU", "MX", "KR",        # EM
    "AU", "IT", "ES", "NL", "SE", "SG", "ZA",  # G20/FC
]

# BIS country codes (ISO2, matching GUHMM set)
# BIS uses some non-standard codes; map to ISO2
_BIS_COUNTRY_MAP: dict[str, str] = {
    "US": "US", "GB": "GB", "DE": "DE", "FR": "FR",
    "JP": "JP", "CA": "CA", "CH": "CH", "CN": "CN",
    "IN": "IN", "BR": "BR", "RU": "RU", "MX": "MX",
    "KR": "KR", "AU": "AU", "IT": "IT", "ES": "ES",
    "NL": "NL", "SE": "SE", "SG": "SG", "ZA": "ZA",
}


@dataclass
class ExposureMatrix:
    """Bilateral cross-border bank exposure matrix."""

    countries: list[str]
    claims: list[list[float]]  # NxN matrix, USD millions
    reference_date: date
    basis: str  # "C1" or "B4"
    source: str = "bis_cbs"

    @property
    def n_countries(self) -> int:
        return len(self.countries)

    def get_claim(self, reporting: str, counterparty: str) -> Optional[float]:
        """Get bilateral claim from reporting country to counterparty."""
        try:
            i = self.countries.index(reporting)
            j = self.countries.index(counterparty)
            return self.claims[i][j]
        except (ValueError, IndexError):
            return None

    def total_foreign_claims(self, reporting: str) -> float:
        """Total foreign claims by a reporting country."""
        try:
            i = self.countries.index(reporting)
            return sum(self.claims[i])
        except (ValueError, IndexError):
            return 0.0


@dataclass
class BISObservation:
    """Single BIS CBS data point."""

    reporting_country: str
    counterparty_country: str
    value: float  # USD millions
    reference_date: date
    basis: str
    measure: str  # "S" (stocks), "C" (changes)


def _quarter_end(year: int, quarter: int) -> date:
    """Return quarter-end date."""
    month_day = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
    m, d = month_day[quarter]
    return date(year, m, d)


def _date_to_quarter_str(d: date) -> str:
    """Convert date to BIS quarter format: YYYY-Q1, YYYY-Q2, etc."""
    q = (d.month - 1) // 3 + 1
    return f"{d.year}-Q{q}"


class BISCBSFetcher:
    """Fetch cross-border bank claims from BIS Consolidated Banking Statistics.

    Produces country-level bilateral exposure matrices via the BIS SDMX API.
    NOT an InstitutionFetcher — BIS CBS is country-aggregated data.
    """

    source = "bis_cbs"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        # Cache: {cache_key: parsed data}
        self._data_cache: dict[str, list[BISObservation]] = {}

    def fetch_exposure_matrix(
        self,
        reference_date: date,
        basis: str = "C1",
        countries: Optional[list[str]] = None,
    ) -> ExposureMatrix:
        """Build a bilateral exposure matrix for a given quarter.

        Args:
            reference_date: Snapped to nearest quarter end.
            basis: "C1" (ultimate risk, preferred) or "B4" (immediate counterparty).
            countries: Country list (default: GUHMM_COUNTRIES).

        Returns:
            ExposureMatrix with bilateral claims in USD millions.
        """
        if countries is None:
            countries = GUHMM_COUNTRIES

        n = len(countries)
        claims = [[0.0] * n for _ in range(n)]

        observations = self._fetch_bilateral_data(reference_date, basis, countries)

        for obs in observations:
            try:
                i = countries.index(obs.reporting_country)
                j = countries.index(obs.counterparty_country)
                claims[i][j] = obs.value
            except ValueError:
                continue

        return ExposureMatrix(
            countries=countries,
            claims=claims,
            reference_date=reference_date,
            basis=basis,
        )

    def fetch_country_claims(
        self,
        reporting_country: str,
        reference_date: date,
        basis: str = "C1",
    ) -> list[BISObservation]:
        """Fetch all claims by one reporting country for one quarter."""
        return self._fetch_bilateral_data(
            reference_date, basis, GUHMM_COUNTRIES,
            reporting_filter=reporting_country,
        )

    def fetch_time_series(
        self,
        reporting: str,
        counterparty: str,
        start: date,
        end: date,
        basis: str = "C1",
    ) -> list[BISObservation]:
        """Fetch bilateral time series between two countries."""
        observations: list[BISObservation] = []
        # Iterate quarters
        year, q = start.year, (start.month - 1) // 3 + 1
        end_year, end_q = end.year, (end.month - 1) // 3 + 1

        while (year, q) <= (end_year, end_q):
            qe = _quarter_end(year, q)
            if start <= qe <= end:
                data = self._fetch_bilateral_data(
                    qe, basis, [reporting, counterparty],
                    reporting_filter=reporting,
                )
                for obs in data:
                    if obs.counterparty_country == counterparty:
                        observations.append(obs)
            q += 1
            if q > 4:
                q = 1
                year += 1

        return observations

    def load_csv_data(
        self,
        csv_content: str,
        basis: str = "C1",
    ) -> None:
        """Load pre-parsed CSV data directly (for testing or manual loading).

        Expected CSV columns: reporting, counterparty, date, value
        """
        cache_key = f"manual_{basis}"
        observations: list[BISObservation] = []

        reader = csv.DictReader(io.StringIO(csv_content))
        for row in reader:
            value_raw = row.get("value", "")
            if not value_raw or value_raw.strip() == "":
                continue
            try:
                value = float(value_raw)
            except (TypeError, ValueError):
                continue

            date_str = row.get("date", row.get("reference_date", ""))
            try:
                ref_date = date.fromisoformat(date_str)
            except (TypeError, ValueError):
                continue

            observations.append(BISObservation(
                reporting_country=row.get("reporting", "").strip().upper(),
                counterparty_country=row.get("counterparty", "").strip().upper(),
                value=value,
                reference_date=ref_date,
                basis=basis,
                measure="S",
            ))

        self._data_cache[cache_key] = observations
        logger.info("Loaded BIS CBS manual data: %d observations", len(observations))

    def _fetch_bilateral_data(
        self,
        reference_date: date,
        basis: str,
        countries: list[str],
        reporting_filter: Optional[str] = None,
    ) -> list[BISObservation]:
        """Fetch bilateral claims data, from cache or API.

        Returns list of BISObservation for the given quarter.
        """
        quarter_str = _date_to_quarter_str(reference_date)
        cache_key = f"{basis}_{quarter_str}"

        # Check manual cache
        for key, obs_list in self._data_cache.items():
            if key.startswith("manual_"):
                matched = [
                    o for o in obs_list
                    if _date_to_quarter_str(o.reference_date) == quarter_str
                    and o.basis == basis
                ]
                if matched:
                    if reporting_filter:
                        matched = [
                            o for o in matched
                            if o.reporting_country == reporting_filter
                        ]
                    return matched

        # Check parsed cache
        if cache_key in self._data_cache:
            data = self._data_cache[cache_key]
            if reporting_filter:
                data = [o for o in data if o.reporting_country == reporting_filter]
            return data

        # Check disk cache
        cache_file = self._cache_dir / f"cbs_{basis}_{quarter_str}.json"
        if cache_file.exists():
            try:
                data = self._load_cache_file(cache_file)
                self._data_cache[cache_key] = data
                if reporting_filter:
                    data = [o for o in data if o.reporting_country == reporting_filter]
                return data
            except Exception as e:
                logger.debug("Cache load failed: %s", e)

        # Fetch from BIS API
        data = self._query_api(reference_date, basis, countries)
        if data:
            self._data_cache[cache_key] = data
            self._save_cache_file(cache_file, data)

        if reporting_filter:
            data = [o for o in data if o.reporting_country == reporting_filter]

        return data

    @staticmethod
    def _validate_country(code: str) -> bool:
        """Validate country code against whitelist (SSRF prevention)."""
        import re
        return bool(re.match(r"^[A-Z]{2}$", code))

    @staticmethod
    def _validate_basis(basis: str) -> bool:
        """Validate basis code against whitelist (SSRF prevention)."""
        return basis in ("C1", "B4")

    def _query_api(
        self,
        reference_date: date,
        basis: str,
        countries: list[str],
    ) -> list[BISObservation]:
        """Query BIS SDMX API for CBS data.

        Returns list of BISObservation.
        """
        if not self._validate_basis(basis):
            logger.error("Invalid basis code: %s", basis)
            return []

        try:
            import requests
        except ImportError:
            logger.error("requests not installed")
            return []

        quarter_str = _date_to_quarter_str(reference_date)

        # Build SDMX key: CBS frequency.basis.reporting.counterparty.sector.measure
        # We fetch all reporting/counterparty pairs for our country set
        observations: list[BISObservation] = []

        for reporting in countries:
            if not self._validate_country(reporting):
                logger.warning("Skipping invalid country code: %s", reporting)
                continue
            # BIS CBS SDMX key format varies by dataset version
            # Simple approach: query per reporting country
            url = (
                f"{_BIS_API_BASE}/data/BIS,CBS,1.0/"
                f"Q.{reporting}.{basis}..S.A.TO1.A.5J.?startPeriod={quarter_str}"
                f"&endPeriod={quarter_str}&format=csv"
            )

            try:
                resp = requests.get(url, timeout=30)
                if resp.status_code == 200:
                    parsed = self._parse_csv_response(
                        resp.text, reporting, basis, reference_date
                    )
                    observations.extend(parsed)
                elif resp.status_code == 404:
                    logger.debug("No BIS CBS data for %s/%s", reporting, quarter_str)
                else:
                    logger.warning(
                        "BIS API returned %d for %s", resp.status_code, reporting
                    )
            except Exception as e:
                logger.warning("BIS API request failed for %s: %s", reporting, e)

            time.sleep(_REQUEST_DELAY)

        return observations

    def _parse_csv_response(
        self,
        csv_text: str,
        reporting: str,
        basis: str,
        reference_date: date,
    ) -> list[BISObservation]:
        """Parse BIS SDMX CSV response into observations."""
        observations: list[BISObservation] = []

        reader = csv.DictReader(io.StringIO(csv_text))
        for row in reader:
            counterparty = row.get("COUNTERPARTY_AREA", row.get("L_CP_COUNTRY", ""))
            value_str = row.get("OBS_VALUE", "")
            if not value_str:
                continue
            try:
                value = float(value_str)
            except (TypeError, ValueError):
                continue

            # Only keep observations for our country set
            cp_upper = counterparty.strip().upper()
            if cp_upper not in _BIS_COUNTRY_MAP:
                continue

            observations.append(BISObservation(
                reporting_country=reporting,
                counterparty_country=cp_upper,
                value=value,
                reference_date=reference_date,
                basis=basis,
                measure="S",
            ))

        return observations

    def _save_cache_file(
        self, path: Path, data: list[BISObservation]
    ) -> None:
        """Save observations to JSON cache file."""
        try:
            records = [
                {
                    "reporting": o.reporting_country,
                    "counterparty": o.counterparty_country,
                    "value": o.value,
                    "date": o.reference_date.isoformat(),
                    "basis": o.basis,
                    "measure": o.measure,
                }
                for o in data
            ]
            path.write_text(json.dumps(records, indent=2))
        except Exception as e:
            logger.debug("Cache save failed: %s", e)

    def _load_cache_file(self, path: Path) -> list[BISObservation]:
        """Load observations from JSON cache file."""
        records = json.loads(path.read_text())
        if not isinstance(records, list):
            raise ValueError("BIS cache file is not a JSON array")
        result: list[BISObservation] = []
        for r in records:
            if not isinstance(r, dict):
                continue
            # Validate required keys exist and have correct types
            if not all(k in r for k in ("reporting", "counterparty", "value", "date", "basis")):
                continue
            result.append(BISObservation(
                reporting_country=str(r["reporting"]),
                counterparty_country=str(r["counterparty"]),
                value=float(r["value"]),
                reference_date=date.fromisoformat(str(r["date"])),
                basis=str(r["basis"]),
                measure=str(r.get("measure", "S")),
            ))
        return result
