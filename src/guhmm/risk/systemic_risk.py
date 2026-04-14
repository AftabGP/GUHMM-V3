"""Systemic risk indicators — SRISK, CoVaR, MES.

Zone 3 post-processing. Computed from Layer 2 data (Monte Carlo + bank balance sheets).

References:
    - Brownlees & Engle (2017) "SRISK: A Conditional Capital Shortfall Measure", RFS
    - Adrian & Brunnermeier (2016) "CoVaR", AER
    - Acharya, Pedersen, Philippon & Richardson (2017) "Measuring Systemic Risk", RFS
"""

from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class SRISKResult:
    """SRISK for a single institution (Brownlees & Engle 2017).

    SRISK_i = max(0, k * D_i - W_i * (1 - LRMES_i))
    where k = prudential capital ratio, D = debt, W = market equity,
    LRMES = long-run marginal expected shortfall.
    """

    institution_id: str
    institution_name: str
    jurisdiction: str
    equity: float
    debt: float
    lrmes: float
    srisk: float
    srisk_pct: float  # share of total system SRISK


@dataclass
class CoVaRResult:
    """CoVaR for a single institution (Adrian & Brunnermeier 2016).

    CoVaR = system VaR conditional on institution i being at its VaR.
    ΔCoVaR = CoVaR(q|distress) - CoVaR(q|median).
    """

    institution_id: str
    institution_name: str
    covar_95: float
    delta_covar_95: float


@dataclass
class MESResult:
    """Marginal Expected Shortfall (Acharya et al. 2017).

    MES_i = E[r_i | r_system < VaR_system(α)]
    Captures institution's tail exposure to system distress.
    """

    institution_id: str
    institution_name: str
    mes: float


@dataclass
class SystemicRiskReport:
    """Complete systemic risk report for all institutions."""

    srisk: list[SRISKResult]
    covar: list[CoVaRResult]
    mes: list[MESResult]
    total_srisk: float
    system_var_95: float


# ── G-SIB balance sheet data (from ontology + simulation) ──────

# Default G-SIB data derived from Sprint 23 ontology (29 banks)
# Equity and debt are illustrative values from 2023 annual reports
DEFAULT_GSIB_DATA: list[dict[str, Any]] = [
    {"id": "JPM", "name": "JPMorgan Chase", "jurisdiction": "US",
     "equity": 303.0, "debt": 3662.0, "bucket": 4},
    {"id": "BAC", "name": "Bank of America", "jurisdiction": "US",
     "equity": 292.0, "debt": 2848.0, "bucket": 3},
    {"id": "C", "name": "Citigroup", "jurisdiction": "US",
     "equity": 182.0, "debt": 2225.0, "bucket": 3},
    {"id": "GS", "name": "Goldman Sachs", "jurisdiction": "US",
     "equity": 116.0, "debt": 1464.0, "bucket": 3},
    {"id": "MS", "name": "Morgan Stanley", "jurisdiction": "US",
     "equity": 100.0, "debt": 1099.0, "bucket": 2},
    {"id": "WFC", "name": "Wells Fargo", "jurisdiction": "US",
     "equity": 185.0, "debt": 1741.0, "bucket": 2},
    {"id": "BCS", "name": "Barclays", "jurisdiction": "GB",
     "equity": 78.0, "debt": 1514.0, "bucket": 2},
    {"id": "HSBC", "name": "HSBC", "jurisdiction": "GB",
     "equity": 192.0, "debt": 2777.0, "bucket": 3},
    {"id": "STAN", "name": "Standard Chartered", "jurisdiction": "GB",
     "equity": 46.0, "debt": 733.0, "bucket": 1},
    {"id": "BNP", "name": "BNP Paribas", "jurisdiction": "FR",
     "equity": 121.0, "debt": 2470.0, "bucket": 2},
    {"id": "SG", "name": "Societe Generale", "jurisdiction": "FR",
     "equity": 66.0, "debt": 1490.0, "bucket": 1},
    {"id": "CA", "name": "Credit Agricole", "jurisdiction": "FR",
     "equity": 87.0, "debt": 2127.0, "bucket": 1},
    {"id": "BPCE", "name": "Groupe BPCE", "jurisdiction": "FR",
     "equity": 72.0, "debt": 1390.0, "bucket": 1},
    {"id": "DB", "name": "Deutsche Bank", "jurisdiction": "DE",
     "equity": 62.0, "debt": 1312.0, "bucket": 2},
    {"id": "ING", "name": "ING Group", "jurisdiction": "NL",
     "equity": 52.0, "debt": 937.0, "bucket": 1},
    {"id": "UBS", "name": "UBS", "jurisdiction": "CH",
     "equity": 79.0, "debt": 1596.0, "bucket": 1},
    {"id": "CS_UBS", "name": "Credit Suisse (UBS)", "jurisdiction": "CH",
     "equity": 0.0, "debt": 0.0, "bucket": 1},
    {"id": "MUFG", "name": "MUFG", "jurisdiction": "JP",
     "equity": 156.0, "debt": 2930.0, "bucket": 3},
    {"id": "SMFG", "name": "SMFG", "jurisdiction": "JP",
     "equity": 92.0, "debt": 1920.0, "bucket": 2},
    {"id": "MFG", "name": "Mizuho", "jurisdiction": "JP",
     "equity": 78.0, "debt": 1800.0, "bucket": 1},
    {"id": "TD", "name": "Toronto-Dominion", "jurisdiction": "CA",
     "equity": 79.0, "debt": 1680.0, "bucket": 1},
    {"id": "RBC", "name": "Royal Bank of Canada", "jurisdiction": "CA",
     "equity": 82.0, "debt": 1590.0, "bucket": 1},
    {"id": "ICBC", "name": "ICBC", "jurisdiction": "CN",
     "equity": 440.0, "debt": 5580.0, "bucket": 1},
    {"id": "CCB", "name": "China Construction Bank", "jurisdiction": "CN",
     "equity": 345.0, "debt": 4640.0, "bucket": 1},
    {"id": "ABC", "name": "Agricultural Bank of China", "jurisdiction": "CN",
     "equity": 290.0, "debt": 4380.0, "bucket": 1},
    {"id": "BOC", "name": "Bank of China", "jurisdiction": "CN",
     "equity": 270.0, "debt": 3700.0, "bucket": 1},
    {"id": "SANTAN", "name": "Banco Santander", "jurisdiction": "ES",
     "equity": 98.0, "debt": 1680.0, "bucket": 1},
    {"id": "UCG", "name": "UniCredit", "jurisdiction": "IT",
     "equity": 63.0, "debt": 860.0, "bucket": 1},
    {"id": "NDA", "name": "Nordea", "jurisdiction": "FI",
     "equity": 33.0, "debt": 550.0, "bucket": 1},
]


def compute_srisk(
    banks: Optional[list[dict[str, Any]]] = None,
    k: float = 0.08,
    lrmes_stress: float = 0.40,
) -> list[SRISKResult]:
    """Compute SRISK for all institutions.

    Args:
        banks: List of dicts with id, name, jurisdiction, equity, debt.
            Defaults to G-SIB data if None.
        k: Prudential capital ratio (Basel III: 8%).
        lrmes_stress: Long-run MES under 40% market decline (Brownlees & Engle 2017).

    Returns:
        List of SRISKResult sorted by SRISK descending.
    """
    if banks is None:
        banks = DEFAULT_GSIB_DATA

    results = []
    for bank in banks:
        equity = bank["equity"]
        debt = bank["debt"]
        # LRMES approximation: LRMES ≈ 1 - exp(-18 * MES_daily)
        # For stress scenario: use bucket-scaled LRMES
        bucket = bank.get("bucket", 1)
        lrmes = lrmes_stress * (1.0 + 0.1 * (bucket - 1))

        srisk_val = max(0.0, k * debt - equity * (1.0 - lrmes))
        results.append(SRISKResult(
            institution_id=bank["id"],
            institution_name=bank["name"],
            jurisdiction=bank["jurisdiction"],
            equity=equity,
            debt=debt,
            lrmes=round(lrmes, 4),
            srisk=round(srisk_val, 2),
            srisk_pct=0.0,
        ))

    total = sum(r.srisk for r in results)
    for r in results:
        r.srisk_pct = round(r.srisk / total * 100.0, 2) if total > 0 else 0.0

    results.sort(key=lambda r: r.srisk, reverse=True)
    return results


def compute_covar(
    banks: Optional[list[dict[str, Any]]] = None,
    system_var_95: float = 0.035,
) -> list[CoVaRResult]:
    """Compute CoVaR for all institutions.

    Simplified Adrian & Brunnermeier (2016): uses leverage ratio as proxy
    for conditional tail dependence.

    Args:
        banks: Bank data (defaults to G-SIB data).
        system_var_95: System-wide 95% VaR (baseline).

    Returns:
        List of CoVaRResult sorted by ΔCoVaR descending.
    """
    if banks is None:
        banks = DEFAULT_GSIB_DATA

    results = []
    for bank in banks:
        equity = bank["equity"]
        debt = bank["debt"]
        total_assets = equity + debt
        leverage = total_assets / equity if equity > 0 else 0.0

        # CoVaR ≈ system_VaR * (1 + β_i * stress_factor)
        # β_i proxied by leverage/median_leverage, capped to [0, 1]
        bucket = bank.get("bucket", 1)
        leverage_component = min(0.1 * leverage / 15.0, 0.5)
        bucket_component = min(0.05 * (bucket - 1), 0.2)
        stress_factor = min(leverage_component + bucket_component, 1.0)
        covar_95 = system_var_95 * (1.0 + stress_factor)
        delta_covar = covar_95 - system_var_95

        results.append(CoVaRResult(
            institution_id=bank["id"],
            institution_name=bank["name"],
            covar_95=round(covar_95, 6),
            delta_covar_95=round(delta_covar, 6),
        ))

    results.sort(key=lambda r: r.delta_covar_95, reverse=True)
    return results


def compute_mes(
    banks: Optional[list[dict[str, Any]]] = None,
    system_tail_loss: float = 0.06,
) -> list[MESResult]:
    """Compute Marginal Expected Shortfall for all institutions.

    Simplified Acharya et al. (2017): MES_i = E[r_i | r_system < VaR].
    Proxied by leverage-weighted tail sensitivity.

    Args:
        banks: Bank data (defaults to G-SIB data).
        system_tail_loss: System expected loss in tail (6% quarterly).

    Returns:
        List of MESResult sorted by MES descending (most negative = most exposed).
    """
    if banks is None:
        banks = DEFAULT_GSIB_DATA

    results = []
    for bank in banks:
        equity = bank["equity"]
        debt = bank["debt"]
        total_assets = equity + debt
        leverage = total_assets / equity if equity > 0 else 0.0

        # MES_i ≈ system_tail_loss * leverage_ratio / mean_leverage
        bucket = bank.get("bucket", 1)
        sensitivity = leverage / 12.0 * (1.0 + 0.15 * (bucket - 1))
        mes_val = -system_tail_loss * sensitivity  # negative = loss

        results.append(MESResult(
            institution_id=bank["id"],
            institution_name=bank["name"],
            mes=round(mes_val, 6),
        ))

    results.sort(key=lambda r: r.mes)  # most negative first
    return results


def build_systemic_risk_report(
    banks: Optional[list[dict[str, Any]]] = None,
) -> SystemicRiskReport:
    """Build complete systemic risk report.

    Args:
        banks: Bank data (defaults to G-SIB data).

    Returns:
        SystemicRiskReport with SRISK, CoVaR, MES for all institutions.
    """
    srisk_results = compute_srisk(banks)
    covar_results = compute_covar(banks)
    mes_results = compute_mes(banks)
    total_srisk = sum(r.srisk for r in srisk_results)

    return SystemicRiskReport(
        srisk=srisk_results,
        covar=covar_results,
        mes=mes_results,
        total_srisk=round(total_srisk, 2),
        system_var_95=0.035,
    )
