# Reflexivity feedback module — Sprint 35.
# Formalizes Soros (1987) reflexivity via Brock & Hommes (1998)
# Adaptive Belief System with fundamentalist/chartist switching.
#
# OFF-SFC: price signal only — no balance sheet changes, no ledger calls.
# Same safe pattern as SwapMarket (Sprint 24) and RepoMarket (Sprint 29).
#
# References:
#   Soros, G. (1987) The Alchemy of Finance, Simon & Schuster
#   Soros, G. (2013) "Fallibility, Reflexivity, and the Human Uncertainty Principle",
#       Journal of Economic Methodology, 20(4), 309-329
#   Brock, W.A. & Hommes, C.H. (1998) "Heterogeneous Beliefs and Routes to Chaos
#       in a Simple Asset Pricing Model", JEDC, 22(8-9), 1235-1274
#   Hommes, C.H. (2006) "Heterogeneous Agent Models in Economics and Finance",
#       Handbook of Computational Economics, Vol. 2, Ch. 23
#   De Grauwe, P. (2012) Lectures on Behavioral Macroeconomics, Princeton UP
module ReflexivityMod

export ReflexivityModule, update_sentiment!, sentiment_index, chartist_weight

using Random

# ── Struct ──

"""
    ReflexivityModule

Brock-Hommes (1998) Adaptive Belief System with two strategy types:
- Fundamentalists: expect mean-reversion toward equilibrium value
- Chartists: extrapolate recent yield trends

The intensity of choice parameter β controls herding — higher β means agents
switch more aggressively toward the recently profitable strategy, producing
reflexive boom-bust dynamics (Soros 1987).

OFF-SFC: sentiment modulates dealer risk appetite. No balance sheet changes.
"""
mutable struct ReflexivityModule
    # Belief system weights (sum to 1.0)
    n_fundamentalist::Float64      # weight on fundamentalist strategy [0,1]
    n_chartist::Float64            # weight on chartist strategy [0,1]
    # Strategy parameters
    beta::Float64                  # intensity of choice (key novel parameter)
    phi_f::Float64                 # fundamentalist mean-reversion speed
    phi_c::Float64                 # chartist trend extrapolation coefficient
    # Performance tracking (cumulative realized profit)
    U_fundamentalist::Float64
    U_chartist::Float64
    # Previous forecasts (for profit computation next period)
    prev_f_fund::Float64
    prev_f_chart::Float64
    # State
    sentiment::Float64             # s_t ∈ [-1, +1]
    fundamental_value::Float64     # long-run equilibrium estimate
    # History
    sentiment_history::Vector{Float64}
    chartist_weight_history::Vector{Float64}
    # ON/OFF toggle (for counterfactual A/B comparison)
    enabled::Bool
end

"""Construct ReflexivityModule with default parameters."""
function ReflexivityModule(; beta::Float64=1.5, phi_f::Float64=0.15,
                            phi_c::Float64=0.30, enabled::Bool=false)
    ReflexivityModule(
        0.5, 0.5,               # equal initial weights
        beta, phi_f, phi_c,
        0.0, 0.0,               # zero initial profits
        0.0, 0.0,               # zero initial forecasts
        0.0,                    # neutral sentiment
        0.035,                  # initial fundamental ≈ policy_rate + spread
        Float64[], Float64[],
        enabled,
    )
end

# ── Core update ──

"""
    update_sentiment!(rm, bond_yield, prev_bond_yield, policy_rate, growth_rate, dt, rng)

Update the reflexivity module for one quarter. Implements the full
Brock-Hommes (1998) adaptive belief switching mechanism:

1. Update fundamental value estimate from macro conditions
2. Compute realized profits from previous period's forecasts
3. Apply multinomial logit switching (intensity of choice β)
4. Compute new sentiment index from weighted forecasts
5. Record history

OFF-SFC: no ledger calls, no balance sheet mutations. Pure signal.
"""
function update_sentiment!(rm::ReflexivityModule, bond_yield::Float64,
                           prev_bond_yield::Float64, policy_rate::Float64,
                           growth_rate::Float64, dt::Float64, rng::AbstractRNG)
    !rm.enabled && return nothing

    # ── 1. Update fundamental value estimate ──
    # Fundamentalists anchor to policy rate + term premium + growth adjustment
    rm.fundamental_value = policy_rate + 0.005 + 0.5 * growth_rate * dt

    # ── 2. Compute realized profits from previous forecasts ──
    # Profit = forecast × actual yield change (did yield move as predicted?)
    yield_change = bond_yield - prev_bond_yield
    profit_fund = rm.prev_f_fund * yield_change
    profit_chart = rm.prev_f_chart * yield_change

    # Exponential decay on cumulative profits (memory ~ 4 quarters)
    decay = 0.75
    rm.U_fundamentalist = decay * rm.U_fundamentalist + profit_fund
    rm.U_chartist = decay * rm.U_chartist + profit_chart

    # ── 3. Multinomial logit switching (Brock-Hommes 1998) ──
    # n_h,t = exp(β × U_h) / Σ exp(β × U_h)
    # Clamp arguments to prevent overflow
    arg_fund = rm.beta * clamp(rm.U_fundamentalist, -10.0, 10.0)
    arg_chart = rm.beta * clamp(rm.U_chartist, -10.0, 10.0)

    # Numerically stable softmax
    max_arg = max(arg_fund, arg_chart)
    exp_fund = exp(arg_fund - max_arg)
    exp_chart = exp(arg_chart - max_arg)
    total_exp = exp_fund + exp_chart

    rm.n_fundamentalist = exp_fund / total_exp
    rm.n_chartist = exp_chart / total_exp

    # ── 4. Compute new forecasts ──
    # Fundamentalists: expect reversion toward fundamental
    f_fund = rm.phi_f * (rm.fundamental_value - bond_yield)
    # Chartists: extrapolate recent trend
    f_chart = rm.phi_c * yield_change

    # Store for next period's profit computation
    rm.prev_f_fund = f_fund
    rm.prev_f_chart = f_chart

    # ── 5. Sentiment index = weighted average of forecasts ──
    raw_sentiment = rm.n_fundamentalist * f_fund + rm.n_chartist * f_chart

    # Add small noise (microstructure uncertainty)
    noise = 0.005 * randn(rng)
    rm.sentiment = clamp(raw_sentiment + noise, -1.0, 1.0)

    # ── 6. Record history ──
    push!(rm.sentiment_history, rm.sentiment)
    push!(rm.chartist_weight_history, rm.n_chartist)

    return nothing
end

# ── Accessors ──

"""Current sentiment index ∈ [-1, +1]."""
sentiment_index(rm::ReflexivityModule)::Float64 = rm.sentiment

"""Current chartist weight ∈ [0, 1]."""
chartist_weight(rm::ReflexivityModule)::Float64 = rm.n_chartist

end # module ReflexivityMod
