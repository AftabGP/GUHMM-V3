"""Sprint 47: Run actual crisis calibrations for all 10 episodes.

Executes Black-it calibration via SubprocessBridge for each crisis episode
with all Phase E mechanisms active. Records results to JSON for analysis.

Usage:
    PYTHONPATH=src python scripts/run_crisis_calibrations.py
"""

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from guhmm.calibration.crisis_calibrator import (
    CRISIS_SPECS,
    build_crisis_bounds,
    build_target_gdp_trajectory,
    calibrate_crisis,
)
from guhmm.calibration.julia_subprocess import SubprocessBridge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Run calibrations for all 10 crisis episodes.

    Uses reduced rounds (5 rounds × 4 batch = 20 evals per episode) for
    practical turnaround with subprocess bridge (~6.5s per eval).
    Full calibration (20 rounds × 8 batch) can be run with --full flag.
    """
    full_mode = "--full" in sys.argv

    # Override n_rounds and batch_size for practical turnaround
    if not full_mode:
        for spec_key, spec in CRISIS_SPECS.items():
            # Replace frozen dataclass with new one (reduced rounds)
            CRISIS_SPECS[spec_key] = type(spec)(
                crisis_id=spec.crisis_id,
                training_start=spec.training_start,
                training_end=spec.training_end,
                validation_start=spec.validation_start,
                validation_end=spec.validation_end,
                observed_gdp_decline=spec.observed_gdp_decline,
                param_names=spec.param_names,
                param_overrides=spec.param_overrides,
                n_rounds=5,
                batch_size=4,
            )
        logger.info("Using reduced rounds (5×4=20 evals/episode) for practical turnaround")

    # Check bridge
    bridge = SubprocessBridge(timeout=300)
    logger.info("SubprocessBridge created, engine: %s", bridge.engine_path)

    # Order: mandatory first, then expanded
    episode_order = [
        "gfc_2008", "euro_crisis_2010", "em_taper_2013",
        "covid_2020", "energy_2022",
        "asian_1997", "ltcm_1998", "dotcom_2000",
        "china_2015", "repo_2019",
    ]

    all_results = []
    total_start = time.time()

    for i, crisis_id in enumerate(episode_order, 1):
        spec = CRISIS_SPECS[crisis_id]
        logger.info(
            "=== [%d/10] Calibrating %s (observed: %.1f%% GDP decline) ===",
            i, crisis_id, spec.observed_gdp_decline,
        )

        ep_start = time.time()
        try:
            result = calibrate_crisis(spec, bridge, conn=None)
            ep_elapsed = time.time() - ep_start

            result["wall_clock_seconds"] = round(ep_elapsed, 1)
            result["timestamp"] = datetime.utcnow().isoformat()
            all_results.append(result)

            # Print summary
            sim_decline = result.get("simulated_gdp_decline", 0.0)
            obs_decline = result.get("observed_gdp_decline", 0.0)
            best_loss = result.get("best_loss", float("inf"))
            n_evals = result.get("n_evaluations", 0)
            max_r_eff = result.get("max_r_eff", 0.0)
            min_cet1 = result.get("min_cet1", 1.0)
            banks_failed = result.get("banks_failed", 0)

            logger.info(
                "  Result: sim_decline=%.2f%% (obs=%.2f%%), loss=%.4f, "
                "n_evals=%d, max_r_eff=%.4f, min_cet1=%.4f, banks_failed=%d, "
                "time=%.1fs",
                sim_decline, obs_decline, best_loss, n_evals,
                max_r_eff, min_cet1, banks_failed, ep_elapsed,
            )

        except Exception as e:
            ep_elapsed = time.time() - ep_start
            logger.error("  FAILED: %s (%.1fs)", e, ep_elapsed)
            all_results.append({
                "crisis_id": crisis_id,
                "error": str(e),
                "wall_clock_seconds": round(ep_elapsed, 1),
                "timestamp": datetime.utcnow().isoformat(),
            })

    total_elapsed = time.time() - total_start
    logger.info("=== All 10 episodes complete in %.1fs ===", total_elapsed)

    # Save results to JSON
    output_path = Path(__file__).resolve().parent / "crisis_calibration_results.json"
    with open(output_path, "w") as f:
        json.dump(
            {
                "sprint": 47,
                "phase_e_mechanisms": {
                    "coupled_dynamics": True,
                    "shock_profiles": True,
                    "strategic_lending": True,
                    "bank_failure": True,
                },
                "total_wall_clock_seconds": round(total_elapsed, 1),
                "timestamp": datetime.utcnow().isoformat(),
                "episodes": all_results,
            },
            f,
            indent=2,
            default=str,
        )
    logger.info("Results saved to %s", output_path)

    # Print summary table
    print("\n" + "=" * 90)
    print(f"{'Episode':<22} {'Obs GDP%':>9} {'Sim GDP%':>9} {'Loss':>10} "
          f"{'r_eff max':>10} {'CET1 min':>9} {'Failed':>7} {'Time':>7}")
    print("-" * 90)
    for r in all_results:
        if "error" in r:
            print(f"{r['crisis_id']:<22} {'ERROR':>9}")
            continue
        print(
            f"{r['crisis_id']:<22} "
            f"{r.get('observed_gdp_decline', 0):>8.1f}% "
            f"{r.get('simulated_gdp_decline', 0):>8.1f}% "
            f"{r.get('best_loss', float('inf')):>10.4f} "
            f"{r.get('max_r_eff', 0):>10.4f} "
            f"{r.get('min_cet1', 0):>9.4f} "
            f"{r.get('banks_failed', 0):>7d} "
            f"{r.get('wall_clock_seconds', 0):>6.1f}s"
        )
    print("=" * 90)
    print(f"Total wall-clock: {total_elapsed:.1f}s")


if __name__ == "__main__":
    main()
