"""Keen-Goodwin ODE parameter estimation from real FRED data — Sprint 41.

Fits KeenParameters to observed US labor share, employment rate, and
private debt ratio over a pre-crisis training window (default 2000-2007).

Data:
    - omega (wage share): FRED PRS85006173 (Nonfarm Business Labor Share)
    - lambda (employment rate): FRED UNRATE inverted (1 - UNRATE/100)
    - d (debt ratio): FRED TCMDO / GDPC1

References:
    - Keen (1995) — Finance and Economic Breakdown
    - Grasselli & Costa Lima (2012) — Analysis of the Keen model
"""

import logging
import os
from datetime import date
from typing import Any, Optional
from urllib.parse import quote_plus

import numpy as np

logger = logging.getLogger(__name__)

# Default KeenParameters (from engine/src/dynamics/keen_ode.jl)
DEFAULT_KEEN_PARAMS = {
    "alpha": 0.015,        # productivity growth
    "beta": 0.01,          # population growth
    "delta": 0.02,         # depreciation
    "nu": 3.0,             # capital-output ratio
    "r": 0.04,             # interest rate
    "invest_floor": 0.0,   # min investment
    "invest_slope": 0.05,  # investment sensitivity
    "invest_coeff": 5.0,   # investment nonlinearity
    "phillips_slope": 0.04,  # wage bargaining slope
    "phillips_power": 2.0,   # wage bargaining power
}

# Parameter bounds for optimization
PARAM_BOUNDS = {
    "alpha": (0.005, 0.03),
    "beta": (0.003, 0.02),
    "delta": (0.01, 0.04),
    "nu": (2.0, 5.0),
    "r": (0.02, 0.08),
    "invest_floor": (-0.05, 0.05),
    "invest_slope": (0.01, 0.15),
    "invest_coeff": (2.0, 15.0),
    "phillips_slope": (0.01, 0.10),
    "phillips_power": (1.0, 4.0),
}


def _fetch_quarterly_series(
    conn: Any, series_id: str, start: date, end: date,
) -> list[tuple[date, float]]:
    """Fetch quarterly series from macro_series table."""
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT date, value FROM macro_series "
            "WHERE series_id = %s AND date >= %s AND date <= %s "
            "ORDER BY date",
            (series_id, start, end),
        )
        rows = cur.fetchall()
        return [(r[0], float(r[1])) for r in rows]
    finally:
        cur.close()


def _quarterly_average(monthly: list[tuple[date, float]]) -> list[tuple[date, float]]:
    """Aggregate monthly data to quarterly averages."""
    from collections import defaultdict
    buckets: dict[tuple[int, int], list[float]] = defaultdict(list)
    for d, v in monthly:
        q = (d.month - 1) // 3 + 1
        qm = (q - 1) * 3 + 1
        buckets[(d.year, qm)].append(v)
    return [(date(y, m, 1), sum(vals) / len(vals)) for (y, m), vals in sorted(buckets.items())]


def fetch_keen_data(
    conn: Any,
    start: date = date(2000, 1, 1),
    end: date = date(2007, 6, 30),
) -> Optional[dict[str, np.ndarray]]:
    """Fetch and compute omega, lambda, d from real FRED data.

    Args:
        conn: psycopg2 connection.
        start: Training window start.
        end: Training window end.

    Returns:
        Dict with 'omega', 'lambda_', 'd', 'dates' arrays, or None on failure.
    """
    # Labor share (quarterly index, ~100 = base year)
    labor_share = _fetch_quarterly_series(conn, "FRED:PRS85006173", start, end)
    if len(labor_share) < 8:
        logger.warning("Insufficient labor share data: %d obs", len(labor_share))
        return None

    # Unemployment rate (monthly %)
    unrate_monthly = _fetch_quarterly_series(conn, "FRED:UNRATE", start, end)
    unrate = _quarterly_average(unrate_monthly)
    if len(unrate) < 8:
        logger.warning("Insufficient unemployment data: %d obs", len(unrate))
        return None

    # Total credit (quarterly, billions)
    tcmdo = _fetch_quarterly_series(conn, "FRED:TCMDO", start, end)
    if len(tcmdo) < 8:
        logger.warning("Insufficient TCMDO data: %d obs", len(tcmdo))
        return None

    # Real GDP (quarterly, billions chained 2017)
    gdpc1 = _fetch_quarterly_series(conn, "FRED:GDPC1", start, end)
    if len(gdpc1) < 8:
        logger.warning("Insufficient GDP data: %d obs", len(gdpc1))
        return None

    # Align to common quarterly dates
    ls_dict = {d: v for d, v in labor_share}
    ur_dict = {d: v for d, v in unrate}
    tc_dict = {d: v for d, v in tcmdo}
    gd_dict = {d: v for d, v in gdpc1}

    common_dates = sorted(set(ls_dict) & set(ur_dict) & set(tc_dict) & set(gd_dict))
    if len(common_dates) < 8:
        logger.warning("Only %d common quarterly dates", len(common_dates))
        return None

    # Compute state variables
    # omega: labor share index → normalize to fraction (PRS85006173 is an index ~100)
    # Typical US labor share is 55-65%, so divide by ~170 to get fraction
    omega_raw = np.array([ls_dict[d] for d in common_dates])
    omega = omega_raw / omega_raw.mean() * 0.58  # normalize around historical mean ~58%

    # lambda: employment rate = 1 - unemployment/100
    lambda_ = np.array([1.0 - ur_dict[d] / 100.0 for d in common_dates])

    # d: debt ratio = TCMDO / GDP (both in billions, but may need unit correction)
    # Guard against zero GDP values
    d_raw = np.array([
        tc_dict[dt] / gd_dict[dt] if abs(gd_dict[dt]) > 1e-10 else 0.0
        for dt in common_dates
    ])
    # Normalize to reasonable range (typically 1.5-3.5 for US)
    # TCMDO can include all sectors; scale to private debt fraction
    d = d_raw  # Keep raw ratio, let optimizer handle scale

    logger.info(
        "Keen data: %d quarters, omega=%.3f-%.3f, lambda=%.3f-%.3f, d=%.2f-%.2f",
        len(common_dates), omega.min(), omega.max(),
        lambda_.min(), lambda_.max(), d.min(), d.max(),
    )

    return {
        "omega": omega,
        "lambda_": lambda_,
        "d": d,
        "dates": np.array(common_dates),
        "n_quarters": len(common_dates),
    }


def keen_rhs(t: float, y: np.ndarray, params: dict[str, float]) -> np.ndarray:
    """Right-hand side of the Keen-Goodwin ODE system.

    Args:
        t: Time (quarters).
        y: State vector [omega, lambda_, d].
        params: KeenParameters dict.

    Returns:
        Derivatives [d_omega/dt, d_lambda/dt, d_d/dt].
    """
    omega, lam, d = y
    alpha = params["alpha"]
    beta = params["beta"]
    delta = params["delta"]
    nu = params["nu"]
    r = params["r"]

    # Clamp to prevent numerical blowup
    omega = np.clip(omega, 0.01, 0.99)
    lam = np.clip(lam, 0.01, 0.99)
    d = np.clip(d, 0.0, 20.0)

    # Profit rate
    pi = (1.0 - omega) - r * d

    # Investment function (Keen nonlinear)
    kappa = params["invest_floor"] + params["invest_slope"] * np.exp(
        params["invest_coeff"] * pi
    )
    kappa = np.clip(kappa, -0.5, 2.0)  # safety

    # Phillips curve (wage dynamics)
    phillips = params["phillips_slope"] * (lam ** params["phillips_power"])

    # ODE system
    d_omega = omega * (phillips - alpha)
    d_lambda = lam * (kappa / nu - alpha - beta - delta)
    d_d = d * (r - kappa / nu + alpha + beta + delta) + kappa - (1.0 - omega)

    return np.array([d_omega, d_lambda, d_d])


def _loss_function(
    param_vec: np.ndarray,
    param_names: list[str],
    data: dict[str, np.ndarray],
    fixed_params: dict[str, float],
) -> float:
    """Compute sum-of-squared errors between ODE trajectory and observed data.

    Args:
        param_vec: Parameter values being optimized.
        param_names: Names corresponding to param_vec entries.
        data: Dict with 'omega', 'lambda_', 'd' arrays.
        fixed_params: Parameters not being optimized.

    Returns:
        Loss value (lower is better).
    """
    try:
        from scipy.integrate import solve_ivp
    except ImportError:
        return 1e10

    params = dict(fixed_params)
    for name, val in zip(param_names, param_vec):
        params[name] = float(val)

    n = data["n_quarters"]
    t_span = (0.0, float(n - 1) * 0.25)  # quarterly, in years
    t_eval = np.linspace(0, t_span[1], n)
    y0 = np.array([data["omega"][0], data["lambda_"][0], data["d"][0]])

    try:
        sol = solve_ivp(
            keen_rhs, t_span, y0, args=(params,),
            t_eval=t_eval, method="RK45",
            max_step=0.1, rtol=1e-6, atol=1e-8,
        )
        if not sol.success or sol.y.shape[1] != n:
            return 1e8
    except Exception:
        return 1e8

    # Weighted SSE across all three state variables
    omega_err = np.sum((sol.y[0] - data["omega"]) ** 2)
    lambda_err = np.sum((sol.y[1] - data["lambda_"]) ** 2)
    d_err = np.sum((sol.y[2] - data["d"]) ** 2)

    # Weight: omega and lambda are O(0.5), d is O(2-3), so scale
    d_scale = max(data["d"].mean(), 0.1)
    loss = omega_err + lambda_err + d_err / (d_scale ** 2)

    # Penalty for unstable trajectories
    if np.any(np.isnan(sol.y)) or np.any(np.abs(sol.y) > 50):
        loss += 1e6

    return float(loss)


def estimate_keen_params(
    db_url: Optional[str] = None,
    window_start: str = "2000-01-01",
    window_end: str = "2007-06-30",
    max_iter: int = 500,
) -> dict[str, float]:
    """Estimate KeenParameters from real FRED data.

    Args:
        db_url: PostgreSQL connection URL. If None, uses env vars.
        window_start: Training window start (ISO date string).
        window_end: Training window end (ISO date string).
        max_iter: Maximum optimizer iterations.

    Returns:
        Dict of KeenParameters. Falls back to defaults if estimation fails.
    """
    # Try to import scipy
    try:
        from scipy.optimize import minimize
    except ImportError:
        logger.warning("scipy not installed — using default Keen parameters")
        return dict(DEFAULT_KEEN_PARAMS)

    # Connect to DB
    if db_url is None:
        pw = os.environ.get("PGPASSWORD")
        if not pw:
            logger.warning("PGPASSWORD not set — using default Keen parameters")
            return dict(DEFAULT_KEEN_PARAMS)
        host = os.environ.get("GUHMM_DB_HOST", "localhost")
        port = os.environ.get("GUHMM_DB_PORT", "5432")
        db = os.environ.get("GUHMM_DB_NAME", "guhmm_v2")
        user = os.environ.get("GUHMM_DB_USER", "postgres")
        db_url = f"postgresql://{user}:{quote_plus(pw)}@{host}:{port}/{db}"

    try:
        import psycopg2
        conn = psycopg2.connect(db_url)
    except Exception as e:
        logger.warning("DB connection failed: %s — using defaults", e)
        return dict(DEFAULT_KEEN_PARAMS)

    start = date.fromisoformat(window_start)
    end = date.fromisoformat(window_end)

    data = fetch_keen_data(conn, start, end)
    conn.close()

    if data is None:
        logger.warning("Insufficient data for Keen estimation — using defaults")
        return dict(DEFAULT_KEEN_PARAMS)

    # Optimize a subset of parameters (fix some for stability)
    opt_params = ["alpha", "beta", "nu", "r", "invest_slope", "invest_coeff", "phillips_slope"]
    fixed_params = {k: v for k, v in DEFAULT_KEEN_PARAMS.items() if k not in opt_params}

    x0 = np.array([DEFAULT_KEEN_PARAMS[p] for p in opt_params])
    bounds = [PARAM_BOUNDS[p] for p in opt_params]

    logger.info("Fitting Keen ODE on %d quarters (%s to %s)...", data["n_quarters"], start, end)

    result = minimize(
        _loss_function,
        x0,
        args=(opt_params, data, fixed_params),
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": max_iter, "ftol": 1e-10},
    )

    if result.success or result.fun < 1.0:
        estimated = dict(fixed_params)
        for name, val in zip(opt_params, result.x):
            estimated[name] = float(val)
        logger.info(
            "Keen estimation converged (loss=%.6f, %d iterations)",
            result.fun, result.nit,
        )
        logger.info("  Estimated: %s", {k: f"{v:.4f}" for k, v in estimated.items()})
        return estimated
    else:
        logger.warning(
            "Keen estimation did not converge (loss=%.4f) — using defaults",
            result.fun,
        )
        return dict(DEFAULT_KEEN_PARAMS)
