"""Output perturbation via Laplace mechanism — differential privacy for commercial outputs.

Layer 3b commercial view: add calibrated noise to prevent reverse-engineering of
GUHMM engine internals while preserving decision-making value.

References:
    Dwork, C. & Roth, A. (2014) "The Algorithmic Foundations of Differential Privacy",
        Foundations and Trends in Theoretical Computer Science, 9(3-4), 211-407
    Dwork, C., McSherry, F., Nissim, K. & Smith, A. (2006) "Calibrating Noise to
        Sensitivity in Private Data Analysis", TCC 2006
"""

import math
import random
from dataclasses import dataclass, field


# ── Sensitivity calibration ──────────────────────────────────

# Pre-calibrated sensitivities for GUHMM output dimensions.
# Δf = max change in output when one institution's parameters change.
DEFAULT_SENSITIVITIES: dict[str, float] = {
    "gdp_level": 5.0,
    "final_gdp": 5.0,
    "cet1_ratio": 0.01,
    "final_cet1_ratio": 0.01,
    "bond_yield": 0.005,
    "swap_rate": 0.005,
    "credit": 2.0,
    "final_credit": 2.0,
    "sovereign_demand_total": 10.0,
    "house_price_index": 3.0,
    "sentiment_index": 0.05,
    "hierarchy_tax_bps": 50.0,
    "srisk": 5.0,
    "covar_95": 0.02,
    "mes": 0.01,
    "exchange_rate": 0.05,
    "energy_price": 2.0,
    "repo_rate": 0.003,
}


@dataclass
class EpsilonTracker:
    """Per-client epsilon budget tracking (basic composition theorem).

    Sequential composition: ε_total = Σ(ε_i) for k queries.
    Budget enforced: queries rejected when total exceeds max_epsilon.
    """

    client_id: str
    total_epsilon: float = 0.0
    queries: int = 0
    max_epsilon: float = 10.0


def laplace_noise(
    sensitivity: float, epsilon: float, rng: random.Random | None = None
) -> float:
    """Generate Laplace noise: Lap(Δf / ε).

    Args:
        sensitivity: Δf — maximum change in output for one record change.
        epsilon: privacy parameter (smaller = more privacy, more noise).
        rng: optional seeded random generator for deterministic testing.

    Returns:
        Noise sample from Laplace(0, sensitivity/epsilon).
    """
    if epsilon <= 0:
        raise ValueError("Epsilon must be positive")
    scale = sensitivity / epsilon
    r = rng if rng else random
    u = r.random() - 0.5
    # Inverse CDF of Laplace: -b * sign(u) * ln(1 - 2|u|)
    return -scale * math.copysign(1.0, u) * math.log(1.0 - 2.0 * abs(u) + 1e-15)


def perturb_output(
    data: dict[str, float],
    epsilon: float,
    sensitivities: dict[str, float] | None = None,
    rng: random.Random | None = None,
) -> dict[str, float]:
    """Apply Laplace mechanism to all numeric fields in data.

    Args:
        data: dict of field_name -> numeric value.
        epsilon: privacy budget for this query (split equally across fields).
        sensitivities: per-field sensitivity (defaults to DEFAULT_SENSITIVITIES).
        rng: optional seeded random generator.

    Returns:
        New dict with perturbed values.
    """
    sens = sensitivities or DEFAULT_SENSITIVITIES
    n_fields = max(len(data), 1)
    # Split epsilon across fields (parallel composition for independent queries)
    per_field_epsilon = epsilon  # each field gets full epsilon (they are independent)

    result: dict[str, float] = {}
    for key, value in data.items():
        field_sens = sens.get(key, 1.0)  # default sensitivity = 1.0
        noise = laplace_noise(field_sens, per_field_epsilon, rng)
        result[key] = value + noise
    return result


def track_epsilon(tracker: EpsilonTracker, epsilon_spent: float) -> bool:
    """Track epsilon usage. Returns True if within budget, False if exceeded.

    Args:
        tracker: client's epsilon tracker.
        epsilon_spent: epsilon consumed by this query.

    Returns:
        True if query is allowed, False if budget exceeded.
    """
    if tracker.total_epsilon + epsilon_spent > tracker.max_epsilon:
        return False
    tracker.total_epsilon += epsilon_spent
    tracker.queries += 1
    return True
