"""Subprocess-based fallback for running Julia simulations.

When juliacall is unavailable or fails (e.g., incompatible Python/Julia
versions, shared library conflicts), this module provides a subprocess-based
alternative that shells out to the ``julia`` binary and communicates via
JSON on stdin/stdout.

Trade-offs vs juliacall (julia_bridge.py):
- Slower: ~2-5s startup overhead per invocation (JIT compilation).
- Safer: no shared-memory coupling; crashes do not bring down the Python process.
- Portable: works anywhere ``julia`` is on PATH, no compiled extension needed.

Use ``JuliaBridge.create_with_fallback()`` for automatic selection.
"""

import json
import logging
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Engine path relative to project root
_ENGINE_PATH = Path(__file__).resolve().parents[3] / "engine"

# Default timeout for a single simulation run (seconds)
_DEFAULT_TIMEOUT_S = 300


class SubprocessBridge:
    """Run GUHMM simulations via a Julia subprocess.

    Each call to ``run_simulation`` spawns a new Julia process, activates
    the engine project, builds a ``SimulationConfig``, runs the simulation,
    and prints the results as JSON to stdout.

    Attributes:
        engine_path: Absolute path to the ``engine/`` directory containing
            ``Project.toml`` and ``src/GUHMM.jl``.
        timeout: Maximum wall-clock seconds per simulation invocation.
    """

    def __init__(
        self,
        engine_path: Path | None = None,
        timeout: int = _DEFAULT_TIMEOUT_S,
    ) -> None:
        """Initialise the subprocess bridge.

        Args:
            engine_path: Path to the Julia engine directory.  Defaults to
                ``<project_root>/engine``.
            timeout: Maximum seconds to wait for a single Julia run before
                raising ``TimeoutError``.  Defaults to 300.
        """
        self.engine_path: Path = (engine_path or _ENGINE_PATH).resolve()
        self.timeout: int = timeout

        if not (self.engine_path / "Project.toml").exists():
            raise FileNotFoundError(
                f"Engine Project.toml not found at {self.engine_path / 'Project.toml'}"
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @staticmethod
    def is_available() -> bool:
        """Check whether the ``julia`` binary is reachable on PATH.

        Returns:
            True if ``julia --version`` succeeds, False otherwise.
        """
        julia_bin = shutil.which("julia")
        if julia_bin is None:
            return False
        try:
            result = subprocess.run(
                ["julia", "--version"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            return False

    def run_simulation(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run a GUHMM simulation with the given parameters.

        Serialises *params* into a Julia keyword-argument string, executes
        a one-shot Julia script, and parses the JSON result from stdout.

        Args:
            params: Keyword arguments forwarded to ``SimulationConfig``.
                Keys must match Julia ``SimulationConfig`` fields (e.g.
                ``quarters``, ``seed``, ``enable_reflexivity``).

        Returns:
            Dict with the same structure as ``JuliaBridge.run_simulation``:
            ``gdp``, ``credit``, ``cet1_ratio``, ``bond_yield``,
            ``swap_rate``, ``house_price_index`` (each a ``list[float]``),
            and ``current_step`` (``int``).

        Raises:
            RuntimeError: If the Julia process exits with a non-zero code
                or produces unparseable output.
            TimeoutError: If the Julia process exceeds *self.timeout*.
        """
        julia_code = self._build_julia_script(params)

        logger.debug(
            "Launching Julia subprocess (timeout=%ds, engine=%s)",
            self.timeout,
            self.engine_path,
        )

        try:
            result = subprocess.run(
                ["julia", f"--project={self.engine_path}", "-e", julia_code],
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(
                f"Julia simulation timed out after {self.timeout}s. "
                f"Consider increasing the timeout or reducing quarters."
            ) from exc
        except FileNotFoundError as exc:
            raise RuntimeError(
                "julia binary not found on PATH. "
                "Install Julia from https://julialang.org/downloads/"
            ) from exc

        if result.returncode != 0:
            stderr_snippet = (result.stderr or "").strip()[-2000:]
            raise RuntimeError(
                f"Julia process exited with code {result.returncode}.\n"
                f"stderr (last 2000 chars):\n{stderr_snippet}"
            )

        stdout = result.stdout.strip()
        if not stdout:
            raise RuntimeError(
                "Julia process produced no output on stdout.\n"
                f"stderr: {(result.stderr or '').strip()[-1000:]}"
            )

        try:
            parsed: dict[str, Any] = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Failed to parse Julia JSON output: {exc}\n"
                f"stdout (first 500 chars): {stdout[:500]}"
            ) from exc

        return self._normalise_result(parsed)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    # Map crisis ID → Julia ShockProfile constructor function name
    _SHOCK_PROFILE_FUNCTIONS: dict[str, str] = {
        "gfc_2008": "gfc_2008_profile()",
        "euro_crisis_2010": "euro_2010_profile()",
        "em_taper_2013": "taper_2013_profile()",
        "covid_2020": "covid_2020_profile()",
        "energy_2022": "energy_2022_profile()",
    }

    def _build_julia_script(self, params: dict[str, Any]) -> str:
        """Build the one-shot Julia script that runs the simulation.

        The script:
        1. Activates the engine project (suppressing Pkg output).
        2. Imports ``GUHMM`` and ``JSON3``.
        3. Constructs a ``SimulationConfig`` from *params*.
        4. Runs the simulation.
        5. Prints a JSON dict to stdout.

        Handles synthetic params:
        - ``shock_profile_name``: mapped to Julia ShockProfile constructor.
        - ``pn_shock_sector`` + ``pn_shock_magnitude``: mapped to
          ``pn_sector_shocks`` tuple vector.

        Args:
            params: SimulationConfig keyword arguments.

        Returns:
            A Julia source string suitable for ``julia -e``.
        """
        # Extract synthetic params before formatting kwargs
        shock_profile_name = params.pop("shock_profile_name", None)
        pn_shock_sector = params.pop("pn_shock_sector", None)
        pn_shock_magnitude = params.pop("pn_shock_magnitude", None)

        config_kwargs = self._format_julia_kwargs(params)
        engine_path_escaped = str(self.engine_path).replace("\\", "\\\\")

        # Add shock_profile kwarg if specified
        if shock_profile_name and shock_profile_name in self._SHOCK_PROFILE_FUNCTIONS:
            profile_func = self._SHOCK_PROFILE_FUNCTIONS[shock_profile_name]
            if config_kwargs:
                config_kwargs += f", shock_profile={profile_func}"
            else:
                config_kwargs = f"shock_profile={profile_func}"

        # Add pn_sector_shocks tuple if both sector and magnitude provided
        if pn_shock_sector is not None and pn_shock_magnitude is not None:
            sector = int(round(float(pn_shock_sector)))
            mag = float(pn_shock_magnitude)
            if abs(mag) > 1e-10:
                if config_kwargs:
                    config_kwargs += f", pn_sector_shocks=[({sector}, {mag})]"
                else:
                    config_kwargs = f"pn_sector_shocks=[({sector}, {mag})]"

        script = textwrap.dedent(f"""\
            import Pkg; Pkg.activate(raw"{engine_path_escaped}"; io=devnull)
            using GUHMM, JSON3
            config = SimulationConfig({config_kwargs})
            sim = run_simulation(config)
            n_active = count(b -> b.equity > 0.0, sim.banking.banks)
            result = Dict(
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
            print(JSON3.write(result))
        """)
        return script

    # Allowlisted SimulationConfig field names — prevents code injection via keys
    # Sprint 47: added Sprint 43-46 params
    _VALID_PARAM_KEYS = frozenset({
        "quarters", "seed", "noise_scale", "stress_quarter", "stress_growth_shock",
        "sovereign_risk_weight", "insurance_spread_charge", "pension_haircut",
        "enable_nbfi", "enable_real_estate", "enable_fx",
        "energy_shock_quarter", "energy_shock_magnitude",
        "enable_production_network", "pn_shock_quarter",
        "dti_limit", "enable_reflexivity", "reflexivity_beta",
        # Sprint 43
        "enable_coupled_dynamics", "lending_dampening",
        # Sprint 46
        "enable_strategic_lending", "enable_bank_failure", "fire_sale_discount",
    })

    # Boolean params that need float → Julia Bool conversion
    _BOOLEAN_PARAMS = frozenset({
        "enable_nbfi", "enable_real_estate", "enable_fx",
        "enable_production_network", "enable_reflexivity",
        "enable_coupled_dynamics", "enable_strategic_lending",
        "enable_bank_failure",
    })

    @staticmethod
    def _format_julia_kwargs(params: dict[str, Any]) -> str:
        """Convert a Python dict to Julia keyword-argument syntax.

        Only allowlisted SimulationConfig field names are accepted as keys
        to prevent code injection through parameter names or values.

        Args:
            params: Parameter dict.

        Returns:
            Comma-separated ``key=value`` string for Julia constructor.
        """
        import re
        parts: list[str] = []
        for key, value in params.items():
            # Validate key against allowlist
            if key not in SubprocessBridge._VALID_PARAM_KEYS:
                logger.warning(
                    "Skipping non-allowlisted param key '%s'", key,
                )
                continue
            if isinstance(value, bool):
                parts.append(f"{key}={'true' if value else 'false'}")
            elif key in SubprocessBridge._BOOLEAN_PARAMS:
                # Float 0.0/1.0 → Julia Bool (Sprint 47 fix)
                bool_val = "true" if float(value) >= 0.5 else "false"
                parts.append(f"{key}={bool_val}")
            elif isinstance(value, (int, float)):
                # Validate numeric values don't contain injection attempts
                parts.append(f"{key}={value}")
            elif isinstance(value, str):
                # Only allow safe alphanumeric + underscore string values
                if not re.match(r'^[a-zA-Z0-9_.\-]+$', value):
                    logger.warning(
                        "Skipping unsafe string value for key '%s'", key,
                    )
                    continue
                parts.append(f'{key}="{value}"')
            else:
                logger.warning(
                    "Skipping unsupported param type %s for key '%s'",
                    type(value).__name__,
                    key,
                )
        return ", ".join(parts)

    @staticmethod
    def _normalise_result(raw: dict[str, Any]) -> dict[str, Any]:
        """Normalise parsed JSON into the canonical result structure.

        Ensures list values are ``list[float]`` and scalar values are
        ``int`` or ``float``.

        Args:
            raw: Parsed JSON dict from Julia stdout.

        Returns:
            Normalised result dict.
        """
        normalised: dict[str, Any] = {}
        for key, value in raw.items():
            if isinstance(value, list):
                normalised[key] = [float(v) for v in value]
            elif isinstance(value, float):
                normalised[key] = value
            elif isinstance(value, int):
                normalised[key] = value
            else:
                normalised[key] = value
        return normalised
