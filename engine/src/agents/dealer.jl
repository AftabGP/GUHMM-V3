# DealerAgent — 8 primary dealers with inventory management and swap rate quoting.
# Composition pattern: DealerState references BankAgent by index in BankingSystem.
# Dealer positions (bond_inventory, swap_notional) are OFF-BALANCE-SHEET for SFC.
# Only quarterly_trading_pnl enters SFC via bank equity channel.
module DealerMod

export DealerState, DealerSystem, PRIMARY_DEALER_CODES,
       dealer_swap_quote, dealer_bond_bid, update_dealer_inventory!,
       dealer_pnl!, total_swap_notional, total_bond_inventory

using Random
using ..BankMod
using ..BankingSystemMod
using ..LedgerMod

# ── The 8 primary dealers (matching Sprint 16 ontology swap_dealer desks) ──

const PRIMARY_DEALER_CODES = [:JPM, :CITI, :GS, :MS, :HSBC, :BARCLAYS, :BNP, :DB]

# ── Structs ──

mutable struct DealerState
    # Identity — index into BankingSystem.banks[]
    bank_index::Int
    code::Symbol
    # Inventory (off-balance-sheet)
    bond_inventory::Float64          # trading book overlay
    swap_notional_net::Float64       # net IRS notional (positive = receive-fixed)
    swap_mark_to_market::Float64     # cumulative MTM on swap book
    # Behavioral parameters (heterogeneous)
    risk_aversion::Float64           # γ_i: higher = wider quotes (0.3-2.5)
    inventory_target::Float64        # target net inventory (typically 0.0)
    quote_aggressiveness::Float64    # θ_i: lower = tighter spreads (0.1-0.5)
    # Rate expectations
    expected_policy_rate::Float64    # E_i[r_{t+1}] — adaptive
    term_premium_view::Float64       # dealer-specific view on term premium
    # Flow state (reset each quarter)
    quarterly_trading_pnl::Float64
    quarterly_swap_volume::Float64
end

mutable struct DealerSystem
    dealers::Vector{DealerState}
    n_dealers::Int
end

"""
    DealerSystem(bs::BankingSystem; rng)

Construct 8 primary dealers from the BankingSystem.
Risk aversion is heterogeneous: bucket 4 (JPM) = most aggressive,
bucket 1 = most cautious. Matches Sprint 16 ontology swap_dealer desks.
"""
function DealerSystem(bs::BankingSystemMod.BankingSystem; rng::AbstractRNG=MersenneTwister(42))
    dealers = DealerState[]
    for code in PRIMARY_DEALER_CODES
        idx = findfirst(b -> b.code == code, bs.banks)
        idx === nothing && error("Primary dealer $code not found in BankingSystem")
        bucket = bs.banks[idx].gsib_bucket
        # Higher bucket = more aggressive (lower risk aversion)
        gamma = 0.5 + (5 - bucket) * 0.3 + 0.1 * randn(rng)
        gamma = clamp(gamma, 0.3, 2.5)
        theta = 0.3 - (bucket - 1) * 0.05 + 0.02 * randn(rng)
        theta = clamp(theta, 0.1, 0.5)
        tp_view = 0.005 + 0.001 * randn(rng)
        tp_view = clamp(tp_view, 0.001, 0.015)

        push!(dealers, DealerState(
            idx, code,
            0.0, 0.0, 0.0,                    # inventory: zero initial
            gamma, 0.0, theta,                 # behavioral params
            0.035, tp_view,                    # expectations
            0.0, 0.0,                          # flow state
        ))
    end
    DealerSystem(dealers, length(dealers))
end

# ── Swap Rate Quoting ──

"""
    dealer_swap_quote(d::DealerState, policy_rate::Float64, dt::Float64) -> Float64

Dealer i's quoted swap rate:
  s_i = E_i[r] + tp_i + rp_i
where:
  E_i[r] = 0.7 * E_prev + 0.3 * r_t  (adaptive expectations)
  tp_i   = view - θ * bond_inventory / normalizer  (inventory-adjusted term premium)
  rp_i   = γ * |swap_notional| / normalizer * 0.001  (risk premium from exposure)
"""
function dealer_swap_quote(d::DealerState, policy_rate::Float64, dt::Float64)::Float64
    # Update adaptive expectations
    d.expected_policy_rate = 0.7 * d.expected_policy_rate + 0.3 * policy_rate

    # Inventory-adjusted term premium
    normalizer = 1000.0  # scale for inventory effects
    tp = d.term_premium_view - d.quote_aggressiveness * (d.bond_inventory / normalizer)

    # Risk premium from swap exposure
    rp = d.risk_aversion * abs(d.swap_notional_net) / normalizer * 0.001

    swap_quote = d.expected_policy_rate + tp + rp
    return clamp(swap_quote, -0.01, 0.20)
end

# ── Bond Auction Bid ──

"""
    dealer_bond_bid(d::DealerState, swap_rate::Float64, deficit::Float64) -> Float64

Bond auction bid yield, anchored to swap rate (Pillar 5 structural linkage).
  y_bid = swap_rate + base_spread + inventory_penalty
"""
function dealer_bond_bid(d::DealerState, swap_rate::Float64, deficit::Float64)::Float64
    base_spread = 0.005  # 50bps swap spread
    inventory_penalty = d.risk_aversion * max(d.bond_inventory, 0.0) / 5000.0
    bid = swap_rate - base_spread + inventory_penalty
    return clamp(bid, 0.001, 0.25)
end

# ── Inventory Management ──

"""
    update_dealer_inventory!(d, bond_alloc, swap_volume, swap_rate, prev_swap_rate, dt)

Update dealer inventory positions:
  - bond_inventory accumulates auction allocation, decays 10% per quarter
  - swap_notional grows with flow, decays 5% per quarter (maturity runoff)
  - swap MTM from rate changes
  - quarterly P&L from spread income + MTM
"""
function update_dealer_inventory!(d::DealerState, bond_alloc::Float64,
                                  swap_volume::Float64, swap_rate::Float64,
                                  prev_swap_rate::Float64, dt::Float64)
    # Bond inventory: accumulate allocation, decay toward zero
    d.bond_inventory = d.bond_inventory * 0.90 + bond_alloc

    # Swap notional: grow with volume, decay 5% for maturity runoff
    d.swap_notional_net = d.swap_notional_net * 0.95 + swap_volume

    # MTM on swap book: rate_change * notional * duration_approx
    rate_change = swap_rate - prev_swap_rate
    duration_approx = 5.0  # ~5Y equivalent duration
    mtm_change = rate_change * d.swap_notional_net * duration_approx * 0.01
    d.swap_mark_to_market += mtm_change

    # Quarterly P&L: spread income + MTM + carry
    spread_income = abs(swap_volume) * 0.0005 * dt  # half a bp per unit notional
    carry = d.bond_inventory * swap_rate * dt * 0.01  # carry on bond inventory
    d.quarterly_trading_pnl += spread_income + mtm_change + carry
    d.quarterly_swap_volume += abs(swap_volume)

    return nothing
end

# ── P&L Settlement (SFC bridge) ──

"""
    dealer_pnl!(ds, bs, ledger, step)

Settle dealer P&L: flows to underlying bank equity.
This is the ONLY channel through which dealer activity enters the SFC framework.
"""
function dealer_pnl!(ds::DealerSystem, bs::BankingSystemMod.BankingSystem,
                     ledger::LedgerMod.Ledger, step::Int)
    for d in ds.dealers
        pnl = d.quarterly_trading_pnl
        if abs(pnl) > 1e-12
            bs.banks[d.bank_index].equity += pnl
            push!(ledger.entries, LedgerMod.LedgerEntry(
                :dealer, :trading_pnl, :banking_system, :equity,
                abs(pnl), step, pnl > 0 ? :income : :expense
            ))
        end
        # Reset quarterly flow state
        d.quarterly_trading_pnl = 0.0
        d.quarterly_swap_volume = 0.0
    end
    return nothing
end

# ── Aggregation ──

total_swap_notional(ds::DealerSystem)::Float64 =
    sum(abs(d.swap_notional_net) for d in ds.dealers)

total_bond_inventory(ds::DealerSystem)::Float64 =
    sum(d.bond_inventory for d in ds.dealers)

end # module DealerMod
