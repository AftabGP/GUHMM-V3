"""Regulatory format exporters — EBA stress test, Fed DFAST/CCAR, FSB systemic risk.

Zone 3 post-processing. Maps GUHMM Layer 2 metrics to standardized regulatory templates.

References:
    - EBA (2023) "EU-wide Stress Test Methodological Note"
    - Federal Reserve (2023) "DFAST 2023 Stress Test Methodology"
    - FSB (2023) "Global Monitoring Report on NBFI"
"""

import csv
import io
from dataclasses import dataclass
from typing import Any, Optional

from guhmm.risk.systemic_risk import (
    build_systemic_risk_report,
)


@dataclass
class ExportResult:
    """Result of a regulatory export operation."""

    format_name: str
    content: str
    content_type: str
    filename: str
    row_count: int


# ── Field mappings: GUHMM internal → regulatory label ──────────

EBA_FIELD_MAP: dict[str, str] = {
    "gdp_level": "Real GDP (index)",
    "growth_rate": "Real GDP growth rate (%)",
    "cet1_ratio": "CET1 ratio (%)",
    "credit": "Total loans (EUR bn equiv)",
    "bond_yield": "10Y government bond yield (%)",
    "house_price_index": "Residential property price index",
    "mortgage_delinquency": "NPL ratio (%)",
    "swap_rate": "Interest rate swap 5Y (%)",
    "exchange_rate": "Exchange rate vs USD",
    "energy_price": "Commodity price index",
    "unemployment_rate": "Unemployment rate (%)",
    "sovereign_bonds_total": "Total sovereign bond holdings (EUR bn equiv)",
}

DFAST_FIELD_MAP: dict[str, str] = {
    "gdp_level": "Real GDP (Billions of Chained 2017 Dollars, SAAR)",
    "growth_rate": "Real GDP Growth Rate (%, QoQ annualized)",
    "cet1_ratio": "Common Equity Tier 1 Capital Ratio (%)",
    "credit": "Total Loans and Leases ($ Billions)",
    "bond_yield": "10-Year Treasury Yield (%)",
    "house_price_index": "National House Price Index (CoreLogic)",
    "mortgage_delinquency": "Mortgage Delinquency Rate (%)",
    "swap_rate": "5-Year Interest Rate Swap Rate (%)",
    "exchange_rate": "Dollar Index (DXY)",
    "energy_price": "BBG Commodity Index",
    "sovereign_bonds_bank": "Bank-Held Treasury and Agency Securities ($ Billions)",
}

FSB_FIELD_MAP: dict[str, str] = {
    "institution_id": "Institution Identifier",
    "institution_name": "Institution Name",
    "jurisdiction": "Jurisdiction",
    "equity": "Market Capitalization (USD bn)",
    "debt": "Total Liabilities (USD bn)",
    "srisk": "SRISK (USD bn)",
    "srisk_pct": "SRISK Share of System (%)",
    "covar_95": "CoVaR (95%)",
    "delta_covar_95": "Delta-CoVaR (95%)",
    "mes": "MES (Marginal Expected Shortfall)",
}


def export_eba_stress_test(
    run_data: dict[str, Any],
    run_id: str = "unknown",
) -> ExportResult:
    """Export simulation results in EBA EU-wide stress test CSV format.

    Maps GUHMM time series to EBA template fields. Quarterly data.

    Args:
        run_data: Dict with 'time_series' and 'config' from Layer 2.
        run_id: Simulation run ID for filename.

    Returns:
        ExportResult with CSV content.
    """
    ts = run_data.get("time_series", {})
    config = run_data.get("config", {})
    quarters = config.get("quarters", len(next(iter(ts.values()), [])))

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    header = ["Quarter"] + [EBA_FIELD_MAP.get(k, k) for k in EBA_FIELD_MAP if k in ts]
    writer.writerow(header)

    # Data rows
    fields = [k for k in EBA_FIELD_MAP if k in ts]
    row_count = 0
    for q in range(quarters):
        row = [q + 1]
        for field in fields:
            values = ts[field]
            val = values[q] if q < len(values) else None
            if val is not None:
                row.append(round(val, 4))
            else:
                row.append("")
        writer.writerow(row)
        row_count += 1

    return ExportResult(
        format_name="EBA EU-wide Stress Test",
        content=output.getvalue(),
        content_type="text/csv",
        filename=f"GUHMM-EBA-{run_id}.csv",
        row_count=row_count,
    )


def export_dfast_ccar(
    run_data: dict[str, Any],
    run_id: str = "unknown",
) -> ExportResult:
    """Export simulation results in Fed DFAST/CCAR format.

    Maps GUHMM time series to FR Y-14A schedule fields.
    14-quarter projection horizon per DFAST methodology.

    Args:
        run_data: Dict with 'time_series' and 'config' from Layer 2.
        run_id: Simulation run ID for filename.

    Returns:
        ExportResult with CSV content.
    """
    ts = run_data.get("time_series", {})
    config = run_data.get("config", {})
    quarters = min(config.get("quarters", 14), 56)  # DFAST uses 14Q horizon

    output = io.StringIO()
    writer = csv.writer(output)

    header = ["Quarter"] + [DFAST_FIELD_MAP.get(k, k) for k in DFAST_FIELD_MAP if k in ts]
    writer.writerow(header)

    fields = [k for k in DFAST_FIELD_MAP if k in ts]
    row_count = 0
    for q in range(min(quarters, 14)):
        row = [q + 1]
        for field in fields:
            values = ts[field]
            val = values[q] if q < len(values) else None
            if val is not None:
                row.append(round(val, 4))
            else:
                row.append("")
        writer.writerow(row)
        row_count += 1

    return ExportResult(
        format_name="Fed DFAST/CCAR",
        content=output.getvalue(),
        content_type="text/csv",
        filename=f"GUHMM-DFAST-{run_id}.csv",
        row_count=row_count,
    )


def export_fsb_systemic(
    banks: Optional[list[dict[str, Any]]] = None,
    run_id: str = "unknown",
) -> ExportResult:
    """Export FSB systemic risk indicators (SRISK, CoVaR, MES).

    Computes indicators from bank data and exports in CSV format.

    Args:
        banks: Bank data for systemic risk computation.
        run_id: Simulation run ID for filename.

    Returns:
        ExportResult with CSV content.
    """
    report = build_systemic_risk_report(banks)

    # Build lookup dicts
    covar_by_id = {r.institution_id: r for r in report.covar}
    mes_by_id = {r.institution_id: r for r in report.mes}

    output = io.StringIO()
    writer = csv.writer(output)

    header = list(FSB_FIELD_MAP.values())
    writer.writerow(header)

    row_count = 0
    for sr in report.srisk:
        cv = covar_by_id.get(sr.institution_id)
        ms = mes_by_id.get(sr.institution_id)
        row = [
            sr.institution_id,
            sr.institution_name,
            sr.jurisdiction,
            sr.equity,
            sr.debt,
            sr.srisk,
            sr.srisk_pct,
            cv.covar_95 if cv else "",
            cv.delta_covar_95 if cv else "",
            ms.mes if ms else "",
        ]
        writer.writerow(row)
        row_count += 1

    return ExportResult(
        format_name="FSB Systemic Risk Indicators",
        content=output.getvalue(),
        content_type="text/csv",
        filename=f"GUHMM-FSB-{run_id}.csv",
        row_count=row_count,
    )
