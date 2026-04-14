"""Julia-Python bridge for GUHMM simulation engine — Sprint 47.

Uses juliacall for in-process Julia execution. Chosen over:
- subprocess: too slow for inner-loop calibration (thousands of evaluations)
- FastAPI: unnecessary network hop for same-machine calls

The bridge initializes Julia once, loads the GUHMM package, and provides
a Python-callable interface to run_simulation() and related functions.

For environments where juliacall is unavailable, use
``JuliaBridge.create_with_fallback()`` which automatically falls back to
``SubprocessBridge`` (see ``julia_subprocess.py``).

Sprint 47 changes:
- Boolean conversion: enable_* params converted from 0.0/1.0 to Julia true/false
- Synthetic params: pn_shock_sector/magnitude mapped to pn_sector_shocks tuple
- ShockProfile: shock_profile_name → Julia ShockProfile constructor call
- New outputs: r_eff, fci, shock_magnitude, active_bank_count
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from guhmm.calibration.julia_subprocess import SubprocessBridge

logger = logging.getLogger(__name__)

# Engine path relative to project root
_ENGINE_PATH = Path(__file__).resolve().parents[3] / "engine"

# SimulationConfig fields that are Bool in Julia.
# Registry stores these as 0.0/1.0 floats; bridge converts to true/false.
BOOLEAN_PARAMS = frozenset({
    "enable_nbfi", "enable_real_estate", "enable_fx",
    "enable_production_network", "enable_reflexivity",
    "enable_coupled_dynamics", "enable_strategic_lending",
    "enable_bank_failure",
})

# Params in the registry that are NOT direct SimulationConfig fields.
# Bridge handles their conversion before building the Julia config string.
SYNTHETIC_PARAMS = frozenset({
    "pn_shock_sector", "pn_shock_magnitude", "shock_profile_name",
})

# Map crisis ID → Julia ShockProfile constructor function name
SHOCK_PROFILE_FUNCTIONS: dict[str, str] = {
    "gfc_2008": "gfc_2008_profile()",
    "euro_crisis_2010": "euro_2010_profile()",
    "em_taper_2013": "taper_2013_profile()",
    "covid_2020": "covid_2020_profile()",
    "energy_2022": "energy_2022_profile()",
}


class JuliaBridge:
    """In-process Julia bridge via juliacall.

    Lazy initialization: Julia is only started when first needed.
    Thread-safe for single-threaded calibration loops.
    """

    def __init__(self, engine_path: Path | None = None) -> None:
        self._engine_path = engine_path or _ENGINE_PATH
        self._jl: Any = None
        self._guhmm: Any = None
        self._initialized = False

    @classmethod
    def create_with_fallback(
        cls,
        engine_path: Path | None = None,
        subprocess_timeout: int = 300,
    ) -> JuliaBridge | SubprocessBridge:
        """Factory that tries juliacall first, falls back to subprocess.

        Attempts to create a ``JuliaBridge`` and eagerly initialise it.
        If juliacall is not importable or initialisation fails, returns a
        ``SubprocessBridge`` instead (provided ``julia`` is on PATH).

        Args:
            engine_path: Path to the Julia engine directory.  Passed to
                whichever bridge is created.
            subprocess_timeout: Timeout in seconds for the subprocess
                fallback.  Ignored when juliacall succeeds.

        Returns:
            A ``JuliaBridge`` if juliacall works, otherwise a
            ``SubprocessBridge``.

        Raises:
            RuntimeError: If neither juliacall nor the Julia binary is
                available.
        """
        from guhmm.calibration.julia_subprocess import SubprocessBridge

        # Try juliacall first
        try:
            bridge = cls(engine_path=engine_path)
            bridge.init_julia()
            logger.info("Using juliacall in-process bridge")
            return bridge
        except Exception as exc:
            logger.warning(
                "juliacall unavailable (%s), trying subprocess fallback", exc
            )

        # Fall back to subprocess
        if SubprocessBridge.is_available():
            logger.info("Using subprocess Julia bridge (julia binary found on PATH)")
            return SubprocessBridge(
                engine_path=engine_path,
                timeout=subprocess_timeout,
            )

        raise RuntimeError(
            "No Julia bridge available. Install juliacall (pip install juliacall) "
            "or ensure the julia binary is on PATH."
        )

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    def init_julia(self) -> None:
        """Initialize Julia runtime and load GUHMM package.

        Pushes engine/src to LOAD_PATH, then `using GUHMM`.
        Idempotent — safe to call multiple times.
        """
        if self._initialized:
            return

        try:
            from juliacall import Main as jl

            self._jl = jl

            # Push engine source path
            src_path = str(self._engine_path / "src")
            jl.seval(f'push!(LOAD_PATH, raw"{src_path}")')

            # Activate the engine project for deps
            project_path = str(self._engine_path)
            jl.seval(f"""
                import Pkg
                Pkg.activate(raw"{project_path}"; io=devnull)
            """)

            # Load GUHMM
            jl.seval("using GUHMM")
            self._guhmm = jl.GUHMM
            self._initialized = True
            logger.info("Julia bridge initialized — GUHMM loaded from %s", src_path)

        except ImportError:
            raise RuntimeError(
                "juliacall not installed. Install with: pip install juliacall"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Julia bridge: {e}") from e

    def run_simulation(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run a GUHMM simulation with the given parameters.

        Handles three kinds of parameter translation:
        1. Boolean params (enable_*): float 0.0/1.0 → Julia true/false
        2. Synthetic params: pn_shock_sector/magnitude → pn_sector_shocks tuple
        3. ShockProfile: shock_profile_name → Julia constructor call

        Args:
            params: Dict of SimulationConfig keyword arguments.
                    Keys must match Julia SimulationConfig fields or be
                    recognized synthetic params.

        Returns:
            Dict with simulation results (GDP, credit, CET1, r_eff, fci, etc.).
        """
        if not self._initialized:
            self.init_julia()

        jl = self._jl

        # Separate synthetic params from direct config params
        direct_params: dict[str, Any] = {}
        pn_shock_sector: int | None = None
        pn_shock_magnitude: float | None = None
        shock_profile_name: str | None = None

        for key, value in params.items():
            if key == "pn_shock_sector":
                pn_shock_sector = int(round(value))
            elif key == "pn_shock_magnitude":
                pn_shock_magnitude = float(value)
            elif key == "shock_profile_name":
                shock_profile_name = str(value)
            elif key in SYNTHETIC_PARAMS:
                continue  # skip unknown synthetic params
            else:
                direct_params[key] = value

        # Build pn_sector_shocks from synthetic sector/magnitude
        if pn_shock_sector is not None and pn_shock_magnitude is not None:
            if abs(pn_shock_magnitude) > 1e-10:
                direct_params["pn_sector_shocks"] = (pn_shock_sector, pn_shock_magnitude)

        # Build ShockProfile from name
        if shock_profile_name and shock_profile_name in SHOCK_PROFILE_FUNCTIONS:
            direct_params["_shock_profile_func"] = SHOCK_PROFILE_FUNCTIONS[shock_profile_name]

        # Build Julia config keyword arguments
        config_kwargs = []
        shock_profile_kwarg = None

        for key, value in direct_params.items():
            if key == "pn_sector_shocks":
                # Tuple vector: [(sector, magnitude)]
                sector, mag = value
                config_kwargs.append(
                    f"pn_sector_shocks=[({sector}, {mag})]"
                )
            elif key == "_shock_profile_func":
                # ShockProfile constructor — handled as special kwarg
                shock_profile_kwarg = value
            elif key in BOOLEAN_PARAMS:
                # Convert float 0.0/1.0 to Julia Bool
                bool_val = "true" if float(value) >= 0.5 else "false"
                config_kwargs.append(f"{key}={bool_val}")
            elif isinstance(value, bool):
                config_kwargs.append(f"{key}={'true' if value else 'false'}")
            elif isinstance(value, (int, float)):
                # Ensure integers for Int fields
                if key in ("quarters", "seed", "stress_quarter",
                           "energy_shock_quarter", "pn_shock_quarter"):
                    config_kwargs.append(f"{key}={int(round(value))}")
                else:
                    config_kwargs.append(f"{key}={value}")
            elif isinstance(value, str):
                config_kwargs.append(f'{key}="{value}"')

        if shock_profile_kwarg:
            config_kwargs.append(f"shock_profile={shock_profile_kwarg}")

        config_str = ", ".join(config_kwargs)

        # Run simulation and extract results including Sprint 43-46 outputs
        result = jl.seval(f"""
            let
                config = SimulationConfig({config_str})
                sim = run_simulation(config)
                n_active = hasfield(typeof(sim.banking), :banks) ?
                    count(b -> b.equity > 0.0, sim.banking.banks) :
                    length(sim.banking.banks)
                Dict(
                    "gdp" => collect(sim.results.gdp),
                    "credit" => collect(sim.results.credit),
                    "cet1_ratio" => collect(sim.results.cet1_ratio),
                    "bond_yield" => collect(sim.results.bond_yield),
                    "swap_rate" => collect(sim.results.swap_rate),
                    "house_price_index" => collect(sim.results.house_price_index),
                    "r_eff" => collect(sim.results.r_eff),
                    "fci" => collect(sim.results.fci),
                    "shock_magnitude" => collect(sim.results.shock_magnitude),
                    "repo_rate" => collect(sim.results.repo_rate),
                    "exchange_rate" => collect(sim.results.exchange_rate),
                    "current_step" => sim.current_step,
                    "active_bank_count" => n_active,
                    "total_bank_count" => length(sim.banking.banks),
                )
            end
        """)

        # Convert Julia Dict to Python dict
        return {str(k): _julia_to_python(v) for k, v in result.items()}

    def close(self) -> None:
        """Clean up Julia runtime (if needed)."""
        self._initialized = False
        self._jl = None
        self._guhmm = None


def _julia_to_python(value: Any) -> Any:
    """Convert Julia values to Python types."""
    try:
        # Julia vectors -> Python lists
        return [float(x) for x in value]
    except (TypeError, ValueError):
        try:
            return float(value)
        except (TypeError, ValueError):
            try:
                return int(value)
            except (TypeError, ValueError):
                return value
