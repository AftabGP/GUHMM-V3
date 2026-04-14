"""Parameter space definition for Black-it calibration — Sprint 30.

Builds calibration bounds from the parameter registry, optionally
filtered to top-N parameters identified by SALib Sobol analysis.
"""

from dataclasses import dataclass

import numpy as np

from guhmm.calibration.param_registry import PARAMETER_REGISTRY, ParameterSpec


@dataclass
class CalibrationBounds:
    """Bounds for Black-it parameter space.

    Attributes:
        names: Parameter names in order.
        lower: Lower bounds array.
        upper: Upper bounds array.
        defaults: Default values array.
        specs: Original ParameterSpec objects.
    """

    names: list[str]
    lower: np.ndarray
    upper: np.ndarray
    defaults: np.ndarray
    specs: list[ParameterSpec]

    @property
    def n_params(self) -> int:
        return len(self.names)

    def to_blackit_bounds(self) -> list[list[float]]:
        """Convert to Black-it bounds format: list of [lower, upper] pairs."""
        return [
            [float(lo), float(hi)]
            for lo, hi in zip(self.lower, self.upper)
        ]

    def params_from_vector(self, values: np.ndarray) -> dict[str, float]:
        """Convert a parameter vector to SimulationConfig kwargs.

        Non-varied parameters get their defaults from the full registry.
        """
        if len(values) != self.n_params:
            raise ValueError(
                f"Expected {self.n_params} values, got {len(values)}"
            )

        # Start with all defaults
        config = {p.name: p.default for p in PARAMETER_REGISTRY}

        # Override with calibration values
        for name, val in zip(self.names, values):
            config[name] = float(val)

        return config


def build_calibration_bounds(
    param_names: list[str] | None = None,
) -> CalibrationBounds:
    """Build calibration bounds, optionally for a subset of parameters.

    Args:
        param_names: Parameter names to include (None = all from registry).

    Returns:
        CalibrationBounds with arrays for Black-it.
    """
    if param_names is None:
        specs = list(PARAMETER_REGISTRY)
    else:
        spec_map = {p.name: p for p in PARAMETER_REGISTRY}
        specs = []
        for name in param_names:
            if name not in spec_map:
                raise ValueError(f"Unknown parameter: {name}")
            specs.append(spec_map[name])

    return CalibrationBounds(
        names=[s.name for s in specs],
        lower=np.array([s.lower for s in specs]),
        upper=np.array([s.upper for s in specs]),
        defaults=np.array([s.default for s in specs]),
        specs=specs,
    )
