# 20-step quarterly simulation with architecturally enforced SFC.
# Every stock change goes through the ledger — step 14 is a CHECK, not a CORRECTION.
#
# SFC invariants maintained throughout (Sprint 25: N-bank + NBFI system):
#   1. sum(bank_i.deposits) = h.deposits + f.deposits + g.deposits
#   2. sum(bank_i.loans) = f.bank_loans + h.consumer_loans
#   3. g.bonds = sum(bank_i.sov) + cb.sov + ins.sov + pen.sov + h.bonds + row.sov + hf.sov + mmf.sov + re.sov  [capital flows move row↔bank]
#   4. sum(bank_i.reserves) = cb.reserves_issued
#   5. cb.advances_to_banks = sum(bank_i.cb_borrowing)
module SimulationMod

export GUHMMSimulation, SimulationConfig, SimulationResults,
       run_simulation, step!, record_results!, init_simulation,
       init_agents_from_data, init_simulation_from_data

using Random
using ..HouseholdMod
using ..FirmMod
using ..BankMod
using ..BankingSystemMod
using ..CentralBankMod
using ..GovernmentMod
using ..RestOfWorldMod
using ..InsurerMod
using ..PensionMod
using ..DealerMod
using ..HedgeFundMod
using ..MMFMod
using ..RealEstateMod
using ..FXEnergyMod
using ..ProductionNetworkMod
using ..SwapMarketMod
using ..RepoMarketMod
using ..ReflexivityMod
using ..LedgerMod
using ..KeenODEMod
using ..DataLoaderMod
using ..FinancialConditionsMod
using ..ShockProfileMod
using ..ConcentrationMod

# ── Configuration ──

Base.@kwdef struct SimulationConfig
    sovereign_risk_weight::Float64 = 0.0
    insurance_spread_charge::Float64 = 0.0
    pension_haircut::Float64 = 0.0
    quarters::Int = 80
    seed::Int = 42
    noise_scale::Float64 = 0.01
    # Sprint 25 — stress testing + NBFI toggle
    stress_quarter::Int = 0              # 0 = no stress; >0 = quarter when shock hits
    stress_growth_shock::Float64 = 0.0   # GDP growth shock magnitude (e.g., -0.10)
    enable_nbfi::Bool = true             # HF + MMF active
    # Sprint 26 — Real estate
    enable_real_estate::Bool = true      # RealEstateSystem + housing market active
    # Sprint 27 — FX + Energy
    enable_fx::Bool = true               # FXEnergySystem active
    energy_shock_quarter::Int = 0        # 0 = no shock; >0 = quarter when energy shock hits
    energy_shock_magnitude::Float64 = 0.0  # multiplicative: 2.0 = double price
    # Sprint 28 — Production Network
    enable_production_network::Bool = true  # 20-sector Leontief IO active
    pn_shock_quarter::Int = 0              # 0 = no shock; >0 = quarter when supply chain shock hits
    pn_sector_shocks::Vector{Tuple{Int,Float64}} = Tuple{Int,Float64}[]  # (sector_idx, magnitude)
    # Sprint 30 — DTI sensitivity tuning
    dti_limit::Float64 = 0.43             # max debt-to-income ratio (QM rule, 12 CFR §1026.43)
    # Sprint 35 — Reflexivity (Soros 1987 / Brock-Hommes 1998)
    enable_reflexivity::Bool = false       # OFF by default for backward compatibility
    reflexivity_beta::Float64 = 1.5        # intensity of choice (herding parameter)
    # Sprint 43 — Coupled dynamics (credit-GDP feedback loop)
    enable_coupled_dynamics::Bool = false   # OFF by default for backward compatibility
    lending_dampening::Float64 = 0.5       # how much lending shortfall reduces kappa
    # Sprint 44 — Multi-quarter shock profiles (Kindleberger 1978, Reinhart & Rogoff 2009)
    shock_profile::Union{Nothing, ShockProfile} = nothing  # nothing = no multi-quarter shock
    # Sprint 46 — Agent heterogeneity (Acemoglu et al. 2015, Battiston et al. 2012)
    enable_strategic_lending::Bool = false  # CET1-conditional lending allocation
    enable_bank_failure::Bool = false       # individual bank failure/resolution
    fire_sale_discount::Float64 = 0.80     # recovery rate on liquidated assets (1 - haircut)
end

# ── Results ──

struct SimulationResults
    gdp::Vector{Float64}
    credit::Vector{Float64}
    cet1_ratio::Vector{Float64}
    sovereign_bonds_bank::Vector{Float64}
    sovereign_bonds_insurer::Vector{Float64}
    sovereign_bonds_pension::Vector{Float64}
    sovereign_bonds_total::Vector{Float64}
    # Sprint 24 — Dealer + SwapMarket
    swap_rate::Vector{Float64}
    bond_yield::Vector{Float64}
    # Sprint 25 — HedgeFund + MMF
    hf_sovereign_bonds::Vector{Float64}
    mmf_sovereign_bonds::Vector{Float64}
    hf_leverage::Vector{Float64}
    mmf_nav::Vector{Float64}
    yield_stress_premium::Vector{Float64}
    # Sprint 26 — Real Estate
    house_price_index::Vector{Float64}
    mortgage_rate::Vector{Float64}
    mortgage_originations::Vector{Float64}
    mortgage_delinquency::Vector{Float64}
    mreit_leverage::Vector{Float64}
    mreit_nav::Vector{Float64}
    re_sovereign_bonds::Vector{Float64}
    # Sprint 27 — FX + Energy
    exchange_rate::Vector{Float64}
    xccy_basis::Vector{Float64}
    energy_price::Vector{Float64}
    trade_balance::Vector{Float64}
    capital_flow::Vector{Float64}
    fx_risk_premium::Vector{Float64}
    # Sprint 28 — Production Network
    sectoral_output::Matrix{Float64}
    aggregate_output_multiplier::Vector{Float64}
    pn_max_sector_shock::Vector{Float64}
    # Sprint 29 — Repo Market
    repo_rate::Vector{Float64}
    # Sprint 35 — Reflexivity
    sentiment_index::Vector{Float64}
    chartist_weight::Vector{Float64}
    # Sprint 43 — Financial Conditions
    fci::Vector{Float64}
    r_eff::Vector{Float64}
    # Sprint 44 — Shock profile magnitude + persistence metrics
    shock_magnitude::Vector{Float64}
    # Sprint 54 — Consolidation metrics
    hhi_assets::Vector{Float64}
    hhi_loans::Vector{Float64}
    hhi_deposits::Vector{Float64}
    cr5::Vector{Float64}
    theil::Vector{Float64}
    active_banks::Vector{Int}
    taxpayer_transfer_cumulative::Vector{Float64}
end

SimulationResults(n::Int) = SimulationResults(
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    # Sprint 26
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    # Sprint 27
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    # Sprint 28
    zeros(ProductionNetworkMod.N_SECTORS, n),
    Vector{Float64}(undef, n), Vector{Float64}(undef, n),
    # Sprint 29
    Vector{Float64}(undef, n),
    # Sprint 35
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    # Sprint 43
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    # Sprint 44
    Vector{Float64}(undef, n),
    # Sprint 54 — Consolidation
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    Vector{Float64}(undef, n),
    Vector{Int}(undef, n),
    zeros(Float64, n),
)

# ── Simulation state ──

mutable struct GUHMMSimulation
    config::SimulationConfig
    results::SimulationResults
    household::HouseholdMod.Household
    firm::FirmMod.Firm
    banking::BankingSystemMod.BankingSystem
    central_bank::CentralBankMod.CentralBank
    government::GovernmentMod.Government
    rest_of_world::RestOfWorldMod.RestOfWorld
    insurer::InsurerMod.InsuranceAgent
    pension::PensionMod.PensionAgent
    ledger::LedgerMod.Ledger
    rng::MersenneTwister
    current_step::Int
    # Macro state (Keen ODE drives these)
    omega::Float64
    lambda::Float64
    debt_ratio::Float64
    gdp_level::Float64
    growth_rate::Float64
    # Sprint 24 — Dealer + SwapMarket
    dealer_system::DealerMod.DealerSystem
    swap_market::SwapMarketMod.SwapMarket
    # Sprint 25 — NBFI agents
    hf_system::HedgeFundMod.HedgeFundSystem
    mmf_system::MMFMod.MMFSystem
    # Sprint 26 — Real Estate
    re_system::RealEstateMod.RealEstateSystem
    # Sprint 27 — FX + Energy
    fx_system::FXEnergyMod.FXEnergySystem
    # Sprint 28 — Production Network
    pn_system::ProductionNetworkMod.ProductionNetwork
    # Sprint 29 — Repo Market
    repo_market::RepoMarketMod.RepoMarket
    # Sprint 35 — Reflexivity
    reflexivity::ReflexivityMod.ReflexivityModule
    # Sprint 43 — Coupled dynamics state
    lending_shortfall_prev::Float64
    hf_stress_prev::Float64
    mmf_stress_prev::Float64
    fci_value::Float64
    r_eff_value::Float64
    # Sprint 54 — Consolidation tracking
    cumulative_taxpayer_cost::Float64
end

# ── SFC-consistent initialization ──
# Cross-sector identities (system-level):
#   NBFI enabled (default):
#     sum(bank.deposits) = h.deposits + f.deposits + g.deposits = 800
#     sum(bank.loans) = f.bank_loans + h.consumer_loans = 600
#     gov.bonds = sum(bank.sov) + cb.sov + ins.sov + pen.sov + h.bonds + row.sov + hf.sov + mmf.sov + re.sov = 1010
#     sum(bank.reserves) = cb.reserves_issued = 100
#     cb.advances = sum(bank.cb_borrowing) = 50
#   NBFI disabled (backward compat):
#     Same as Sprint 24: deposits=700, bonds=900, no HF/MMF

function init_agents(config::SimulationConfig)
    # NBFI-conditional initial values
    bonds_outstanding = config.enable_nbfi ? 1000.0 : 900.0
    # Sprint 26: REIT sovereign bonds add 10.0 to bonds_outstanding
    if config.enable_real_estate
        bonds_outstanding += 10.0
    end
    g_deposits = config.enable_nbfi ? 200.0 : 100.0
    total_deposits = config.enable_nbfi ? 800.0 : 700.0

    h = HouseholdMod.Household(
        deposits=400.0, bonds=50.0, equities=0.0,
        insurance_claim=0.0, pension_claim=50.0,
        consumer_loans=10.0,
        wages=80.0, interest_income=5.0, taxes=15.0,
        alpha1=0.7, alpha2=0.04,
    )
    f = FirmMod.Firm(
        deposits=200.0, capital=500.0, bank_loans=590.0,
        output=100.0, wage_bill=60.0, interest_payments=6.0,
        inv_floor=0.01, inv_slope=0.02, inv_coeff=5.0, nu=3.0,
    )
    bs = BankingSystemMod.BankingSystem(
        total_loans=600.0, total_sovereign_bonds=150.0,
        total_reserves=100.0, total_hqla_other=0.0,
        total_deposits=total_deposits, total_interbank=0.0, total_cb_borrowing=50.0,
        total_equity=100.0,
        sovereign_risk_weight=config.sovereign_risk_weight,
        total_net_cash_outflows=200.0,
        total_rsf=500.0, total_asf=600.0,
    )
    cb = CentralBankMod.CentralBank(
        sovereign_bonds=200.0, advances_to_banks=50.0,
        reserves_issued=100.0,
        policy_rate=0.035, has_swap_lines=true,
        inflation_target=0.02, output_gap_weight=0.5,
        inflation_weight=0.5, neutral_rate=0.02,
    )
    g = GovernmentMod.Government(
        tax_revenue_claim=0.0, deposits=g_deposits,
        bonds_outstanding=bonds_outstanding,
        spending=100.0, tax_rate=0.20,
    )
    r = RestOfWorldMod.RestOfWorld(
        foreign_reserves=0.0, sovereign_bonds_held=100.0,
        external_debt=0.0,
        foreign_rate=0.03, flow_sensitivity=100.0, risk_premium=0.0,
    )
    ins = InsurerMod.InsuranceAgent(
        sovereign_bonds=200.0, corporate_bonds=0.0, equities=1.0,
        technical_provisions=1.0,
        sovereign_spread_charge=config.insurance_spread_charge,
        corporate_spread_charge=0.10, equity_charge=0.39,
    )
    pen = PensionMod.PensionAgent(
        sovereign_bonds=200.0, equities=0.0, cash_collateral=0.0,
        pension_obligations=50.0,
        haircut=config.pension_haircut,
    )
    ds = DealerMod.DealerSystem(bs; rng=MersenneTwister(config.seed + 1000))
    sm = SwapMarketMod.SwapMarket()

    # Sprint 25: conditional NBFI initialization
    if config.enable_nbfi
        hfs = HedgeFundMod.HedgeFundSystem(bs; rng=MersenneTwister(config.seed + 2000))
        mmfs = MMFMod.MMFSystem(bs; rng=MersenneTwister(config.seed + 3000))
    else
        hfs = HedgeFundMod.HedgeFundSystem()
        mmfs = MMFMod.MMFSystem()
    end

    # Sprint 26: conditional real estate initialization
    if config.enable_real_estate
        res = RealEstateMod.RealEstateSystem(bs; rng=MersenneTwister(config.seed + 4000))
    else
        res = RealEstateMod.RealEstateSystem()
    end
    # Sprint 30: DTI sensitivity tuning — override from SimulationConfig
    res.housing.max_dti = config.dti_limit

    # Sprint 27: conditional FX + Energy initialization
    if config.enable_fx
        fxe = FXEnergyMod.FXEnergySystem(cb; rng=MersenneTwister(config.seed + 5000))
    else
        fxe = FXEnergyMod.FXEnergySystem()
    end

    # Sprint 28: conditional production network initialization
    if config.enable_production_network
        pn = ProductionNetworkMod.ProductionNetwork(f.output)
    else
        pn = ProductionNetworkMod.ProductionNetwork()
    end

    # Sprint 35: reflexivity module (Brock-Hommes 1998)
    reflex = ReflexivityMod.ReflexivityModule(
        beta=config.reflexivity_beta, enabled=config.enable_reflexivity
    )

    return h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex
end

# ── Paired SFC verification ──
# Only checks instruments that have both an asset holder and a liability issuer.
# Uses BankingSystem aggregates for the bank side of each pair.

function paired_sfc_check!(h, f, bs, cb, g, r, ins, pen, hfs, mmfs, res, step)
    # Deposits: depositor assets vs banking system liability
    dep_fa = h.deposits + f.deposits + g.deposits
    dep_fl = BankingSystemMod.total_deposits(bs)

    # Loans: banking system assets vs borrower liabilities
    loan_fa = BankingSystemMod.total_loans(bs)
    loan_fl = f.bank_loans + h.consumer_loans

    # Sovereign bonds: holder assets vs government liability
    # Sprint 25: HF + MMF sovereign bonds ON this identity
    # Sprint 26: REIT sovereign bonds ON this identity
    sov_fa = BankingSystemMod.total_sovereign_bonds(bs) + cb.sovereign_bonds +
             ins.sovereign_bonds + pen.sovereign_bonds + h.bonds + r.sovereign_bonds_held +
             HedgeFundMod.total_hf_sovereign_bonds(hfs) +
             MMFMod.total_mmf_sovereign_bonds(mmfs) +
             RealEstateMod.total_re_sovereign_bonds(res)
    sov_fl = g.bonds_outstanding

    # CB reserves: banking system asset vs CB liability
    res_fa = BankingSystemMod.total_reserves(bs)
    res_fl = cb.reserves_issued

    # CB advances: CB asset vs banking system liability
    adv_fa = cb.advances_to_banks
    adv_fl = BankingSystemMod.total_cb_borrowing(bs)

    total_fa = dep_fa + loan_fa + sov_fa + res_fa + adv_fa
    total_fl = dep_fl + loan_fl + sov_fl + res_fl + adv_fl

    LedgerMod.verify_sfc!(total_fa, total_fl, step)
end

# ── Ledger-wrapped helpers ──

function deposit_transfer!(l, from_agent, from_name, to_agent, to_name, amount, step)
    amount <= 0.0 && return nothing
    from_val = Ref(getfield(from_agent, :deposits))
    to_val   = Ref(getfield(to_agent,   :deposits))
    LedgerMod.transfer!(l, from_name, :deposits, from_val,
                         to_name, :deposits, to_val, amount, step)
    setfield!(from_agent, :deposits, from_val[])
    setfield!(to_agent,   :deposits, to_val[])
    return nothing
end

# ── The 14-step SFC loop ──

function step!(sim::GUHMMSimulation)
    t = sim.current_step
    h    = sim.household
    f    = sim.firm
    bs   = sim.banking
    cb   = sim.central_bank
    g    = sim.government
    r    = sim.rest_of_world
    ins  = sim.insurer
    pen  = sim.pension
    l    = sim.ledger
    ds   = sim.dealer_system
    sm   = sim.swap_market
    repo = sim.repo_market
    hfs  = sim.hf_system
    mmfs = sim.mmf_system
    res  = sim.re_system
    fxe  = sim.fx_system
    cfg  = sim.config
    rng  = sim.rng

    noise = cfg.noise_scale * randn(rng)

    # ── Step 1: Production (Keen ODE dynamics) ──
    du = zeros(3)
    dt = 0.25  # quarterly

    if cfg.enable_coupled_dynamics
        # Sprint 43: coupled dynamics — r_eff from market conditions, lending contraction feedback
        r_eff = FinancialConditionsMod.compute_r_eff(
            cb.policy_rate,
            BankingSystemMod.system_cet1_ratio(bs),
            repo.stress_spread,
            sim.hf_stress_prev,
            sim.mmf_stress_prev,
        )
        sim.r_eff_value = r_eff
        p_coupled = CoupledKeenParameters(
            r=r_eff,
            lending_shortfall_fraction=sim.lending_shortfall_prev,
            lending_dampening=cfg.lending_dampening,
        )
        coupled_keen_system!(du, [sim.omega, sim.lambda, sim.debt_ratio], p_coupled, 0.0)

        sim.omega      = clamp(sim.omega + du[1] * dt, 0.01, 4.0)
        sim.lambda     = clamp(sim.lambda + du[2] * dt, 0.01, 4.0)
        sim.debt_ratio = clamp(sim.debt_ratio + du[3] * dt, -0.5, 19.0)

        pi_rate = 1.0 - sim.omega - p_coupled.r * sim.debt_ratio
        kappa = p_coupled.inv_floor + p_coupled.inv_slope * exp(p_coupled.inv_coeff * clamp(pi_rate, -2.0, 2.0))
        shortfall_effect = sim.lending_shortfall_prev * cfg.lending_dampening
        kappa_eff = kappa * (1.0 - clamp(shortfall_effect, 0.0, 0.95))
        sim.growth_rate = kappa_eff / p_coupled.nu - p_coupled.delta
    else
        # Original uncoupled dynamics (backward compatible)
        p_keen = KeenParameters(r=cb.policy_rate)
        keen_system!(du, [sim.omega, sim.lambda, sim.debt_ratio], p_keen, 0.0)

        sim.omega      = clamp(sim.omega + du[1] * dt, 0.01, 4.0)
        sim.lambda     = clamp(sim.lambda + du[2] * dt, 0.01, 4.0)
        sim.debt_ratio = clamp(sim.debt_ratio + du[3] * dt, -0.5, 19.0)

        pi_rate = 1.0 - sim.omega - p_keen.r * sim.debt_ratio
        kappa = p_keen.inv_floor + p_keen.inv_slope * exp(p_keen.inv_coeff * clamp(pi_rate, -2.0, 2.0))
        sim.growth_rate = kappa / p_keen.nu - p_keen.delta
        sim.r_eff_value = cb.policy_rate
    end

    # Sprint 25: Exogenous stress shock injection (e.g., COVID Q2 2020)
    if cfg.stress_quarter > 0 && t == cfg.stress_quarter
        sim.growth_rate = cfg.stress_growth_shock

        # Sprint 46: Differential bank equity loss by G-SIB bucket (Acemoglu et al. 2015).
        # Higher-bucket banks (more systemically important, more interconnected) take
        # proportionally larger MTM losses during stress. Creates endogenous CET1
        # heterogeneity that drives strategic lending and failure dynamics.
        if cfg.enable_bank_failure || cfg.enable_strategic_lending
            stress_magnitude = abs(cfg.stress_growth_shock)
            for bank in bs.banks
                bucket_factor = 1.0 + 0.15 * bank.gsib_bucket  # bucket 4 → 1.6×, bucket 1 → 1.15×
                equity_hit = stress_magnitude * bucket_factor * bank.equity * 0.3
                bank.equity -= equity_hit
            end
        end
    end

    # Sprint 44: Multi-quarter shock profile (Kindleberger 1978, Reinhart & Rogoff 2009)
    # ShockProfile provides configurable onset/peak/recovery/decay stress trajectory.
    # Additive with single-quarter stress_growth_shock for backward compatibility.
    shock_mag = 0.0
    if cfg.shock_profile !== nothing
        shock_mag = ShockProfileMod.shock_magnitude_at_quarter(cfg.shock_profile, t)
        if shock_mag != 0.0 && ShockProfileMod.has_channel(cfg.shock_profile, :growth)
            sim.growth_rate += shock_mag
        end
    end

    sim.gdp_level = max(sim.gdp_level * (1.0 + sim.growth_rate * dt + noise), 1.0)
    f.output = sim.gdp_level

    # ── Step 1.5: Production Network — sectoral IO decomposition (Sprint 28) ──
    # Keen ODE provides aggregate growth. Production network decomposes across 20 sectors,
    # propagates supply chain shocks (Acemoglu et al. 2012), and feeds modified aggregate
    # back to firm output. OFF-SFC: no new financial stocks created.
    pn = sim.pn_system
    if cfg.enable_production_network && pn.n_sectors > 0
        ProductionNetworkMod.pn_reset_quarterly!(pn)

        # Apply exogenous sector shocks (e.g., COVID scenario)
        has_shock = false
        if cfg.pn_shock_quarter > 0 && t == cfg.pn_shock_quarter
            for (sector_idx, magnitude) in cfg.pn_sector_shocks
                ProductionNetworkMod.apply_sector_shock!(pn, sector_idx, magnitude)
            end
            has_shock = !isempty(cfg.pn_sector_shocks)
        end

        # Compute sectoral output via Leontief model
        ProductionNetworkMod.compute_sectoral_output!(pn, sim.gdp_level)

        # Propagate supply chain shocks through IO matrix
        if has_shock
            ProductionNetworkMod.propagate_supply_shock!(pn, sim.gdp_level)
            # Supply-push propagation (Ghosh 1958, Sprint 30):
            # forward-propagate supply constraints via Ghosh inverse.
            # Binding: aggregate_output_multiplier = min(demand_pull, supply_push)
            ProductionNetworkMod.propagate_supply_push!(pn, sim.gdp_level)
        end

        # Recovery: capacity_utilization mean-reverts toward 1.0
        ProductionNetworkMod.recover_capacity!(pn)

        # Feed aggregate impact back to macro
        sim.gdp_level *= pn.aggregate_output_multiplier
        sim.gdp_level = max(sim.gdp_level, 1.0)
        f.output = sim.gdp_level
    end

    # ── Step 2: Wage payment (firm → household) ──
    wage_bill = min(sim.omega * f.output, f.deposits)
    deposit_transfer!(l, f, :firm, h, :household, wage_bill, t)
    h.wages = wage_bill
    f.wage_bill = wage_bill

    # ── Step 3: Consumption (household → firm) ──
    cons = h.alpha1 * HouseholdMod.disposable_income(h) + h.alpha2 * HouseholdMod.net_worth(h)
    cons = clamp(cons, 0.0, h.deposits)
    deposit_transfer!(l, h, :household, f, :firm, cons, t)

    # ── Step 4: Tax collection (h + f → government) ──
    tax_base = wage_bill + max(f.output - wage_bill, 0.0)
    total_tax = g.tax_rate * tax_base
    h_tax = min(0.6 * total_tax, h.deposits)
    f_tax = min(0.4 * total_tax, f.deposits)
    deposit_transfer!(l, h, :household, g, :government, h_tax, t)
    deposit_transfer!(l, f, :firm, g, :government, f_tax, t)
    h.taxes = h_tax

    # ── Step 5: Government spending (government → h + f) ──
    spending = g.spending * (1.0 + sim.growth_rate * dt)
    g.spending = spending
    actual_spending = min(spending, g.deposits)
    deposit_transfer!(l, g, :government, h, :household, 0.7 * actual_spending, t)
    deposit_transfer!(l, g, :government, f, :firm, 0.3 * actual_spending, t)

    # ── Step 6: Interest on loans (firm → banking system income) ──
    # Firm pays interest: f.deposits ↓, banking system equity ↑ (distributed by market share)
    loan_interest = min(cb.policy_rate * dt * f.bank_loans, f.deposits)
    if loan_interest > 0.0
        f.deposits -= loan_interest
        BankingSystemMod.allocate_equity_change!(bs, loan_interest)
        f.interest_payments = loan_interest
        push!(l.entries, LedgerEntry(:firm, :deposits, :banking_system, :equity,
                                     loan_interest, t, :interest))
    end

    # ── Step 7: Interest on deposits (banking system expense → household) ──
    # Banks pay: h.deposits ↑, banking system equity ↓
    deposit_rate = max(cb.policy_rate - 0.01, 0.0)
    dep_interest = deposit_rate * dt * h.deposits
    dep_interest = min(dep_interest, max(BankingSystemMod.total_equity(bs), 0.0))
    if dep_interest > 0.0
        h.deposits += dep_interest
        BankingSystemMod.allocate_equity_change!(bs, -dep_interest)
        h.interest_income = dep_interest
        push!(l.entries, LedgerEntry(:banking_system, :equity, :household, :deposits,
                                     dep_interest, t, :interest))
    end

    # ── Step 8: Interest on bonds (government → banking system equity) ──
    # Government pays from deposits. Banking system receives all as intermediary income.
    # Sprint 24: bond_rate from endogenous swap market (fallback for quarter 1)
    bond_rate = sm.bond_yield > 0.001 ? sm.bond_yield : cb.policy_rate + 0.005
    bank_sov = BankingSystemMod.total_sovereign_bonds(bs)
    total_bonds_held = bank_sov + ins.sovereign_bonds + pen.sovereign_bonds
    bond_interest = min(bond_rate * dt * g.bonds_outstanding, g.deposits)
    if total_bonds_held > 0.0 && bond_interest > 0.0
        g.deposits -= bond_interest
        BankingSystemMod.allocate_equity_change!(bs, bond_interest)
        push!(l.entries, LedgerEntry(:government, :deposits, :banking_system, :equity,
                                     bond_interest, t, :interest))
    end

    # Sync after all deposit changes in steps 6-8
    BankingSystemMod.sync_banking_deposits!(bs, h, f, g)

    # ── Step 9: New lending (endogenous money creation) ──
    # Sprint 46: strategic allocation if enabled (Adrian & Shin 2010),
    # otherwise capacity-weighted (original). sum(bank_i.loans Δ) == new_loans.
    invest_demand = FirmMod.investment(f) * f.output * dt
    lending_capacity = BankingSystemMod.system_max_new_lending(bs)
    new_loans = max(min(invest_demand, lending_capacity), 0.0)
    if new_loans > 0.0
        if cfg.enable_strategic_lending
            alloc = BankingSystemMod.strategic_allocate_new_lending(bs, new_loans)
        else
            alloc = BankingSystemMod.allocate_new_lending(bs, new_loans)
        end
        actual_allocated = sum(alloc)
        if actual_allocated > 1e-10
            for (i, bank) in enumerate(bs.banks)
                bank.loans += alloc[i]
            end
            f.deposits += actual_allocated
            f.bank_loans += actual_allocated
            push!(l.entries, LedgerEntry(:banking_system, :loans, :firm, :deposits,
                                         actual_allocated, t, :loan_creation))
            BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
        end
        new_loans = actual_allocated  # update for shortfall calculation

        # Sprint 28: sectoral credit allocation (informational — Bigio & La'O 2020)
        if cfg.enable_production_network && pn.n_sectors > 0
            stress_indicator = max(0.0, 1.0 - BankingSystemMod.system_cet1_ratio(bs) / 0.12)
            ProductionNetworkMod.compute_credit_allocation!(pn, new_loans, stress_indicator)
        end
    end

    # Sprint 43: record lending shortfall for next quarter's coupled ODE
    if cfg.enable_coupled_dynamics
        sim.lending_shortfall_prev = FinancialConditionsMod.compute_lending_shortfall(
            invest_demand, new_loans
        )
    end

    # ── Step 9.5: Mortgage origination + defaults (Sprint 26 — credit-property channel) ──
    # House prices evolve from credit conditions (Kiyotaki-Moore 1997).
    # Mortgage origination is endogenous money creation: bank.loans ↑, h.consumer_loans ↑.
    # Defaults: negative equity → writeoff (bank.loans ↓, h.consumer_loans ↓) + bank equity loss.
    if cfg.enable_real_estate && res.n_reits > 0
        # Reset mortgage flows from previous quarter (before origination/defaults)
        res.housing.quarterly_originations = 0.0
        res.housing.quarterly_defaults = 0.0

        # Update house prices (credit availability → HPI momentum → feedback)
        RealEstateMod.update_house_prices!(res.housing, sim.gdp_level, sm.bond_yield, bs,
                                           cfg.noise_scale, rng)

        # Mortgage origination (endogenous money creation)
        new_mortgages = RealEstateMod.compute_mortgage_origination(res.housing, h, bs, sim.gdp_level)
        if new_mortgages > 0.01
            alloc = BankingSystemMod.allocate_new_lending(bs, new_mortgages)
            for (i, bank) in enumerate(bs.banks)
                bank.loans += alloc[i]
            end
            h.deposits += new_mortgages
            h.consumer_loans += new_mortgages
            res.housing.mortgage_stock += new_mortgages
            res.housing.quarterly_originations = new_mortgages
            push!(l.entries, LedgerEntry(:banking_system, :loans, :household, :deposits,
                                         new_mortgages, t, :mortgage_origination))
            BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
        end

        # Mortgage defaults (negative equity → bank losses)
        RealEstateMod.process_mortgage_defaults!(res.housing, bs, h, l, t)
        BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
    end

    # ── Step 10: Loan repayment (money destruction) ──
    # Loan-share-proportional allocation across banks.
    amort_rate = 0.02
    repayment = min(amort_rate * f.bank_loans, f.deposits, f.bank_loans)
    if repayment > 0.0
        alloc = BankingSystemMod.allocate_loan_repayment(bs, repayment)
        for (i, bank) in enumerate(bs.banks)
            bank.loans -= alloc[i]
        end
        f.deposits -= repayment
        f.bank_loans -= repayment
        push!(l.entries, LedgerEntry(:firm, :deposits, :banking_system, :loans,
                                     repayment, t, :loan_repayment))
        BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
    end

    # ── Step 10.3: Reflexivity feedback (Sprint 35, Brock-Hommes 1998) ──
    # OFF-SFC: sentiment signal modulates dealer risk appetite. No balance sheet changes.
    # Must run BEFORE swap market clearing so sentiment feeds into dealer quotes.
    reflex = sim.reflexivity
    saved_risk_aversions = Float64[d.risk_aversion for d in ds.dealers]
    if reflex.enabled
        prev_yield_for_reflex = sm.bond_yield
        prev_prev_yield = length(sm.bond_yield_history) >= 2 ?
            sm.bond_yield_history[end-1] : sm.bond_yield
        ReflexivityMod.update_sentiment!(reflex, prev_yield_for_reflex,
                                          prev_prev_yield, cb.policy_rate,
                                          sim.growth_rate, dt, rng)
        # Sentiment → dealer risk appetite: positive sentiment → lower risk aversion
        # (optimism → more aggressive quoting → tighter spreads → self-reinforcing)
        for d in ds.dealers
            sentiment_effect = reflex.sentiment * 0.2  # ±20% modulation
            d.risk_aversion *= (1.0 - clamp(sentiment_effect, -0.15, 0.15))
        end
    end

    # ── Step 10.5: Swap market clearing (Sprint 24 — endogenous rates) ──
    # Dealers quote swap rates → market aggregates → bond yield via partial adjustment.
    # This MUST precede bond issuance so auction yield references swap rate.
    # Capture prev_bond_yield BEFORE clearing for HF mark-to-market in step 11.7
    prev_bond_yield = sm.bond_yield
    deficit_est = max(actual_spending + bond_interest - (h_tax + f_tax), 0.0)
    SwapMarketMod.clear_swap_market!(sm, ds, cb.policy_rate, deficit_est, dt, rng)

    # Sprint 35: Restore dealer risk_aversion after swap clearing to prevent cumulative drift
    if reflex.enabled
        for (i, d) in enumerate(ds.dealers)
            d.risk_aversion = saved_risk_aversions[i]
        end
    end

    # Sprint 25: Direct yield shock on stress quarter.
    # Represents the market panic and liquidity crunch that accompanies a major
    # economic shock — the "dash for cash" selling of even safe assets.
    # Applied AFTER clearing to bypass partial adjustment (panic is instantaneous).
    if cfg.stress_quarter > 0 && t == cfg.stress_quarter
        panic = abs(cfg.stress_growth_shock) * 0.5  # 10% GDP shock → 500bps yield spike
        sm.bond_yield += panic
        sm.bond_yield = clamp(sm.bond_yield, 0.001, 0.30)
        sm.yield_stress_premium += panic  # carry forward for future quarters (decays 50%/q)
    end

    # ── Step 11: Bond issuance (dealer-intermediated auction) ──
    # 70% through 8 primary dealers (PD obligation), 30% to all banks.
    # Total allocation == deficit exactly, preserving SFC identity 3.
    deficit = deficit_est
    if deficit > 0.0
        dealer_amount = 0.7 * deficit
        non_dealer_amount = 0.3 * deficit

        # Dealer allocation: proportional to existing sovereign bond holdings
        dealer_total_sov = 0.0
        for d in ds.dealers
            dealer_total_sov += bs.banks[d.bank_index].sovereign_bonds
        end
        for d in ds.dealers
            if dealer_total_sov > 1e-10
                share = bs.banks[d.bank_index].sovereign_bonds / dealer_total_sov
            else
                share = 1.0 / ds.n_dealers
            end
            alloc_d = share * dealer_amount
            bs.banks[d.bank_index].sovereign_bonds += alloc_d
            DealerMod.update_dealer_inventory!(
                d, alloc_d, 0.0, sm.swap_rate, sm.swap_rate, dt
            )
        end

        # Non-dealer allocation: all 29 banks via existing mechanism
        alloc = BankingSystemMod.allocate_bond_purchase(bs, non_dealer_amount)
        for (i, bank) in enumerate(bs.banks)
            bank.sovereign_bonds += alloc[i]
        end

        g.bonds_outstanding += deficit
        g.deposits += deficit
        push!(l.entries, LedgerEntry(:government, :bonds, :banking_system, :sovereign_bonds,
                                     deficit, t, :bond_issuance))
        BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
    end

    # ── Step 11.5: Dealer P&L settlement (Sprint 24) ──
    # P&L flows to bank equity — the ONLY channel into SFC framework.
    DealerMod.dealer_pnl!(ds, bs, l, t)

    # ── Step 11.6: Repo market update (Sprint 29 — Gorton & Metrick 2012) ──
    # Repo rate = policy_rate + base_spread + stress_spread.
    # Fire sale pressure from previous quarter's HF/MMF/mREIT forced sales.
    fire_sale_pressure = (cfg.enable_nbfi ? hfs.quarterly_forced_sales : 0.0) +
                         (cfg.enable_real_estate && res.n_reits > 0 ? res.quarterly_forced_mbs_sales : 0.0)
    RepoMarketMod.update_repo_rate!(repo, cb.policy_rate,
                                     sm.yield_stress_premium, fire_sale_pressure)

    # ── Step 11.7: HedgeFund leverage check + forced selling (Sprint 25) ──
    # Phase 2 of dash-for-cash: MTM → leverage breach → fire sales → yield stress
    if cfg.enable_nbfi && hfs.n_funds > 0
        HedgeFundMod.hf_reset_quarterly!(hfs)
        HedgeFundMod.hf_mark_to_market!(hfs, sm.bond_yield, prev_bond_yield)
        HedgeFundMod.hf_check_leverage!(hfs)
        HedgeFundMod.hf_forced_selling!(hfs, bs, l, t)

        # Fire sale price impact → yield stress premium for next quarter
        if hfs.quarterly_forced_sales > 0.01
            stress = hfs.quarterly_forced_sales * 0.005  # gamma = 0.005 (CD-2 spec)
            SwapMarketMod.add_yield_stress!(sm, stress)
        end
    end

    # ── Step 11.8: MMF liquidity check + redemptions (Sprint 25) ──
    # Phase 4 of dash-for-cash: yield vol + HF contagion → redemption → "dash for cash"
    if cfg.enable_nbfi && mmfs.n_funds > 0
        MMFMod.mmf_reset_quarterly!(mmfs)
        MMFMod.mmf_compute_redemption_pressure!(
            mmfs, sm.bond_yield, prev_bond_yield, hfs.quarterly_forced_sales
        )
        MMFMod.mmf_execute_redemptions!(mmfs, bs, h, l, t)
        BankingSystemMod.sync_banking_deposits!(bs, h, f, g)

        # MMF bond sales also add yield stress
        if mmfs.quarterly_total_bond_sales > 0.01
            stress = mmfs.quarterly_total_bond_sales * 0.003  # lower gamma for MMF (orderly)
            SwapMarketMod.add_yield_stress!(sm, stress)
        end
    end

    # ── Step 11.9: REIT leverage check + forced selling (Sprint 26) ──
    # mREITs: MTM on MBS portfolio, NII computation, leverage check, forced selling.
    # Forced MBS sales add yield stress (same channel as HF fire sales).
    if cfg.enable_real_estate && res.n_reits > 0
        RealEstateMod.re_reset_quarterly!(res)
        RealEstateMod.mreit_mark_to_market!(res, sm.bond_yield, prev_bond_yield)
        RealEstateMod.mreit_compute_nii!(res, res.housing.mortgage_rate, repo.repo_rate)
        RealEstateMod.mreit_check_leverage!(res)
        RealEstateMod.mreit_forced_selling!(res, bs, l, t)

        # Forced MBS sales add yield stress
        if res.quarterly_forced_mbs_sales > 0.01
            stress = res.quarterly_forced_mbs_sales * 0.004  # gamma = 0.004
            SwapMarketMod.add_yield_stress!(sm, stress)
        end
    end

    # ── Step 11.95: Financial Conditions Index (Sprint 43) ──
    # Record stress metrics for next quarter's r_eff and FCI for monitoring/export.
    if cfg.enable_coupled_dynamics
        hf_nav = cfg.enable_nbfi && hfs.n_funds > 0 ?
            HedgeFundMod.total_hf_nav(hfs) : 0.0
        mmf_shares = cfg.enable_nbfi && mmfs.n_funds > 0 ?
            MMFMod.total_mmf_shares(mmfs) : 0.0
        sim.hf_stress_prev = FinancialConditionsMod.compute_hf_stress(
            cfg.enable_nbfi ? hfs.quarterly_forced_sales : 0.0, hf_nav
        )
        sim.mmf_stress_prev = FinancialConditionsMod.compute_mmf_stress(
            cfg.enable_nbfi ? mmfs.quarterly_total_bond_sales : 0.0, mmf_shares
        )
        hpi_deviation = cfg.enable_real_estate && res.n_reits > 0 ?
            (res.housing.house_price_index - 100.0) / 100.0 : 0.0
        sim.fci_value = FinancialConditionsMod.compute_fci(
            BankingSystemMod.system_cet1_ratio(bs),
            repo.stress_spread,
            sm.swap_spread,
            sim.hf_stress_prev,
            sim.mmf_stress_prev,
            hpi_deviation,
        )
    end

    # ── Step 12: CB operations (Taylor rule, QE) ──
    inflation_est = sim.growth_rate
    output_gap = sim.lambda - 0.85
    new_rate = cb.neutral_rate +
               cb.inflation_weight * (inflation_est - cb.inflation_target) +
               cb.output_gap_weight * output_gap
    cb.policy_rate = clamp(new_rate, -0.005, 0.15)

    # QE: CB buys bonds from banking system, paying with reserves
    total_bank_sov = BankingSystemMod.total_sovereign_bonds(bs)
    if cb.policy_rate <= 0.005 && total_bank_sov > 10.0
        qe_amount = 0.01 * total_bank_sov
        BankingSystemMod.allocate_qe!(bs, qe_amount)
        cb.sovereign_bonds += qe_amount
        cb.reserves_issued += qe_amount
        push!(l.entries, LedgerEntry(:banking_system, :sovereign_bonds, :central_bank, :sovereign_bonds,
                                     qe_amount, t, :transfer))
    end

    # ── Step 12.5: FX + Energy dynamics (Sprint 27) ──
    # Exchange rate: Dornbusch (1976) + Fama (1984) + Rogoff (1996)
    # Energy: Hamilton (2009) mean-reversion + trade balance channel
    # Capital flows: ON-SFC sovereign bond transfers (RoW ↔ banking system)
    if cfg.enable_fx
        FXEnergyMod.fx_reset_quarterly!(fxe)
        FXEnergyMod.update_energy_price!(fxe, cfg.energy_shock_quarter,
                                          cfg.energy_shock_magnitude, t, rng)
        FXEnergyMod.compute_trade_balance!(fxe, sim.gdp_level)
        FXEnergyMod.update_exchange_rate!(fxe, cb.policy_rate,
                                           sm.yield_stress_premium, rng)
        FXEnergyMod.update_xccy_basis!(fxe, sm.yield_stress_premium, rng)
        FXEnergyMod.execute_capital_flows!(fxe, r, bs, l, cb.policy_rate,
                                            sm.bond_yield, t)
    end

    # ── Step 13: Insurance/pension (minimal — banking system intermediates) ──
    # Premium: h.deposits ↓, banking system equity ↑
    premium = min(0.005 * h.deposits, h.deposits)
    if premium > 0.0
        h.deposits -= premium
        BankingSystemMod.allocate_equity_change!(bs, premium)
        h.insurance_claim += premium * 0.5
        ins.technical_provisions += premium * 0.5
        push!(l.entries, LedgerEntry(:household, :deposits, :banking_system, :equity,
                                     premium, t, :transfer))
    end

    # Pension contribution: same pattern
    contribution = min(0.008 * h.deposits, h.deposits)
    if contribution > 0.0
        h.deposits -= contribution
        BankingSystemMod.allocate_equity_change!(bs, contribution)
        h.pension_claim += contribution * 0.5
        pen.pension_obligations += contribution * 0.5
        push!(l.entries, LedgerEntry(:household, :deposits, :banking_system, :equity,
                                     contribution, t, :transfer))
    end

    BankingSystemMod.sync_banking_deposits!(bs, h, f, g)

    # ── Step 13.5: Bank failure resolution (Sprint 46 — Battiston et al. 2012) ──
    # Scan for banks with equity <= 0. Resolve via directed acquisition (Sprint 54, D1):
    # largest eligible bank absorbs failed bank's franchise. Non-performing assets at
    # fire sale discount, losses distributed to survivors.
    # Capped at one round per quarter to prevent infinite cascade.
    if cfg.enable_bank_failure
        n_resolved, acq_events = BankingSystemMod.resolve_failed_banks!(bs; fire_sale_discount=cfg.fire_sale_discount)
        # Track cumulative taxpayer cost from acquisition events
        for evt in acq_events
            sim.cumulative_taxpayer_cost += evt.taxpayer_cost
        end
        BankingSystemMod.sync_banking_deposits!(bs, h, f, g)
    end

    # ── Step 14: SFC VERIFICATION (CHECK, not correction) ──
    paired_sfc_check!(h, f, bs, cb, g, r, ins, pen, hfs, mmfs, res, t)

    return nothing
end

# ── Record results ──

function record_results!(sim::GUHMMSimulation)
    t = sim.current_step
    r = sim.results
    bs   = sim.banking
    ins  = sim.insurer
    pen  = sim.pension
    hfs  = sim.hf_system
    mmfs = sim.mmf_system
    res  = sim.re_system
    sm   = sim.swap_market

    bank_sov = BankingSystemMod.total_sovereign_bonds(bs)

    r.gdp[t]     = sim.gdp_level
    r.credit[t]  = sim.firm.bank_loans
    r.cet1_ratio[t] = BankingSystemMod.system_cet1_ratio(bs)
    r.sovereign_bonds_bank[t]    = bank_sov
    r.sovereign_bonds_insurer[t] = ins.sovereign_bonds
    r.sovereign_bonds_pension[t] = pen.sovereign_bonds
    r.sovereign_bonds_total[t]   = bank_sov + ins.sovereign_bonds + pen.sovereign_bonds
    # Sprint 24 — record endogenous rates
    r.swap_rate[t]   = sm.swap_rate
    r.bond_yield[t]  = sm.bond_yield
    # Sprint 25 — record NBFI metrics
    r.hf_sovereign_bonds[t]   = HedgeFundMod.total_hf_sovereign_bonds(hfs)
    r.mmf_sovereign_bonds[t]  = MMFMod.total_mmf_sovereign_bonds(mmfs)
    r.hf_leverage[t]          = hfs.n_funds > 0 ?
        maximum(hf.leverage for hf in hfs.funds) : 0.0
    r.mmf_nav[t]              = mmfs.n_funds > 0 ?
        minimum(m.nav_per_share for m in mmfs.funds) : 1.0
    r.yield_stress_premium[t] = sm.yield_stress_premium
    # Sprint 26 — record real estate metrics
    r.house_price_index[t]     = res.housing.house_price_index
    r.mortgage_rate[t]         = res.housing.mortgage_rate
    r.mortgage_originations[t] = res.housing.quarterly_originations
    r.mortgage_delinquency[t]  = res.housing.delinquency_rate
    r.mreit_leverage[t]        = res.n_reits > 0 ?
        maximum(re.leverage for re in res.reits if re.reit_type == RealEstateMod.MORTGAGE_REIT; init=0.0) : 0.0
    r.mreit_nav[t]             = RealEstateMod.total_re_nav(res)
    r.re_sovereign_bonds[t]    = RealEstateMod.total_re_sovereign_bonds(res)
    # Sprint 27 — record FX + Energy metrics
    fxe = sim.fx_system
    r.exchange_rate[t]   = fxe.fx.exchange_rate
    r.xccy_basis[t]      = fxe.fx.xccy_basis
    r.energy_price[t]    = fxe.energy.energy_price
    r.trade_balance[t]   = fxe.energy.trade_balance
    r.capital_flow[t]    = fxe.quarterly_capital_flow
    r.fx_risk_premium[t] = fxe.fx.risk_premium
    # Sprint 28 — record production network metrics
    pn = sim.pn_system
    if pn.n_sectors > 0
        for i in 1:pn.n_sectors
            r.sectoral_output[i, t] = pn.sectors[i].output
        end
        r.aggregate_output_multiplier[t] = pn.aggregate_output_multiplier
        r.pn_max_sector_shock[t] = pn.n_sectors > 0 ?
            maximum(abs(s.total_shock) for s in pn.sectors) : 0.0
    else
        r.sectoral_output[:, t] .= 0.0
        r.aggregate_output_multiplier[t] = 1.0
        r.pn_max_sector_shock[t] = 0.0
    end
    # Sprint 29 — record repo market rate
    r.repo_rate[t] = sim.repo_market.repo_rate
    # Sprint 35 — record reflexivity metrics
    r.sentiment_index[t] = sim.reflexivity.enabled ? sim.reflexivity.sentiment : 0.0
    r.chartist_weight[t] = sim.reflexivity.enabled ? sim.reflexivity.n_chartist : 0.5
    # Sprint 43 — record financial conditions
    r.fci[t] = sim.fci_value
    r.r_eff[t] = sim.r_eff_value
    # Sprint 44 — record shock magnitude
    r.shock_magnitude[t] = sim.config.shock_profile !== nothing ?
        ShockProfileMod.shock_magnitude_at_quarter(sim.config.shock_profile, t) : 0.0
    # Sprint 54 — record concentration metrics
    snap = ConcentrationMod.concentration_snapshot(bs; cumulative_taxpayer=sim.cumulative_taxpayer_cost)
    r.hhi_assets[t] = snap.hhi_assets
    r.hhi_loans[t] = snap.hhi_loans
    r.hhi_deposits[t] = snap.hhi_deposits
    r.cr5[t] = snap.cr5
    r.theil[t] = snap.theil
    r.active_banks[t] = snap.active_banks
    r.taxpayer_transfer_cumulative[t] = snap.taxpayer_transfer
    return nothing
end

# ── Initialization (separate from run, for multi-country stepping) ──

"""
    init_simulation(config) -> GUHMMSimulation

Create a fully initialized simulation without running it.
Used by `run_multi_country()` for per-quarter stepping with contagion coupling (Sprint 45).
"""
function init_simulation(config::SimulationConfig=SimulationConfig())::GUHMMSimulation
    rng = MersenneTwister(config.seed)
    h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex = init_agents(config)

    results = SimulationResults(config.quarters)
    ledger  = LedgerMod.Ledger()

    # Initial macro state near Keen equilibrium
    eq = keen_equilibria(KeenParameters(r=cb.policy_rate))
    repo = RepoMarketMod.RepoMarket(cb.policy_rate)
    return GUHMMSimulation(
        config, results,
        h, f, bs, cb, g, r, ins, pen,
        ledger, rng, 0,
        eq.ω, eq.λ, min(eq.d, 10.0),
        f.output,
        eq.g,
        ds, sm,
        hfs, mmfs,
        res,
        fxe,
        pn,
        repo,
        reflex,
        # Sprint 43 — coupled dynamics initial state
        0.0,  # lending_shortfall_prev
        0.0,  # hf_stress_prev
        0.0,  # mmf_stress_prev
        0.0,  # fci_value
        cb.policy_rate,  # r_eff_value (starts at policy rate)
        # Sprint 54 — consolidation tracking
        0.0,  # cumulative_taxpayer_cost
    )
end

# ── Data-driven initialization (Sprint 53) ──

"""
    init_agents_from_data(config::SimulationConfig, ic::InitialConditions) -> Tuple

Initialize all 16 agent types, replacing the BankingSystem with real institutional
data from regulatory filings (Sprint 53). Non-bank agents (Household, Firm,
CentralBank, Government, RestOfWorld, Insurer, Pension, Dealer, SwapMarket,
HedgeFund, MMF, RealEstate, FXEnergy, ProductionNetwork, Reflexivity) use
V2 defaults from init_agents(). Real data for non-bank agents is Sprint 54+.

SFC identity preservation (5 cross-sector adjustments):
  1. Deposits: g.deposits = bank_deposits - h.deposits - f.deposits
     (government deposit account absorbs the identity gap; Adrian & Shin 2010 Eq. 5)
  2. Sovereign bonds: g.bonds_outstanding = Σ all holder sovereign bond positions
     (supply = demand identity; Pillar 2 sovereign privilege stack)
  3. Loans: f.bank_loans = bank_loans - h.consumer_loans
     (firm borrowing absorbs the identity gap; BoE 2014 endogenous money)
  4. Reserves: cb.reserves_issued = Σ bank reserves
     (CB liability = bank asset identity; balance sheet mechanics)
  5. CB advances: cb.advances_to_banks = Σ bank CB borrowing
     (CB asset = bank liability identity)

Multiple dispatch (D1): BankingSystem(ic.banks) calls the data-driven constructor
in agents/banking_system.jl, which computes market shares from actual total_assets
rather than the V2 approach of scaling system totals by GSIBRecord shares.

Returns 16-tuple: (h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex)

Note: DealerSystem (ds) retains V2 bank_index values (1-8) referencing the first 8
banks in the BankingSystem. This requires n_banks ≥ 8 for step!() compatibility.
Real usage provides 19+ banks (8 US + 11 EU/UK/CH G-SIBs).

References:
  - Adrian & Shin (2010): heterogeneous balance sheets drive procyclicality
  - Cont & Schaanning (2017): initial conditions matter for fire sale dynamics
  - BoE (2014): money creation in the modern economy (endogenous money)
"""
function init_agents_from_data(config::SimulationConfig, ic::InitialConditions)
    # Initialize non-bank agents using V2 defaults
    h, f, _bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex = init_agents(config)

    # Build BankingSystem from real data via multiple dispatch (D1)
    # — agents/banking_system.jl BankingSystem(bank_data::Vector{BankInitData})
    bs = BankingSystemMod.BankingSystem(
        ic.banks;
        sovereign_risk_weight=config.sovereign_risk_weight,
    )

    # ── SFC Cross-Sector Identity Adjustments ──
    # Real bank data provides filing-sourced deposits/loans/reserves.
    # Non-bank agents (h, f, g, cb) initialized from V2 defaults.
    # Adjust residual agents to make system-wide identities bind.

    # ADJ-1: Deposits identity — total bank deposits = h + f + g deposits
    # Government deposit account absorbs the gap (Adrian & Shin 2010, Eq. 5)
    real_total_deposits = BankingSystemMod.total_deposits(bs)
    g.deposits = max(0.0, real_total_deposits - h.deposits - f.deposits)

    # ADJ-2: Sovereign bond identity — bonds outstanding = Σ all holder positions
    # Pillar 2 sovereign privilege: banks + CB + insurers + pensions + HH + RoW + NBFI
    real_sov = BankingSystemMod.total_sovereign_bonds(bs) + cb.sovereign_bonds +
               ins.sovereign_bonds + pen.sovereign_bonds + h.bonds + r.sovereign_bonds_held +
               HedgeFundMod.total_hf_sovereign_bonds(hfs) +
               MMFMod.total_mmf_sovereign_bonds(mmfs) +
               (config.enable_real_estate ? RealEstateMod.total_re_sovereign_bonds(res) : 0.0)
    g.bonds_outstanding = real_sov

    # ADJ-3: Loan identity — total bank loans = firm borrowing + consumer loans
    # Firm bank_loans absorbs the gap (BoE 2014 endogenous money creation)
    real_total_loans = BankingSystemMod.total_loans(bs)
    f.bank_loans = max(0.0, real_total_loans - h.consumer_loans)

    # ADJ-4: Reserves identity — CB reserves issued = Σ bank reserves held
    real_total_reserves = BankingSystemMod.total_reserves(bs)
    cb.reserves_issued = real_total_reserves

    # ADJ-5: CB advances identity — CB advances to banks = Σ bank CB borrowing
    real_total_cb = BankingSystemMod.total_cb_borrowing(bs)
    cb.advances_to_banks = real_total_cb

    return h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex
end

"""
    init_simulation_from_data(config::SimulationConfig, filepath::String) -> GUHMMSimulation

Create a GUHMMSimulation initialized from real institutional data (Sprint 53).
Three-path logic ensures robustness:
  1. File exists + parses → init_agents_from_data() with real bank data
  2. File exists + parse fails → @warn + V2 default fallback (backward compatible)
  3. File missing → @info + V2 default fallback (development/testing mode)

Fallback semantics (Adrian & Shin 2010, Section 2): when real data is unavailable,
simulation initializes with V2 defaults from Sprints 22-23. This preserves full
backward compatibility — all existing tests and Monte Carlo runs work unchanged.
Non-fatal @warn/@info logs ensure debugging transparency.

Keen ODE equilibrium computed from cb.policy_rate, not from real bank funding costs.
Future work (Sprint 54): compute r_eff from actual bank spreads → adjust equilibrium.
See FinancialConditionsMod (dynamics/financial_conditions.jl, Sprint 43) for coupled dynamics.

Coupled dynamics fields (lending_shortfall_prev, hf_stress_prev, mmf_stress_prev,
fci_value) initialized to 0.0 — neutral baseline. FCI (6-variable Financial Conditions
Index, Hatzius et al. 2010) and r_eff (effective rate = policy_rate + spreads) evolve
endogenously from quarter 1. See Sprint 43 FinancialConditionsMod for equations.

Returns fully initialized GUHMMSimulation compatible with run_simulation() loop.
"""
function init_simulation_from_data(
    config::SimulationConfig,
    filepath::String,
)::GUHMMSimulation
    rng = MersenneTwister(config.seed)

    local h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex

    if isfile(filepath)
        try
            ic = load_initial_conditions(filepath)
            h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex =
                init_agents_from_data(config, ic)
            @info "Initialized from real data: $(ic.bank_count) banks, confidence=$(round(ic.overall_confidence, digits=2))"
        catch e
            @warn "Failed to load initial conditions from $filepath: $e — falling back to V2 defaults"
            h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex = init_agents(config)
        end
    else
        @info "No initial conditions file at $filepath — using V2 defaults"
        h, f, bs, cb, g, r, ins, pen, ds, sm, hfs, mmfs, res, fxe, pn, reflex = init_agents(config)
    end

    results = SimulationResults(config.quarters)
    ledger  = LedgerMod.Ledger()

    eq = keen_equilibria(KeenParameters(r=cb.policy_rate))
    repo = RepoMarketMod.RepoMarket(cb.policy_rate)
    return GUHMMSimulation(
        config, results,
        h, f, bs, cb, g, r, ins, pen,
        ledger, rng, 0,
        eq.ω, eq.λ, min(eq.d, 10.0),
        f.output,
        eq.g,
        ds, sm,
        hfs, mmfs,
        res,
        fxe,
        pn,
        repo,
        reflex,
        0.0, 0.0, 0.0, 0.0,
        cb.policy_rate,
        0.0,  # cumulative_taxpayer_cost (Sprint 54)
    )
end

# ── Main entry point ──

function run_simulation(config::SimulationConfig=SimulationConfig())
    sim = init_simulation(config)

    for q in 1:config.quarters
        sim.current_step = q
        step!(sim)
        record_results!(sim)
    end

    return sim
end

end # module SimulationMod
