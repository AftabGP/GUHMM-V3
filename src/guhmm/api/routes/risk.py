"""Risk analytics routes — Sprint 34.

5 endpoints: options pricing, Greeks, VaR, systemic risk (all + single institution).
All Zone 3 post-processing — read FROM engine output, zero SFC risk.

References:
    - Black & Scholes (1973), Hull (2021) — options + Greeks
    - Jorion (2006), Rockafellar & Uryasev (2002) — VaR + CVaR
    - Brownlees & Engle (2017) — SRISK
    - Adrian & Brunnermeier (2016) — CoVaR
    - Acharya et al. (2017) — MES
"""

import logging
import re
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.models import (
    CoVaREntry,
    GreeksResponse,
    MESEntry,
    OptionPriceResponse,
    SRISKEntry,
    SystemicRiskResponse,
    VaRResponse,
)
from guhmm.risk.systemic_risk import (
    DEFAULT_GSIB_DATA,
    build_systemic_risk_report,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/risk", tags=["risk"])

# In-memory VaR store: run_id -> VaR data
_var_store: dict[str, dict[str, Any]] = {}

# Valid option types
_VALID_OPTION_TYPES = {"call", "put"}


def set_var_store(data: dict[str, dict[str, Any]]) -> None:
    """Set VaR store (for testing)."""
    _var_store.clear()
    _var_store.update(data)


def clear_var_store() -> None:
    """Clear VaR store."""
    _var_store.clear()


def _validate_positive(value: float, name: str) -> None:
    """Validate a parameter is positive."""
    if value <= 0:
        raise HTTPException(status_code=422, detail=f"{name} must be positive")


# ── Black-Scholes option pricing ──────────────────────────────


@router.get("/options/price", response_model=OptionPriceResponse)
async def get_option_price(
    spot: float = Query(..., description="Spot price", gt=0),
    strike: float = Query(..., description="Strike price", gt=0),
    time_to_expiry: float = Query(..., description="Time to expiration (years)", gt=0),
    risk_free_rate: float = Query(0.05, description="Risk-free rate (annualized)"),
    volatility: float = Query(..., description="Volatility (annualized)", gt=0),
    option_type: str = Query("call", description="Option type: call or put"),
) -> OptionPriceResponse:
    """Black-Scholes European option pricing.

    Reference: Black & Scholes (1973), JPE.
    """
    ot = option_type.lower()
    if ot not in _VALID_OPTION_TYPES:
        raise HTTPException(status_code=400, detail="option_type must be 'call' or 'put'")

    # Black-Scholes in Python (mirrors Julia OptionsPricerMod)
    import math
    S, K, T, r, sigma = spot, strike, time_to_expiry, risk_free_rate, volatility

    d1 = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)

    # Standard normal CDF (Abramowitz & Stegun 26.2.17)
    def phi(x: float) -> float:
        return 0.5 * math.erfc(-x / math.sqrt(2.0))

    if ot == "call":
        price = S * phi(d1) - K * math.exp(-r * T) * phi(d2)
    else:
        price = K * math.exp(-r * T) * phi(-d2) - S * phi(-d1)

    return OptionPriceResponse(
        option_type=ot,
        spot=S,
        strike=K,
        time_to_expiry=T,
        risk_free_rate=r,
        volatility=sigma,
        price=round(price, 6),
    )


@router.get("/options/greeks", response_model=GreeksResponse)
async def get_option_greeks(
    spot: float = Query(..., gt=0),
    strike: float = Query(..., gt=0),
    time_to_expiry: float = Query(..., gt=0),
    risk_free_rate: float = Query(0.05),
    volatility: float = Query(..., gt=0),
    option_type: str = Query("call"),
) -> GreeksResponse:
    """Compute all five Greeks: delta, gamma, vega, theta, rho.

    Reference: Hull (2021) Options, Futures, and Other Derivatives, 11th ed.
    """
    ot = option_type.lower()
    if ot not in _VALID_OPTION_TYPES:
        raise HTTPException(status_code=400, detail="option_type must be 'call' or 'put'")

    import math
    S, K, T, r, sigma = spot, strike, time_to_expiry, risk_free_rate, volatility
    sqrtT = math.sqrt(T)

    d1 = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * sqrtT)
    d2 = d1 - sigma * sqrtT

    def phi(x: float) -> float:
        return 0.5 * math.erfc(-x / math.sqrt(2.0))

    def pdf_n(x: float) -> float:
        return math.exp(-0.5 * x**2) / math.sqrt(2 * math.pi)

    phi_d1 = pdf_n(d1)
    Nd1 = phi(d1)
    Nd2 = phi(d2)

    gamma = phi_d1 / (S * sigma * sqrtT)
    vega = S * phi_d1 * sqrtT / 100.0

    if ot == "call":
        delta = Nd1
        theta = (-S * phi_d1 * sigma / (2.0 * sqrtT)
                 - r * K * math.exp(-r * T) * Nd2) / 365.0
        rho = K * T * math.exp(-r * T) * Nd2 / 100.0
    else:
        delta = Nd1 - 1.0
        theta = (-S * phi_d1 * sigma / (2.0 * sqrtT)
                 + r * K * math.exp(-r * T) * phi(-d2)) / 365.0
        rho = -K * T * math.exp(-r * T) * phi(-d2) / 100.0

    return GreeksResponse(
        option_type=ot,
        delta=round(delta, 6),
        gamma=round(gamma, 6),
        vega=round(vega, 6),
        theta=round(theta, 6),
        rho=round(rho, 6),
    )


# ── VaR per run ───────────────────────────────────────────────


@router.get("/var/{run_id}", response_model=VaRResponse)
async def get_var(run_id: str) -> VaRResponse:
    """Value-at-Risk and Expected Shortfall for a simulation run.

    Computed from Monte Carlo output (historical simulation method).
    Reference: Jorion (2006), Rockafellar & Uryasev (2002).
    """
    if not re.match(r"^[a-f0-9\-]{36}$", run_id):
        raise HTTPException(status_code=400, detail="Invalid run_id format")

    if run_id in _var_store:
        data = _var_store[run_id]
        return VaRResponse(
            run_id=run_id,
            var_95=data.get("var_95", 0.0),
            var_99=data.get("var_99", 0.0),
            cvar_95=data.get("cvar_95", 0.0),
            cvar_99=data.get("cvar_99", 0.0),
            method=data.get("method", "historical_simulation"),
        )

    raise HTTPException(status_code=404, detail="Run not found or VaR not computed")


# ── Systemic risk ─────────────────────────────────────────────


@router.get("/systemic", response_model=SystemicRiskResponse)
async def get_systemic_risk() -> SystemicRiskResponse:
    """SRISK, CoVaR, and MES for all 29 G-SIBs.

    References:
        - Brownlees & Engle (2017) SRISK
        - Adrian & Brunnermeier (2016) CoVaR
        - Acharya et al. (2017) MES
    """
    report = build_systemic_risk_report()

    return SystemicRiskResponse(
        srisk=[SRISKEntry(
            institution_id=r.institution_id,
            institution_name=r.institution_name,
            jurisdiction=r.jurisdiction,
            equity=r.equity,
            debt=r.debt,
            lrmes=r.lrmes,
            srisk=r.srisk,
            srisk_pct=r.srisk_pct,
        ) for r in report.srisk],
        covar=[CoVaREntry(
            institution_id=r.institution_id,
            institution_name=r.institution_name,
            covar_95=r.covar_95,
            delta_covar_95=r.delta_covar_95,
        ) for r in report.covar],
        mes=[MESEntry(
            institution_id=r.institution_id,
            institution_name=r.institution_name,
            mes=r.mes,
        ) for r in report.mes],
        total_srisk=report.total_srisk,
        system_var_95=report.system_var_95,
    )


@router.get("/systemic/{institution_id}")
async def get_institution_systemic_risk(institution_id: str) -> dict[str, Any]:
    """Systemic risk metrics for a single institution."""
    if not re.match(r"^[A-Z0-9_]{1,20}$", institution_id):
        raise HTTPException(status_code=400, detail="Invalid institution_id format")

    report = build_systemic_risk_report()

    srisk = next((r for r in report.srisk if r.institution_id == institution_id), None)
    covar = next((r for r in report.covar if r.institution_id == institution_id), None)
    mes = next((r for r in report.mes if r.institution_id == institution_id), None)

    if srisk is None:
        raise HTTPException(status_code=404, detail="Institution not found")

    return {
        "institution_id": institution_id,
        "institution_name": srisk.institution_name,
        "jurisdiction": srisk.jurisdiction,
        "srisk": srisk.srisk,
        "srisk_pct": srisk.srisk_pct,
        "covar_95": covar.covar_95 if covar else None,
        "delta_covar_95": covar.delta_covar_95 if covar else None,
        "mes": mes.mes if mes else None,
    }
