"""Run crisis-specific calibration for all 5 mandatory episodes.

Directly uses juliacall to run the Keen-Goodwin simulation engine,
bypassing the bridge abstraction to avoid param-mapping bugs.

Uses random search (no Black-it dependency required) with 200
evaluations per episode to find parameter configurations that
produce GDP trajectories matching observed crisis severity.

Results printed to stdout and optionally stored to PostgreSQL.
"""

import json
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# ── Crisis episode definitions ──────────────────────────────────────

@dataclass
class CrisisEpisode:
    """One historical crisis episode to calibrate against."""
    crisis_id: str
    label: str
    observed_gdp_decline: float  # peak-to-trough % (negative)
    n_quarters: int              # simulation length
    stress_quarter_range: tuple[int, int]  # valid range for shock timing
    extra_params: dict           # fixed params for this episode
    calibrate_params: list[str]  # which params to search over


EPISODES = [
    CrisisEpisode(
        crisis_id="gfc_2008",
        label="Global Financial Crisis 2008",
        observed_gdp_decline=-4.3,
        n_quarters=32,
        stress_quarter_range=(4, 16),
        extra_params={},
        calibrate_params=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "sovereign_risk_weight", "dti_limit",
        ],
    ),
    CrisisEpisode(
        crisis_id="euro_crisis_2010",
        label="European Sovereign Debt Crisis 2010",
        observed_gdp_decline=-5.8,
        n_quarters=40,
        stress_quarter_range=(4, 20),
        extra_params={},
        calibrate_params=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "sovereign_risk_weight", "insurance_spread_charge",
        ],
    ),
    CrisisEpisode(
        crisis_id="em_taper_2013",
        label="EM Taper Tantrum 2013",
        observed_gdp_decline=-1.2,
        n_quarters=16,
        stress_quarter_range=(2, 8),
        extra_params={},
        calibrate_params=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
        ],
    ),
    CrisisEpisode(
        crisis_id="covid_2020",
        label="COVID-19 Recession 2020",
        observed_gdp_decline=-10.1,
        n_quarters=16,
        stress_quarter_range=(1, 6),
        extra_params={},
        calibrate_params=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "dti_limit",
        ],
    ),
    CrisisEpisode(
        crisis_id="energy_2022",
        label="Energy Crisis 2022",
        observed_gdp_decline=-0.4,
        n_quarters=16,
        stress_quarter_range=(2, 8),
        extra_params={
            "energy_shock_magnitude": 2.0,
            "energy_shock_quarter": 4,
        },
        calibrate_params=[
            "stress_growth_shock", "stress_quarter", "noise_scale",
            "energy_shock_magnitude", "energy_shock_quarter",
        ],
    ),
]

# Parameter bounds (subset that SimulationConfig actually supports)
PARAM_BOUNDS = {
    "stress_growth_shock": (-0.50, -0.001),  # always negative for crisis
    "stress_quarter": None,   # set per episode from stress_quarter_range
    "noise_scale": (0.001, 0.05),
    "sovereign_risk_weight": (0.0, 0.50),
    "insurance_spread_charge": (0.0, 0.08),
    "pension_haircut": (0.0, 0.15),
    "dti_limit": (0.25, 0.60),
    "energy_shock_magnitude": (1.0, 3.0),
    "energy_shock_quarter": None,  # set per episode
}


def init_julia():
    """Initialize Julia runtime and load GUHMM."""
    logger.info("Initializing Julia runtime via juliacall...")
    t0 = time.time()

    from juliacall import Main as jl

    engine_path = str(Path(__file__).resolve().parents[1] / "engine")
    src_path = engine_path + "/src"

    jl.seval(f'push!(LOAD_PATH, raw"{src_path}")')
    jl.seval(f"""
        import Pkg
        Pkg.activate(raw"{engine_path}"; io=devnull)
    """)
    jl.seval("using GUHMM")

    elapsed = time.time() - t0
    logger.info("Julia initialized in %.1fs", elapsed)
    return jl


def run_simulation(jl, params: dict) -> dict:
    """Run a single GUHMM simulation with given params.

    Handles type conversion: booleans from floats, integers from floats.
    Only passes params that SimulationConfig actually accepts.
    """
    # Valid SimulationConfig fields
    VALID_FIELDS = {
        "sovereign_risk_weight", "insurance_spread_charge", "pension_haircut",
        "quarters", "seed", "noise_scale", "stress_quarter", "stress_growth_shock",
        "enable_nbfi", "enable_real_estate", "enable_fx", "enable_production_network",
        "energy_shock_quarter", "energy_shock_magnitude", "dti_limit",
        "enable_reflexivity", "reflexivity_beta",
    }

    BOOL_FIELDS = {
        "enable_nbfi", "enable_real_estate", "enable_fx",
        "enable_production_network", "enable_reflexivity",
    }

    INT_FIELDS = {
        "quarters", "seed", "stress_quarter", "energy_shock_quarter",
    }

    # Filter to valid fields and convert types
    config_parts = []
    for key, value in params.items():
        if key not in VALID_FIELDS:
            continue
        if key in BOOL_FIELDS:
            val_str = "true" if float(value) >= 0.5 else "false"
            config_parts.append(f"{key}={val_str}")
        elif key in INT_FIELDS:
            config_parts.append(f"{key}={int(round(float(value)))}")
        else:
            config_parts.append(f"{key}={float(value)}")

    config_str = ", ".join(config_parts)

    result = jl.seval(f"""
        let
            config = SimulationConfig({config_str})
            sim = run_simulation(config)
            Dict(
                "gdp" => collect(sim.results.gdp),
                "credit" => collect(sim.results.credit),
                "cet1_ratio" => collect(sim.results.cet1_ratio),
                "bond_yield" => collect(sim.results.bond_yield),
                "house_price_index" => collect(sim.results.house_price_index),
                "current_step" => sim.current_step,
            )
        end
    """)

    return {str(k): _to_python(v) for k, v in result.items()}


def _to_python(value):
    """Convert Julia values to Python."""
    try:
        return [float(x) for x in value]
    except (TypeError, ValueError):
        try:
            return float(value)
        except (TypeError, ValueError):
            return value


def build_target_trajectory(episode: CrisisEpisode) -> np.ndarray:
    """Build synthetic observed GDP trajectory for comparison.

    Smooth decline to trough at mid-point, then partial recovery.
    """
    n = episode.n_quarters
    decline = episode.observed_gdp_decline / 100.0
    trough_q = max(1, n // 2)
    trajectory = np.ones(n) * 100.0

    for i in range(1, n):
        if i <= trough_q:
            trajectory[i] = 100.0 * (1.0 + decline * (i / trough_q))
        else:
            recovery_frac = (i - trough_q) / max(1, n - trough_q)
            trajectory[i] = trajectory[trough_q] * (1.0 - 0.5 * decline * recovery_frac)

    return trajectory


def compute_loss(sim_gdp: np.ndarray, target_gdp: np.ndarray) -> float:
    """RMSE between simulated and target GDP trajectories.

    Both should be indexed to 100 at start.
    """
    n = min(len(sim_gdp), len(target_gdp))
    if n < 2:
        return float("inf")
    return float(np.sqrt(np.mean((sim_gdp[:n] - target_gdp[:n]) ** 2)))


def random_params(episode: CrisisEpisode, rng: np.random.Generator) -> dict:
    """Sample random parameter vector for a crisis episode."""
    params = {
        "quarters": episode.n_quarters,
        "seed": int(rng.integers(1, 10000)),
        "enable_nbfi": True,
        "enable_real_estate": True,
        "enable_fx": True,
        "enable_production_network": True,
    }

    # Merge fixed extra params
    params.update(episode.extra_params)

    # Sample calibration params
    for pname in episode.calibrate_params:
        if pname == "stress_quarter":
            lo, hi = episode.stress_quarter_range
            params[pname] = int(rng.integers(lo, hi + 1))
        elif pname == "energy_shock_quarter":
            lo, hi = episode.stress_quarter_range
            params[pname] = int(rng.integers(lo, hi + 1))
        elif pname in PARAM_BOUNDS and PARAM_BOUNDS[pname] is not None:
            lo, hi = PARAM_BOUNDS[pname]
            params[pname] = float(rng.uniform(lo, hi))

    return params


def calibrate_episode(jl, episode: CrisisEpisode, n_evals: int = 200) -> dict:
    """Run random-search calibration for one crisis episode."""
    logger.info("=" * 60)
    logger.info("Calibrating: %s (observed: %.1f%%)", episode.label, episode.observed_gdp_decline)
    logger.info("Parameters: %s", episode.calibrate_params)

    target_gdp = build_target_trajectory(episode)
    rng = np.random.default_rng(42)

    best_loss = float("inf")
    best_params = {}
    best_gdp = None
    losses = []

    t0 = time.time()

    for i in range(n_evals):
        params = random_params(episode, rng)

        try:
            result = run_simulation(jl, params)
            sim_gdp = np.array(result.get("gdp", [100.0]))

            # Rebase to 100
            if len(sim_gdp) > 0 and abs(sim_gdp[0]) > 1e-10:
                sim_gdp = sim_gdp / sim_gdp[0] * 100.0

            loss = compute_loss(sim_gdp, target_gdp)
            losses.append(loss)

            if loss < best_loss:
                best_loss = loss
                best_params = params.copy()
                best_gdp = sim_gdp.copy()

                if (i + 1) % 20 == 0 or i < 5:
                    sim_decline = float((np.min(sim_gdp) - sim_gdp[0]) / sim_gdp[0] * 100)
                    logger.info(
                        "  [%d/%d] New best: loss=%.4f, sim_decline=%.2f%%",
                        i + 1, n_evals, loss, sim_decline,
                    )

        except Exception as e:
            if i < 3:
                logger.warning("  Sim failed at eval %d: %s", i + 1, str(e)[:100])
            losses.append(float("inf"))

    elapsed = time.time() - t0
    valid_losses = [l for l in losses if l < float("inf")]

    # Compute simulated decline from best params
    sim_decline = 0.0
    if best_gdp is not None and len(best_gdp) > 1:
        sim_decline = float((np.min(best_gdp) - best_gdp[0]) / best_gdp[0] * 100)

    result = {
        "crisis_id": episode.crisis_id,
        "label": episode.label,
        "observed_gdp_decline": episode.observed_gdp_decline,
        "simulated_gdp_decline": round(sim_decline, 2),
        "best_loss_rmse": round(best_loss, 4),
        "median_loss": round(float(np.median(valid_losses)), 4) if valid_losses else None,
        "n_evaluations": n_evals,
        "n_valid": len(valid_losses),
        "best_params": {k: round(v, 4) if isinstance(v, float) else v
                        for k, v in best_params.items()
                        if k in episode.calibrate_params},
        "wall_clock_seconds": round(elapsed, 1),
        "decline_match_pct": round(
            abs(sim_decline / episode.observed_gdp_decline * 100), 1
        ) if episode.observed_gdp_decline != 0 else 0,
    }

    logger.info(
        "  RESULT: sim=%.2f%% vs observed=%.2f%% (match: %.1f%%), RMSE=%.4f, %.1fs",
        sim_decline, episode.observed_gdp_decline,
        result["decline_match_pct"], best_loss, elapsed,
    )

    return result


def check_parameter_diversity(results: list[dict]) -> dict:
    """H3 test: different crises require structurally different parameters."""
    shock_values = {}
    for r in results:
        bp = r.get("best_params", {})
        shock_values[r["crisis_id"]] = bp.get("stress_growth_shock", 0.0)

    values = list(shock_values.values())
    spread = max(values) - min(values) if len(values) >= 2 else 0.0
    std = float(np.std(values)) if len(values) >= 2 else 0.0

    return {
        "h3_confirmed": spread > 0.05,
        "spread": round(spread, 4),
        "std": round(std, 4),
        "shock_values": shock_values,
    }


def main():
    """Run calibration for all 5 crisis episodes."""
    logger.info("GUHMM Crisis-Specific Calibration — Sprint 42")
    logger.info("=" * 60)

    n_evals = 200  # random search evaluations per episode

    # Initialize Julia
    jl = init_julia()

    # Warm up with a quick test simulation
    logger.info("Warming up Julia JIT...")
    test_result = run_simulation(jl, {"quarters": 4, "seed": 1})
    logger.info("Warmup complete: %d GDP values", len(test_result.get("gdp", [])))

    # Calibrate each episode
    all_results = []
    total_t0 = time.time()

    for episode in EPISODES:
        result = calibrate_episode(jl, episode, n_evals=n_evals)
        all_results.append(result)

    total_elapsed = time.time() - total_t0

    # H3: Parameter diversity test
    diversity = check_parameter_diversity(all_results)

    # Summary
    print("\n" + "=" * 70)
    print("CRISIS CALIBRATION RESULTS")
    print("=" * 70)
    print(f"{'Episode':<30} {'Observed':>10} {'Simulated':>10} {'Match%':>8} {'RMSE':>8}")
    print("-" * 70)

    for r in all_results:
        print(
            f"{r['label']:<30} {r['observed_gdp_decline']:>9.1f}% "
            f"{r['simulated_gdp_decline']:>9.2f}% "
            f"{r['decline_match_pct']:>7.1f}% "
            f"{r['best_loss_rmse']:>7.4f}"
        )

    avg_match = np.mean([r["decline_match_pct"] for r in all_results])
    print("-" * 70)
    print(f"Average decline match: {avg_match:.1f}%")
    print(f"H3 parameter diversity: {'CONFIRMED' if diversity['h3_confirmed'] else 'NOT CONFIRMED'}")
    print(f"  stress_growth_shock spread: {diversity['spread']:.4f}")
    print(f"  values: {diversity['shock_values']}")
    print(f"Total wall clock: {total_elapsed:.1f}s ({n_evals} evals x {len(EPISODES)} episodes)")

    # Write JSON results
    output = {
        "calibration_results": all_results,
        "parameter_diversity": diversity,
        "total_seconds": round(total_elapsed, 1),
        "n_evaluations_per_episode": n_evals,
        "method": "random_search",
        "julia_version": "1.12.5",
    }

    out_path = Path(__file__).resolve().parents[1] / "data" / "crisis_calibration_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    logger.info("Results saved to %s", out_path)

    return all_results


if __name__ == "__main__":
    results = main()
