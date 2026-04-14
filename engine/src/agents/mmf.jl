# Money Market Fund agent — SEC Rule 2a-7 with NAV stability and run dynamics.
# 3 representative MMFs: government (CNAV), prime (VNAV), EU (LVNAV).
# Sovereign bonds are ON the SFC sovereign bond identity.
# Shares outstanding are OFF the SFC check (internal tracking).
# Redemptions transfer bonds to banking system, deposits to households ("dash for cash").
module MMFMod

export MMFState, MMFSystem,
       mmf_compute_redemption_pressure!, mmf_execute_redemptions!, mmf_reset_quarterly!,
       total_mmf_sovereign_bonds, total_mmf_shares,
       net_worth, financial_assets, financial_liabilities, total_sovereign_demand

using Random
using ..BankMod
using ..BankingSystemMod
using ..LedgerMod

# ── Fund types (SEC 2a-7 classifications) ──

@enum MMFType GOV=1 PRIME=2 LVNAV=3

# ── Registry ──

const MMF_REGISTRY = [
    # (code, name, type, sponsor_code, sov_bonds, shares, daily_liq, weekly_liq, fee_threshold, run_sensitivity)
    (:GOV_MMF,   "Government MMF",   GOV,   :JPM, 30.0, 30.0, 0.25, 0.50, 0.005, 0.2),
    (:PRIME_MMF, "Prime MMF",        PRIME, :GS,  25.0, 25.0, 0.25, 0.50, 0.005, 1.0),
    (:LVNAV_MMF, "EU LVNAV MMF",    LVNAV, :BNP, 15.0, 15.0, 0.25, 0.50, 0.005, 0.5),
]

# ── Structs ──

mutable struct MMFState
    # Identity
    name::Symbol
    mmf_type::MMFType
    sponsor_bank_index::Int         # sponsor bank index into BankingSystem.banks[]
    # Balance sheet (sovereign_bonds ON SFC)
    sovereign_bonds::Float64        # government bonds / T-bills
    # Liabilities (off-SFC tracking)
    shares_outstanding::Float64     # liability to shareholders, NAV ~ $1.00
    # Regulatory (SEC 2a-7, 2023 amendments)
    daily_liquid_min::Float64       # 0.25 (25%)
    weekly_liquid_min::Float64      # 0.50 (50%)
    nav_per_share::Float64          # target $1.00
    liquidity_fee_threshold::Float64 # 0.005 (0.5% NAV deviation)
    # Behavioral
    run_sensitivity::Float64        # multiplier for redemption pressure (GOV=0.2, PRIME=1.0)
    # State
    redemption_pressure::Float64    # 0-1 scale
    quarterly_redemptions::Float64
    quarterly_bond_sales::Float64
end

mutable struct MMFSystem
    funds::Vector{MMFState}
    n_funds::Int
    quarterly_total_redemptions::Float64
    quarterly_total_bond_sales::Float64
end

# ── Constructor ──

"""
    MMFSystem(bs::BankingSystem; rng)

Construct 3 representative MMFs. Each references a sponsor bank in the
BankingSystem. GOV (CNAV, least run-prone), PRIME (VNAV, most run-prone),
LVNAV (EU, medium). Total sovereign_bonds = 70, shares = 70.
"""
function MMFSystem(bs::BankingSystemMod.BankingSystem; rng::AbstractRNG=MersenneTwister(42))
    funds = MMFState[]
    for (code, name_str, mtype, sponsor_code, sov, shares, d_liq, w_liq, fee_thresh, sensitivity) in MMF_REGISTRY
        idx = findfirst(b -> b.code == sponsor_code, bs.banks)
        idx === nothing && error("MMF sponsor bank $sponsor_code not found in BankingSystem")

        push!(funds, MMFState(
            code, mtype, idx,
            sov,                                # sovereign_bonds (on SFC)
            shares,                             # shares_outstanding
            d_liq, w_liq,                       # liquidity minimums
            1.0,                                # nav_per_share
            fee_thresh,                         # liquidity fee threshold
            sensitivity,                        # run_sensitivity
            0.0, 0.0, 0.0,                     # state: no pressure, no redemptions
        ))
    end
    MMFSystem(funds, length(funds), 0.0, 0.0)
end

"""Construct an empty MMFSystem (for enable_nbfi=false)."""
function MMFSystem()
    MMFSystem(MMFState[], 0, 0.0, 0.0)
end

# ── Redemption Pressure ──

"""
    mmf_compute_redemption_pressure!(mmfs, bond_yield, prev_bond_yield, hf_forced_sales)

Compute redemption pressure for each MMF based on:
  1. Bond yield volatility (market stress signal)
  2. HF forced sales (contagion from hedge fund deleveraging)
PRIME MMFs are most sensitive (run_sensitivity=1.0).
GOV MMFs are most stable (run_sensitivity=0.2).
"""
function mmf_compute_redemption_pressure!(mmfs::MMFSystem, bond_yield::Float64,
                                          prev_bond_yield::Float64,
                                          hf_forced_sales::Float64)
    yield_vol = abs(bond_yield - prev_bond_yield) / max(prev_bond_yield, 0.01)
    contagion = hf_forced_sales / 50.0  # normalize: 50 units of fire sales → pressure 1.0

    for mmf in mmfs.funds
        base_pressure = yield_vol * 10.0  # scale yield vol to [0, ~1]
        contagion_pressure = contagion * 0.5
        mmf.redemption_pressure = clamp(
            mmf.run_sensitivity * (base_pressure + contagion_pressure),
            0.0, 1.0
        )
    end
    return nothing
end

# ── Execute Redemptions ──

"""
    mmf_execute_redemptions!(mmfs, bs, h, ledger, step)

Execute MMF redemptions: investors redeem shares → MMF sells sovereign bonds →
banks absorb bonds → household gets deposits ("dash for cash").

SFC flow:
  - mmf.sovereign_bonds ↓ Y, bank.sovereign_bonds ↑ Y → sov_fa net 0 ✓
  - h.deposits ↑ Y, bank.deposits ↑ Y (via sync) → dep_fa/fl increase equally ✓
  - mmf.shares ↓ Y (off-SFC internal tracking)
"""
function mmf_execute_redemptions!(mmfs::MMFSystem, bs::BankingSystemMod.BankingSystem,
                                  h, ledger::LedgerMod.Ledger, step::Int)
    mmfs.quarterly_total_redemptions = 0.0
    mmfs.quarterly_total_bond_sales = 0.0

    for mmf in mmfs.funds
        # Only redeem if pressure exceeds a threshold
        mmf.redemption_pressure < 0.05 && continue
        mmf.sovereign_bonds < 0.5 && continue

        # Redemption amount: pressure × shares × quarterly rate
        base_rate = 0.03  # 3% normal quarterly redemption
        stress_rate = mmf.redemption_pressure * 0.15  # up to 15% in extreme stress
        redemption_rate = base_rate + stress_rate
        redemption = redemption_rate * mmf.shares_outstanding
        redemption = min(redemption, mmf.sovereign_bonds - 0.1)  # keep minimum holding
        redemption = max(redemption, 0.0)

        redemption < 0.01 && continue

        # MMF sells bonds to banking system
        mmf.sovereign_bonds -= redemption
        alloc = BankingSystemMod.allocate_bond_purchase(bs, redemption)
        for (i, bank) in enumerate(bs.banks)
            bank.sovereign_bonds += alloc[i]
        end

        # Household gets deposits ("dash for cash")
        h.deposits += redemption

        # MMF shares decrease
        mmf.shares_outstanding -= redemption

        # Update NAV per share
        if mmf.shares_outstanding > 0.01
            mmf.nav_per_share = mmf.sovereign_bonds / mmf.shares_outstanding
        end

        # Ledger entry
        push!(ledger.entries, LedgerMod.LedgerEntry(
            :mmf, :sovereign_bonds, :household, :deposits,
            redemption, step, :redemption
        ))

        mmf.quarterly_redemptions += redemption
        mmf.quarterly_bond_sales += redemption
        mmfs.quarterly_total_redemptions += redemption
        mmfs.quarterly_total_bond_sales += redemption
    end
    return nothing
end

# ── Quarterly Reset ──

"""Reset quarterly flow state for all funds."""
function mmf_reset_quarterly!(mmfs::MMFSystem)
    for mmf in mmfs.funds
        mmf.quarterly_redemptions = 0.0
        mmf.quarterly_bond_sales = 0.0
        mmf.redemption_pressure = 0.0
    end
    mmfs.quarterly_total_redemptions = 0.0
    mmfs.quarterly_total_bond_sales = 0.0
    return nothing
end

# ── Aggregation ──

total_mmf_sovereign_bonds(mmfs::MMFSystem)::Float64 =
    isempty(mmfs.funds) ? 0.0 : sum(m.sovereign_bonds for m in mmfs.funds)

total_mmf_shares(mmfs::MMFSystem)::Float64 =
    isempty(mmfs.funds) ? 0.0 : sum(m.shares_outstanding for m in mmfs.funds)

# ── Balance sheet functions (dispatch targets) ──

financial_assets(mmf::MMFState)::Float64 = mmf.sovereign_bonds
financial_liabilities(mmf::MMFState)::Float64 = mmf.shares_outstanding
net_worth(mmf::MMFState)::Float64 = mmf.sovereign_bonds - mmf.shares_outstanding
total_sovereign_demand(mmf::MMFState)::Float64 = mmf.sovereign_bonds

end # module MMFMod
