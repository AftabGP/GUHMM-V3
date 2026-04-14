"""Parameter registry for sensitivity analysis and calibration — Sprint 47.

Maps GUHMM SimulationConfig parameters to their bounds, descriptions,
and groupings for SALib Sobol analysis.

Two-stage strategy:
1. Morris screening on all ~24 params (~200 evaluations) → identify top-10
2. Sobol on top-10 (~10K evaluations) → full sensitivity indices

Sprint 36: Expanded from 6 → 22 parameters to support full historical
calibration across 23 crisis scenarios.
Sprint 47: Fixed phantom params (4 removed), added Sprint 43-46 feedback
loop params (5 new) + missing pn_shock_quarter. 24 total params.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ParameterSpec:
    """Specification for a single calibration parameter."""

    name: str                  # SimulationConfig field name
    lower: float               # Lower bound for sensitivity analysis
    upper: float               # Upper bound
    default: float             # Default (baseline) value
    group: str                 # Parameter group (e.g., "macro", "banking", "housing")
    description: str           # Human-readable description
    unit: str = ""             # Unit (e.g., "pct", "ratio", "bps")
    is_integer: bool = False   # Whether parameter should be rounded to int


# Core simulation parameters available via SimulationConfig.
# Every entry must map to either:
#   (a) a direct SimulationConfig field, OR
#   (b) a synthetic param handled by julia_bridge.py SYNTHETIC_PARAMS
#
# Sprint 47: removed 4 phantom params (policy_rate_override, qe_pace,
# capital_flow_sensitivity, hierarchy_premium_em) that caused Julia
# MethodError when passed to SimulationConfig(). Added 5 Sprint 43-46
# feedback loop params + missing pn_shock_quarter. 24 total.
PARAMETER_REGISTRY: list[ParameterSpec] = [
    # ── Macro parameters ──────────────────────────────────────────
    ParameterSpec("noise_scale", 0.001, 0.05, 0.01, "macro",
                  "GDP noise scale (quarterly volatility)", "ratio"),

    # ── Banking / privilege stack ─────────────────────────────────
    ParameterSpec("sovereign_risk_weight", 0.0, 1.0, 0.0, "banking",
                  "Basel III sovereign risk weight (0% = C6 privilege, 100% = no privilege)", "ratio"),
    ParameterSpec("insurance_spread_charge", 0.0, 0.10, 0.0, "banking",
                  "Solvency II spread charge on sovereigns", "ratio"),
    ParameterSpec("pension_haircut", 0.0, 0.25, 0.0, "banking",
                  "LDI sovereign bond haircut", "ratio"),
    ParameterSpec("fire_sale_discount", 0.50, 0.95, 0.80, "banking",
                  "Recovery rate on liquidated bank assets (Cont & Schaanning 2017)", "ratio"),

    # ── Housing / macroprudential ─────────────────────────────────
    ParameterSpec("dti_limit", 0.25, 0.65, 0.43, "housing",
                  "Max debt-to-income ratio (QM rule)", "ratio"),

    # ── Stress testing ────────────────────────────────────────────
    ParameterSpec("stress_growth_shock", -0.50, 0.0, 0.0, "stress",
                  "GDP growth shock magnitude at stress quarter", "pct"),
    ParameterSpec("stress_quarter", 0, 80, 0, "stress",
                  "Quarter when GDP shock is applied (0 = no shock)", "quarter",
                  is_integer=True),

    # ── Energy ────────────────────────────────────────────────────
    ParameterSpec("energy_shock_magnitude", 0.5, 3.0, 1.0, "energy",
                  "Multiplicative energy price shock", "multiplier"),
    ParameterSpec("energy_shock_quarter", 0, 80, 0, "energy",
                  "Quarter when energy shock is applied (0 = no shock)", "quarter",
                  is_integer=True),

    # ── Reflexivity (Brock & Hommes 1998) ─────────────────────────
    ParameterSpec("enable_reflexivity", 0.0, 1.0, 0.0, "reflexivity",
                  "Activate Brock-Hommes adaptive belief system (0=off, 1=on)", "boolean"),
    ParameterSpec("reflexivity_beta", 0.0, 5.0, 1.5, "reflexivity",
                  "Intensity of choice — higher = more herding", "dimensionless"),

    # ── Simulation horizon ────────────────────────────────────────
    ParameterSpec("quarters", 20, 200, 80, "simulation",
                  "Number of quarters to simulate", "quarters", is_integer=True),

    # ── System toggles ────────────────────────────────────────────
    ParameterSpec("enable_nbfi", 0.0, 1.0, 1.0, "system",
                  "Enable NBFI agents (hedge funds, MMFs)", "boolean"),
    ParameterSpec("enable_real_estate", 0.0, 1.0, 1.0, "system",
                  "Enable real estate agents (REITs, mortgage)", "boolean"),
    ParameterSpec("enable_fx", 0.0, 1.0, 1.0, "system",
                  "Enable FX & energy system", "boolean"),
    ParameterSpec("enable_production_network", 0.0, 1.0, 1.0, "system",
                  "Enable 20-sector production network", "boolean"),

    # ── Sprint 43: Coupled dynamics (credit-GDP feedback loop) ────
    ParameterSpec("enable_coupled_dynamics", 0.0, 1.0, 0.0, "system",
                  "Enable r_eff + lending contraction feedback (Keen 1995, BGG 1999)", "boolean"),
    ParameterSpec("lending_dampening", 0.0, 1.0, 0.5, "macro",
                  "How much lending shortfall reduces investment (Adrian & Shin 2010)", "ratio"),

    # ── Sprint 46: Agent heterogeneity ────────────────────────────
    ParameterSpec("enable_strategic_lending", 0.0, 1.0, 0.0, "system",
                  "CET1-conditional lending allocation (Adrian & Shin 2010)", "boolean"),
    ParameterSpec("enable_bank_failure", 0.0, 1.0, 0.0, "system",
                  "Individual bank failure/resolution (Battiston et al. 2012)", "boolean"),

    # ── Production network shocks ─────────────────────────────────
    # pn_shock_quarter is a direct SimulationConfig field.
    # pn_shock_sector/magnitude are synthetic — julia_bridge maps them
    # to pn_sector_shocks::Vector{Tuple{Int,Float64}}.
    ParameterSpec("pn_shock_quarter", 0, 80, 0, "production",
                  "Quarter when supply chain shock hits (0 = no shock)", "quarter",
                  is_integer=True),
    ParameterSpec("pn_shock_sector", 0, 19, 0, "production",
                  "Sector index to shock (0=Agriculture, 19=Public)", "index",
                  is_integer=True),
    ParameterSpec("pn_shock_magnitude", -0.50, 0.0, 0.0, "production",
                  "Sectoral output shock magnitude", "pct"),
]


def get_param_names() -> list[str]:
    """Return parameter names for SALib problem definition."""
    return [p.name for p in PARAMETER_REGISTRY]


def get_param_bounds() -> list[list[float]]:
    """Return [lower, upper] bounds for SALib problem definition."""
    return [[p.lower, p.upper] for p in PARAMETER_REGISTRY]


def get_salib_problem() -> dict:
    """Build SALib problem definition dict.

    Returns:
        Dict with 'num_vars', 'names', 'bounds', 'groups' keys.
    """
    return {
        "num_vars": len(PARAMETER_REGISTRY),
        "names": get_param_names(),
        "bounds": get_param_bounds(),
        "groups": [p.group for p in PARAMETER_REGISTRY],
    }


def params_to_config(values: list[float]) -> dict:
    """Convert a parameter vector to SimulationConfig kwargs.

    Args:
        values: Parameter values in registry order.

    Returns:
        Dict of SimulationConfig keyword arguments.
    """
    if len(values) != len(PARAMETER_REGISTRY):
        raise ValueError(
            f"Expected {len(PARAMETER_REGISTRY)} values, got {len(values)}"
        )
    return {
        spec.name: float(val)
        for spec, val in zip(PARAMETER_REGISTRY, values, strict=True)
    }


def get_defaults() -> dict:
    """Return default parameter values as SimulationConfig kwargs."""
    return {p.name: p.default for p in PARAMETER_REGISTRY}
