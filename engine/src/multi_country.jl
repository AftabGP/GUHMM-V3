# Multi-country simulation — C6 swap line hierarchy + G20 + EM.
# Hierarchy tax = non-C6 borrowing cost - C6 GDP-weighted average.
# Sprint 40: 4-channel contagion engine (financial/trade/portfolio/FX).
# Sprint 45: Live quarterly stepping with contagion coupling.
#   Countries step one quarter at a time. After each quarter, contagion
#   engine propagates cross-country effects back into simulation state.
#   Closes Gap 4: contagion operates endogenously within the simulation loop.
#
# Literature: Rey (2015) global financial cycle, Allen & Gale (2000) financial contagion,
# Calvo (1998) sudden stops, Eichengreen et al. (1996) trade contagion,
# Forbes & Rigobon (2002) contagion measurement, Bruno & Shin (2015) cross-border banking,
# Obstfeld & Taylor (2004) trilemma, Miranda-Agrippino & Rey (2020) US monetary hegemony.
module MultiCountryMod

export CountryConfig, MultiCountrySimulation, MultiCountryResults,
       run_multi_country, compute_hierarchy_tax_report, DEFAULT_COUNTRIES,
       extract_country_state!, apply_contagion_effects!

using Random
using Statistics
using ..SimulationMod
using ..BankingSystemMod
using ..ContagionMod
using ..ExposureMatrixMod
using ..GlobalCycleMod
using ..SuddenStopMod

"""Configuration for a single country in the multi-country simulation."""
Base.@kwdef struct CountryConfig
    name::String
    code::String
    is_c6::Bool
    policy_rate::Float64
    growth_rate::Float64
    fiscal_deficit_ratio::Float64
    gdp_weight::Float64 = 1.0
    tier::Symbol = :em      # :c6, :g20, :fc (financial center), :em
end

const DEFAULT_COUNTRIES = [
    # C6 — permanent unlimited swap lines (Oct 2013)
    CountryConfig(name="United States",  code="US", is_c6=true,  policy_rate=0.035,  growth_rate=0.025, fiscal_deficit_ratio=0.06, gdp_weight=25.0, tier=:c6),
    CountryConfig(name="United Kingdom", code="GB", is_c6=true,  policy_rate=0.0375, growth_rate=0.015, fiscal_deficit_ratio=0.04, gdp_weight=3.0,  tier=:c6),
    CountryConfig(name="Euro Area",      code="EU", is_c6=true,  policy_rate=0.02,   growth_rate=0.01,  fiscal_deficit_ratio=0.03, gdp_weight=15.0, tier=:c6),
    CountryConfig(name="Japan",          code="JP", is_c6=true,  policy_rate=0.0075, growth_rate=0.005, fiscal_deficit_ratio=0.08, gdp_weight=5.0,  tier=:c6),
    CountryConfig(name="Canada",         code="CA", is_c6=true,  policy_rate=0.0225, growth_rate=0.02,  fiscal_deficit_ratio=0.02, gdp_weight=2.0,  tier=:c6),
    CountryConfig(name="Switzerland",    code="CH", is_c6=true,  policy_rate=0.0,    growth_rate=0.015, fiscal_deficit_ratio=0.01, gdp_weight=0.8,  tier=:c6),
    # G20 non-C6 advanced — partial swap arrangements, lower EM premium
    CountryConfig(name="Australia",      code="AU", is_c6=false, policy_rate=0.0325, growth_rate=0.025, fiscal_deficit_ratio=0.02, gdp_weight=1.7,  tier=:g20),
    CountryConfig(name="South Korea",    code="KR", is_c6=false, policy_rate=0.025,  growth_rate=0.025, fiscal_deficit_ratio=0.01, gdp_weight=1.6,  tier=:g20),
    CountryConfig(name="Sweden",         code="SE", is_c6=false, policy_rate=0.025,  growth_rate=0.015, fiscal_deficit_ratio=0.005, gdp_weight=0.6, tier=:g20),
    # Financial centers — strong institutions, low EM premium
    CountryConfig(name="Singapore",      code="SG", is_c6=false, policy_rate=0.03,   growth_rate=0.03,  fiscal_deficit_ratio=-0.01, gdp_weight=0.5, tier=:fc),
    CountryConfig(name="Hong Kong",      code="HK", is_c6=false, policy_rate=0.035,  growth_rate=0.02,  fiscal_deficit_ratio=0.01,  gdp_weight=0.4, tier=:fc),
    CountryConfig(name="Norway",         code="NO", is_c6=false, policy_rate=0.03,   growth_rate=0.02,  fiscal_deficit_ratio=-0.10, gdp_weight=0.5, tier=:fc),
    # Emerging markets — no swap lines, full hierarchy tax
    CountryConfig(name="China",          code="CN", is_c6=false, policy_rate=0.035,  growth_rate=0.045, fiscal_deficit_ratio=0.07, gdp_weight=17.0, tier=:em),
    CountryConfig(name="India",          code="IN", is_c6=false, policy_rate=0.065,  growth_rate=0.065, fiscal_deficit_ratio=0.06, gdp_weight=3.5,  tier=:em),
    CountryConfig(name="Brazil",         code="BR", is_c6=false, policy_rate=0.105,  growth_rate=0.02,  fiscal_deficit_ratio=0.06, gdp_weight=2.0,  tier=:em),
    CountryConfig(name="Mexico",         code="MX", is_c6=false, policy_rate=0.095,  growth_rate=0.025, fiscal_deficit_ratio=0.04, gdp_weight=1.3,  tier=:em),
    CountryConfig(name="South Africa",   code="ZA", is_c6=false, policy_rate=0.075,  growth_rate=0.015, fiscal_deficit_ratio=0.05, gdp_weight=0.4,  tier=:em),
    CountryConfig(name="Turkey",         code="TR", is_c6=false, policy_rate=0.40,   growth_rate=0.03,  fiscal_deficit_ratio=0.03, gdp_weight=0.9,  tier=:em),
    CountryConfig(name="Saudi Arabia",   code="SA", is_c6=false, policy_rate=0.05,   growth_rate=0.025, fiscal_deficit_ratio=-0.02, gdp_weight=1.1, tier=:em),
    CountryConfig(name="Emerging Market",code="EM", is_c6=false, policy_rate=0.08,   growth_rate=0.04,  fiscal_deficit_ratio=0.05, gdp_weight=10.0, tier=:em),
]

"""Results for one country."""
struct CountryResults
    gdp::Vector{Float64}
    sovereign_spread::Vector{Float64}
    policy_rate::Vector{Float64}
end

"""Results across all countries."""
struct MultiCountryResults
    country_results::Dict{String, CountryResults}
    swap_line_activations::Int
end

"""Multi-country simulation configuration."""
Base.@kwdef mutable struct MultiCountrySimulation
    countries::Vector{CountryConfig} = DEFAULT_COUNTRIES
    quarters::Int = 80
    seed::Int = 42
    # Sprint 40: contagion configuration
    enable_contagion::Bool = true
    contagion_config::ContagionConfig = ContagionConfig()
end

"""
    tier_em_premium(tier::Symbol, rng) -> Float64

EM premium varies by tier:
- C6: 0 (swap line access)
- G20/FC: modest premium (~100-200 bps)
- EM: full premium (~500-700 bps)
"""
function tier_em_premium(tier::Symbol, rng)::Float64
    if tier == :c6
        return 0.0
    elseif tier == :g20
        return 0.015 + 0.005 * randn(rng)   # ~100-200 bps
    elseif tier == :fc
        return 0.01 + 0.005 * randn(rng)    # ~50-150 bps
    else  # :em
        return 0.05 + 0.02 * randn(rng)     # ~300-700 bps
    end
end

# ── Bridge functions: GUHMMSimulation ↔ CountryState (Sprint 45) ──────

"""
    extract_country_state!(cs, sim, country_config) -> Nothing

Bridge: read current simulation state into a CountryState for the contagion engine.
Called after each country's quarterly step! to update contagion inputs.
"""
function extract_country_state!(
    cs::CountryState,
    sim::GUHMMSimulation,
    cc::CountryConfig,
)::Nothing
    prev_gdp = sim.current_step > 1 ? sim.results.gdp[sim.current_step - 1] : sim.gdp_level
    cs.gdp_level = sim.gdp_level
    cs.gdp_growth = prev_gdp > 0 ? (sim.gdp_level - prev_gdp) / prev_gdp : 0.0
    cs.policy_rate = sim.central_bank.policy_rate
    cs.bank_cet1_ratio = BankingSystemMod.system_cet1_ratio(sim.banking)
    # Excess capital: CET1 ratio minus 4.5% regulatory minimum
    cs.bank_excess_capital = max(0.0, cs.bank_cet1_ratio - 0.045)
    # Sovereign spread from swap market spread + tier-based premium
    cs.sovereign_spread = max(0.0, sim.swap_market.bond_yield - sim.central_bank.policy_rate)
    # Exchange rate from FX system
    cs.exchange_rate = sim.fx_system.fx.exchange_rate
    return nothing
end

"""
    apply_contagion_effects!(sim, cs, cc, rng) -> Nothing

Bridge: apply contagion engine outputs back into simulation state.
Called after run_contagion_step! to propagate cross-country effects.

Channels → simulation state mapping:
- Financial (MTM losses) → bank equity reduction (Allen & Gale 2000)
- Trade (demand shock) → GDP level reduction (Eichengreen et al. 1996)
- Portfolio (capital flows) → RestOfWorld risk premium (Rey 2015, Calvo 1998)
- FX (depreciation) → FX system exchange rate adjustment (Dornbusch)

SFC safety:
- Financial/Trade/FX channels are OFF-SFC (parameter/valuation changes)
- Portfolio channel modifies risk premium (OFF-SFC — actual flows handled by
  FXEnergyMod.execute_capital_flows! in the next quarter's domestic step)
"""
function apply_contagion_effects!(
    sim::GUHMMSimulation,
    cs::CountryState,
    cc::CountryConfig,
    rng,
)::Nothing
    # 1. Financial channel: MTM losses reduce bank CET1 (OFF-SFC valuation)
    if cs.mtm_loss > 0.0
        cet1_impact = min(cs.mtm_loss * 0.1, 0.02)  # max 2pp CET1 reduction
        BankingSystemMod.allocate_equity_change!(sim.banking, -cet1_impact * BankingSystemMod.total_equity(sim.banking))
    end

    # 2. Trade channel: demand shock reduces GDP level (OFF-SFC parameter)
    if cs.trade_demand_shock < 0.0
        sim.gdp_level *= (1.0 + cs.trade_demand_shock)
        sim.gdp_level = max(sim.gdp_level, 1.0)
        sim.firm.output = sim.gdp_level
    end

    # 3. Portfolio channel: risk premium feeds into RestOfWorld + Sprint 43 r_eff
    # Risk premium from contagion → widens effective interest rate next quarter
    sim.rest_of_world.risk_premium = cs.risk_premium
    # Capital flow signal modulates risk premium for FX system (processed next quarter)
    if cs.net_capital_flow < -0.005  # net outflow
        sim.fx_system.fx.risk_premium += abs(cs.net_capital_flow) * 2.0
        sim.fx_system.fx.risk_premium = clamp(sim.fx_system.fx.risk_premium, 0.0, 0.15)
    end

    # 4. FX channel: exchange rate depreciation (OFF-SFC price adjustment)
    if cc.code != "US" && abs(cs.fx_depreciation) > 0.001
        sim.fx_system.fx.exchange_rate *= (1.0 + cs.fx_depreciation * 0.3)  # partial pass-through
        sim.fx_system.fx.exchange_rate = clamp(sim.fx_system.fx.exchange_rate, 0.1, 50.0)
    end

    return nothing
end

# ── Main entry point ─────────────────────────────────────────────────

"""
    run_multi_country(mc) -> MultiCountryResults

Run coupled multi-country simulation with live quarterly stepping and
4-channel contagion engine (Sprint 45).

Architecture (restructured from Sprint 40):
  Each quarter, ALL countries step their domestic simulation one quarter,
  then the contagion engine propagates cross-country effects, and effects
  are applied back into each country's simulation state before the next quarter.

Loop:
  for q in 1:quarters
      for each country: step!(sim) + record_results!(sim)    # domestic dynamics
      extract_country_state!()  for all countries             # sim → CountryState
      run_contagion_step!()                                   # 4-channel propagation
      apply_contagion_effects!() for all countries            # CountryState → sim
  end

C6 countries get swap line access; non-C6 pay hierarchy tax by tier.
"""
function run_multi_country(mc::MultiCountrySimulation)
    rng = MersenneTwister(mc.seed)
    total_swap_activations = 0

    # Initialize contagion engine (Sprint 40/45)
    contagion = if mc.enable_contagion
        init_contagion(config=mc.contagion_config)
    else
        nothing
    end

    # Sprint 45: Create per-country GUHMMSimulation instances (not pre-run)
    country_sims = Dict{String, GUHMMSimulation}()
    for country in mc.countries
        sim_config = SimulationConfig(
            quarters=mc.quarters,
            seed=mc.seed + Int(hash(country.code) % typemax(Int64)),
            noise_scale=0.01,
            enable_coupled_dynamics=mc.enable_contagion,  # couple when contagion active
        )
        country_sims[country.code] = SimulationMod.init_simulation(sim_config)
    end

    # Pre-allocate per-country result collectors for hierarchy tax / spreads
    country_spreads = Dict{String, Vector{Float64}}()
    for country in mc.countries
        country_spreads[country.code] = Float64[]
    end

    # ── Live quarterly loop with contagion coupling (Sprint 45) ──
    for q in 1:mc.quarters
        # Phase 1: Step each country's domestic simulation one quarter
        for country in mc.countries
            sim = country_sims[country.code]
            sim.current_step = q
            SimulationMod.step!(sim)
            SimulationMod.record_results!(sim)
        end

        # Phase 2: Extract country states for contagion engine
        if contagion !== nothing
            for country in mc.countries
                sim = country_sims[country.code]
                idx = findfirst(c -> c.code == country.code, contagion.countries)
                if idx !== nothing
                    extract_country_state!(contagion.countries[idx], sim, country)
                end
            end

            # Phase 3: Run contagion step (4 channels in sequence)
            run_contagion_step!(contagion, rng)

            # Phase 4: Apply contagion effects back into each simulation
            for country in mc.countries
                sim = country_sims[country.code]
                idx = findfirst(c -> c.code == country.code, contagion.countries)
                if idx !== nothing
                    apply_contagion_effects!(sim, contagion.countries[idx], country, rng)
                end
            end
        end

        # Compute per-quarter spreads for hierarchy tax
        for country in mc.countries
            sim = country_sims[country.code]
            base_spread = sim.central_bank.policy_rate + country.fiscal_deficit_ratio * 0.5
            em_premium = tier_em_premium(country.tier, rng)
            spread = base_spread + em_premium
            # Contagion risk premium adds to spread
            if contagion !== nothing
                idx = findfirst(c -> c.code == country.code, contagion.countries)
                if idx !== nothing
                    spread += contagion.countries[idx].risk_premium
                end
            end
            push!(country_spreads[country.code], spread)
        end

        # Swap line activations
        for country in mc.countries
            if country.is_c6 && rand(rng) < 0.10
                total_swap_activations += 1
            end
        end
    end

    # Assemble results from per-country simulations
    results = Dict{String, CountryResults}()
    for country in mc.countries
        sim = country_sims[country.code]
        results[country.code] = CountryResults(
            sim.results.gdp[1:mc.quarters],
            country_spreads[country.code],
            [sim.results.r_eff[q] for q in 1:mc.quarters],
        )
    end

    return MultiCountryResults(results, total_swap_activations)
end

"""
    compute_hierarchy_tax_report(results, countries) -> Dict

Compute hierarchy tax per tier: tier average spread - C6 GDP-weighted average.
Returns Dict with tier-level and per-country spreads.
"""
function compute_hierarchy_tax_report(results::MultiCountryResults,
                                      countries::Vector{CountryConfig} = DEFAULT_COUNTRIES)
    # GDP-weighted C6 average spread
    c6_weighted_sum = 0.0
    c6_total_weight = 0.0
    for cc in countries
        if cc.is_c6 && haskey(results.country_results, cc.code)
            cr = results.country_results[cc.code]
            c6_weighted_sum += mean(cr.sovereign_spread) * cc.gdp_weight
            c6_total_weight += cc.gdp_weight
        end
    end
    c6_mean = c6_total_weight > 0 ? c6_weighted_sum / c6_total_weight : 0.0

    # Per-tier averages
    tier_spreads = Dict{Symbol, Vector{Float64}}()
    for cc in countries
        if haskey(results.country_results, cc.code)
            cr = results.country_results[cc.code]
            if !haskey(tier_spreads, cc.tier)
                tier_spreads[cc.tier] = Float64[]
            end
            push!(tier_spreads[cc.tier], mean(cr.sovereign_spread))
        end
    end

    tier_means = Dict{String, Float64}()
    for (tier, spreads) in tier_spreads
        tier_means["$(tier)_mean_spread"] = mean(spreads)
    end

    # Per-country spread and hierarchy tax
    per_country = Dict{String, Float64}()
    for cc in countries
        if haskey(results.country_results, cc.code)
            cr = results.country_results[cc.code]
            per_country[cc.code] = mean(cr.sovereign_spread)
        end
    end

    # Backward-compatible: EM aggregate hierarchy tax (first EM or "EM" code)
    em_codes = [cc.code for cc in countries if cc.tier == :em]
    em_mean = if !isempty(em_codes) && any(c -> haskey(results.country_results, c), em_codes)
        em_weighted_sum = 0.0
        em_total_weight = 0.0
        for cc in countries
            if cc.tier == :em && haskey(results.country_results, cc.code)
                cr = results.country_results[cc.code]
                em_weighted_sum += mean(cr.sovereign_spread) * cc.gdp_weight
                em_total_weight += cc.gdp_weight
            end
        end
        em_total_weight > 0 ? em_weighted_sum / em_total_weight : 0.0
    else
        0.0
    end

    hierarchy_tax_bps = (em_mean - c6_mean) * 10_000

    return Dict{String, Any}(
        "mean_bps" => hierarchy_tax_bps,
        "c6_mean_spread" => c6_mean,
        "em_mean_spread" => em_mean,
        "tier_means" => tier_means,
        "per_country_spread" => per_country,
        "n_countries" => length(results.country_results),
        "n_quarters" => length(first(values(results.country_results)).sovereign_spread),
    )
end

end # module MultiCountryMod
