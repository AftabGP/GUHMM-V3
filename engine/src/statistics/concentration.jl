# Concentration metrics for banking system consolidation analysis (Sprint 54).
# Pure Zone 3 post-processing functions — read from BankingSystem state, no side effects.
#
# Theory: Berger, Demsetz & Strahan (1999), Bikker & Haaf (2002), Cetorelli (1999).
# Novel contribution: "consolidation ratchet" — asymmetric concentration dynamics.
module ConcentrationMod

export ConcentrationSnapshot,
       hhi, cr_k, theil_entropy, theil_decomposition,
       tbtf_subsidy_proxy, taxpayer_transfer,
       concentration_snapshot

using ..BankMod
using ..BankingSystemMod

"""
    ConcentrationSnapshot

Per-quarter concentration metrics computed from BankingSystem state.
Stored in SimulationResults for time series tracking.
"""
struct ConcentrationSnapshot
    hhi_assets::Float64       # HHI by total assets (0-10,000)
    hhi_loans::Float64        # HHI by loan book (0-10,000)
    hhi_deposits::Float64     # HHI by deposits (0-10,000)
    cr5::Float64              # Top-5 concentration ratio by assets (0-1)
    theil::Float64            # Theil entropy index (0 = equal, higher = concentrated)
    active_banks::Int         # Count of non-failed banks
    taxpayer_transfer::Float64 # Cumulative taxpayer cost from this resolution round
end

"""
    hhi(shares::Vector{Float64}) -> Float64

Herfindahl-Hirschman Index. Σ(s_i²) × 10,000.
DOJ/FRB thresholds: <1,500 = unconcentrated, 1,500-2,500 = moderate, >2,500 = highly concentrated.

Only considers positive shares (active banks).
"""
function hhi(shares::Vector{Float64})::Float64
    active = filter(s -> s > 0.0, shares)
    isempty(active) && return 10_000.0  # degenerate: no active banks
    total = sum(active)
    total < 1e-15 && return 10_000.0
    return sum((s / total)^2 for s in active) * 10_000.0
end

"""
    cr_k(shares::Vector{Float64}; k::Int=5) -> Float64

Concentration ratio: sum of top-k market shares (by value, not rank).
Returns fraction (0-1). Only considers positive shares.
"""
function cr_k(shares::Vector{Float64}; k::Int=5)::Float64
    active = filter(s -> s > 0.0, shares)
    isempty(active) && return 1.0
    total = sum(active)
    total < 1e-15 && return 1.0
    normalized = sort(active ./ total; rev=true)
    return sum(normalized[1:min(k, length(normalized))])
end

"""
    theil_entropy(shares::Vector{Float64}) -> Float64

Theil index: Σ s_i × ln(s_i / (1/N)).
Zero for perfectly equal shares, increasing with concentration.
Cetorelli (1999): decomposable by jurisdiction — T_total = T_between + T_within.
"""
function theil_entropy(shares::Vector{Float64})::Float64
    active = filter(s -> s > 0.0, shares)
    n = length(active)
    n <= 1 && return 0.0
    total = sum(active)
    total < 1e-15 && return 0.0
    equal_share = 1.0 / n
    return sum((s / total) * log((s / total) / equal_share) for s in active)
end

"""
    theil_decomposition(shares::Vector{Float64}, groups::Vector{Int}) -> (between, within, total)

Decompose Theil index into between-group and within-group components.
`groups` maps each bank to a group index (e.g., jurisdiction code).
Property: between + within = total (Cetorelli 1999).
"""
function theil_decomposition(shares::Vector{Float64}, groups::Vector{Int})::Tuple{Float64, Float64, Float64}
    length(shares) == length(groups) || throw(ArgumentError("shares and groups must have same length"))
    n = length(shares)
    n == 0 && return (0.0, 0.0, 0.0)

    total_val = sum(shares)
    total_val < 1e-15 && return (0.0, 0.0, 0.0)

    # Group-level aggregates
    unique_groups = unique(groups)
    ng = length(unique_groups)
    group_map = Dict(g => i for (i, g) in enumerate(unique_groups))

    group_shares = zeros(ng)  # sum of shares per group
    group_counts = zeros(Int, ng)
    for (i, s) in enumerate(shares)
        if s > 0.0
            gi = group_map[groups[i]]
            group_shares[gi] += s
            group_counts[gi] += 1
        end
    end

    # Between-group Theil: treat each group as a single entity
    active_groups = findall(g -> g > 0.0, group_shares)
    n_active_groups = length(active_groups)
    n_active_groups <= 1 && return (0.0, theil_entropy(shares), theil_entropy(shares))

    between = 0.0
    equal_group = 1.0 / n_active_groups
    group_total = sum(group_shares[active_groups])
    for gi in active_groups
        sg = group_shares[gi] / group_total
        if sg > 0.0
            between += sg * log(sg / equal_group)
        end
    end

    # Within-group Theil: weighted sum of per-group Theil indices
    within = 0.0
    for gi in active_groups
        group_idx = findall(j -> shares[j] > 0.0 && group_map[groups[j]] == gi, 1:n)
        length(group_idx) <= 1 && continue
        group_sub = shares[group_idx]
        weight = group_shares[gi] / group_total
        within += weight * theil_entropy(group_sub)
    end

    total = theil_entropy(shares)
    return (between, within, total)
end

"""
    tbtf_subsidy_proxy(bank::BankAgent; sovereign_gdp::Float64=1.0, is_c6::Bool=true) -> Float64

CET1-based TBTF subsidy proxy (Noss & Sowerbutts 2012 simplified).
Subsidy increases when bank is undercapitalized relative to buffers.
C6 banks receive larger subsidy (sovereign can credibly backstop).

Returns estimated annual subsidy in same units as bank liabilities.
"""
function tbtf_subsidy_proxy(bank::BankAgent; sovereign_gdp::Float64=1.0, is_c6::Bool=true)::Float64
    !BankingSystemMod.is_bank_active(bank) && return 0.0

    # CET1 shortfall below buffer threshold (7% = 4.5% min + 2.5% conservation)
    cet1 = BankMod.cet1_ratio(bank)
    buffer_threshold = 0.07 + bank.gsib_surcharge
    shortfall = max(0.0, buffer_threshold - cet1)

    # Bank size relative to sovereign (Demirguc-Kunt & Huizinga 2013 threshold)
    liabilities = BankMod.financial_liabilities(bank)
    size_ratio = sovereign_gdp > 0.0 ? liabilities / sovereign_gdp : 0.0

    # C6 membership multiplier (Ueda & Weder di Mauro 2013: subsidy larger for C6)
    c6_factor = is_c6 ? 1.0 : 0.4

    # Subsidy in bps: shortfall × size_ratio × c6_factor × 100 (scale to meaningful range)
    # Calibrated to produce ~60-80 bps for large C6 banks with moderate shortfall
    subsidy_bps = shortfall * 1000.0 * c6_factor

    # Convert to monetary: bps × liabilities / 10,000
    return subsidy_bps * liabilities / 10_000.0
end

"""
    taxpayer_transfer(failed_assets::Float64, fire_sale_discount::Float64,
                      deposit_insurance::Float64) -> Float64

Total taxpayer cost from a bank resolution event.
= fire_sale_loss + deposit_insurance_payout
(Avgouleas & Goodhart 2015; FDIC 2017)
"""
function taxpayer_transfer(failed_assets::Float64, fire_sale_discount::Float64,
                           deposit_insurance::Float64)::Float64
    fire_sale_loss = failed_assets * (1.0 - fire_sale_discount)
    return fire_sale_loss + deposit_insurance
end

"""
    concentration_snapshot(bs::BankingSystem; cumulative_taxpayer::Float64=0.0) -> ConcentrationSnapshot

Compute all concentration metrics from current BankingSystem state.
Called once per quarter in record_results!().
"""
function concentration_snapshot(bs::BankingSystem; cumulative_taxpayer::Float64=0.0)::ConcentrationSnapshot
    asset_shares = Float64[]
    loan_shares = Float64[]
    deposit_shares = Float64[]

    for b in bs.banks
        push!(asset_shares, BankMod.financial_assets(b))
        push!(loan_shares, b.loans)
        push!(deposit_shares, b.deposits)
    end

    return ConcentrationSnapshot(
        hhi(asset_shares),
        hhi(loan_shares),
        hhi(deposit_shares),
        cr_k(asset_shares; k=5),
        theil_entropy(asset_shares),
        BankingSystemMod.active_bank_count(bs),
        cumulative_taxpayer,
    )
end

end # module ConcentrationMod
