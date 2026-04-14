# RealEstateAgent — Credit-property feedback loop with mortgage REITs.
# 6 representative REITs: 4 mortgage REITs (leverage + MBS), 2 equity REITs.
# Composition pattern: RealEstateState references BankAgent by bank_index in BankingSystem.
# Sovereign bonds are ON the SFC sovereign bond identity.
# MBS holdings and repo borrowing are OFF-SFC (avoids double-counting with bank.loans).
#
# House price dynamics follow Kiyotaki & Moore (1997) collateral amplification with
# Case & Shiller (2003) extrapolative expectations. Credit-property feedback via
# Mian & Sufi (2014): credit supply drives housing demand.
#
# Crisis dynamic CD-6 (Minsky Cycle): credit expansion → HPI boom → stress → bust → contagion.
module RealEstateMod

export RealEstateState, RealEstateSystem, HousingMarket, REITType,
       re_reset_quarterly!, mreit_mark_to_market!, mreit_compute_nii!,
       mreit_check_leverage!, mreit_forced_selling!,
       update_house_prices!, compute_mortgage_origination, process_mortgage_defaults!,
       total_re_sovereign_bonds, total_re_mbs, total_re_nav,
       net_worth, financial_assets, financial_liabilities, total_sovereign_demand

using Random
using ..BankMod
using ..BankingSystemMod
using ..LedgerMod

# ── REIT types (from Tier 14 ontology) ──

@enum REITType EQUITY_REIT=1 MORTGAGE_REIT=2

# ── Registry ──

const REIT_REGISTRY = [
    # (code, name, type, bank_code, mbs, sov_bonds, repo, target_lev, max_lev, div_payout, spread_sens)
    (:ANNALY,      "Annaly Capital",    MORTGAGE_REIT, :JPM,      25.0, 2.0, 21.0, 6.5, 10.0, 0.90, 0.80),
    (:AGNC,        "AGNC Investment",   MORTGAGE_REIT, :GS,       20.0, 1.5, 17.0, 6.0,  9.0, 0.90, 0.90),
    (:STARWOOD,    "Starwood Property", MORTGAGE_REIT, :MS,       15.0, 1.0, 12.5, 5.0,  8.0, 0.92, 0.70),
    (:TWO_HARBOR,  "Two Harbors",       MORTGAGE_REIT, :BARCLAYS, 12.0, 0.5, 10.0, 5.5,  8.5, 0.90, 0.85),
    (:PROLOGIS,    "Prologis (Equity)", EQUITY_REIT,   :CITI,      0.0, 3.0,  0.0, 0.7,  2.0, 0.92, 0.20),
    (:AM_TOWER,    "American Tower",    EQUITY_REIT,   :HSBC,      0.0, 2.0,  0.0, 0.8,  2.0, 0.90, 0.15),
]

# ── Structs ──

mutable struct RealEstateState
    # Identity
    name::Symbol
    reit_type::REITType
    bank_index::Int                     # primary lender bank (composition pattern)
    # Balance sheet
    mbs_holdings::Float64               # mREIT asset (OFF-SFC — underlying mortgages in bank.loans)
    sovereign_bonds::Float64            # Treasury buffer (ON-SFC identity 3)
    repo_borrowing::Float64             # mREIT leverage funding (OFF-SFC, like HF margin_loans)
    property_portfolio::Float64         # eREIT real asset value (OFF-SFC)
    # Behavioral parameters (heterogeneous)
    target_leverage::Float64            # mREIT: 5-6.5x, eREIT: 0.7-0.8x
    max_leverage::Float64               # mREIT: 8-10x, eREIT: 2x
    dividend_payout_ratio::Float64      # 0.90 minimum (REIT mandate, IRC §856)
    spread_sensitivity::Float64         # NII sensitivity to yield curve
    # State
    nav::Float64
    leverage::Float64
    net_interest_income::Float64
    unrealized_pnl::Float64
    forced_mbs_sales::Float64
    quarterly_dividend::Float64
end

"""
    HousingMarket

Aggregate housing market state. House price dynamics follow Kiyotaki & Moore (1997)
collateral amplification with Case & Shiller (2003) extrapolative momentum.
Credit availability index captures Mian & Sufi (2014) credit supply channel.
Macroprudential parameters from Tier 14 ontology (FHFA, CFPB).
"""
mutable struct HousingMarket
    # Price dynamics (Case-Shiller-style index, base = 100.0)
    house_price_index::Float64
    hpi_growth_rate::Float64
    hpi_history::Vector{Float64}
    hpi_peak::Float64                   # running peak for negative equity computation
    # Credit conditions
    mortgage_rate::Float64              # endogenous: bond_yield + spread
    credit_availability_index::Float64  # 0-1 scale, from banking system
    # Flow tracking
    quarterly_originations::Float64
    quarterly_defaults::Float64
    mortgage_stock::Float64             # outstanding mortgage balance
    delinquency_rate::Float64
    # Macroprudential parameters (from Tier 14 ontology)
    max_ltv_conforming::Float64         # 0.80 without PMI
    max_ltv_fha::Float64                # 0.965
    max_dti::Float64                    # 0.43 (QM rule, 12 CFR §1026.43)
    guarantee_fee::Float64              # 0.0050 (Fannie avg, 50 bps)
    # House price model parameters (Kiyotaki-Moore + Case-Shiller)
    alpha_m::Float64                    # momentum coefficient (extrapolative expectations)
    alpha_f::Float64                    # mean reversion speed (weak — allows prolonged booms)
    alpha_c::Float64                    # credit impulse coefficient (Mian & Sufi channel)
    fundamental_ratio::Float64          # normalizes fundamental price to HPI=100 at init
end

mutable struct RealEstateSystem
    reits::Vector{RealEstateState}
    n_reits::Int
    housing::HousingMarket
    quarterly_forced_mbs_sales::Float64
end

# ── Constructor ──

"""
    RealEstateSystem(bs::BankingSystem; rng)

Construct 6 representative REITs (4 mortgage, 2 equity) and initialize the
housing market. mREITs hold MBS funded by repo (OFF-SFC). Sovereign bonds
are ON-SFC identity 3. Total initial sovereign_bonds = 10.0.
"""
function RealEstateSystem(bs::BankingSystemMod.BankingSystem; rng::AbstractRNG=MersenneTwister(42))
    reits = RealEstateState[]
    for (code, name_str, rtype, bank_code, mbs, sov, repo, tgt_lev, max_lev, div_pay, spread_s) in REIT_REGISTRY
        idx = findfirst(b -> b.code == bank_code, bs.banks)
        idx === nothing && error("REIT bank $bank_code not found in BankingSystem")

        # NAV = assets - liabilities (mbs + sov - repo for mREITs; sov + property for eREITs)
        total_assets = mbs + sov
        nav = total_assets - repo
        prop = rtype == EQUITY_REIT ? sov / max(tgt_lev, 0.01) : 0.0
        leverage = total_assets > 0.0 ? total_assets / max(nav, 0.1) : 0.0

        push!(reits, RealEstateState(
            code, rtype, idx,
            mbs, sov, repo, prop,                   # balance sheet
            tgt_lev, max_lev, div_pay, spread_s,    # behavioral params
            nav, leverage,                           # state
            0.0, 0.0, 0.0, 0.0,                    # nii, unrealized_pnl, forced_sales, dividend
        ))
    end

    housing = HousingMarket(
        100.0, 0.0,                 # hpi, growth rate
        Float64[100.0],             # history
        100.0,                      # peak
        0.04,                       # initial mortgage rate (bond_yield + spread)
        0.5,                        # initial CAI (moderate)
        0.0, 0.0,                   # quarterly originations, defaults
        200.0,                      # initial mortgage stock
        0.005,                      # initial delinquency (2% annualized)
        # Macroprudential (Tier 14 ontology)
        0.80, 0.965, 0.43, 0.0050,
        # House price model (Kiyotaki-Moore + Case-Shiller)
        0.35,                       # alpha_m: quarterly momentum (Case & Shiller 2003, annual 0.6 → quarterly 0.35)
        0.08,                       # alpha_f: mean reversion (stronger to prevent explosive growth)
        0.10,                       # alpha_c: credit impulse (Mian & Sufi 2014, quarterly calibration)
        1.15,                       # fundamental_ratio: HPI=100, r_m=0.04, tau=3.75 → 100*(1+0.04*3.75)/100
    )

    RealEstateSystem(reits, length(reits), housing, 0.0)
end

"""Construct an empty RealEstateSystem (for enable_real_estate=false)."""
function RealEstateSystem()
    housing = HousingMarket(
        100.0, 0.0, Float64[100.0], 100.0,
        0.04, 0.5, 0.0, 0.0, 0.0, 0.005,
        0.80, 0.965, 0.43, 0.0050,
        0.35, 0.08, 0.10, 1.15,
    )
    RealEstateSystem(RealEstateState[], 0, housing, 0.0)
end

# ── House Price Dynamics ──

"""
    update_house_prices!(housing, gdp_level, bond_yield, bs, noise_scale, rng)

Update house price index using Kiyotaki-Moore (1997) collateral amplification
with Case & Shiller (2003) extrapolative expectations:

    g_t = alpha_m * g_{t-1} + alpha_f * (p*/p - 1) + alpha_c * (CAI - 0.5) + noise

Credit availability index (CAI) captures Mian & Sufi (2014) credit supply channel.
Fundamental price from GDP and mortgage rate (Iacoviello 2005 asset pricing).
"""
function update_house_prices!(housing::HousingMarket, gdp_level::Float64,
                              bond_yield::Float64, bs::BankingSystemMod.BankingSystem,
                              noise_scale::Float64, rng::AbstractRNG)
    # Credit availability index: lending headroom relative to loan book
    total_loans = BankingSystemMod.total_loans(bs)
    lending_cap = BankingSystemMod.system_max_new_lending(bs)
    housing.credit_availability_index = clamp(lending_cap / max(total_loans, 1.0), 0.0, 1.0)
    cai = housing.credit_availability_index

    # Mortgage rate: endogenous from bond yield + credit-sensitive spread
    base_spread = 0.015
    credit_spread = 0.005 * (1.0 - cai)  # spread widens when credit tightens
    housing.mortgage_rate = max(bond_yield + base_spread + credit_spread, 0.005)

    # Fundamental price (Iacoviello 2005): P* = GDP * phi / (1 + r_m * tau)
    duration_factor = 3.75  # ~15 year mortgage duration / 4 quarters
    p_fundamental = gdp_level * housing.fundamental_ratio / (1.0 + housing.mortgage_rate * duration_factor)

    # Growth rate: momentum + mean reversion + credit impulse + noise
    g_prev = housing.hpi_growth_rate
    momentum = housing.alpha_m * g_prev
    reversion = housing.alpha_f * (p_fundamental / max(housing.house_price_index, 1.0) - 1.0)
    credit_impulse = housing.alpha_c * (cai - 0.5)
    noise = noise_scale * 0.5 * randn(rng)

    g_new = momentum + reversion + credit_impulse + noise
    g_new = clamp(g_new, -0.05, 0.05)  # max ±5% quarterly (≈20% annualized, Case-Shiller peak)

    # Update HPI
    housing.hpi_growth_rate = g_new
    housing.house_price_index = max(housing.house_price_index * (1.0 + g_new), 10.0)
    push!(housing.hpi_history, housing.house_price_index)

    # Track peak for negative equity computation
    if housing.house_price_index > housing.hpi_peak
        housing.hpi_peak = housing.house_price_index
    end

    return nothing
end

# ── Mortgage Origination ──

"""
    compute_mortgage_origination(housing, h, bs, gdp_level) -> Float64

Compute quarterly mortgage origination volume. Demand from household income
and price momentum; supply constrained by LTV, DTI, and banking capacity.
Returns the origination amount (endogenous money creation).

Mortgage origination follows Jordà, Schularick & Taylor (2016): mortgage credit
is the dominant channel of financial expansion.
"""
function compute_mortgage_origination(housing::HousingMarket, h, bs::BankingSystemMod.BankingSystem,
                                      gdp_level::Float64)::Float64
    cai = housing.credit_availability_index

    # Demand side: households want mortgages based on price momentum and income
    income_proxy = h.wages
    growth_effect = max(housing.hpi_growth_rate, 0.0)  # only positive growth drives demand
    demand = 0.02 * housing.mortgage_stock * (1.0 + 5.0 * growth_effect)

    # Supply side: constrained by LTV, DTI, and bank lending capacity
    # LTV constraint: when HPI >> fundamental, effective LTV worsens (Geanakoplos 2010)
    # Use weighted average of conforming (70%), FHA (25%), VA (5%)
    avg_ltv = 0.70 * housing.max_ltv_conforming + 0.25 * housing.max_ltv_fha + 0.05 * 1.0
    ltv_factor = clamp(avg_ltv, 0.3, 1.0)

    # DTI constraint: higher mortgage rates reduce qualifying amount
    # Monthly payment as fraction of quarterly income
    quarterly_payment_ratio = housing.mortgage_rate * 0.25  # simplified
    dti_headroom = max(housing.max_dti - quarterly_payment_ratio, 0.0) / housing.max_dti
    dti_factor = clamp(dti_headroom, 0.0, 1.0)

    # Bank lending capacity
    supply = cai * ltv_factor * dti_factor * housing.mortgage_stock * 0.03

    # Origination = min(demand, supply)
    origination = min(demand, supply)
    origination = max(origination, 0.0)
    return origination
end

# ── Mortgage Defaults ──

"""
    process_mortgage_defaults!(housing, bs, h, ledger, step)

Process mortgage defaults. Default rate rises with negative equity fraction
(Mian & Sufi 2014: high-LTV households default most). Bank equity absorbs
losses at 40% LGD (Basel IRB residential mortgage estimate).

SFC: bank.loans ↓, h.consumer_loans ↓ (equal), bank equity absorbs LGD loss.
"""
function process_mortgage_defaults!(housing::HousingMarket, bs::BankingSystemMod.BankingSystem,
                                    h, ledger::LedgerMod.Ledger, step::Int)
    housing.mortgage_stock < 1.0 && return nothing

    # Base default rate: 2% annualized (0.5% quarterly)
    base_default = 0.005

    # Negative equity fraction: when HPI falls below peak, some mortgages underwater
    # Average LTV at origination ~ 0.80 (conforming)
    avg_ltv_at_origination = 0.80
    hpi_ratio = housing.house_price_index / max(housing.hpi_peak, 1.0)
    negative_equity_frac = max(0.0, 1.0 - hpi_ratio / avg_ltv_at_origination)
    negative_equity_frac = clamp(negative_equity_frac, 0.0, 0.5)

    # Stress default rate
    gamma_ne = 0.10  # negative equity sensitivity
    default_rate = base_default + gamma_ne * negative_equity_frac
    default_rate = clamp(default_rate, 0.0, 0.05)  # max 20% annualized

    # Default volume
    defaults = default_rate * housing.mortgage_stock
    defaults = min(defaults, housing.mortgage_stock - 1.0)
    defaults < 0.01 && return nothing

    # LGD: 40% (Basel IRB residential mortgage)
    lgd = 0.40
    loss = defaults * lgd
    writeoff = defaults

    # SFC: reduce both sides of loan identity equally
    # bank.loans ↓, h.consumer_loans ↓
    alloc = BankingSystemMod.allocate_loan_repayment(bs, writeoff)
    for (i, bank) in enumerate(bs.banks)
        bank.loans -= alloc[i]
    end
    h.consumer_loans -= writeoff
    housing.mortgage_stock -= writeoff

    # Bank equity absorbs the loss (LGD portion)
    BankingSystemMod.allocate_equity_change!(bs, -loss)

    housing.quarterly_defaults = defaults
    housing.delinquency_rate = default_rate

    push!(ledger.entries, LedgerMod.LedgerEntry(
        :household, :consumer_loans, :banking_system, :loans,
        writeoff, step, :mortgage_default
    ))

    return nothing
end

# ── mREIT Mark-to-Market ──

"""
    mreit_mark_to_market!(res, bond_yield, prev_bond_yield)

Mark mREIT MBS portfolios to market. MBS duration ≈ 4.5Y (shorter than
Treasuries due to prepayment optionality). Unrealized P&L is OFF-SFC.
"""
function mreit_mark_to_market!(res::RealEstateSystem, bond_yield::Float64,
                                prev_bond_yield::Float64)
    yield_change = bond_yield - prev_bond_yield
    for reit in res.reits
        reit.reit_type == EQUITY_REIT && continue
        duration = 4.5  # MBS effective duration
        pnl = reit.mbs_holdings * (-duration * yield_change)
        reit.unrealized_pnl += pnl
        total_assets = reit.mbs_holdings + reit.sovereign_bonds
        reit.nav = total_assets - reit.repo_borrowing + reit.unrealized_pnl
        reit.leverage = total_assets / max(reit.nav, 0.1)
    end
    return nothing
end

# ── mREIT Net Interest Income ──

"""
    mreit_compute_nii!(res, mortgage_rate, repo_rate)

Compute net interest income for mREITs. NII = asset yield - funding cost.
90% dividend distribution mandate (IRC §856) forces distributions even when
NII is compressed — procyclical amplifier.
"""
function mreit_compute_nii!(res::RealEstateSystem, mortgage_rate::Float64, repo_rate::Float64)
    for reit in res.reits
        reit.reit_type == EQUITY_REIT && continue
        asset_yield = mortgage_rate * reit.mbs_holdings * 0.25  # quarterly
        funding_cost = max(repo_rate, 0.001) * reit.repo_borrowing * 0.25
        reit.net_interest_income = asset_yield - funding_cost
        # 90% distribution mandate
        reit.quarterly_dividend = max(reit.dividend_payout_ratio * reit.net_interest_income, 0.0)
    end
    return nothing
end

# ── mREIT Leverage Check ──

"""
    mreit_check_leverage!(res)

Check mREIT leverage against maximums. If leverage > max_leverage,
compute forced MBS sell amount to return to target (same pattern as HF).
"""
function mreit_check_leverage!(res::RealEstateSystem)
    for reit in res.reits
        reit.reit_type == EQUITY_REIT && continue
        total_assets = reit.mbs_holdings + reit.sovereign_bonds
        if reit.leverage > reit.max_leverage && reit.mbs_holdings > 1.0
            # Sell MBS to bring leverage to target
            sell = total_assets - reit.nav * reit.target_leverage
            sell = clamp(sell, 0.0, reit.mbs_holdings - 0.5)
            reit.forced_mbs_sales = sell
        else
            reit.forced_mbs_sales = 0.0
        end
    end
    return nothing
end

# ── mREIT Forced Selling ──

"""
    mreit_forced_selling!(res, bs, ledger, step)

Execute forced MBS sales: mREIT sells MBS → banks absorb as loan-equivalent.
Repo borrowing decreases (deleveraging). OFF-SFC operation — MBS and repo
are both internal tracking. Yield stress premium from fire sales.
"""
function mreit_forced_selling!(res::RealEstateSystem, bs::BankingSystemMod.BankingSystem,
                                ledger::LedgerMod.Ledger, step::Int)
    res.quarterly_forced_mbs_sales = 0.0
    for reit in res.reits
        sell = reit.forced_mbs_sales
        sell <= 0.01 && continue

        # mREIT sells MBS, reduces repo borrowing (both OFF-SFC)
        reit.mbs_holdings -= sell
        reit.repo_borrowing = max(reit.repo_borrowing - sell, 0.0)

        # Update NAV and leverage
        total_assets = reit.mbs_holdings + reit.sovereign_bonds
        reit.nav = total_assets - reit.repo_borrowing + reit.unrealized_pnl
        reit.leverage = total_assets / max(reit.nav, 0.1)

        # Ledger entry for audit trail (OFF-SFC but tracked)
        push!(ledger.entries, LedgerMod.LedgerEntry(
            :real_estate, :mbs_holdings, :banking_system, :loans,
            sell, step, :forced_sale
        ))

        res.quarterly_forced_mbs_sales += sell
    end
    return nothing
end

# ── Quarterly Reset ──

"""Reset quarterly flow state for all REITs."""
function re_reset_quarterly!(res::RealEstateSystem)
    for reit in res.reits
        reit.forced_mbs_sales = 0.0
        reit.quarterly_dividend = 0.0
        reit.net_interest_income = 0.0
        # Reset unrealized_pnl each quarter (prevents death spiral — Sprint 25 lesson)
        reit.unrealized_pnl = 0.0
    end
    res.quarterly_forced_mbs_sales = 0.0
    # NOTE: housing.quarterly_originations and housing.quarterly_defaults are
    # reset at the start of step 9.5 (before origination), NOT here in step 11.9,
    # because record_results! runs after step 11.9 and must capture those values.
    return nothing
end

# ── Aggregation ──

total_re_sovereign_bonds(res::RealEstateSystem)::Float64 =
    isempty(res.reits) ? 0.0 : sum(r.sovereign_bonds for r in res.reits)

total_re_mbs(res::RealEstateSystem)::Float64 =
    isempty(res.reits) ? 0.0 : sum(r.mbs_holdings for r in res.reits)

total_re_nav(res::RealEstateSystem)::Float64 =
    isempty(res.reits) ? 0.0 : sum(r.nav for r in res.reits)

# ── Balance sheet functions (dispatch targets) ──

financial_assets(re::RealEstateState)::Float64 = re.mbs_holdings + re.sovereign_bonds
financial_liabilities(re::RealEstateState)::Float64 = re.repo_borrowing
net_worth(re::RealEstateState)::Float64 = re.nav
total_sovereign_demand(re::RealEstateState)::Float64 = re.sovereign_bonds

end # module RealEstateMod
