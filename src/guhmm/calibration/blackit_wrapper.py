"""Black-it (Bank of Italy) calibration wrapper — Sprint 30.

Wraps the Black-it library for GUHMM-specific ABM calibration.
Black-it uses Bayesian methods to calibrate agent-based models
by matching simulated output distributions to empirical targets.

Reference: https://github.com/bancaditalia/black-it
"""

import logging
from typing import Any, Callable

import numpy as np

from guhmm.calibration.loss_functions import moment_loss
from guhmm.calibration.parameter_space import CalibrationBounds, build_calibration_bounds

logger = logging.getLogger(__name__)


class GUHMMCalibrator:
    """Black-it calibration wrapper for GUHMM.

    Args:
        model_func: Callable taking SimulationConfig kwargs dict,
                    returning dict with output time series.
        bounds: CalibrationBounds for parameter space.
        target_series: Dict of output name -> observed numpy array.
        n_rounds: Number of Black-it calibration rounds.
        batch_size: Proposals per round.
        seed: Random seed.
    """

    def __init__(
        self,
        model_func: Callable[[dict[str, Any]], dict[str, Any]],
        bounds: CalibrationBounds,
        target_series: dict[str, np.ndarray],
        n_rounds: int = 10,
        batch_size: int = 8,
        seed: int = 42,
    ) -> None:
        self.model_func = model_func
        self.bounds = bounds
        self.target_series = target_series
        self.n_rounds = n_rounds
        self.batch_size = batch_size
        self.seed = seed
        self._best_params: np.ndarray | None = None
        self._best_loss: float = float("inf")
        self._history: list[dict[str, Any]] = []

    @property
    def best_params(self) -> np.ndarray | None:
        """Best parameter vector found so far."""
        return self._best_params

    @property
    def best_loss(self) -> float:
        """Best loss value found so far."""
        return self._best_loss

    @property
    def best_config(self) -> dict[str, float] | None:
        """Best parameters as SimulationConfig kwargs."""
        if self._best_params is None:
            return None
        return self.bounds.params_from_vector(self._best_params)

    def evaluate(self, params: np.ndarray) -> float:
        """Evaluate a single parameter proposal.

        Args:
            params: Parameter vector in bounds order.

        Returns:
            Scalar loss value.
        """
        config = self.bounds.params_from_vector(params)
        result = self.model_func(config)

        total_loss = 0.0
        n_series = 0

        for key, observed in self.target_series.items():
            simulated = result.get(key)
            if simulated is None:
                continue
            sim_array = np.array(simulated)
            loss = moment_loss(sim_array, observed)
            total_loss += loss
            n_series += 1

        return total_loss / max(n_series, 1)

    def run_calibration(self) -> dict[str, Any]:
        """Run Black-it calibration loop.

        Returns:
            Dict with 'best_params', 'best_loss', 'best_config',
            'n_evaluations', 'history'.
        """
        try:
            from black_it.calibrator import Calibrator
            from black_it.loss_functions.msm import MethodOfMomentsLoss
            from black_it.samplers.best_batch import BestBatchSampler
            from black_it.samplers.halton import HaltonSampler
        except ImportError:
            logger.warning(
                "black-it not installed — running manual grid search fallback"
            )
            return self._fallback_calibration()

        # Build Black-it model function
        # Black-it expects: model(params, n_sims, seed) -> array
        # We adapt our interface
        bounds_list = self.bounds.to_blackit_bounds()
        param_bounds = np.array(bounds_list)

        # Use first target series for calibration
        primary_key = next(iter(self.target_series))
        real_data = self.target_series[primary_key].reshape(1, -1)

        samplers = [
            HaltonSampler(batch_size=self.batch_size),
            BestBatchSampler(batch_size=self.batch_size),
        ]

        cal = Calibrator(
            samplers=samplers,
            real_data=real_data,
            model=self._blackit_model_wrapper(primary_key),
            parameters_bounds=param_bounds,
            ensemble_size=1,
            loss_function=MethodOfMomentsLoss(),
            random_state=self.seed,
        )

        # Run calibration
        best_params, best_loss = cal.calibrate(n_batches=self.n_rounds)

        self._best_params = best_params
        self._best_loss = float(best_loss)

        return {
            "best_params": best_params.tolist(),
            "best_loss": self._best_loss,
            "best_config": self.best_config,
            "n_evaluations": self.n_rounds * self.batch_size * len(samplers),
            "param_names": self.bounds.names,
        }

    def _blackit_model_wrapper(
        self, output_key: str
    ) -> Callable:
        """Create a Black-it compatible model function.

        Black-it calls model(params, n_sims, seed) and expects
        a 2D array of shape (n_sims, series_length).
        """
        bounds = self.bounds

        def model(params: np.ndarray, n_sims: int, seed: int) -> np.ndarray:
            results = []
            for i in range(n_sims):
                config = bounds.params_from_vector(params)
                config["seed"] = seed + i
                result = self.model_func(config)
                series = np.array(result.get(output_key, [0.0]))
                results.append(series)
            return np.array(results)

        return model

    def _fallback_calibration(self) -> dict[str, Any]:
        """Simple random search when Black-it is not installed.

        Evaluates random parameter combinations within bounds.
        """
        rng = np.random.default_rng(self.seed)
        n_evals = self.n_rounds * self.batch_size

        for i in range(n_evals):
            params = rng.uniform(self.bounds.lower, self.bounds.upper)
            loss = self.evaluate(params)

            self._history.append({
                "iteration": i,
                "params": params.tolist(),
                "loss": loss,
            })

            if loss < self._best_loss:
                self._best_loss = loss
                self._best_params = params.copy()
                logger.info("Fallback round %d: new best loss = %.6f", i, loss)

        return {
            "best_params": self._best_params.tolist() if self._best_params is not None else None,
            "best_loss": self._best_loss,
            "best_config": self.best_config,
            "n_evaluations": n_evals,
            "param_names": self.bounds.names,
            "method": "random_search_fallback",
        }
