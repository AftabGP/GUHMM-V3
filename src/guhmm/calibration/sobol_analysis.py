"""SALib Sobol sensitivity analysis wrapper — Sprint 30.

Two-stage strategy:
1. Morris screening on all ~20 params (~200 evaluations) -> identify top-10
2. Sobol on top-10 (~10K evaluations) -> full sensitivity indices (S1, ST)

Uses julia_bridge for model evaluation in inner loop.
"""

import logging
from typing import Any, Callable

import numpy as np

from guhmm.calibration.param_registry import (
    PARAMETER_REGISTRY,
    ParameterSpec,
    get_salib_problem,
    params_to_config,
)

logger = logging.getLogger(__name__)


def run_morris_screening(
    model_func: Callable[[dict[str, Any]], dict[str, Any]],
    output_key: str = "gdp",
    n_trajectories: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Morris (Elementary Effects) screening on all parameters.

    Identifies which parameters have the largest effect on outputs,
    allowing expensive Sobol analysis to focus on the top-N.

    Args:
        model_func: Callable that takes SimulationConfig kwargs dict,
                    returns dict with time series arrays.
        output_key: Which output to analyze (e.g., "gdp", "cet1_ratio").
        n_trajectories: Number of Morris trajectories (default 10).
        seed: Random seed for reproducibility.

    Returns:
        Dict with 'mu_star' (mean absolute EE), 'sigma' (std of EE),
        'names', and 'ranking' (parameter names sorted by mu_star).
    """
    from SALib.analyze import morris as morris_analyze
    from SALib.sample import morris as morris_sample

    problem = get_salib_problem()

    # Generate Morris samples
    param_values = morris_sample.sample(
        problem, N=n_trajectories, seed=seed
    )
    logger.info(
        "Morris screening: %d evaluations for %d parameters",
        len(param_values), problem["num_vars"],
    )

    # Evaluate model at each sample point
    outputs = []
    for i, values in enumerate(param_values):
        config = params_to_config(values.tolist())
        result = model_func(config)
        # Use final value of the output series as scalar metric
        series = result.get(output_key, [0.0])
        scalar = series[-1] if isinstance(series, (list, np.ndarray)) and len(series) > 0 else float(series)
        outputs.append(scalar)
        if (i + 1) % 50 == 0:
            logger.info("Morris: %d / %d evaluations complete", i + 1, len(param_values))

    outputs_array = np.array(outputs)

    # Analyze
    analysis = morris_analyze.analyze(
        problem, param_values, outputs_array, seed=seed
    )

    # Build ranking (highest mu_star first)
    names = problem["names"]
    mu_star = analysis["mu_star"]
    ranking_indices = np.argsort(-mu_star)
    ranking = [names[i] for i in ranking_indices]

    return {
        "mu_star": mu_star.tolist(),
        "sigma": analysis["sigma"].tolist(),
        "names": names,
        "ranking": ranking,
        "n_evaluations": len(param_values),
    }


def build_focused_problem(
    top_params: list[str],
) -> tuple[dict, list[ParameterSpec]]:
    """Build a SALib problem for a subset of parameters.

    Args:
        top_params: Parameter names from Morris ranking.

    Returns:
        Tuple of (SALib problem dict, list of ParameterSpec).
    """
    specs = [p for p in PARAMETER_REGISTRY if p.name in top_params]
    if len(specs) != len(top_params):
        found = {p.name for p in specs}
        missing = set(top_params) - found
        raise ValueError(f"Parameters not in registry: {missing}")

    problem = {
        "num_vars": len(specs),
        "names": [p.name for p in specs],
        "bounds": [[p.lower, p.upper] for p in specs],
    }
    return problem, specs


def run_sobol_analysis(
    model_func: Callable[[dict[str, Any]], dict[str, Any]],
    top_params: list[str] | None = None,
    output_key: str = "gdp",
    n_samples: int = 1024,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Sobol sensitivity analysis on selected parameters.

    Computes first-order (S1) and total-order (ST) sensitivity indices.

    Args:
        model_func: Callable taking SimulationConfig kwargs, returning result dict.
        top_params: Parameter names to analyze (None = all).
        output_key: Which output to analyze.
        n_samples: Base sample size (total evals = N * (2D + 2)).
        seed: Random seed.

    Returns:
        Dict with 'S1', 'ST', 'S1_conf', 'ST_conf', 'names'.
    """
    from SALib.analyze import sobol as sobol_analyze
    from SALib.sample import sobol as sobol_sample

    if top_params is not None:
        problem, specs = build_focused_problem(top_params)
    else:
        problem = get_salib_problem()
        # Remove groups for Sobol (not supported)
        problem = {k: v for k, v in problem.items() if k != "groups"}
        specs = list(PARAMETER_REGISTRY)

    # Generate Sobol samples
    param_values = sobol_sample.sample(problem, N=n_samples, seed=seed)
    n_evals = len(param_values)
    logger.info(
        "Sobol analysis: %d evaluations for %d parameters",
        n_evals, problem["num_vars"],
    )

    # Build default config for non-varied parameters
    default_config = {p.name: p.default for p in PARAMETER_REGISTRY}
    varied_names = set(problem["names"])

    # Evaluate
    outputs = []
    for i, values in enumerate(param_values):
        config = dict(default_config)
        for j, name in enumerate(problem["names"]):
            config[name] = float(values[j])
        result = model_func(config)
        series = result.get(output_key, [0.0])
        scalar = series[-1] if isinstance(series, (list, np.ndarray)) and len(series) > 0 else float(series)
        outputs.append(scalar)
        if (i + 1) % 500 == 0:
            logger.info("Sobol: %d / %d evaluations complete", i + 1, n_evals)

    outputs_array = np.array(outputs)

    # Analyze
    analysis = sobol_analyze.analyze(problem, outputs_array)

    return {
        "S1": analysis["S1"].tolist(),
        "ST": analysis["ST"].tolist(),
        "S1_conf": analysis["S1_conf"].tolist(),
        "ST_conf": analysis["ST_conf"].tolist(),
        "names": problem["names"],
        "n_evaluations": n_evals,
    }


def identify_top_parameters(
    morris_result: dict[str, Any],
    top_n: int = 10,
) -> list[str]:
    """Extract top-N most influential parameters from Morris screening.

    Args:
        morris_result: Output of run_morris_screening().
        top_n: Number of parameters to select.

    Returns:
        List of parameter names, most influential first.
    """
    return morris_result["ranking"][:top_n]
