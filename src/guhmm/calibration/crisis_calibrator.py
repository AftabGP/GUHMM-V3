"""Crisis-specific Black-it calibration — Sprint 47.

Orchestrates crisis-specific calibration so the Keen-Goodwin ODE produces
GDP trajectories matching the severity and timing of historical episodes.

Sprint 42 results showed the Keen-Goodwin ODE's stable equilibrium absorbed
shocks: GFC 0%, Euro 0% GDP match. Root cause: ODE was isolated from the
financial agent layer. Sprints 43-46 closed all feedback loops:
  - Sprint 43: r_eff coupling (credit spread → ODE interest rate)
  - Sprint 44: ShockProfile multi-quarter stress (Kindleberger 1978)
  - Sprint 45: 4-channel contagion coupling
  - Sprint 46: Bank failure/resolution + strategic lending

Sprint 47 re-calibrates with ALL Phase E mechanisms active:
  - enable_coupled_dynamics=true (r_eff feeds into Keen ODE)
  - shock_profile per episode (multi-quarter stress trajectory)
  - enable_strategic_lending=true (CET1-conditional lending)
  - enable_bank_failure=true (bank resolution under stress)

5 mandatory + 5 expanded episodes (10 total).

References:
    - Bianchi et al. (2022) — Black-it JOSS paper
    - Platt (2020) — ABM calibration methods comparison
    - Recchioni et al. (2015) — crisis-period moment matching
    - Dosi et al. (2015) — crisis-specific ABM calibration
    - Grasselli & Costa Lima (2012) — Keen model equilibria analysis
    - Laeven & Valencia (2018) — crisis severity benchmarks (IMF WP/18/206)
    - Kindleberger (1978) — crisis lifecycle phases
    - Adrian & Shin (2010) — procyclical leverage
    - Battiston et al. (2012) — bank failure cascades
    - Cont & Schaanning (2017) — fire sale contagion
"""

import logging
import subprocess
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Optional

import numpy as np

from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
from guhmm.calibration.loss_functions import trajectory_loss
from guhmm.calibration.parameter_space import CalibrationBounds, build_calibration_bounds
from guhmm.pipeline.crisis_dates import CrisisEpisode, get_crisis_by_id

logger = logging.getLogger(__name__)


# ── Crisis Episode Calibration Specs ──────────────────────────────────

@dataclass(frozen=True)
class CrisisCalibrationSpec:
    """Specification for calibrating one crisis episode.

    Attributes:
        crisis_id: Episode identifier from crisis_dates.py.
        training_start: Start of pre-crisis training window.
        training_end: End of training window (just before crisis onset).
        validation_start: Start of crisis validation window.
        validation_end: End of crisis validation window.
        observed_gdp_decline: Peak-to-trough GDP decline (negative %).
        param_names: Which parameters to calibrate for this episode.
        param_overrides: Fixed parameter overrides (system toggles, etc.).
        n_rounds: Black-it calibration rounds.
        batch_size: Proposals per round.
    """

    crisis_id: str
    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    observed_gdp_decline: float
    param_names: list[str]
    param_overrides: dict[str, float]
    n_rounds: int = 20
    batch_size: int = 8


# Base param_overrides shared by all crisis episodes.
# Sprint 47: ALL Phase E feedback loops active for every calibration run.
_BASE_OVERRIDES: dict[str, object] = {
    "enable_nbfi": 1.0,
    "enable_real_estate": 1.0,
    "enable_fx": 1.0,
    "enable_production_network": 1.0,
    # Sprint 43: credit-GDP feedback loop
    "enable_coupled_dynamics": 1.0,
    # Sprint 46: agent heterogeneity + bank failure
    "enable_strategic_lending": 1.0,
    "enable_bank_failure": 1.0,
}


def _overrides(quarters: int, **extra: object) -> dict[str, object]:
    """Build param_overrides = base + quarters + episode-specific extras."""
    return {**_BASE_OVERRIDES, "quarters": quarters, **extra}


# 5 mandatory + 5 expanded crisis calibration specifications.
# Sprint 47: Phase E mechanisms active, shock_profile_name for multi-quarter stress.
CRISIS_SPECS: dict[str, CrisisCalibrationSpec] = {
    # ── 5 Mandatory Episodes (Sprint 42 → 47 recalibration) ──────
    "gfc_2008": CrisisCalibrationSpec(
        crisis_id="gfc_2008",
        training_start=date(2002, 1, 1),
        training_end=date(2007, 6, 30),
        validation_start=date(2007, 7, 1),
        validation_end=date(2009, 6, 30),
        observed_gdp_decline=-4.3,  # IMF WEO April 2009
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "sovereign_risk_weight", "dti_limit", "lending_dampening",
            "fire_sale_discount",
        ],
        param_overrides=_overrides(
            32,
            shock_profile_name="gfc_2008",
            enable_reflexivity=1.0,
        ),
    ),
    "euro_crisis_2010": CrisisCalibrationSpec(
        crisis_id="euro_crisis_2010",
        training_start=date(2007, 1, 1),
        training_end=date(2009, 12, 31),
        validation_start=date(2010, 1, 1),
        validation_end=date(2013, 3, 31),
        observed_gdp_decline=-5.8,  # Laeven & Valencia 2018, EU periphery
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "sovereign_risk_weight", "insurance_spread_charge",
            "lending_dampening",
        ],
        param_overrides=_overrides(
            52,
            shock_profile_name="euro_crisis_2010",
        ),
    ),
    "em_taper_2013": CrisisCalibrationSpec(
        crisis_id="em_taper_2013",
        training_start=date(2010, 1, 1),
        training_end=date(2013, 3, 31),
        validation_start=date(2013, 4, 1),
        validation_end=date(2014, 3, 31),
        observed_gdp_decline=-1.2,  # IMF WEO 2014, EM aggregate
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "lending_dampening",
        ],
        param_overrides=_overrides(
            16,
            shock_profile_name="em_taper_2013",
        ),
    ),
    "covid_2020": CrisisCalibrationSpec(
        crisis_id="covid_2020",
        training_start=date(2017, 1, 1),
        training_end=date(2019, 12, 31),
        validation_start=date(2020, 1, 1),
        validation_end=date(2020, 12, 31),
        observed_gdp_decline=-10.1,  # FRED GDPC1, Q2 2020 annualized
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "pn_shock_sector", "pn_shock_magnitude",
        ],
        param_overrides=_overrides(
            16,
            shock_profile_name="covid_2020",
            pn_shock_quarter=4,  # Q2 2020 supply shock
        ),
    ),
    "energy_2022": CrisisCalibrationSpec(
        crisis_id="energy_2022",
        training_start=date(2020, 1, 1),
        training_end=date(2021, 12, 31),
        validation_start=date(2022, 1, 1),
        validation_end=date(2022, 12, 31),
        observed_gdp_decline=-0.4,  # ECB projections, Euro area
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "energy_shock_magnitude", "energy_shock_quarter",
        ],
        param_overrides=_overrides(
            16,
            shock_profile_name="energy_2022",
        ),
    ),
    # ── 5 Expanded Episodes (Sprint 47 new) ──────────────────────
    "asian_1997": CrisisCalibrationSpec(
        crisis_id="asian_1997",
        training_start=date(1994, 1, 1),
        training_end=date(1997, 3, 31),
        validation_start=date(1997, 7, 1),
        validation_end=date(1998, 12, 31),
        observed_gdp_decline=-7.4,  # Radelet & Sachs (1998), Thailand
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
        param_overrides=_overrides(24),
    ),
    "ltcm_1998": CrisisCalibrationSpec(
        crisis_id="ltcm_1998",
        training_start=date(1996, 1, 1),
        training_end=date(1998, 6, 30),
        validation_start=date(1998, 7, 1),
        validation_end=date(1999, 3, 31),
        observed_gdp_decline=-0.5,  # US GDP mild, systemic risk severe
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
        param_overrides=_overrides(12),
    ),
    "dotcom_2000": CrisisCalibrationSpec(
        crisis_id="dotcom_2000",
        training_start=date(1998, 1, 1),
        training_end=date(2000, 3, 31),
        validation_start=date(2000, 4, 1),
        validation_end=date(2001, 12, 31),
        observed_gdp_decline=-0.3,  # NBER: mild recession
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
        param_overrides=_overrides(28),
    ),
    "china_2015": CrisisCalibrationSpec(
        crisis_id="china_2015",
        training_start=date(2013, 1, 1),
        training_end=date(2015, 5, 31),
        validation_start=date(2015, 6, 1),
        validation_end=date(2016, 3, 31),
        observed_gdp_decline=-1.0,  # IMF WEO 2016, EM spillover
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
        param_overrides=_overrides(12),
    ),
    "repo_2019": CrisisCalibrationSpec(
        crisis_id="repo_2019",
        training_start=date(2018, 1, 1),
        training_end=date(2019, 8, 31),
        validation_start=date(2019, 9, 1),
        validation_end=date(2019, 12, 31),
        observed_gdp_decline=-0.1,  # Fed intervention prevented GDP impact
        param_names=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
        param_overrides=_overrides(8),
    ),
}


def _get_git_commit() -> Optional[str]:
    """Get current git commit hash, or None if unavailable."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()[:40]
    except Exception:
        pass
    return None


def build_crisis_bounds(spec: CrisisCalibrationSpec) -> CalibrationBounds:
    """Build calibration bounds for a specific crisis episode.

    Uses the subset of parameters specified in the crisis spec,
    with the full registry providing bounds.

    Args:
        spec: Crisis calibration specification.

    Returns:
        CalibrationBounds restricted to the crisis-relevant parameters.
    """
    return build_calibration_bounds(param_names=spec.param_names)


def build_target_gdp_trajectory(
    spec: CrisisCalibrationSpec,
    conn: Optional[Any] = None,
) -> np.ndarray:
    """Build the observed GDP trajectory for a crisis episode.

    If a DB connection with real macro data is available, fetches FRED:GDPC1.
    Otherwise generates a synthetic decline trajectory from the known
    peak-to-trough decline.

    Args:
        spec: Crisis calibration specification.
        conn: Optional psycopg2 connection.

    Returns:
        Quarterly GDP index array (base 100) for the validation window.
    """
    n_quarters = _quarters_between(spec.validation_start, spec.validation_end)

    # Try real data first
    if conn is not None:
        try:
            trajectory = _fetch_gdp_trajectory(conn, spec)
            if trajectory is not None and len(trajectory) >= n_quarters:
                return trajectory[:n_quarters]
        except Exception as e:
            logger.warning("Failed to fetch real GDP for %s: %s", spec.crisis_id, e)

    # Synthetic fallback: smooth decline to trough then partial recovery
    decline_pct = spec.observed_gdp_decline / 100.0  # e.g., -0.043 for GFC
    trough_q = max(1, n_quarters // 2)
    trajectory = np.ones(n_quarters) * 100.0

    for i in range(1, n_quarters):
        if i <= trough_q:
            # Linear decline to trough
            trajectory[i] = 100.0 * (1.0 + decline_pct * (i / trough_q))
        else:
            # Partial recovery (half the decline recovers)
            recovery_frac = (i - trough_q) / max(1, n_quarters - trough_q)
            trajectory[i] = trajectory[trough_q] * (
                1.0 - 0.5 * decline_pct * recovery_frac
            )

    return trajectory


def _fetch_gdp_trajectory(
    conn: Any,
    spec: CrisisCalibrationSpec,
) -> Optional[np.ndarray]:
    """Fetch quarterly GDPC1 values for the validation window.

    Args:
        conn: psycopg2 connection.
        spec: Crisis specification.

    Returns:
        GDP index array (rebased to 100 at start) or None.
    """
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT value FROM macro_series "
            "WHERE series_id = %s AND date >= %s AND date <= %s "
            "ORDER BY date ASC",
            ("FRED:GDPC1", spec.validation_start, spec.validation_end),
        )
        rows = cur.fetchall()
    finally:
        cur.close()

    if len(rows) < 2:
        return None

    values = np.array([float(r[0]) for r in rows])
    # Rebase to 100 at start
    return values / values[0] * 100.0


def _quarters_between(start: date, end: date) -> int:
    """Count quarters between two dates."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    return max(1, months // 3)


def calibrate_crisis(
    spec: CrisisCalibrationSpec,
    bridge: Any,
    conn: Optional[Any] = None,
) -> dict[str, Any]:
    """Run Black-it calibration for a single crisis episode.

    Args:
        spec: Crisis calibration specification.
        bridge: JuliaBridge or SubprocessBridge instance.
        conn: Optional psycopg2 connection for real data + result storage.

    Returns:
        Dict with calibration results: best_params, best_loss,
        simulated_gdp_decline, observed_gdp_decline, crisis_id, etc.
    """
    logger.info("Starting calibration for %s", spec.crisis_id)

    # Build target trajectory
    target_gdp = build_target_gdp_trajectory(spec, conn)

    # Build parameter bounds
    bounds = build_crisis_bounds(spec)

    # Model function: runs Julia simulation, returns GDP trajectory + Sprint 47 metrics.
    #
    # Key design: coupled dynamics cause an initial GDP spike (low r_eff →
    # high Keen investment → GDP overshoots before shock hits). The decline
    # portion is extracted by rebasing to the pre-shock peak. This mirrors
    # the peak-to-trough measurement used in the Julia tests (T254/T257).
    def model_func(params: dict[str, Any]) -> dict[str, Any]:
        # Merge calibrated params with fixed overrides
        full_params = {**params, **spec.param_overrides}

        # Ensure integer params are integers (bridge also handles this,
        # but belt-and-suspenders for safety)
        for key in ("stress_quarter", "quarters", "pn_shock_sector",
                     "pn_shock_quarter", "energy_shock_quarter"):
            if key in full_params:
                full_params[key] = int(round(full_params[key]))

        result = bridge.run_simulation(full_params)

        # Extract raw GDP
        gdp_raw = np.array(result.get("gdp", [100.0]))

        # Rebase to pre-shock peak (coupled dynamics produce initial spike)
        # Find peak in first half (pre-stress), measure decline from there
        half = max(2, len(gdp_raw) // 2)
        peak_idx = int(np.argmax(gdp_raw[:half]))
        peak_val = gdp_raw[peak_idx]

        # Rebase: peak = 100, trajectory from peak onward
        if abs(peak_val) > 1e-10:
            gdp_rebased = gdp_raw[peak_idx:] / peak_val * 100.0
        else:
            gdp_rebased = gdp_raw / gdp_raw[0] * 100.0

        # Also compute full trajectory rebased to Q1 for raw storage
        gdp_full = gdp_raw / gdp_raw[0] * 100.0 if abs(gdp_raw[0]) > 1e-10 else gdp_raw

        return {
            "gdp": gdp_rebased,           # decline portion for loss comparison
            "gdp_full": gdp_full.tolist(), # full trajectory for diagnostics
            "peak_quarter": int(peak_idx + 1),
            # Sprint 47: additional metrics for hypothesis testing
            "r_eff": result.get("r_eff", []),
            "fci": result.get("fci", []),
            "cet1_ratio": result.get("cet1_ratio", []),
            "shock_magnitude": result.get("shock_magnitude", []),
            "active_bank_count": result.get("active_bank_count", 29),
            "total_bank_count": result.get("total_bank_count", 29),
        }

    # Create calibrator
    calibrator = GUHMMCalibrator(
        model_func=model_func,
        bounds=bounds,
        target_series={"gdp": target_gdp},
        n_rounds=spec.n_rounds,
        batch_size=spec.batch_size,
        seed=42,
    )

    # Run calibration
    cal_result = calibrator.run_calibration()

    # Compute simulated GDP decline (peak-to-trough) + Sprint 47 metrics
    best_config = cal_result.get("best_config", {})
    sim_decline = 0.0
    max_r_eff = 0.0
    max_fci = 0.0
    min_cet1 = 1.0
    active_banks = 29
    total_banks = 29
    peak_quarter = 1

    if best_config:
        sim_result = model_func(best_config)
        # GDP is already rebased to peak=100 (decline portion)
        sim_gdp = np.array(sim_result.get("gdp", [100.0]))
        # Peak-to-trough: minimum relative to 100 (the peak)
        sim_decline = float(np.min(sim_gdp) - 100.0)
        peak_quarter = int(sim_result.get("peak_quarter", 1))

        # Sprint 47: extract feedback loop metrics for hypothesis testing
        r_eff_arr = np.array(sim_result.get("r_eff", [0.0]))
        fci_arr = np.array(sim_result.get("fci", [0.0]))
        cet1_arr = np.array(sim_result.get("cet1_ratio", [1.0]))
        max_r_eff = float(np.max(r_eff_arr)) if len(r_eff_arr) > 0 else 0.0
        max_fci = float(np.max(fci_arr)) if len(fci_arr) > 0 else 0.0
        min_cet1 = float(np.min(cet1_arr)) if len(cet1_arr) > 0 else 1.0
        active_banks = int(sim_result.get("active_bank_count", 29))
        total_banks = int(sim_result.get("total_bank_count", 29))

    result = {
        "crisis_id": spec.crisis_id,
        "best_params": cal_result.get("best_params"),
        "best_loss": cal_result.get("best_loss", float("inf")),
        "best_config": cal_result.get("best_config"),
        "n_evaluations": cal_result.get("n_evaluations", 0),
        "observed_gdp_decline": spec.observed_gdp_decline,
        "simulated_gdp_decline": sim_decline,
        "training_window": f"{spec.training_start} to {spec.training_end}",
        "validation_window": f"{spec.validation_start} to {spec.validation_end}",
        "method": cal_result.get("method", "blackit"),
        "param_names": cal_result.get("param_names", spec.param_names),
        # Sprint 47: Phase E feedback loop metrics
        "max_r_eff": max_r_eff,
        "max_fci": max_fci,
        "min_cet1": min_cet1,
        "active_banks": active_banks,
        "total_banks": total_banks,
        "peak_quarter": peak_quarter,
        "banks_failed": total_banks - active_banks,
        "phase_e_mechanisms": {
            "coupled_dynamics": True,
            "shock_profile": spec.param_overrides.get("shock_profile_name"),
            "strategic_lending": True,
            "bank_failure": True,
        },
    }

    # Store to database if available
    if conn is not None:
        _store_calibration_result(conn, spec, result)

    logger.info(
        "Calibration %s complete: loss=%.4f, sim_decline=%.2f%% (observed=%.2f%%)",
        spec.crisis_id, result["best_loss"],
        result["simulated_gdp_decline"], spec.observed_gdp_decline,
    )

    return result


def _store_calibration_result(
    conn: Any,
    spec: CrisisCalibrationSpec,
    result: dict[str, Any],
) -> None:
    """Store calibration result in crisis_calibration_runs table.

    Args:
        conn: psycopg2 connection.
        spec: Crisis specification.
        result: Calibration result dict.
    """
    import json

    git_commit = _get_git_commit()
    best_params_json = json.dumps(
        result.get("best_config") or result.get("best_params")
    )

    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO crisis_calibration_runs "
            "(crisis_id, best_params, best_loss, n_evaluations, "
            "observed_gdp_decline, simulated_gdp_decline, "
            "training_window_start, training_window_end, "
            "validation_window_start, validation_window_end, "
            "method, git_commit, notes) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                spec.crisis_id,
                best_params_json,
                result["best_loss"],
                result["n_evaluations"],
                spec.observed_gdp_decline,
                result["simulated_gdp_decline"],
                spec.training_start,
                spec.training_end,
                spec.validation_start,
                spec.validation_end,
                result.get("method", "blackit"),
                git_commit,
                f"Sprint 47 crisis calibration for {spec.crisis_id} (Phase E mechanisms active)",
            ),
        )
        conn.commit()
        logger.info("Stored calibration result for %s in database", spec.crisis_id)
    except Exception as e:
        conn.rollback()
        logger.warning("Failed to store calibration result: %s", e)
    finally:
        cur.close()


def calibrate_all_crises(
    bridge: Any,
    conn: Optional[Any] = None,
    crisis_ids: Optional[list[str]] = None,
) -> list[dict[str, Any]]:
    """Run calibration for all (or specified) crisis episodes.

    Args:
        bridge: JuliaBridge or SubprocessBridge instance.
        conn: Optional psycopg2 connection.
        crisis_ids: Specific crisis IDs to calibrate (None = all 5).

    Returns:
        List of calibration result dicts.
    """
    if crisis_ids is None:
        crisis_ids = list(CRISIS_SPECS.keys())

    results = []
    for crisis_id in crisis_ids:
        spec = CRISIS_SPECS.get(crisis_id)
        if spec is None:
            logger.warning("Unknown crisis ID: %s — skipping", crisis_id)
            continue

        try:
            result = calibrate_crisis(spec, bridge, conn)
            results.append(result)
        except Exception as e:
            logger.error("Calibration failed for %s: %s", crisis_id, e)
            results.append({
                "crisis_id": crisis_id,
                "error": str(e),
                "best_loss": float("inf"),
            })

    return results


def get_latest_calibration(
    conn: Any,
    crisis_id: str,
) -> Optional[dict[str, Any]]:
    """Fetch the latest calibration result for a crisis episode.

    Args:
        conn: psycopg2 connection.
        crisis_id: Crisis episode identifier.

    Returns:
        Dict with calibration data, or None if not found.
    """
    import json

    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, crisis_id, calibration_date, best_params, best_loss, "
            "n_evaluations, observed_gdp_decline, simulated_gdp_decline, "
            "training_window_start, training_window_end, "
            "validation_window_start, validation_window_end, "
            "method, git_commit, notes "
            "FROM crisis_calibration_runs "
            "WHERE crisis_id = %s "
            "ORDER BY calibration_date DESC LIMIT 1",
            (crisis_id,),
        )
        row = cur.fetchone()
    finally:
        cur.close()

    if row is None:
        return None

    return {
        "id": row[0],
        "crisis_id": row[1],
        "calibration_date": row[2].isoformat() if row[2] else None,
        "best_params": json.loads(row[3]) if isinstance(row[3], str) else row[3],
        "best_loss": row[4],
        "n_evaluations": row[5],
        "observed_gdp_decline": row[6],
        "simulated_gdp_decline": row[7],
        "training_window_start": row[8].isoformat() if row[8] else None,
        "training_window_end": row[9].isoformat() if row[9] else None,
        "validation_window_start": row[10].isoformat() if row[10] else None,
        "validation_window_end": row[11].isoformat() if row[11] else None,
        "method": row[12],
        "git_commit": row[13],
        "notes": row[14],
    }


def list_all_calibrations(conn: Any) -> list[dict[str, Any]]:
    """List all crisis calibration runs.

    Args:
        conn: psycopg2 connection.

    Returns:
        List of calibration summaries, newest first.
    """
    import json

    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, crisis_id, calibration_date, best_loss, "
            "n_evaluations, observed_gdp_decline, simulated_gdp_decline, "
            "method, git_commit "
            "FROM crisis_calibration_runs "
            "ORDER BY calibration_date DESC",
        )
        rows = cur.fetchall()
    finally:
        cur.close()

    return [
        {
            "id": r[0],
            "crisis_id": r[1],
            "calibration_date": r[2].isoformat() if r[2] else None,
            "best_loss": r[3],
            "n_evaluations": r[4],
            "observed_gdp_decline": r[5],
            "simulated_gdp_decline": r[6],
            "method": r[7],
            "git_commit": r[8],
        }
        for r in rows
    ]


def check_parameter_diversity(
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Check H3: parameter diversity across crisis episodes.

    Verifies that stress_growth_shock and other key parameters differ
    across crisis types (financial vs supply-side vs energy shocks).

    Args:
        results: List of calibration result dicts.

    Returns:
        Dict with diversity metrics and H3 verdict.
    """
    configs = {}
    for r in results:
        config = r.get("best_config") or r.get("best_params")
        if config and r.get("crisis_id"):
            configs[r["crisis_id"]] = config

    if len(configs) < 2:
        return {"h3_confirmed": False, "reason": "fewer than 2 episodes calibrated"}

    # Check stress_growth_shock diversity
    shock_values = {}
    for cid, cfg in configs.items():
        if isinstance(cfg, dict):
            val = cfg.get("stress_growth_shock", 0.0)
        elif isinstance(cfg, list) and len(cfg) > 0:
            val = cfg[0]  # First param is typically stress_growth_shock
        else:
            val = 0.0
        shock_values[cid] = val

    values = list(shock_values.values())
    spread = max(values) - min(values) if values else 0.0
    std = float(np.std(values)) if values else 0.0

    return {
        "h3_confirmed": spread > 0.05,  # At least 5pp spread
        "stress_growth_shock_values": shock_values,
        "spread": spread,
        "std": std,
        "n_episodes": len(configs),
    }
