"""Loss functions for Black-it calibration — Sprint 30.

Distance metrics comparing simulated output to empirical targets.
Used by Black-it's calibration loop to evaluate parameter proposals.
"""

import numpy as np


def moment_loss(
    simulated: np.ndarray,
    observed: np.ndarray,
    moments: tuple[str, ...] = ("mean", "std", "skew"),
) -> float:
    """Moment-matching loss between simulated and observed series.

    Computes weighted sum of squared differences in statistical moments.

    Args:
        simulated: Simulated time series (1D array).
        observed: Observed/target time series (1D array).
        moments: Which moments to match.

    Returns:
        Scalar loss value (lower is better).
    """
    loss = 0.0

    if "mean" in moments:
        diff = np.mean(simulated) - np.mean(observed)
        scale = max(abs(np.mean(observed)), 1e-8)
        loss += (diff / scale) ** 2

    if "std" in moments:
        diff = np.std(simulated) - np.std(observed)
        scale = max(np.std(observed), 1e-8)
        loss += (diff / scale) ** 2

    if "skew" in moments:
        from scipy.stats import skew
        sim_skew = skew(simulated)
        obs_skew = skew(observed)
        loss += (sim_skew - obs_skew) ** 2

    if "kurtosis" in moments:
        from scipy.stats import kurtosis
        sim_kurt = kurtosis(simulated)
        obs_kurt = kurtosis(observed)
        loss += (sim_kurt - obs_kurt) ** 2

    return float(loss)


def growth_rate_loss(
    simulated: np.ndarray,
    observed: np.ndarray,
) -> float:
    """Loss based on growth rate distribution matching.

    Compares the distribution of period-over-period growth rates.

    Args:
        simulated: Simulated levels (1D array, length >= 2).
        observed: Observed levels (1D array, length >= 2).

    Returns:
        Scalar loss (lower is better).
    """
    if len(simulated) < 2 or len(observed) < 2:
        return float("inf")

    sim_growth = np.diff(simulated) / np.maximum(np.abs(simulated[:-1]), 1e-10)
    obs_growth = np.diff(observed) / np.maximum(np.abs(observed[:-1]), 1e-10)

    # Mean and std of growth rates
    mean_diff = (np.mean(sim_growth) - np.mean(obs_growth)) ** 2
    std_diff = (np.std(sim_growth) - np.std(obs_growth)) ** 2

    return float(mean_diff + std_diff)


def trajectory_loss(
    simulated: np.ndarray,
    observed: np.ndarray,
) -> float:
    """Point-by-point trajectory loss (RMSE-based).

    Requires series of same length. Normalizes by observed std to make
    the loss scale-invariant.

    Args:
        simulated: Simulated series (same length as observed).
        observed: Observed series.

    Returns:
        Normalized RMSE (lower is better).
    """
    if len(simulated) != len(observed):
        raise ValueError(
            f"Series length mismatch: {len(simulated)} vs {len(observed)}"
        )

    rmse = np.sqrt(np.mean((simulated - observed) ** 2))
    scale = max(np.std(observed), 1e-8)
    return float(rmse / scale)


def composite_loss(
    simulated_series: dict[str, np.ndarray],
    observed_series: dict[str, np.ndarray],
    weights: dict[str, float] | None = None,
) -> float:
    """Composite loss across multiple output series.

    Combines moment losses for each output dimension with configurable weights.

    Args:
        simulated_series: Dict of output name -> simulated array.
        observed_series: Dict of output name -> observed array.
        weights: Dict of output name -> weight (default: equal weights).

    Returns:
        Weighted composite loss.
    """
    common_keys = set(simulated_series) & set(observed_series)
    if not common_keys:
        raise ValueError("No common series keys between simulated and observed")

    if weights is None:
        weights = {k: 1.0 for k in common_keys}

    total_loss = 0.0
    total_weight = 0.0

    for key in common_keys:
        w = weights.get(key, 1.0)
        loss = moment_loss(simulated_series[key], observed_series[key])
        total_loss += w * loss
        total_weight += w

    return float(total_loss / max(total_weight, 1e-8))
