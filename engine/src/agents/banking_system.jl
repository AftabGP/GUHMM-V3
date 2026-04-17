# BankingSystem — wraps N heterogeneous BankAgents with allocation + aggregation.
# SFC invariant: sum(per-bank allocations) == system total, guaranteed by normalized shares.
module BankingSystemMod

export BankingSystem,
       sync_banking_deposits!, allocate_equity_change!,
       allocate_new_lending, allocate_bond_purchase, allocate_loan_repayment,
       allocate_qe!,
       total_loans, total_sovereign_bonds, total_reserves, total_deposits,
       total_equity, total_cb_borrowing, total_hqla,
       system_cet1_ratio, system_max_new_lending,
       system_financial_assets, system_financial_liabilities,
       # Sprint 46 — Agent heterogeneity
       strategic_allocate_new_lending, resolve_failed_banks!,
       active_bank_count, is_bank_active, bank_cet1_ratios,
       # Sprint 54 — Consolidation metrics
       AcquisitionEvent, select_acquirer, update_market_shares!

using ..BankMod
using ..GSIBRegistryMod
using ..DataLoaderMod

# ── Struct ──

mutable struct BankingSystem
    banks::Vector{BankAgent}
    market_shares::Vector{Float64}
    n_banks::Int
end

"""
    BankingSystem(; total_loans, total_sovereign_bonds, ..., sovereign_risk_weight, registry)

Construct a heterogeneous banking system from the G-SIB registry.
Each bank's balance sheet is scaled by its market share from the registry.
Regulatory parameters (gsib_surcharge, cet1_min, rw_corporate) come from each GSIBRecord.
`sovereign_risk_weight` overrides the registry value (for Monte Carlo counterfactuals).
"""
function BankingSystem(;
    total_loans::Float64 = 600.0,
    total_sovereign_bonds::Float64 = 150.0,
    total_reserves::Float64 = 100.0,
    total_hqla_other::Float64 = 0.0,
    total_deposits::Float64 = 700.0,
    total_interbank::Float64 = 0.0,
    total_cb_borrowing::Float64 = 50.0,
    total_equity::Float64 = 100.0,
    sovereign_risk_weight::Float64 = 0.0,
    total_net_cash_outflows::Float64 = 200.0,
    total_rsf::Float64 = 500.0,
    total_asf::Float64 = 600.0,
    registry::Vector{GSIBRecord} = get_gsib_registry(),
)
    n = length(registry)
    shares = [r.market_share for r in registry]

    # Normalize shares (registry should already be normalized, but be safe)
    share_sum = sum(shares)
    if abs(share_sum - 1.0) > 1e-10
        shares ./= share_sum
    end

    banks = Vector{BankAgent}(undef, n)
    for (i, rec) in enumerate(registry)
        s = shares[i]
        banks[i] = BankAgent(
            # Balance sheet scaled by market share
            loans              = s * total_loans,
            sovereign_bonds    = s * total_sovereign_bonds,
            reserves           = s * total_reserves,
            hqla_other         = s * total_hqla_other,
            deposits           = s * total_deposits,
            interbank_borrowing = s * total_interbank,
            cb_borrowing       = s * total_cb_borrowing,
            equity             = s * total_equity,
            # Regulatory params: surcharge from record, risk weight from argument (CF override)
            sovereign_risk_weight = sovereign_risk_weight,
            rw_corporate       = rec.rw_corporate,
            cet1_min           = rec.cet1_min,
            gsib_surcharge     = rec.gsib_surcharge,
            net_cash_outflows  = s * total_net_cash_outflows,
            required_stable_funding  = s * total_rsf,
            available_stable_funding = s * total_asf,
            # Identity
            name          = rec.name,
            code          = rec.code,
            jurisdiction  = rec.jurisdiction,
            gsib_bucket   = rec.gsib_bucket,
        )
    end

    BankingSystem(banks, shares, n)
end

"""
    BankingSystem(bank_data::Vector{BankInitData}; sovereign_risk_weight=0.0)

Construct a heterogeneous banking system from real institutional data (Sprint 53).
Each bank's balance sheet comes directly from regulatory filings (EDGAR/FFIEC/EBA)
rather than scaling system totals by market share.

Market shares are computed from actual total_assets ratios.
The `sovereign_risk_weight` override is preserved for Monte Carlo counterfactuals.
"""
function BankingSystem(
    bank_data::Vector{BankInitData};
    sovereign_risk_weight::Float64 = 0.0,
)
    n = length(bank_data)
    n > 0 || throw(ArgumentError("bank_data must not be empty"))

    # Compute market shares from actual total assets
    total_assets_vec = [d.loans + d.sovereign_bonds + d.reserves + d.hqla_other for d in bank_data]
    total_system_assets = sum(total_assets_vec)
    shares = if total_system_assets > 0
        total_assets_vec ./ total_system_assets
    else
        fill(1.0 / n, n)
    end

    banks = Vector{BankAgent}(undef, n)
    for (i, d) in enumerate(bank_data)
        banks[i] = bank_data_to_agent(d)
        # Override sovereign risk weight for counterfactual analysis
        if sovereign_risk_weight != d.sovereign_risk_weight
            banks[i].sovereign_risk_weight = sovereign_risk_weight
        end
    end

    BankingSystem(banks, shares, n)
end

# ── Aggregation functions ──

total_loans(bs::BankingSystem)::Float64 = sum(b.loans for b in bs.banks)
total_sovereign_bonds(bs::BankingSystem)::Float64 = sum(b.sovereign_bonds for b in bs.banks)
total_reserves(bs::BankingSystem)::Float64 = sum(b.reserves for b in bs.banks)
total_deposits(bs::BankingSystem)::Float64 = sum(b.deposits for b in bs.banks)
total_equity(bs::BankingSystem)::Float64 = sum(b.equity for b in bs.banks)
total_cb_borrowing(bs::BankingSystem)::Float64 = sum(b.cb_borrowing for b in bs.banks)
total_hqla(bs::BankingSystem)::Float64 = sum(BankMod.hqla(b) for b in bs.banks)

"""System-level CET1 = total equity / total RWA (RWA-weighted average)."""
function system_cet1_ratio(bs::BankingSystem)::Float64
    total_rwa = sum(BankMod.risk_weighted_assets(b) for b in bs.banks)
    total_rwa < 1e-10 && return 1.0  # avoid div by zero if no risk assets
    return total_equity(bs) / total_rwa
end

"""Total lending capacity across all banks."""
system_max_new_lending(bs::BankingSystem)::Float64 =
    sum(BankMod.max_new_lending(b) for b in bs.banks)

system_financial_assets(bs::BankingSystem)::Float64 =
    sum(BankMod.financial_assets(b) for b in bs.banks)

system_financial_liabilities(bs::BankingSystem)::Float64 =
    sum(BankMod.financial_liabilities(b) for b in bs.banks)

# ── Allocation functions ──
# All allocation functions guarantee: sum(per-bank allocation) == total amount.

"""Sync deposits across all banks: bank_i.deposits = share_i × total_deposits."""
function sync_banking_deposits!(bs::BankingSystem, h, f, g)
    td = h.deposits + f.deposits + g.deposits
    for (i, b) in enumerate(bs.banks)
        b.deposits = bs.market_shares[i] * td
    end
    return nothing
end

"""Distribute equity change (income/expense) across banks by market share."""
function allocate_equity_change!(bs::BankingSystem, amount::Float64)
    for (i, b) in enumerate(bs.banks)
        b.equity += bs.market_shares[i] * amount
    end
    return nothing
end

"""Compute per-bank new lending allocation, capacity-weighted. Returns Vector{Float64}."""
function allocate_new_lending(bs::BankingSystem, total_demand::Float64)::Vector{Float64}
    alloc = Vector{Float64}(undef, bs.n_banks)
    capacities = [BankMod.max_new_lending(b) for b in bs.banks]
    total_cap = sum(capacities)

    if total_cap > 1e-10
        for i in 1:bs.n_banks
            alloc[i] = (capacities[i] / total_cap) * total_demand
        end
    else
        # Fallback to market share if no bank has lending capacity
        for i in 1:bs.n_banks
            alloc[i] = bs.market_shares[i] * total_demand
        end
    end
    return alloc
end

"""Compute per-bank bond purchase allocation, proportional to existing holdings."""
function allocate_bond_purchase(bs::BankingSystem, total_purchase::Float64)::Vector{Float64}
    alloc = Vector{Float64}(undef, bs.n_banks)
    holdings = [b.sovereign_bonds for b in bs.banks]
    total_held = sum(holdings)

    if total_held > 1e-10
        for i in 1:bs.n_banks
            alloc[i] = (holdings[i] / total_held) * total_purchase
        end
    else
        for i in 1:bs.n_banks
            alloc[i] = bs.market_shares[i] * total_purchase
        end
    end
    return alloc
end

"""Compute per-bank loan repayment allocation, proportional to loan book."""
function allocate_loan_repayment(bs::BankingSystem, total_repayment::Float64)::Vector{Float64}
    alloc = Vector{Float64}(undef, bs.n_banks)
    loans = [b.loans for b in bs.banks]
    total_l = sum(loans)

    if total_l > 1e-10
        for i in 1:bs.n_banks
            alloc[i] = (loans[i] / total_l) * total_repayment
        end
    else
        for i in 1:bs.n_banks
            alloc[i] = bs.market_shares[i] * total_repayment
        end
    end
    return alloc
end

"""Distribute QE: CB buys sovereign bonds from banks, pays with reserves.
   Proportional to each bank's sovereign bond holdings."""
function allocate_qe!(bs::BankingSystem, qe_amount::Float64)
    holdings = [b.sovereign_bonds for b in bs.banks]
    total_held = sum(holdings)
    total_held < 1e-10 && return nothing

    for (i, b) in enumerate(bs.banks)
        share = holdings[i] / total_held
        b.sovereign_bonds -= share * qe_amount
        b.reserves += share * qe_amount
    end
    return nothing
end

# ── Sprint 46: Agent Heterogeneity + Differential Crisis Dynamics ──
# Strategic lending allocation (Adrian & Shin 2010), bank failure/resolution
# (Battiston et al. 2012), fire sale contagion (Cont & Schaanning 2017).

"""Check if a bank is active (equity > 0 and has positive assets)."""
is_bank_active(b::BankAgent)::Bool = b.equity > 0.0 && BankMod.financial_assets(b) > 0.0

"""Count of active (non-failed) banks."""
active_bank_count(bs::BankingSystem)::Int = count(is_bank_active, bs.banks)

"""Per-bank CET1 ratios vector."""
function bank_cet1_ratios(bs::BankingSystem)::Vector{Float64}
    return [BankMod.cet1_ratio(b) for b in bs.banks]
end

"""
    strategic_allocate_new_lending(bs, total_demand) -> Vector{Float64}

CET1-conditional lending allocation (Adrian & Shin 2010).
Banks in stress reduce or halt lending:
  - CET1 > 10%:  full lending capacity (normal operations)
  - CET1 6-10%:  reduced capacity × 0.5 (conservation buffer binding)
  - CET1 < 6%:   lending halted (critical — preserving capital)
  - Inactive:     zero capacity
"""
function strategic_allocate_new_lending(bs::BankingSystem, total_demand::Float64)::Vector{Float64}
    alloc = Vector{Float64}(undef, bs.n_banks)
    effective = Vector{Float64}(undef, bs.n_banks)

    for (i, b) in enumerate(bs.banks)
        if !is_bank_active(b)
            effective[i] = 0.0
        else
            cap = BankMod.max_new_lending(b)
            cet1 = BankMod.cet1_ratio(b)
            if cet1 > 0.10
                effective[i] = cap           # normal
            elseif cet1 > 0.06
                effective[i] = cap * 0.5     # stressed — conservation buffer binding
            else
                effective[i] = 0.0           # critical — lending halted
            end
        end
    end

    total_eff = sum(effective)
    if total_eff > 1e-10
        for i in 1:bs.n_banks
            alloc[i] = (effective[i] / total_eff) * total_demand
        end
    else
        # No bank has effective capacity — zero allocation
        fill!(alloc, 0.0)
    end
    return alloc
end

"""
    AcquisitionEvent

Record of a directed bank acquisition during resolution (Sprint 54).
Tracks who acquired whom, what was transferred, and taxpayer cost.
Pattern: Bear Stearns→JPM, WaMu→JPM (FDIC 2017).
"""
struct AcquisitionEvent
    failed_index::Int         # Index of failed bank in BankingSystem
    failed_code::Symbol       # Code of failed bank
    acquirer_index::Int       # Index of acquiring bank (0 = no acquirer, proportional fallback)
    acquirer_code::Symbol     # Code of acquiring bank (:NONE if proportional)
    deposits_transferred::Float64
    loans_transferred::Float64
    fire_sale_loss::Float64   # Loss from liquidating non-performing assets
    taxpayer_cost::Float64    # = fire_sale_loss (absorbed by system/government)
end

"""
    select_acquirer(bs::BankingSystem, failed_idx::Int, failed_indices::Vector{Int}) -> Int

Select acquiring bank for a failed institution (D5 decision).
Eligibility: CET1 > 7% (conservation buffer) AND active AND not failed.
Selection: max(CET1 × total_assets) among eligible — strongest bank absorbs franchise.
Returns index of acquirer, or 0 if no eligible acquirer (fallback to proportional).

Calibrated to FDIC 2008-2013 patterns (Berger & Bouwman 2013).
"""
function select_acquirer(bs::BankingSystem, failed_idx::Int, failed_indices::Vector{Int})::Int
    best_idx = 0
    best_score = -Inf

    for (j, b) in enumerate(bs.banks)
        j == failed_idx && continue
        j in failed_indices && continue
        !is_bank_active(b) && continue

        cet1 = BankMod.cet1_ratio(b)
        cet1 < 0.07 && continue  # must exceed conservation buffer

        # Score: CET1 ratio × total assets — strongest + largest
        score = cet1 * BankMod.financial_assets(b)
        if score > best_score
            best_score = score
            best_idx = j
        end
    end

    return best_idx
end

"""
    update_market_shares!(bs::BankingSystem)

Recompute market shares from current total assets.
Called after resolution to reflect post-acquisition concentration.
"""
function update_market_shares!(bs::BankingSystem)
    total_system = 0.0
    for b in bs.banks
        total_system += BankMod.financial_assets(b)
    end
    if total_system > 1e-10
        for (i, b) in enumerate(bs.banks)
            bs.market_shares[i] = BankMod.financial_assets(b) / total_system
        end
    end
    return nothing
end

"""
    resolve_failed_banks!(bs; fire_sale_discount=0.80) -> (Int, Vector{AcquisitionEvent})

Resolve banks with equity <= 0 via directed acquisition (Sprint 54, D1).

Resolution mechanics (Battiston et al. 2012, Cont & Schaanning 2017, FDIC 2017):
  1. Identify failed banks (equity <= 0)
  2. For each failed bank, select an acquirer (select_acquirer — D5)
  3. Acquirer absorbs deposits + performing loans from failed bank
  4. Non-performing assets liquidated at fire_sale_discount
  5. Fire sale loss distributed to ALL surviving banks (indirect contagion)
  6. Failed bank zeroed out (inactive)
  7. Market shares recomputed to reflect post-acquisition concentration

If no eligible acquirer exists, falls back to proportional redistribution.

Returns (count_resolved, Vector{AcquisitionEvent}).
Capped at one resolution round per call to prevent infinite cascade.
"""
function resolve_failed_banks!(bs::BankingSystem; fire_sale_discount::Float64=0.80)::Tuple{Int, Vector{AcquisitionEvent}}
    failed_indices = Int[]
    for (i, b) in enumerate(bs.banks)
        if b.equity <= 0.0 && BankMod.financial_assets(b) > 1e-10
            push!(failed_indices, i)
        end
    end

    events = AcquisitionEvent[]
    isempty(failed_indices) && return (0, events)

    # Compute surviving equity for fire sale loss distribution
    surviving_equity = 0.0
    for (i, b) in enumerate(bs.banks)
        if !(i in failed_indices) && is_bank_active(b)
            surviving_equity += b.equity
        end
    end

    for idx in failed_indices
        failed = bs.banks[idx]
        assets = BankMod.financial_assets(failed)
        failed_code = failed.code

        # Fire sale loss from liquidating non-performing assets
        fire_sale_loss = assets * (1.0 - fire_sale_discount)

        # Distribute fire sale loss to surviving banks (Cont & Schaanning 2017)
        if surviving_equity > 1e-10
            for (j, b) in enumerate(bs.banks)
                if !(j in failed_indices) && is_bank_active(b)
                    loss_share = (b.equity / surviving_equity) * fire_sale_loss
                    b.equity -= loss_share
                end
            end
        end

        # Select acquirer (D5: strongest eligible bank)
        acq_idx = select_acquirer(bs, idx, failed_indices)

        deposits_transferred = failed.deposits
        loans_transferred = failed.loans

        if acq_idx > 0
            # Directed acquisition: acquirer absorbs deposits + performing loans
            acquirer = bs.banks[acq_idx]
            acquirer.deposits += failed.deposits
            acquirer.loans += failed.loans
            acquirer.sovereign_bonds += failed.sovereign_bonds
            acquirer.reserves += failed.reserves
            acquirer.hqla_other += failed.hqla_other
            # Acquirer also takes on interbank liabilities
            acquirer.interbank_borrowing += failed.interbank_borrowing
            acquirer.cb_borrowing += failed.cb_borrowing
            # Net equity effect: acquirer gains net assets minus fire sale haircut
            # (fire sale loss already distributed above to all survivors)

            push!(events, AcquisitionEvent(
                idx, failed_code, acq_idx, acquirer.code,
                deposits_transferred, loans_transferred,
                fire_sale_loss, fire_sale_loss,
            ))
        else
            # Fallback: proportional redistribution (no single acquirer eligible)
            if failed.deposits > 1e-10
                surviving_deposits = 0.0
                for (j, b) in enumerate(bs.banks)
                    if !(j in failed_indices) && is_bank_active(b)
                        surviving_deposits += b.deposits
                    end
                end
                if surviving_deposits > 1e-10
                    for (j, b) in enumerate(bs.banks)
                        if !(j in failed_indices) && is_bank_active(b)
                            dep_share = (b.deposits / surviving_deposits) * failed.deposits
                            b.deposits += dep_share
                        end
                    end
                end
            end

            push!(events, AcquisitionEvent(
                idx, failed_code, 0, :NONE,
                deposits_transferred, 0.0,
                fire_sale_loss, fire_sale_loss,
            ))
        end

        # Zero out failed bank
        failed.loans = 0.0
        failed.sovereign_bonds = 0.0
        failed.reserves = 0.0
        failed.hqla_other = 0.0
        failed.deposits = 0.0
        failed.interbank_borrowing = 0.0
        failed.cb_borrowing = 0.0
        failed.equity = 0.0
    end

    # Recompute market shares post-acquisition (Sprint 54)
    update_market_shares!(bs)

    return (length(failed_indices), events)
end

end # module BankingSystemMod
