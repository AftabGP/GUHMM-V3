# 4-channel cross-country contagion engine — Sprint 40.
#
# Channels:
#   1. Financial: cross-border bank mark-to-market (Allen & Gale 2000, OFF-SFC)
#   2. Trade: demand spillover via production network (Eichengreen et al. 1996, OFF-SFC)
#   3. Portfolio: capital flow rebalancing (Rey 2015, Calvo 1998, ON-SFC)
#   4. FX: exchange rate adjustment (Dornbusch, OFF-SFC)
#
# SFC Safety:
#   - Channels 1, 2, 4 are OFF-SFC (valuation/parameter changes, no flows)
#   - Channel 3 is ON-SFC: cross_border_transfer! creates matched debit/credit
#   - verify_sfc! must pass across ALL 20 countries after contagion step
#
# References:
#   - Allen & Gale (2000) — Financial Contagion
#   - Acemoglu, Ozdaglar & Tahbaz-Salehi (2015) — Systemic Risk and Stability
#   - Eichengreen, Rose & Wyplosz (1996) — Contagious Currency Crises
#   - Rey (2015) — Dilemma not Trilemma
#   - Calvo (1998) — Capital Flows and Capital-Market Crises
#   - Bruno & Shin (2015) — Cross-Border Banking
module ContagionMod

export ContagionConfig, ContagionState, CountryState,
       init_contagion, apply_financial_contagion!, apply_trade_contagion!,
       apply_portfolio_contagion!, apply_fx_contagion!,
       run_contagion_step!, contagion_summary

using Random
using Statistics

# These modules are siblings included in GUHMM before this file
import ..ExposureMatrixMod
import ..GlobalCycleMod
import ..SuddenStopMod

using ..ExposureMatrixMod: ExposureMatrix, TradeMatrix, build_default_exposure_matrix,
                           build_default_trade_matrix, N_CONTAGION_COUNTRIES,
                           CONTAGION_COUNTRY_CODES, is_c6_country
using ..GlobalCycleMod: GlobalCycleState, update_global_cycle!, global_risk_factor
using ..SuddenStopMod: SuddenStopState, check_sudden_stop!, is_in_sudden_stop,
                       sudden_stop_flow_multiplier, reset_sudden_stop!

# ── Configuration ──────────────────────────────────────────────

"""Configuration for the contagion engine."""
Base.@kwdef struct ContagionConfig
    enabled::Bool = true
    # Channel toggles (for ablation study, H5)
    enable_financial::Bool = true
    enable_trade::Bool = true
    enable_portfolio::Bool = true
    enable_fx::Bool = true
    # Financial channel parameters
    financial_duration::Float64 = 5.0   # Average duration of sovereign bonds (years)
    financial_fire_sale_threshold::Float64 = 0.5  # Excess capital buffer fraction triggering fire sales
    financial_fire_sale_amplifier::Float64 = 2.0  # Acemoglu et al. (2015) phase transition
    # Trade channel parameters
    trade_elasticity::Float64 = 1.5     # Trade flow elasticity to GDP changes
    # Portfolio channel parameters
    portfolio_base_flow::Float64 = 0.01  # Base quarterly capital flow (fraction of GDP)
    portfolio_rate_sensitivity::Float64 = 50.0  # Flow sensitivity to rate differential
    # FX channel parameters
    fx_passthrough_advanced::Float64 = 0.15  # FX pass-through for advanced economies
    fx_passthrough_em::Float64 = 0.40         # FX pass-through for EM
end

# ── Country state for contagion ──────────────────────────────

"""Snapshot of a country's relevant state for contagion computation."""
mutable struct CountryState
    code::String
    index::Int                   # 1-based index in CONTAGION_COUNTRY_CODES
    is_c6::Bool
    # Macro state
    gdp_level::Float64
    gdp_growth::Float64          # Quarterly growth rate
    sovereign_spread::Float64    # Spread over risk-free rate
    policy_rate::Float64
    exchange_rate::Float64       # vs USD (1.0 for US)
    # Bank state
    bank_cet1_ratio::Float64     # Aggregate CET1 ratio
    bank_excess_capital::Float64 # CET1 - minimum requirement
    # Contagion-specific
    mtm_loss::Float64            # Mark-to-market loss this quarter (financial channel)
    trade_demand_shock::Float64  # Demand shock from trade partners (trade channel)
    net_capital_flow::Float64    # Net capital inflow (portfolio channel)
    fx_depreciation::Float64     # Exchange rate depreciation this quarter (FX channel)
    # Foreign rate (endogenous from other countries)
    foreign_rate::Float64        # GDP-weighted average of other countries' rates
    risk_premium::Float64        # Endogenous risk premium
    # Sudden stop
    sudden_stop::SuddenStopState
end

function CountryState(code::String, idx::Int, is_c6::Bool)
    CountryState(
        code, idx, is_c6,
        100.0, 0.02, 0.0, 0.03, 1.0,
        0.12, 0.04,
        0.0, 0.0, 0.0, 0.0,
        0.03, 0.0,
        SuddenStopState(threshold=0.03, duration=2, is_c6=is_c6),
    )
end

# ── Contagion engine state ──────────────────────────────────

"""Full contagion engine state across all countries."""
mutable struct ContagionState
    config::ContagionConfig
    countries::Vector{CountryState}
    exposure::ExposureMatrix
    trade::TradeMatrix
    global_cycle::GlobalCycleState
    step::Int
end

"""Initialize contagion engine."""
function init_contagion(;
    config::ContagionConfig=ContagionConfig(),
    exposure::ExposureMatrix=build_default_exposure_matrix(),
    trade::TradeMatrix=build_default_trade_matrix(),
)::ContagionState
    countries = [
        CountryState(
            CONTAGION_COUNTRY_CODES[i], i,
            is_c6_country(i),
        )
        for i in 1:N_CONTAGION_COUNTRIES
    ]
    gc = GlobalCycleState(n_countries=N_CONTAGION_COUNTRIES)
    return ContagionState(config, countries, exposure, trade, gc, 0)
end

# ── Channel 1: Financial Contagion (OFF-SFC) ──────────────────

"""
    apply_financial_contagion!(cs) -> Nothing

Cross-border bank mark-to-market losses (Allen & Gale 2000).

When country j's sovereign spread widens by Δs_j, banks in country i
holding j's bonds suffer MTM loss = exposure_ij * duration * Δs_j.
This reduces bank i's effective CET1 ratio.

OFF-SFC: valuation change only, no balance sheet flow.
"""
function apply_financial_contagion!(cs::ContagionState)::Nothing
    !cs.config.enable_financial && return nothing

    N = length(cs.countries)
    duration = cs.config.financial_duration

    for i in 1:N
        total_loss = 0.0
        for j in 1:N
            i == j && continue
            exp_ij = cs.exposure.matrix[i, j]
            spread_change = max(0.0, cs.countries[j].sovereign_spread - 0.02)
            loss = exp_ij * duration * spread_change
            total_loss += loss
        end

        cs.countries[i].mtm_loss = total_loss

        # Check for fire sale amplification (Acemoglu et al. 2015)
        # Phase transition: small losses absorbed linearly, large losses amplified
        if total_loss > cs.config.financial_fire_sale_threshold * cs.countries[i].bank_excess_capital
            total_loss *= cs.config.financial_fire_sale_amplifier
            cs.countries[i].mtm_loss = total_loss
        end

        # Impact on CET1 and sovereign spread
        cet1_impact = min(total_loss * 0.1, 0.02)  # max 2pp CET1 reduction
        cs.countries[i].bank_cet1_ratio = max(0.04, cs.countries[i].bank_cet1_ratio - cet1_impact)

        # Spread widens with bank stress (sovereign-bank doom loop)
        spread_impact = cet1_impact * 2.0  # 200bps per pp of CET1 loss
        cs.countries[i].sovereign_spread += spread_impact
    end

    return nothing
end

# ── Channel 2: Trade Contagion (OFF-SFC) ──────────────────────

"""
    apply_trade_contagion!(cs) -> Nothing

Trade demand spillover (Eichengreen, Rose & Wyplosz 1996).

When country j's GDP falls, country i's export demand falls by
trade_share_ij * Δg_j * trade_elasticity.

OFF-SFC: modifies exogenous demand parameter, no flows.
"""
function apply_trade_contagion!(cs::ContagionState)::Nothing
    !cs.config.enable_trade && return nothing

    N = length(cs.countries)
    elasticity = cs.config.trade_elasticity

    for i in 1:N
        total_demand_shock = 0.0
        for j in 1:N
            i == j && continue
            trade_ij = cs.trade.matrix[i, j]
            # Negative GDP growth in j reduces demand for i's exports
            gdp_shock = min(0.0, cs.countries[j].gdp_growth)
            total_demand_shock += trade_ij * gdp_shock * elasticity
        end
        cs.countries[i].trade_demand_shock = total_demand_shock
    end

    return nothing
end

# ── Channel 3: Portfolio Contagion (ON-SFC) ───────────────────

"""
    apply_portfolio_contagion!(cs, rng) -> Nothing

Capital flow rebalancing (Rey 2015, Calvo 1998).

Capital flows respond to:
1. Global risk factor (VIX) — flight to safety in stress
2. Rate differentials — higher rates attract capital
3. Sudden stop trigger — self-fulfilling flow reversal

ON-SFC: actual transfer between country RestOfWorld agents.
Must be matched by cross_border_transfer! in the simulation loop.
"""
function apply_portfolio_contagion!(cs::ContagionState, rng)::Nothing
    !cs.config.enable_portfolio && return nothing

    N = length(cs.countries)
    risk_factor = global_risk_factor(cs.global_cycle)

    # Compute GDP-weighted average policy rate (for differential)
    total_gdp = sum(c.gdp_level for c in cs.countries)
    avg_rate = total_gdp > 0 ? sum(c.policy_rate * c.gdp_level for c in cs.countries) / total_gdp : 0.03

    for i in 1:N
        c = cs.countries[i]
        reset_sudden_stop!(c.sudden_stop)

        # Base flow: toward higher-yielding countries
        rate_diff = c.policy_rate - avg_rate
        base_flow = cs.config.portfolio_base_flow + cs.config.portfolio_rate_sensitivity * rate_diff * 0.001

        # Global cycle modulation (Rey 2015)
        # High VIX → capital flows TO C6 (safe havens), AWAY FROM EM
        if c.is_c6
            cycle_effect = risk_factor * 0.005  # C6 receives flight-to-safety
        else
            cycle_effect = -risk_factor * 0.015  # EM loses capital in risk-off
        end

        net_flow = base_flow + cycle_effect + 0.002 * randn(rng)

        # Check for sudden stop (Calvo 1998)
        if net_flow < 0
            outflow_ratio = abs(net_flow)
            triggered = check_sudden_stop!(c.sudden_stop, outflow_ratio)
            if triggered || is_in_sudden_stop(c.sudden_stop)
                net_flow = 0.0  # flows freeze
            end
        end

        c.net_capital_flow = net_flow

        # Update endogenous foreign rate and risk premium
        c.foreign_rate = avg_rate
        # Risk premium: higher for EM, higher during risk-off
        if c.is_c6
            c.risk_premium = risk_factor * 0.005
        else
            c.risk_premium = 0.02 + risk_factor * 0.03  # 200-500bps
            if is_in_sudden_stop(c.sudden_stop)
                c.risk_premium += 0.05  # +500bps during sudden stop
            end
        end
    end

    return nothing
end

# ── Channel 4: FX Contagion (OFF-SFC) ─────────────────────────

"""
    apply_fx_contagion!(cs) -> Nothing

Exchange rate adjustment from capital flow changes (Dornbusch).

Depreciation from capital outflows increases import costs (pass-through)
and worsens FX-denominated debt service.

OFF-SFC: price adjustment, no balance sheet flow.
"""
function apply_fx_contagion!(cs::ContagionState)::Nothing
    !cs.config.enable_fx && return nothing

    for c in cs.countries
        # US is numeraire
        c.code == "US" && continue

        # Depreciation driven by capital flow and risk premium
        flow_pressure = -c.net_capital_flow * 5.0  # outflow → depreciation
        risk_pressure = c.risk_premium * 2.0

        depreciation = flow_pressure + risk_pressure
        depreciation = clamp(depreciation, -0.10, 0.20)  # max 20% quarterly depreciation

        c.fx_depreciation = depreciation
        c.exchange_rate *= (1.0 + depreciation)
        c.exchange_rate = clamp(c.exchange_rate, 0.1, 50.0)

        # Pass-through to sovereign spread
        passthrough = c.is_c6 ? cs.config.fx_passthrough_advanced : cs.config.fx_passthrough_em
        spread_impact = max(0.0, depreciation) * passthrough * 0.5
        c.sovereign_spread += spread_impact
    end

    return nothing
end

# ── Full contagion step ───────────────────────────────────────

"""
    run_contagion_step!(cs, rng) -> Nothing

Execute all 4 contagion channels in sequence.

Order matters:
1. Financial — MTM losses affect bank capital
2. Trade — GDP growth changes affect export demand
3. Portfolio — Capital flows respond to risk factor + rates
4. FX — Exchange rates adjust to capital flows

After this step, the simulation loop must:
- Apply cs.countries[i].trade_demand_shock to each country's GDP
- Apply cs.countries[i].net_capital_flow via cross_border_transfer!
- Run verify_sfc! across all countries
"""
function run_contagion_step!(cs::ContagionState, rng)::Nothing
    !cs.config.enabled && return nothing

    cs.step += 1

    # Update global cycle
    us_idx = findfirst(c -> c.code == "US", cs.countries)
    us_rate = us_idx !== nothing ? cs.countries[us_idx].policy_rate : 0.035
    returns = [c.gdp_growth for c in cs.countries]
    update_global_cycle!(cs.global_cycle, us_rate, returns, rng)

    # Run channels in order
    apply_financial_contagion!(cs)
    apply_trade_contagion!(cs)
    apply_portfolio_contagion!(cs, rng)
    apply_fx_contagion!(cs)

    return nothing
end

# ── Summary ──────────────────────────────────────────────────

"""Generate summary dict of current contagion state."""
function contagion_summary(cs::ContagionState)::Dict{String, Any}
    return Dict{String, Any}(
        "step" => cs.step,
        "global_risk_factor" => global_risk_factor(cs.global_cycle),
        "vix_level" => cs.global_cycle.vix_level,
        "n_sudden_stops" => count(c -> is_in_sudden_stop(c.sudden_stop), cs.countries),
        "mean_spread_c6" => mean(c.sovereign_spread for c in cs.countries if c.is_c6),
        "mean_spread_em" => mean(c.sovereign_spread for c in cs.countries if !c.is_c6),
        "max_mtm_loss" => maximum(c.mtm_loss for c in cs.countries),
        "total_capital_flow" => sum(c.net_capital_flow for c in cs.countries),
    )
end

end # module ContagionMod
