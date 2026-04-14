"""Sprint 41 — Ingest real macro data into PostgreSQL.

Fetches data from FRED + Yahoo Finance for C6 + 5 key EMs (2000-2025).
Stores in macro_series table via MacroPipeline.

Usage:
    export PGPASSWORD='...'
    export FRED_API_KEY='...'
    python scripts/ingest_macro_data.py
"""

import logging
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from guhmm.macro.fred_fetcher import FREDFetcher
from guhmm.macro.yahoo_fetcher import YahooFetcher
from guhmm.macro.pipeline import MacroPipeline
from guhmm.macro.models import MacroSeries, SeriesMetadata

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

START = date(2000, 1, 1)
END = date(2025, 12, 31)

# --- FRED series (US-specific) ---
US_FRED_SERIES = [
    "GDPC1",                  # Real GDP
    "FEDFUNDS",               # Fed Funds Rate
    "DGS10",                  # 10-Year Treasury
    "DGS2",                   # 2-Year Treasury
    "CPIAUCSL",               # CPI
    "CSUSHPINSA",             # Case-Shiller HPI
    "UNRATE",                 # Unemployment
    "TOTALSL",                # Total Consumer Credit
    "BOGZ1FL144104005Q",      # Total Mortgage Debt
    "BAMLH0A0HYM2",          # HY OAS Spread
    "VIXCLS",                 # VIX (FRED version)
]

# --- Yahoo series (global) ---
YAHOO_GLOBAL = [
    "^VIX",         # VIX
    "^GSPC",        # S&P 500
    "^STOXX50E",    # Euro Stoxx 50
    "^FTSE",        # FTSE 100
    "^N225",        # Nikkei 225
    "CL=F",         # WTI Crude
    "GC=F",         # Gold
]

# FX rates (Yahoo)
YAHOO_FX = [
    "EURUSD=X",
    "GBPUSD=X",
    "USDJPY=X",
    "USDCNY=X",
    "USDBRL=X",
    "USDINR=X",
    "USDMXN=X",
    "USDTRY=X",
    "USDCAD=X",
    "USDCHF=X",
    "USDKRW=X",
    "USDZAR=X",
]

# Country equity indices (Yahoo) — proxy for economic activity
YAHOO_INDICES = {
    "^GSPC": "US",
    "^FTSE": "GB",
    "^STOXX50E": "EU",
    "^N225": "JP",
    "^GSPTSE": "CA",
    "000001.SS": "CN",
    "^BVSP": "BR",
    "^BSESN": "IN",
    "^MXX": "MX",
    "XU100.IS": "TR",
}

# Additional FRED series for Keen ODE calibration
KEEN_FRED_SERIES = [
    "PRS85006173",            # Nonfarm Business Labor Share
    "TCMDO",                  # Total Credit Market Debt Outstanding
]


def build_db_url() -> str | None:
    """Build PostgreSQL URL from environment."""
    pw = os.environ.get("PGPASSWORD")
    if not pw:
        logger.warning("PGPASSWORD not set — will skip DB writes")
        return None

    host = os.environ.get("GUHMM_DB_HOST", "localhost")
    port = os.environ.get("GUHMM_DB_PORT", "5432")
    db = os.environ.get("GUHMM_DB_NAME", "guhmm_v2")
    user = os.environ.get("GUHMM_DB_USER", "postgres")

    # URL-encode password for special characters
    from urllib.parse import quote_plus
    return f"postgresql://{user}:{quote_plus(pw)}@{host}:{port}/{db}"


def ingest_fred(pipeline: MacroPipeline, fetcher: FREDFetcher) -> list[MacroSeries]:
    """Fetch all FRED series for US."""
    all_series = US_FRED_SERIES + KEEN_FRED_SERIES
    successful = []

    print(f"\n--- FRED: Fetching {len(all_series)} US series ---")
    for sid in all_series:
        result = fetcher.fetch_series(sid, START, END, country="US")
        if result.success and result.series:
            # Tag with country
            result.series.metadata.country = "US"
            successful.append(result.series)
            print(f"  [OK] {sid}: {len(result.series.values)} obs")
        else:
            print(f"  [--] {sid}: {result.error}")

    return successful


def ingest_yahoo_global(pipeline: MacroPipeline, fetcher: YahooFetcher) -> list[MacroSeries]:
    """Fetch global Yahoo series (VIX, commodities, FX)."""
    successful = []

    # Global market series
    print(f"\n--- Yahoo: Fetching {len(YAHOO_GLOBAL)} global series ---")
    for sid in YAHOO_GLOBAL:
        result = fetcher.fetch_series(sid, START, END)
        if result.success and result.series:
            successful.append(result.series)
            print(f"  [OK] {sid}: {len(result.series.values)} obs")
        else:
            print(f"  [--] {sid}: {result.error}")

    # FX rates
    print(f"\n--- Yahoo: Fetching {len(YAHOO_FX)} FX rates ---")
    for sid in YAHOO_FX:
        result = fetcher.fetch_series(sid, START, END)
        if result.success and result.series:
            successful.append(result.series)
            print(f"  [OK] {sid}: {len(result.series.values)} obs")
        else:
            print(f"  [--] {sid}: {result.error}")

    # Country equity indices
    print(f"\n--- Yahoo: Fetching {len(YAHOO_INDICES)} country indices ---")
    for sid, country in YAHOO_INDICES.items():
        if sid in ("^GSPC", "^FTSE", "^STOXX50E", "^N225"):
            continue  # Already fetched in global
        result = fetcher.fetch_series(sid, START, END)
        if result.success and result.series:
            result.series.metadata.country = country
            successful.append(result.series)
            print(f"  [OK] {sid} ({country}): {len(result.series.values)} obs")
        else:
            print(f"  [--] {sid} ({country}): {result.error}")

    return successful


def main():
    print("=== GUHMM V2 Macro Data Ingestion (Sprint 41) ===")
    print(f"Date range: {START} to {END}")

    # Check prerequisites
    fred_key = os.environ.get("FRED_API_KEY")
    if not fred_key:
        print("\n[ERROR] FRED_API_KEY not set. Run: export FRED_API_KEY=your_key")
        sys.exit(1)

    db_url = build_db_url()
    if db_url:
        print(f"[OK] Database URL configured")
    else:
        print("[WARN] No database — results will be in-memory only")

    # Initialize
    fred = FREDFetcher()
    yahoo = YahooFetcher()
    pipeline = MacroPipeline(fetchers=[fred, yahoo], db_url=db_url)

    all_series: list[MacroSeries] = []

    # Fetch FRED (US macro data)
    fred_series = ingest_fred(pipeline, fred)
    all_series.extend(fred_series)

    # Fetch Yahoo (global markets, FX, indices)
    yahoo_series = ingest_yahoo_global(pipeline, yahoo)
    all_series.extend(yahoo_series)

    # Store to database
    print(f"\n--- Storing {len(all_series)} series to database ---")
    if db_url and all_series:
        total_rows = pipeline.store_to_db(all_series)
        print(f"[OK] {total_rows} rows inserted/updated in macro_series")
    else:
        total_obs = sum(len(s.values) for s in all_series)
        print(f"[INFO] {total_obs} observations fetched (not stored — no DB)")

    # Summary
    print(f"\n=== Summary ===")
    print(f"  Series fetched: {len(all_series)}")
    total_obs = sum(len(s.values) for s in all_series)
    print(f"  Total observations: {total_obs}")
    sources = set(s.metadata.source for s in all_series)
    print(f"  Sources: {', '.join(sorted(sources))}")
    countries = set(s.metadata.country for s in all_series if s.metadata.country)
    print(f"  Countries: {', '.join(sorted(countries)) if countries else 'global only'}")

    if total_obs > 1000:
        print("\n[OK] Macro data pipeline is OPERATIONAL")
    else:
        print("\n[WARN] Low observation count — check fetcher availability")


if __name__ == "__main__":
    main()
