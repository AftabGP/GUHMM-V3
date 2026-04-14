# Endogenous repo market — Sprint 29.
# Repo rate anchored to policy rate with stress-dependent spread.
# Literature: Gorton & Metrick (2012) securitized banking + repo runs,
# Krishnamurthy (2010) amplification via haircut spirals,
# Copeland, Martin & Walker (2014) tri-party repo.
module RepoMarketMod

export RepoMarket, update_repo_rate!, repo_funding_cost

"""
    RepoMarket

Unified repo market connecting HF margin loans, mREIT repo borrowing,
and MMF funding to a single endogenous overnight rate.

OFF-SFC: this is a price-setting mechanism, not a new stock.
The underlying loans are already counted in bank.loans (HF prime brokerage)
and mREIT.repo_borrowing (OFF-SFC per Sprint 26).
"""
mutable struct RepoMarket
    repo_rate::Float64              # overnight secured rate
    base_spread::Float64            # spread over policy rate (normal: ~5-25 bps)
    stress_spread::Float64          # additional spread under stress (0 in normal times)
    haircut::Float64                # collateral haircut (normal: 2-5%, stress: 10-50%)
    repo_rate_history::Vector{Float64}
end

"""Default construction: anchored to policy rate + 10bps."""
function RepoMarket(policy_rate::Float64)
    rate = policy_rate + 0.001  # 10 bps normal spread
    RepoMarket(rate, 0.001, 0.0, 0.02, Float64[rate])
end

"""
    update_repo_rate!(rm, policy_rate, yield_stress, fire_sale_pressure)

Update the endogenous repo rate. The rate has three components:
1. Policy rate anchor (CB sets the floor)
2. Base spread (normal intermediation cost, ~5-25 bps)
3. Stress spread (widens under fire sales / yield stress)

Gorton & Metrick (2012): repo haircuts rose from ~0% to 45% during 2007-2009.
Krishnamurthy (2010): haircut spirals amplify initial shocks.
"""
function update_repo_rate!(rm::RepoMarket, policy_rate::Float64,
                           yield_stress::Float64, fire_sale_pressure::Float64)
    # Stress spread: proportional to yield stress + fire sale pressure
    # Gorton & Metrick (2012): repo spread can widen 200-500 bps in crisis
    rm.stress_spread = 0.8 * rm.stress_spread + 0.2 * (
        yield_stress * 0.5 + fire_sale_pressure * 0.01
    )
    rm.stress_spread = clamp(rm.stress_spread, 0.0, 0.05)  # cap at 500 bps

    # Haircut: rises under stress (Krishnamurthy 2010)
    # Normal: 2%, Stress: up to 50%
    target_haircut = 0.02 + yield_stress * 2.0 + fire_sale_pressure * 0.05
    rm.haircut = 0.7 * rm.haircut + 0.3 * clamp(target_haircut, 0.02, 0.50)

    # Repo rate = policy_rate + base_spread + stress_spread
    rm.repo_rate = policy_rate + rm.base_spread + rm.stress_spread
    rm.repo_rate = clamp(rm.repo_rate, 0.0, 0.20)  # floor at 0, cap at 20%

    push!(rm.repo_rate_history, rm.repo_rate)
    return nothing
end

"""
    repo_funding_cost(rm, position, dt) -> Float64

Quarterly funding cost for a given position size at current repo rate.
"""
function repo_funding_cost(rm::RepoMarket, position::Float64, dt::Float64)::Float64
    max(rm.repo_rate, 0.001) * position * dt
end

end # module RepoMarketMod
