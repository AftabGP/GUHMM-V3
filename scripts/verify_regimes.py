"""Sprint 41 — Verify regime classification on real macro data.

Reads GDPC1 (GDP), CPIAUCSL (CPI), and BIS credit gap from macro_series,
computes quarterly growth rates, classifies regimes, and checks known
crisis episodes are correctly identified.

Usage:
    export PGPASSWORD='...'
    python scripts/verify_regimes.py
"""

import os
import sys
from datetime import date
from urllib.parse import quote_plus

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from guhmm.calibration.regime_classifier import (
    classify_regime,
    classify_sequence,
    GDPRegime,
)


def build_db_url() -> str | None:
    pw = os.environ.get("PGPASSWORD")
    if not pw:
        return None
    host = os.environ.get("GUHMM_DB_HOST", "localhost")
    port = os.environ.get("GUHMM_DB_PORT", "5432")
    db = os.environ.get("GUHMM_DB_NAME", "guhmm_v2")
    user = os.environ.get("GUHMM_DB_USER", "postgres")
    return f"postgresql://{user}:{quote_plus(pw)}@{host}:{port}/{db}"


def fetch_quarterly_series(conn, series_id: str) -> list[tuple[date, float]]:
    """Fetch a time series from macro_series, return sorted (date, value) pairs."""
    cur = conn.cursor()
    cur.execute(
        "SELECT date, value FROM macro_series WHERE series_id = %s ORDER BY date",
        (series_id,),
    )
    rows = cur.fetchall()
    cur.close()
    return rows


def compute_yoy_growth(series: list[tuple[date, float]], lag: int = 4) -> list[tuple[date, float]]:
    """Compute year-over-year growth rate from quarterly levels.

    lag=4 for quarterly data gives YoY growth.
    Returns list of (date, pct_change).
    """
    result = []
    for i in range(lag, len(series)):
        d, v = series[i]
        _, v_prev = series[i - lag]
        if v_prev != 0:
            growth = ((v / v_prev) - 1) * 100
            result.append((d, growth))
    return result


def compute_mom_annualized(series: list[tuple[date, float]], lag: int = 12) -> list[tuple[date, float]]:
    """Compute annualized growth from monthly CPI levels.

    lag=12 for monthly data gives YoY inflation.
    """
    result = []
    for i in range(lag, len(series)):
        d, v = series[i]
        _, v_prev = series[i - lag]
        if v_prev != 0:
            growth = ((v / v_prev) - 1) * 100
            result.append((d, growth))
    return result


def quarterly_avg(monthly: list[tuple[date, float]]) -> list[tuple[date, float]]:
    """Aggregate monthly values to quarterly averages."""
    from collections import defaultdict
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    for d, v in monthly:
        q = (d.month - 1) // 3 + 1
        quarter_month = (q - 1) * 3 + 1
        key = (d.year, quarter_month)
        buckets[key].append(v)

    result = []
    for (year, month), vals in sorted(buckets.items()):
        result.append((date(year, month, 1), sum(vals) / len(vals)))
    return result


def main():
    import psycopg2

    print("=== GUHMM V2 Regime Verification on Real Data (Sprint 41) ===\n")

    db_url = build_db_url()
    if not db_url:
        print("[ERROR] PGPASSWORD not set")
        sys.exit(1)

    conn = psycopg2.connect(db_url)

    # --- Fetch GDP (quarterly levels) ---
    gdp_raw = fetch_quarterly_series(conn, "FRED:GDPC1")
    print(f"[OK] GDPC1 (Real GDP): {len(gdp_raw)} quarterly obs")
    gdp_growth = compute_yoy_growth(gdp_raw, lag=4)
    print(f"     YoY growth rates: {len(gdp_growth)} obs ({gdp_growth[0][0]} to {gdp_growth[-1][0]})")

    # --- Fetch CPI (monthly levels) ---
    cpi_raw = fetch_quarterly_series(conn, "FRED:CPIAUCSL")
    print(f"[OK] CPIAUCSL (CPI): {len(cpi_raw)} monthly obs")
    cpi_yoy = compute_mom_annualized(cpi_raw, lag=12)
    cpi_quarterly = quarterly_avg(cpi_yoy)
    print(f"     YoY inflation (quarterly avg): {len(cpi_quarterly)} obs")

    # --- Credit gap proxy: use total credit / GDP ratio deviation ---
    # We don't have BIS credit gap directly, so compute a proxy:
    # private_credit_ratio = TCMDO / GDP, then gap = ratio - HP-trend
    # For simplicity, use the credit growth rate as a proxy
    tcmdo_raw = fetch_quarterly_series(conn, "FRED:TCMDO")
    print(f"[OK] TCMDO (Total Credit): {len(tcmdo_raw)} quarterly obs")

    # Credit-to-GDP ratio (both quarterly)
    credit_gdp = []
    gdp_dict = {d: v for d, v in gdp_raw}
    for d, credit_val in tcmdo_raw:
        if d in gdp_dict and gdp_dict[d] > 0:
            ratio = (credit_val / gdp_dict[d]) * 100
            credit_gdp.append((d, ratio))

    # Simple credit gap: deviation from 20-quarter rolling mean
    credit_gap = []
    window = 20
    for i in range(window, len(credit_gdp)):
        d, current_ratio = credit_gdp[i]
        rolling_mean = sum(v for _, v in credit_gdp[i - window : i]) / window
        gap = current_ratio - rolling_mean
        credit_gap.append((d, gap))
    print(f"     Credit gap proxy: {len(credit_gap)} obs")

    # --- Align all three series to common quarterly dates ---
    gdp_dict_g = {d: v for d, v in gdp_growth}
    cpi_dict = {d: v for d, v in cpi_quarterly}
    credit_dict = {d: v for d, v in credit_gap}

    common_dates = sorted(set(gdp_dict_g) & set(cpi_dict) & set(credit_dict))
    print(f"\n[OK] Common quarterly dates: {len(common_dates)} ({common_dates[0]} to {common_dates[-1]})")

    # --- Classify regimes ---
    classifications = classify_sequence(
        country="US",
        quarters=common_dates,
        gdp_values=[gdp_dict_g[d] for d in common_dates],
        cpi_values=[cpi_dict[d] for d in common_dates],
        credit_values=[credit_dict[d] for d in common_dates],
    )

    # --- Known crisis checks ---
    PASS = 0
    FAIL = 0

    print("\n--- Crisis Episode Verification ---\n")

    # GFC: 2008Q1-2009Q2 should show contraction
    gfc_quarters = [c for c in classifications if date(2008, 1, 1) <= c.date <= date(2009, 7, 1)]
    gfc_contractions = sum(1 for c in gfc_quarters if c.gdp_regime == GDPRegime.CONTRACTION)
    if gfc_contractions >= 3:
        print(f"  [PASS] GFC 2008-2009: {gfc_contractions}/{len(gfc_quarters)} quarters in contraction")
        PASS += 1
    else:
        print(f"  [FAIL] GFC 2008-2009: only {gfc_contractions}/{len(gfc_quarters)} contractions")
        FAIL += 1

    for c in gfc_quarters:
        print(f"         {c.date}: GDP={c.gdp_growth:+.1f}% CPI={c.cpi_inflation:.1f}% "
              f"Credit gap={c.credit_gap:+.1f}pp → {c.composite_code}")

    # COVID: 2020Q2 should show deep contraction
    covid_quarters = [c for c in classifications if date(2020, 1, 1) <= c.date <= date(2020, 10, 1)]
    covid_contractions = sum(1 for c in covid_quarters if c.gdp_regime == GDPRegime.CONTRACTION)
    if covid_contractions >= 1:
        print(f"\n  [PASS] COVID 2020: {covid_contractions}/{len(covid_quarters)} quarters in contraction")
        PASS += 1
    else:
        print(f"\n  [FAIL] COVID 2020: no contractions found")
        FAIL += 1

    for c in covid_quarters:
        print(f"         {c.date}: GDP={c.gdp_growth:+.1f}% CPI={c.cpi_inflation:.1f}% "
              f"Credit gap={c.credit_gap:+.1f}pp → {c.composite_code}")

    # Pre-GFC boom: 2005-2007 should show credit boom or high growth
    boom_quarters = [c for c in classifications if date(2005, 1, 1) <= c.date <= date(2007, 7, 1)]
    boom_high_credit = sum(1 for c in boom_quarters if c.credit_gap > 0)
    if boom_high_credit >= len(boom_quarters) // 2:
        print(f"\n  [PASS] Pre-GFC 2005-2007: {boom_high_credit}/{len(boom_quarters)} quarters with positive credit gap")
        PASS += 1
    else:
        print(f"\n  [FAIL] Pre-GFC 2005-2007: only {boom_high_credit}/{len(boom_quarters)} positive credit gap quarters")
        FAIL += 1

    # 2022 inflation spike
    inflation_2022 = [c for c in classifications if date(2022, 1, 1) <= c.date <= date(2022, 10, 1)]
    high_inf = sum(1 for c in inflation_2022 if c.cpi_inflation > 3.0)
    if high_inf >= 2:
        print(f"\n  [PASS] 2022 inflation: {high_inf}/{len(inflation_2022)} quarters with high inflation (>3%)")
        PASS += 1
    else:
        print(f"\n  [FAIL] 2022 inflation: only {high_inf}/{len(inflation_2022)} high-inflation quarters")
        FAIL += 1

    # --- Regime distribution summary ---
    print("\n--- Regime Distribution (US, full sample) ---\n")
    from collections import Counter
    gdp_dist = Counter(c.gdp_regime.value for c in classifications)
    inf_dist = Counter(c.inflation_regime.value for c in classifications)
    cred_dist = Counter(c.credit_regime.value for c in classifications)

    print(f"  GDP:     {dict(gdp_dist)}")
    print(f"  Inflation: {dict(inf_dist)}")
    print(f"  Credit:  {dict(cred_dist)}")

    crisis_count = sum(1 for c in classifications if c.is_crisis)
    print(f"\n  Crisis quarters: {crisis_count}/{len(classifications)} ({100 * crisis_count / len(classifications):.0f}%)")

    # --- Summary ---
    print(f"\n=== Results: {PASS} passed, {FAIL} failed ===")
    if FAIL == 0:
        print("Regime classifier works correctly on real US macro data")
    else:
        print("Some crisis episodes not correctly identified — check thresholds")

    conn.close()
    sys.exit(min(FAIL, 1))


if __name__ == "__main__":
    main()
