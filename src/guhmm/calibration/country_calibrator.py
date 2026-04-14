"""Country calibrator — Sprint 41.

Reads real macro data from PostgreSQL macro_series table and maps
to Julia CountryConfig parameters for simulation.

Sources:
    - FRED: US policy rate (FEDFUNDS), bond yield (DGS10), GDP (GDPC1), CPI (CPIAUCSL)
    - Yahoo: FX rates, equity indices (proxy for other countries)
"""

import logging
import os
from datetime import date, timedelta
from typing import Any, Optional
from urllib.parse import quote_plus

import numpy as np

logger = logging.getLogger(__name__)

# Series mapping: country -> {param: series_id}
US_SERIES = {
    "policy_rate": "FRED:FEDFUNDS",
    "bond_yield": "FRED:DGS10",
    "gdp_level": "FRED:GDPC1",
    "cpi_level": "FRED:CPIAUCSL",
    "unemployment": "FRED:UNRATE",
}

# Yahoo equity indices as GDP growth proxies
EQUITY_INDEX_MAP = {
    "GB": "YAHOO:^FTSE",
    "EU": "YAHOO:^STOXX50E",
    "JP": "YAHOO:^N225",
    "CA": "YAHOO:^GSPTSE",
    "CN": "YAHOO:000001.SS",
    "BR": "YAHOO:^BVSP",
    "IN": "YAHOO:^BSESN",
    "MX": "YAHOO:^MXX",
    "TR": "YAHOO:XU100.IS",
}

# C6 countries
C6 = {"US", "GB", "EU", "JP", "CA", "CH"}

# Default fallback configs (used if DB unavailable)
DEFAULT_CONFIGS: dict[str, dict[str, Any]] = {
    "US": {"policy_rate": 5.25, "bond_rate": 4.2, "gdp_growth": 2.5, "inflation": 3.0, "is_c6": True},
    "GB": {"policy_rate": 5.00, "bond_rate": 4.0, "gdp_growth": 1.0, "inflation": 2.5, "is_c6": True},
    "EU": {"policy_rate": 4.00, "bond_rate": 2.5, "gdp_growth": 0.8, "inflation": 2.4, "is_c6": True},
    "JP": {"policy_rate": 0.10, "bond_rate": 0.9, "gdp_growth": 1.0, "inflation": 3.0, "is_c6": True},
    "CA": {"policy_rate": 4.50, "bond_rate": 3.5, "gdp_growth": 1.5, "inflation": 2.8, "is_c6": True},
    "CH": {"policy_rate": 1.50, "bond_rate": 0.8, "gdp_growth": 1.0, "inflation": 1.5, "is_c6": True},
    "CN": {"policy_rate": 3.45, "bond_rate": 2.7, "gdp_growth": 5.0, "inflation": 0.5, "is_c6": False},
    "BR": {"policy_rate": 10.50, "bond_rate": 11.0, "gdp_growth": 2.0, "inflation": 4.5, "is_c6": False},
    "IN": {"policy_rate": 6.50, "bond_rate": 7.0, "gdp_growth": 6.5, "inflation": 5.0, "is_c6": False},
    "MX": {"policy_rate": 11.00, "bond_rate": 9.5, "gdp_growth": 3.0, "inflation": 4.5, "is_c6": False},
    "TR": {"policy_rate": 50.00, "bond_rate": 25.0, "gdp_growth": 4.0, "inflation": 60.0, "is_c6": False},
}


def build_db_url() -> Optional[str]:
    """Build PostgreSQL URL from environment."""
    pw = os.environ.get("PGPASSWORD")
    if not pw:
        return None
    host = os.environ.get("GUHMM_DB_HOST", "localhost")
    port = os.environ.get("GUHMM_DB_PORT", "5432")
    db = os.environ.get("GUHMM_DB_NAME", "guhmm_v2")
    user = os.environ.get("GUHMM_DB_USER", "postgres")
    return f"postgresql://{user}:{quote_plus(pw)}@{host}:{port}/{db}"


def _fetch_latest_value(conn: Any, series_id: str, before: Optional[date] = None) -> Optional[float]:
    """Fetch the most recent value for a series from macro_series.

    Args:
        conn: psycopg2 connection.
        series_id: Series identifier (e.g., "FRED:FEDFUNDS").
        before: Only consider values before this date (for expanding window).

    Returns:
        Latest value or None if not found.
    """
    cur = conn.cursor()
    try:
        if before:
            cur.execute(
                "SELECT value FROM macro_series WHERE series_id = %s AND date <= %s "
                "ORDER BY date DESC LIMIT 1",
                (series_id, before),
            )
        else:
            cur.execute(
                "SELECT value FROM macro_series WHERE series_id = %s "
                "ORDER BY date DESC LIMIT 1",
                (series_id,),
            )
        row = cur.fetchone()
        return float(row[0]) if row else None
    finally:
        cur.close()


def _fetch_yoy_growth(conn: Any, series_id: str, before: Optional[date] = None) -> Optional[float]:
    """Compute YoY growth rate from the latest available quarterly data.

    Args:
        conn: psycopg2 connection.
        series_id: Series identifier for level data.
        before: Cutoff date.

    Returns:
        Annualized growth rate (%) or None.
    """
    cur = conn.cursor()
    try:
        if before:
            cur.execute(
                "SELECT date, value FROM macro_series WHERE series_id = %s AND date <= %s "
                "ORDER BY date DESC LIMIT 8",
                (series_id, before),
            )
        else:
            cur.execute(
                "SELECT date, value FROM macro_series WHERE series_id = %s "
                "ORDER BY date DESC LIMIT 8",
                (series_id,),
            )
        rows = cur.fetchall()
    finally:
        cur.close()

    if len(rows) < 5:
        return None

    # Latest and ~4 quarters ago
    latest_val = float(rows[0][1])
    year_ago_val = float(rows[4][1])

    if abs(year_ago_val) < 1e-10:
        return None

    return ((latest_val / year_ago_val) - 1) * 100


def get_us_config(conn: Any, before: Optional[date] = None) -> dict[str, Any]:
    """Build US CountryConfig from real FRED data.

    Args:
        conn: psycopg2 connection.
        before: Cutoff date for expanding window calibration.

    Returns:
        Dict with CountryConfig fields.
    """
    config = {
        "code": "US",
        "name": "United States",
        "is_c6": True,
    }

    # Policy rate (latest FEDFUNDS)
    val = _fetch_latest_value(conn, "FRED:FEDFUNDS", before)
    config["policy_rate"] = val / 100 if val is not None else 0.0525

    # Bond yield (latest 10Y)
    val = _fetch_latest_value(conn, "FRED:DGS10", before)
    config["bond_rate"] = val / 100 if val is not None else 0.042

    # GDP growth (YoY from GDPC1)
    growth = _fetch_yoy_growth(conn, "FRED:GDPC1", before)
    config["gdp_growth"] = growth / 100 if growth is not None else 0.025

    # CPI inflation (YoY from CPIAUCSL)
    inflation = _fetch_yoy_growth(conn, "FRED:CPIAUCSL", before)
    config["inflation"] = inflation / 100 if inflation is not None else 0.03

    # Unemployment
    val = _fetch_latest_value(conn, "FRED:UNRATE", before)
    config["unemployment"] = val / 100 if val is not None else 0.04

    # Foreign rate placeholder (average of EM rates)
    config["foreign_rate"] = 0.06

    return config


def get_country_config(
    conn: Any,
    country: str,
    before: Optional[date] = None,
) -> dict[str, Any]:
    """Build CountryConfig for any country from real data.

    Args:
        conn: psycopg2 connection.
        country: ISO 2-letter country code.
        before: Cutoff date for expanding window.

    Returns:
        Dict with CountryConfig fields.
    """
    if country == "US":
        return get_us_config(conn, before)

    # For non-US countries, use defaults + any available data
    defaults = DEFAULT_CONFIGS.get(country, {
        "policy_rate": 5.0, "bond_rate": 5.0, "gdp_growth": 2.0,
        "inflation": 3.0, "is_c6": False,
    })

    config = {
        "code": country,
        "name": country,
        "is_c6": country in C6,
        "policy_rate": defaults["policy_rate"] / 100,
        "bond_rate": defaults["bond_rate"] / 100,
        "gdp_growth": defaults["gdp_growth"] / 100,
        "inflation": defaults["inflation"] / 100,
        "foreign_rate": 0.05,
    }

    # Try to get equity index YoY return as GDP proxy
    index_sid = EQUITY_INDEX_MAP.get(country)
    if index_sid:
        growth = _fetch_yoy_growth(conn, index_sid, before)
        if growth is not None:
            # Equity return / 3 as rough GDP growth proxy
            config["gdp_growth"] = (growth / 3) / 100
            logger.info("  %s: equity proxy GDP growth = %.1f%%", country, growth / 3)

    return config


def get_all_country_configs(
    db_url: Optional[str] = None,
    before: Optional[date] = None,
    countries: Optional[list[str]] = None,
) -> list[dict[str, Any]]:
    """Build CountryConfig dicts for all target countries.

    Args:
        db_url: PostgreSQL connection URL. If None, uses env vars.
        before: Cutoff date for expanding window calibration.
        countries: List of country codes. Default: C6 + key EMs.

    Returns:
        List of CountryConfig dicts.
    """
    if countries is None:
        countries = ["US", "GB", "EU", "JP", "CA", "CH", "CN", "BR", "IN", "MX", "TR"]

    url = db_url or build_db_url()
    if not url:
        logger.warning("No DB URL — returning default configs")
        return [_default_config(c) for c in countries]

    try:
        import psycopg2
        conn = psycopg2.connect(url)
    except Exception as e:
        logger.warning("DB connection failed: %s — using defaults", e)
        return [_default_config(c) for c in countries]

    configs = []
    for code in countries:
        try:
            config = get_country_config(conn, code, before)
            configs.append(config)
            logger.info(
                "  %s: rate=%.2f%% bond=%.2f%% gdp=%.1f%% cpi=%.1f%%",
                code,
                config["policy_rate"] * 100,
                config["bond_rate"] * 100,
                config["gdp_growth"] * 100,
                config["inflation"] * 100,
            )
        except Exception as e:
            logger.warning("  %s: failed (%s) — using defaults", code, e)
            configs.append(_default_config(code))

    conn.close()
    return configs


def _default_config(country: str) -> dict[str, Any]:
    """Return hardcoded default config for a country."""
    defaults = DEFAULT_CONFIGS.get(country, {
        "policy_rate": 5.0, "bond_rate": 5.0, "gdp_growth": 2.0,
        "inflation": 3.0, "is_c6": False,
    })
    return {
        "code": country,
        "name": country,
        "is_c6": country in C6,
        "policy_rate": defaults["policy_rate"] / 100,
        "bond_rate": defaults["bond_rate"] / 100,
        "gdp_growth": defaults["gdp_growth"] / 100,
        "inflation": defaults["inflation"] / 100,
        "foreign_rate": 0.05,
    }
