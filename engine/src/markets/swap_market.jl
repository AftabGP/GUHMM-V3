# SwapMarket — endogenous swap rate generation from dealer oligopoly.
# NOT a traditional agent — market mechanism that aggregates dealer quotes.
# THE PILLAR 5 TEST: do these endogenous swap rates Granger-cause bond yields?
module SwapMarketMod

export SwapMarket, clear_swap_market!, add_yield_stress!

using Random
using ..DealerMod

# ── Struct ──

mutable struct SwapMarket
    swap_rate::Float64               # current quarter consensus rate
    bond_yield::Float64              # auction-clearing yield
    swap_spread::Float64             # swap_rate - bond_yield
    swap_rate_history::Vector{Float64}
    bond_yield_history::Vector{Float64}
    total_notional::Float64
    total_volume::Float64
    # Sprint 25 — fire sale price impact channel
    yield_stress_premium::Float64    # accumulates from NBFI fire sales, decays 50%/quarter
end

"""Construct SwapMarket with initial rates and empty histories."""
function SwapMarket()
    SwapMarket(
        0.04, 0.035, 0.005,         # initial rates
        Float64[], Float64[],         # empty histories
        0.0, 0.0,                     # volumes
        0.0,                          # yield_stress_premium
    )
end

# ── Market Clearing ──

"""
    clear_swap_market!(sm, ds, policy_rate, deficit, dt, rng) -> (swap_rate, bond_yield)

Two-phase market clearing:

Phase 1 — Swap rate from dealer quotes:
  s_t = Σ(w_i · s_i) / Σ(w_i)   where w_i = 1/γ_i

Phase 2 — Bond yield with partial adjustment (THE GRANGER MECHANISM):
  y_t = (1-φ)·y_{t-1} + φ·(s_t - spread_base) + fiscal_premium + ε_t
  where φ=0.4 creates the temporal lag that produces Granger causality.
"""
function clear_swap_market!(sm::SwapMarket, ds::DealerMod.DealerSystem,
                            policy_rate::Float64, deficit::Float64,
                            dt::Float64, rng::AbstractRNG)
    prev_swap_rate = sm.swap_rate

    # ── Phase 1: Swap rate from dealer quotes ──
    total_weight = 0.0
    weighted_sum = 0.0
    total_volume = 0.0

    for d in ds.dealers
        swap_quote = DealerMod.dealer_swap_quote(d, policy_rate, dt)
        w = 1.0 / max(d.risk_aversion, 0.1)  # aggressive dealers have more weight
        weighted_sum += w * swap_quote
        total_weight += w
        # Dealer swap volume proportional to aggressiveness
        volume = w * 100.0  # notional units
        total_volume += volume
    end

    sm.swap_rate = total_weight > 1e-10 ? weighted_sum / total_weight : policy_rate + 0.005
    sm.swap_rate = clamp(sm.swap_rate, -0.01, 0.20)

    # ── Phase 2: Bond yield with partial adjustment ──
    # THIS IS THE MECHANISM THAT CREATES GRANGER CAUSALITY.
    # Bond yield responds to PREVIOUS quarter's swap rate (prev_swap_rate), not
    # the just-updated current rate. This one-period lag creates the temporal
    # structure that Granger causality tests detect: s_{t-1} → y_t.
    phi = 0.4  # partial adjustment speed
    spread_base = 0.005  # structural swap spread (~50bps)
    fiscal_premium = deficit / 10000.0  # deficit raises yield
    noise = 0.0003 * randn(rng)  # microstructure noise

    # Sprint 25: yield_stress_premium from NBFI fire sales (decays each quarter)
    sm.yield_stress_premium *= 0.5  # 50% decay per quarter (~3-month half-life)

    sm.bond_yield = (1.0 - phi) * sm.bond_yield +
                    phi * (prev_swap_rate - spread_base) +
                    fiscal_premium + sm.yield_stress_premium + noise
    sm.bond_yield = clamp(sm.bond_yield, 0.001, 0.30)  # raised upper bound for crisis

    # Update swap spread identity
    sm.swap_spread = sm.swap_rate - sm.bond_yield

    # Record histories
    push!(sm.swap_rate_history, sm.swap_rate)
    push!(sm.bond_yield_history, sm.bond_yield)

    # Update dealer inventories
    for (i, d) in enumerate(ds.dealers)
        w = 1.0 / max(d.risk_aversion, 0.1)
        dealer_volume = w * 100.0 * (0.8 + 0.4 * rand(rng))  # stochastic volume
        DealerMod.update_dealer_inventory!(
            d, 0.0, dealer_volume, sm.swap_rate, prev_swap_rate, dt
        )
    end

    sm.total_notional += total_volume
    sm.total_volume = total_volume

    return (sm.swap_rate, sm.bond_yield)
end

"""
    add_yield_stress!(sm, stress_amount)

Accumulate yield stress premium from NBFI fire sales.
Called by simulation steps 11.7 (HF) and 11.8 (MMF).
Decays 50% per quarter in clear_swap_market!().
"""
function add_yield_stress!(sm::SwapMarket, stress_amount::Float64)
    sm.yield_stress_premium += stress_amount
    return nothing
end

end # module SwapMarketMod
