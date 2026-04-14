# HedgeFundAgent — 4 representative hedge funds with leverage constraints and fire sales.
# Composition pattern: HedgeFundState references BankAgent by pb_bank_index in BankingSystem.
# Sovereign bonds are ON the SFC sovereign bond identity (unlike dealer inventory).
# Margin loans are OFF the loan SFC identity (internal tracking only).
# Fire sales transfer bonds to banking system and increase dealer inventory for price impact.
module HedgeFundMod

export HedgeFundState, HedgeFundSystem,
       hf_mark_to_market!, hf_check_leverage!, hf_forced_selling!, hf_reset_quarterly!,
       total_hf_sovereign_bonds, total_hf_margin_loans, total_hf_nav,
       net_worth, financial_assets, financial_liabilities, total_sovereign_demand

using Random
using ..BankMod
using ..BankingSystemMod
using ..LedgerMod

# ── Strategy types (from Tier 13 ontology) ──

@enum HFStrategy MACRO=1 RV=2 MULTI=3 LS=4

# ── Prime broker codes — subset of PRIMARY_DEALER_CODES ──

const HF_REGISTRY = [
    # (code, name, strategy, pb_code, sov_bonds, target_lev, max_lev, maint_margin, risk_aversion)
    (:MACRO_HF, "Macro Strategy HF",    MACRO, :GS,       10.0, 3.0,  5.0,  0.25, 0.20),
    (:RV_HF,    "Relative Value HF",    RV,    :MS,        8.0, 6.0, 10.0,  0.25, 0.15),
    (:MULTI_HF, "Multi-Strategy HF",    MULTI, :JPM,       7.0, 4.0,  7.0,  0.25, 0.25),
    (:LS_HF,    "Long-Short Equity HF", LS,    :BARCLAYS,  5.0, 2.5,  4.0,  0.30, 0.30),
]

# ── Structs ──

mutable struct HedgeFundState
    # Identity
    name::Symbol
    strategy::HFStrategy
    pb_bank_index::Int              # prime broker index into BankingSystem.banks[]
    # Balance sheet (sovereign_bonds ON SFC)
    sovereign_bonds::Float64        # government bond holdings (face value)
    # Off-SFC tracking
    margin_loans::Float64           # borrowing from prime broker
    unrealized_pnl::Float64         # MTM on bond portfolio (off-SFC, like dealer swap_mtm)
    # Derived
    nav::Float64                    # sovereign_bonds - margin_loans + unrealized_pnl
    # Behavioral parameters (heterogeneous by strategy)
    target_leverage::Float64        # gross_exposure / NAV target (2-8x)
    max_leverage::Float64           # PB-imposed maximum before margin call
    maintenance_margin_pct::Float64 # minimum margin before forced selling
    risk_aversion::Float64          # affects selling aggressiveness
    # State
    leverage::Float64               # current: sovereign_bonds / max(nav, 1.0)
    margin_call_active::Bool
    forced_sell_amount::Float64     # bonds to sell this quarter
    quarterly_pnl::Float64
end

mutable struct HedgeFundSystem
    funds::Vector{HedgeFundState}
    n_funds::Int
    quarterly_forced_sales::Float64  # aggregate fire sales this quarter
end

# ── Constructor ──

"""
    HedgeFundSystem(bs::BankingSystem; rng)

Construct 4 representative hedge funds. Each fund references a prime broker
bank in the BankingSystem by index. Leverage parameters vary by strategy:
MACRO (3x), RV (6x), MULTI (4x), LS (2.5x).
"""
function HedgeFundSystem(bs::BankingSystemMod.BankingSystem; rng::AbstractRNG=MersenneTwister(42))
    funds = HedgeFundState[]
    for (code, name_str, strategy, pb_code, sov_bonds, tgt_lev, max_lev, maint, risk_av) in HF_REGISTRY
        idx = findfirst(b -> b.code == pb_code, bs.banks)
        idx === nothing && error("Prime broker $pb_code not found in BankingSystem")

        # margin_loans derived from target leverage: lev = sov / nav → nav = sov / lev
        # nav = sov - margin → margin = sov - sov/lev = sov * (1 - 1/lev)
        margin = sov_bonds * (1.0 - 1.0 / tgt_lev)
        nav = sov_bonds - margin  # == sov_bonds / tgt_lev
        leverage = sov_bonds / max(nav, 1e-10)

        push!(funds, HedgeFundState(
            code, strategy, idx,
            sov_bonds,                          # sovereign_bonds (on SFC)
            margin, 0.0,                        # margin_loans, unrealized_pnl
            nav,                                # nav
            tgt_lev, max_lev, maint, risk_av,   # behavioral params
            leverage, false, 0.0, 0.0,          # state: leverage, no margin call, no forced sell
        ))
    end
    HedgeFundSystem(funds, length(funds), 0.0)
end

"""Construct an empty HedgeFundSystem (for enable_nbfi=false)."""
function HedgeFundSystem()
    HedgeFundSystem(HedgeFundState[], 0, 0.0)
end

# ── Mark-to-Market ──

"""
    hf_mark_to_market!(hfs, bond_yield, prev_bond_yield)

Mark hedge fund portfolios to market. Duration ≈ 5Y:
  pnl = sovereign_bonds × (-5.0 × yield_change)
Unrealized P&L is OFF the SFC check (like dealer swap MTM).
NAV and leverage are updated.
"""
function hf_mark_to_market!(hfs::HedgeFundSystem, bond_yield::Float64, prev_bond_yield::Float64)
    yield_change = bond_yield - prev_bond_yield
    for hf in hfs.funds
        duration = 5.0
        pnl = hf.sovereign_bonds * (-duration * yield_change)
        hf.unrealized_pnl += pnl
        hf.quarterly_pnl += pnl
        hf.nav = hf.sovereign_bonds - hf.margin_loans + hf.unrealized_pnl
        hf.leverage = hf.sovereign_bonds / max(hf.nav, 0.1)
    end
    return nothing
end

# ── Leverage Check ──

"""
    hf_check_leverage!(hfs)

Check leverage constraints. If leverage > max_leverage, compute forced sell amount.
Uses CD-2 crisis specification: sell enough to bring leverage to target.
"""
function hf_check_leverage!(hfs::HedgeFundSystem)
    for hf in hfs.funds
        if hf.leverage > hf.max_leverage && hf.sovereign_bonds > 1.0
            # Need to sell bonds to reduce leverage back toward target
            # At target: sov_new / nav_new = target_leverage
            # Selling X bonds: sov_new = sov - X, margin_new = margin - X (deleverage)
            # nav_new = nav (unchanged by sale at face value)
            # leverage_new = (sov - X) / nav → X = sov - nav * target_leverage
            sell = hf.sovereign_bonds - hf.nav * hf.target_leverage
            sell = clamp(sell, 0.0, hf.sovereign_bonds - 0.5)  # keep minimum holding
            hf.margin_call_active = sell > 0.01
            hf.forced_sell_amount = sell
        else
            hf.margin_call_active = false
            hf.forced_sell_amount = 0.0
        end
    end
    return nothing
end

# ── Forced Selling ──

"""
    hf_forced_selling!(hfs, bs, ledger, step)

Execute forced sales: transfer sovereign bonds from HF to banking system.
SFC: hf.sovereign_bonds ↓ X, bank.sovereign_bonds ↑ X → net sov_fa unchanged.
Margin loans decrease by sale amount (off-SFC deleveraging).
Accumulates quarterly_forced_sales for yield stress premium computation.
"""
function hf_forced_selling!(hfs::HedgeFundSystem, bs::BankingSystemMod.BankingSystem,
                            ledger::LedgerMod.Ledger, step::Int)
    hfs.quarterly_forced_sales = 0.0
    for hf in hfs.funds
        sell = hf.forced_sell_amount
        sell <= 0.01 && continue

        # Transfer bonds: HF → banking system
        hf.sovereign_bonds -= sell
        alloc = BankingSystemMod.allocate_bond_purchase(bs, sell)
        for (i, bank) in enumerate(bs.banks)
            bank.sovereign_bonds += alloc[i]
        end

        # Deleverage: reduce margin loans (off-SFC)
        hf.margin_loans = max(hf.margin_loans - sell, 0.0)

        # Update NAV and leverage after sale
        hf.nav = hf.sovereign_bonds - hf.margin_loans + hf.unrealized_pnl
        hf.leverage = hf.sovereign_bonds / max(hf.nav, 0.1)

        # Ledger entry (records the transfer for audit trail)
        push!(ledger.entries, LedgerMod.LedgerEntry(
            :hedge_fund, :sovereign_bonds, :banking_system, :sovereign_bonds,
            sell, step, :forced_sale
        ))

        hfs.quarterly_forced_sales += sell
    end
    return nothing
end

# ── Quarterly Reset ──

"""Reset quarterly flow state for all funds."""
function hf_reset_quarterly!(hfs::HedgeFundSystem)
    for hf in hfs.funds
        hf.quarterly_pnl = 0.0
        hf.forced_sell_amount = 0.0
        hf.margin_call_active = false
        # Reset unrealized_pnl each quarter — it's a quarterly MTM flow, not cumulative.
        # Without this, small yield drifts compound and cause a death spiral.
        hf.unrealized_pnl = 0.0
    end
    hfs.quarterly_forced_sales = 0.0
    return nothing
end

# ── Aggregation ──

total_hf_sovereign_bonds(hfs::HedgeFundSystem)::Float64 =
    isempty(hfs.funds) ? 0.0 : sum(hf.sovereign_bonds for hf in hfs.funds)

total_hf_margin_loans(hfs::HedgeFundSystem)::Float64 =
    isempty(hfs.funds) ? 0.0 : sum(hf.margin_loans for hf in hfs.funds)

total_hf_nav(hfs::HedgeFundSystem)::Float64 =
    isempty(hfs.funds) ? 0.0 : sum(hf.nav for hf in hfs.funds)

# ── Balance sheet functions (dispatch targets) ──

financial_assets(hf::HedgeFundState)::Float64 = hf.sovereign_bonds
financial_liabilities(hf::HedgeFundState)::Float64 = hf.margin_loans
net_worth(hf::HedgeFundState)::Float64 = hf.nav
total_sovereign_demand(hf::HedgeFundState)::Float64 = hf.sovereign_bonds

end # module HedgeFundMod
