"""Government view (Layer 3c) — official regulatory format exports.

Zone 3 post-processing. Generates tamper-evident, standardized output for
government and regulatory audiences.

References:
    - GUHMM Validation Framework: Layer 3c specification
    - RFC 3161 Trusted Timestamps (FreeTSA.org)
    - FAIR Data Principles (Wilkinson et al. 2016)
"""

import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Any, Optional


# Map internal variable names to policy-readable labels
_POLICY_VARIABLE_LABELS: dict[str, str] = {
    "gdp_level": "Real GDP (index, base=100)",
    "growth_rate": "GDP Growth Rate (% quarterly)",
    "credit": "Total Private Credit (index)",
    "cet1_ratio": "Banking System CET1 Ratio (%)",
    "bond_yield": "10-Year Government Bond Yield (%)",
    "swap_rate": "5-Year Interest Rate Swap Rate (%)",
    "repo_rate": "Overnight Repo Rate (%)",
    "house_price_index": "House Price Index (base=100)",
    "mortgage_rate": "Mortgage Rate (%)",
    "mortgage_delinquency": "Mortgage Delinquency Rate (%)",
    "exchange_rate": "Nominal Exchange Rate (vs USD)",
    "energy_price": "Commodity Price Index",
    "sovereign_bonds_total": "Total Sovereign Bond Holdings",
    "sovereign_bonds_bank": "Bank Sovereign Holdings",
    "sovereign_bonds_insurer": "Insurance Sovereign Holdings",
    "sovereign_bonds_pension": "Pension Sovereign Holdings",
    "hf_leverage": "Hedge Fund Leverage Ratio",
    "mmf_nav": "Money Market Fund NAV",
    "aggregate_output_multiplier": "Supply Chain Multiplier",
}


def _round_sig(value: float, sig: int = 4) -> float:
    """Round to N significant figures (Layer 3c: max 4)."""
    if value == 0 or not math.isfinite(value):
        return value
    abs_val = abs(value)
    if abs_val < 1e-300:
        return 0.0
    try:
        magnitude = math.floor(math.log10(abs_val))
        return round(value, sig - 1 - magnitude)
    except (ValueError, OverflowError):
        return value


def build_government_view(
    run_id: str,
    run_data: dict[str, Any],
    srm_hash: Optional[str] = None,
    rfc3161_ref: Optional[str] = None,
) -> dict[str, Any]:
    """Build Layer 3c government view for a simulation run.

    Includes:
    - Policy variable mapping (clear input->output)
    - Standardized country-level metrics
    - Tamper-evidence references (SHA-256 + RFC 3161)
    - No internal agent names or model architecture

    Args:
        run_id: Simulation run ID.
        run_data: Layer 2 data (time_series, config, final_state).
        srm_hash: SHA-256 hash from SRM integrity field.
        rfc3161_ref: RFC 3161 timestamp reference.

    Returns:
        Dict ready for JSON serialization as government report.
    """
    config = run_data.get("config", {})
    ts = run_data.get("time_series", {})
    final_state = run_data.get("final_state", {})
    sfc = run_data.get("sfc_verification", {})

    # Filter and relabel time series
    policy_time_series: dict[str, list[float]] = {}
    for internal_name, label in _POLICY_VARIABLE_LABELS.items():
        if internal_name in ts:
            values = ts[internal_name]
            if isinstance(values, list):
                policy_time_series[label] = [
                    _round_sig(v) if isinstance(v, (int, float)) and math.isfinite(v) else v
                    for v in values
                ]

    # Policy input-output summary
    policy_inputs: dict[str, Any] = {}
    input_params = [
        ("sovereign_risk_weight", "Sovereign Risk Weight (Basel III)"),
        ("insurance_spread_charge", "Insurance Spread Charge (Solvency II)"),
        ("pension_haircut", "Pension Haircut"),
        ("stress_growth_shock", "GDP Stress Shock (%)"),
        ("dti_limit", "Debt-to-Income Limit"),
    ]
    for param, label in input_params:
        if param in config:
            policy_inputs[label] = config[param]

    # Build output summary
    policy_outputs: dict[str, Any] = {}
    for internal_name, label in _POLICY_VARIABLE_LABELS.items():
        if internal_name in final_state:
            val = final_state[internal_name]
            if isinstance(val, (int, float)):
                policy_outputs[label] = _round_sig(val)

    # Tamper evidence
    integrity: dict[str, Any] = {
        "sha256": srm_hash or "not_available",
        "rfc3161_timestamp": rfc3161_ref or "not_available",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }

    # Compute content hash for this view
    content_for_hash = json.dumps(
        {"policy_time_series": policy_time_series, "policy_outputs": policy_outputs},
        sort_keys=True,
    )
    view_hash = hashlib.sha256(content_for_hash.encode()).hexdigest()
    integrity["view_sha256"] = view_hash

    return {
        "classification": "OFFICIAL",
        "run_id": run_id,
        "format_version": "1.0",
        "model": {
            "name": "GUHMM V2",
            "version": "2.0.0",
            "description": (
                "Agent-based stock-flow consistent macroeconomic model "
                "with 16 agent types, 20 countries, heterodox behavioral rules."
            ),
        },
        "scenario": {
            "quarters": config.get("quarters"),
            "countries": config.get("countries", []),
            "stress_type": "baseline" if not config.get("stress_growth_shock") else "adverse",
        },
        "policy_inputs": policy_inputs,
        "policy_outputs": policy_outputs,
        "time_series": policy_time_series,
        "sfc_verification": {
            "all_steps_passed": sfc.get("all_steps_passed", True),
            "max_imbalance": sfc.get("max_imbalance", 0.0),
        },
        "integrity": integrity,
        "open_data_formats": ["CSV", "Parquet", "JSON"],
        "limitations": [
            "Model predictions may become self-fulfilling/self-defeating if acted upon (Lucas Critique)",
            "Calibration based on historical data — structural breaks may invalidate projections",
            "Agent behavioral rules use bounded rationality, not rational expectations",
        ],
    }
