# GUHMM — Global Unified Heterodox Macroeconomic Model
# Version 2.0 — Julia Simulation Engine
#
# Sprint 15: Port of V1 Python AB-SFC simulation with identical numerical results.
# 8 agent types, Keen-Goodwin 3D ODE, double-entry ledger, Monte Carlo counterfactual,
# multi-country simulation (C6 + EM), hierarchy tax computation.
#
# Architecture: BeforeIT.jl-inspired, using DifferentialEquations.jl for ODE solving.
# Target: ≥10× speedup over Python V1.
module GUHMM

# ── Agent modules (core — no cross-agent dependencies) ──
include("agents/household.jl")
include("agents/firm.jl")
include("agents/bank.jl")
include("agents/gsib_registry.jl")
include("data_loader.jl")
include("agents/banking_system.jl")

# ── Accounting (needed by DealerMod) ──
include("accounting/ledger.jl")

# ── Agent modules (depend on LedgerMod) ──
include("agents/dealer.jl")
include("agents/hedge_fund.jl")
include("agents/mmf.jl")
include("agents/real_estate.jl")
include("agents/central_bank.jl")
include("agents/government.jl")
include("agents/rest_of_world.jl")
include("agents/insurer.jl")
include("agents/pension.jl")
include("agents/fx_energy.jl")
include("agents/production_network.jl")

# ── Markets ──
include("markets/swap_market.jl")
include("markets/repo_market.jl")
include("markets/reflexivity.jl")

# ── Contagion (Sprint 40) ──
include("contagion/exposure_matrix.jl")
include("contagion/global_cycle.jl")
include("contagion/sudden_stop.jl")
include("contagion/channels.jl")

# ── Dynamics ──
include("dynamics/keen_ode.jl")
include("dynamics/financial_conditions.jl")
include("dynamics/shock_profiles.jl")

# ── Statistics ──
include("statistics/granger.jl")
include("statistics/validation_tests.jl")
include("statistics/benchmarks.jl")
include("statistics/pattern_matching.jl")
include("statistics/concentration.jl")

# ── Simulation ──
include("simulation.jl")
include("multi_country.jl")
include("monte_carlo.jl")

# ── Evidence system (Sprint 29) ──
include("evidence/serialization.jl")
include("evidence/database.jl")
include("evidence/validation.jl")
include("evidence/campaign.jl")

# ── Risk analytics (Sprint 34-35 — Zone 3 post-processing) ──
include("risk/options_pricer.jl")
include("risk/var_engine.jl")
include("risk/risk_parity.jl")
include("risk/black_litterman.jl")

# ── ML corpus export (Sprint 39 — Zone 3 post-processing) ──
include("ml/corpus_export.jl")

# ── Import submodules (import, NOT using, to avoid ambiguous re-exports) ──
import .HouseholdMod
import .FirmMod
import .BankMod
import .GSIBRegistryMod
import .DataLoaderMod
import .BankingSystemMod
import .DealerMod
import .HedgeFundMod
import .MMFMod
import .RealEstateMod
import .FXEnergyMod
import .ProductionNetworkMod
import .SwapMarketMod
import .GrangerMod
import .ValidationTestsMod
import .BenchmarksMod
import .PatternMatchingMod
import .CentralBankMod
import .GovernmentMod
import .RestOfWorldMod
import .InsurerMod
import .PensionMod
import .KeenODEMod
import .FinancialConditionsMod
import .ShockProfileMod
import .LedgerMod
import .RepoMarketMod
import .ReflexivityMod
import .SimulationMod
import .MultiCountryMod
import .MonteCarloMod
import .SerializationMod
import .EvidenceDBMod
import .ValidationMod
import .CampaignMod
import .OptionsPricerMod
import .VaREngineMod
import .RiskParityMod
import .BlackLittermanMod
import .CorpusExportMod
import .ExposureMatrixMod
import .GlobalCycleMod
import .SuddenStopMod
import .ContagionMod
import .ConcentrationMod

# ── Re-export types (these are unique to their modules, no ambiguity) ──
using .HouseholdMod: Household
using .FirmMod: Firm
using .BankMod: BankAgent
using .GSIBRegistryMod: GSIBRecord, get_gsib_registry, get_gsib_by_code,
                        get_gsibs_by_jurisdiction, gsib_count
using .DataLoaderMod: BankInitData, InitialConditions,
                     load_initial_conditions, validate_bank_data, bank_data_to_agent
using .BankingSystemMod: BankingSystem, sync_banking_deposits!,
                         allocate_equity_change!, allocate_new_lending,
                         allocate_bond_purchase, allocate_loan_repayment, allocate_qe!,
                         total_loans, total_sovereign_bonds, total_reserves,
                         total_deposits, total_equity, total_cb_borrowing, total_hqla,
                         system_cet1_ratio, system_max_new_lending,
                         system_financial_assets, system_financial_liabilities,
                         # Sprint 46 — Agent heterogeneity
                         strategic_allocate_new_lending, resolve_failed_banks!,
                         active_bank_count, is_bank_active, bank_cet1_ratios,
                         # Sprint 54 — Consolidation
                         AcquisitionEvent, select_acquirer, update_market_shares!

# Re-export Concentration metrics (Sprint 54)
using .ConcentrationMod: ConcentrationSnapshot,
                         hhi, cr_k, theil_entropy, theil_decomposition,
                         tbtf_subsidy_proxy, taxpayer_transfer,
                         concentration_snapshot

using .DealerMod: DealerState, DealerSystem, PRIMARY_DEALER_CODES,
                  dealer_swap_quote, dealer_bond_bid, update_dealer_inventory!,
                  dealer_pnl!, total_swap_notional, total_bond_inventory
using .HedgeFundMod: HedgeFundState, HedgeFundSystem, HFStrategy,
                     hf_mark_to_market!, hf_check_leverage!, hf_forced_selling!,
                     hf_reset_quarterly!,
                     total_hf_sovereign_bonds, total_hf_margin_loans, total_hf_nav
using .MMFMod: MMFState, MMFSystem, MMFType,
               mmf_compute_redemption_pressure!, mmf_execute_redemptions!,
               mmf_reset_quarterly!,
               total_mmf_sovereign_bonds, total_mmf_shares
using .RealEstateMod: RealEstateState, RealEstateSystem, HousingMarket, REITType,
                      re_reset_quarterly!, mreit_mark_to_market!, mreit_compute_nii!,
                      mreit_check_leverage!, mreit_forced_selling!,
                      update_house_prices!, compute_mortgage_origination,
                      process_mortgage_defaults!,
                      total_re_sovereign_bonds, total_re_mbs, total_re_nav
using .FXEnergyMod: FXMarket, EnergyMarket, FXEnergySystem,
                    fx_reset_quarterly!, update_energy_price!, compute_trade_balance!,
                    update_exchange_rate!, update_xccy_basis!, execute_capital_flows!
using .ProductionNetworkMod: ProductionNetwork, SectorState, N_SECTORS,
                             pn_reset_quarterly!, compute_sectoral_output!,
                             propagate_supply_shock!, propagate_supply_push!,
                             build_ghosh_matrix, compute_credit_allocation!,
                             apply_sector_shock!, recover_capacity!,
                             total_sectoral_output, sector_output_shares,
                             sector_gdp_share, sector_utilization
using .SwapMarketMod: SwapMarket, clear_swap_market!, add_yield_stress!
using .RepoMarketMod: RepoMarket, update_repo_rate!, repo_funding_cost
using .ReflexivityMod: ReflexivityModule, update_sentiment!, sentiment_index, chartist_weight
using .GrangerMod: GrangerResult, granger_causality_test

# Re-export Statistical tests (Sprint 37)
using .ValidationTestsMod: KSResult, WelchResult, DMResult,
                           ks_test, welch_t_test, cohens_d,
                           crps, crps_ensemble, dm_test

# Re-export Benchmark models (Sprint 37)
using .BenchmarksMod: BenchmarkForecast, BenchmarkComparison,
                      random_walk_forecast, ar1_forecast, mean_forecast,
                      compare_benchmarks, compute_auroc

# Re-export Pattern matching (Sprint 38)
using .PatternMatchingMod: DTWResult, PatternMatchResult,
                           state_vector, cosine_similarity, dtw_distance,
                           pre_crisis_library, historical_pattern_match,
                           noise_to_signal_ratio
using .CentralBankMod: CentralBank
using .GovernmentMod: Government
using .RestOfWorldMod: RestOfWorld
using .InsurerMod: InsuranceAgent
using .PensionMod: PensionAgent

# Re-export non-ambiguous agent functions
using .HouseholdMod: consumption, disposable_income
using .FirmMod: profit_rate, investment
using .BankMod: risk_weighted_assets, cet1_ratio, hqla, lcr, nsfr, max_new_lending
using .InsurerMod: own_funds, scr, solvency_ratio
using .PensionMod: funding_ratio
using .RestOfWorldMod: capital_flow

# Re-export Keen ODE (all unique names)
using .KeenODEMod: KeenParameters, keen_system!, solve_keen, keen_equilibria

# Re-export Financial Conditions (Sprint 43)
using .FinancialConditionsMod: CoupledKeenParameters, coupled_keen_system!,
       compute_r_eff, compute_credit_spread, compute_fire_sale_premium,
       compute_fci, compute_hf_stress, compute_mmf_stress,
       compute_lending_shortfall

# Re-export Shock Profiles (Sprint 44)
using .ShockProfileMod: ShockProfile, shock_magnitude_at_quarter,
       gfc_2008_profile, euro_2010_profile, taper_2013_profile,
       covid_2020_profile, energy_2022_profile

# Re-export Ledger (all unique names)
using .LedgerMod: Ledger, LedgerEntry, transfer!, create_loan!, repay_loan!,
                  issue_bond!, pay_interest!, verify_sfc!, entry_count

# Re-export Simulation (all unique names)
using .SimulationMod: GUHMMSimulation, SimulationConfig, SimulationResults,
                      run_simulation, step!, record_results!, init_simulation,
                      init_agents_from_data, init_simulation_from_data

# Re-export Multi-country (all unique names)
using .MultiCountryMod: CountryConfig, MultiCountrySimulation, MultiCountryResults,
                        run_multi_country, compute_hierarchy_tax_report, DEFAULT_COUNTRIES,
                        extract_country_state!, apply_contagion_effects!

# Re-export Monte Carlo (all unique names)
using .MonteCarloMod: Scenario, MonteCarloConfig, MonteCarloResults,
                      run_monte_carlo, DEFAULT_SCENARIOS, summarize_results,
                      # Sprint 36 — Trajectory Monte Carlo
                      TrajectoryConfig, TrajectoryResults, PercentileBand,
                      run_trajectory_monte_carlo, compute_percentile_bands,
                      # Sprint 37 — Compute info
                      compute_info,
                      # Sprint 38 — Forward projection
                      ForwardProjectionConfig, run_forward_projection

# Re-export Evidence system (Sprint 29)
using .SerializationMod: SRMMetadata, SimulationRunManifest,
                         serialize_config, serialize_results, build_srm,
                         compute_integrity_hash, export_srm_to_file, srm_to_json,
                         request_rfc3161_timestamp
using .EvidenceDBMod: write_srm_to_db!, list_runs, verify_db_integrity, db_available

# Re-export Validation exercises (Sprint 30)
using .ValidationMod: run_val_009, run_val_006, run_val_010,
                      detect_minsky_cycle, MinskyResult

# Re-export Campaign engine (Sprint 37)
using .CampaignMod: CrisisValidation, CrossValidationEntry, CampaignResults,
                    run_crisis_validation, run_cross_validation, run_leave_one_out,
                    run_expanding_window, compute_batting_average, aggregate_crps,
                    build_campaign_summary

# Re-export Risk analytics (Sprint 34)
using .OptionsPricerMod: OptionType, CALL, PUT, black_scholes, option_greeks,
                         implied_volatility
using .VaREngineMod: VaRResult, historical_var, parametric_var, expected_shortfall,
                     component_var, stress_var, portfolio_var_from_returns
using .RiskParityMod: RiskParityResult, risk_parity_weights, portfolio_risk,
                      risk_contributions
using .BlackLittermanMod: BlackLittermanResult, black_litterman_posterior,
                          implied_equilibrium_returns, he_litterman_omega

# Re-export ML corpus export (Sprint 39)
using .CorpusExportMod: CorpusConfig, CorpusEntry, build_corpus_entry, export_corpus_batch,
                        CORPUS_METRICS, detect_crisis_quarter

# Re-export Contagion engine (Sprint 40)
using .ExposureMatrixMod: ExposureMatrix, TradeMatrix, build_default_exposure_matrix,
                          build_default_trade_matrix, exposure, trade_share,
                          N_CONTAGION_COUNTRIES, CONTAGION_COUNTRY_CODES, C6_INDICES,
                          is_c6_country, country_index
using .GlobalCycleMod: GlobalCycleState, update_global_cycle!, global_risk_factor,
                       compute_pc1_variance
using .SuddenStopMod: SuddenStopState, check_sudden_stop!, is_in_sudden_stop,
                      sudden_stop_flow_multiplier, reset_sudden_stop!
using .ContagionMod: ContagionConfig, ContagionState, CountryState,
                     init_contagion, apply_financial_contagion!,
                     apply_trade_contagion!, apply_portfolio_contagion!,
                     apply_fx_contagion!, run_contagion_step!, contagion_summary

# ── Dispatch wrappers for functions exported by multiple agent modules ──
# These resolve the Julia 1.12 ambiguity by dispatching on concrete type.

net_worth(h::Household) = HouseholdMod.net_worth(h)
net_worth(f::Firm) = FirmMod.net_worth(f)
net_worth(b::BankAgent) = BankMod.net_worth(b)
net_worth(cb::CentralBank) = CentralBankMod.net_worth(cb)
net_worth(g::Government) = GovernmentMod.net_worth(g)
net_worth(r::RestOfWorld) = RestOfWorldMod.net_worth(r)
net_worth(ins::InsuranceAgent) = InsurerMod.net_worth(ins)
net_worth(pen::PensionAgent) = PensionMod.net_worth(pen)
net_worth(hf::HedgeFundState) = HedgeFundMod.net_worth(hf)
net_worth(mmf::MMFState) = MMFMod.net_worth(mmf)
net_worth(re::RealEstateState) = RealEstateMod.net_worth(re)

financial_assets(h::Household) = HouseholdMod.financial_assets(h)
financial_assets(f::Firm) = FirmMod.financial_assets(f)
financial_assets(b::BankAgent) = BankMod.financial_assets(b)
financial_assets(cb::CentralBank) = CentralBankMod.financial_assets(cb)
financial_assets(g::Government) = GovernmentMod.financial_assets(g)
financial_assets(r::RestOfWorld) = RestOfWorldMod.financial_assets(r)
financial_assets(ins::InsuranceAgent) = InsurerMod.financial_assets(ins)
financial_assets(pen::PensionAgent) = PensionMod.financial_assets(pen)
financial_assets(hf::HedgeFundState) = HedgeFundMod.financial_assets(hf)
financial_assets(mmf::MMFState) = MMFMod.financial_assets(mmf)
financial_assets(re::RealEstateState) = RealEstateMod.financial_assets(re)

financial_liabilities(h::Household) = HouseholdMod.financial_liabilities(h)
financial_liabilities(f::Firm) = FirmMod.financial_liabilities(f)
financial_liabilities(b::BankAgent) = BankMod.financial_liabilities(b)
financial_liabilities(cb::CentralBank) = CentralBankMod.financial_liabilities(cb)
financial_liabilities(g::Government) = GovernmentMod.financial_liabilities(g)
financial_liabilities(r::RestOfWorld) = RestOfWorldMod.financial_liabilities(r)
financial_liabilities(ins::InsuranceAgent) = InsurerMod.financial_liabilities(ins)
financial_liabilities(pen::PensionAgent) = PensionMod.financial_liabilities(pen)
financial_liabilities(hf::HedgeFundState) = HedgeFundMod.financial_liabilities(hf)
financial_liabilities(mmf::MMFState) = MMFMod.financial_liabilities(mmf)
financial_liabilities(re::RealEstateState) = RealEstateMod.financial_liabilities(re)

total_sovereign_demand(b::BankAgent) = BankMod.total_sovereign_demand(b)
total_sovereign_demand(ins::InsuranceAgent) = InsurerMod.total_sovereign_demand(ins)
total_sovereign_demand(pen::PensionAgent) = PensionMod.total_sovereign_demand(pen)
total_sovereign_demand(bs::BankingSystem) = BankingSystemMod.total_sovereign_bonds(bs)
total_sovereign_demand(hf::HedgeFundState) = HedgeFundMod.total_sovereign_demand(hf)
total_sovereign_demand(mmf::MMFState) = MMFMod.total_sovereign_demand(mmf)
total_sovereign_demand(re::RealEstateState) = RealEstateMod.total_sovereign_demand(re)

# BankingSystem dispatch wrappers
net_worth(bs::BankingSystem) = system_financial_assets(bs) - system_financial_liabilities(bs)
financial_assets(bs::BankingSystem) = system_financial_assets(bs)
financial_liabilities(bs::BankingSystem) = system_financial_liabilities(bs)

# Export all key types and functions
export
    # Agent types
    Household, Firm, BankAgent, CentralBank, Government,
    RestOfWorld, InsuranceAgent, PensionAgent,

    # Data loader (Sprint 53)
    BankInitData, InitialConditions,
    load_initial_conditions, validate_bank_data, bank_data_to_agent,

    # G-SIB Registry + Banking System (Sprint 23)
    GSIBRecord, get_gsib_registry, get_gsib_by_code,
    get_gsibs_by_jurisdiction, gsib_count,
    BankingSystem, system_cet1_ratio, system_max_new_lending,
    total_loans, total_sovereign_bonds, total_reserves,
    total_deposits, total_equity, total_cb_borrowing, total_hqla,
    system_financial_assets, system_financial_liabilities,
    allocate_new_lending,
    strategic_allocate_new_lending, resolve_failed_banks!,
    active_bank_count, is_bank_active, bank_cet1_ratios,
    # Sprint 54 — Consolidation
    AcquisitionEvent, select_acquirer, update_market_shares!,
    ConcentrationSnapshot,
    hhi, cr_k, theil_entropy, theil_decomposition,
    tbtf_subsidy_proxy, taxpayer_transfer,
    concentration_snapshot,

    # Dealer + SwapMarket + Granger (Sprint 24)
    DealerState, DealerSystem, PRIMARY_DEALER_CODES,
    dealer_swap_quote, dealer_bond_bid, total_swap_notional, total_bond_inventory,
    SwapMarket, clear_swap_market!, add_yield_stress!,
    RepoMarket, update_repo_rate!, repo_funding_cost,
    ReflexivityModule, update_sentiment!, sentiment_index, chartist_weight,
    GrangerResult, granger_causality_test,

    # HedgeFund + MMF (Sprint 25)
    HedgeFundState, HedgeFundSystem, HFStrategy,
    hf_mark_to_market!, hf_check_leverage!, hf_forced_selling!, hf_reset_quarterly!,
    total_hf_sovereign_bonds, total_hf_margin_loans, total_hf_nav,
    MMFState, MMFSystem, MMFType,
    mmf_compute_redemption_pressure!, mmf_execute_redemptions!, mmf_reset_quarterly!,
    total_mmf_sovereign_bonds, total_mmf_shares,

    # RealEstate (Sprint 26)
    RealEstateState, RealEstateSystem, HousingMarket, REITType,
    re_reset_quarterly!, mreit_mark_to_market!, mreit_compute_nii!,
    mreit_check_leverage!, mreit_forced_selling!,
    update_house_prices!, compute_mortgage_origination, process_mortgage_defaults!,
    total_re_sovereign_bonds, total_re_mbs, total_re_nav,

    # FXEnergy (Sprint 27)
    FXMarket, EnergyMarket, FXEnergySystem,
    fx_reset_quarterly!, update_energy_price!, compute_trade_balance!,
    update_exchange_rate!, update_xccy_basis!, execute_capital_flows!,

    # ProductionNetwork (Sprint 28) + Ghosh supply-push (Sprint 30)
    ProductionNetwork, SectorState, N_SECTORS,
    pn_reset_quarterly!, compute_sectoral_output!,
    propagate_supply_shock!, propagate_supply_push!,
    build_ghosh_matrix, compute_credit_allocation!,
    apply_sector_shock!, recover_capacity!,
    total_sectoral_output, sector_output_shares,
    sector_gdp_share, sector_utilization,

    # Agent functions (dispatch wrappers)
    net_worth, financial_assets, financial_liabilities,
    total_sovereign_demand,
    
    # Non-ambiguous agent functions
    consumption, disposable_income,
    profit_rate, investment,
    risk_weighted_assets, cet1_ratio, hqla, lcr, nsfr, max_new_lending,
    own_funds, scr, solvency_ratio,
    funding_ratio,
    capital_flow,
    
    # Keen ODE
    KeenParameters, keen_system!, solve_keen, keen_equilibria,

    # Financial Conditions (Sprint 43)
    CoupledKeenParameters, coupled_keen_system!,
    compute_r_eff, compute_credit_spread, compute_fire_sale_premium,
    compute_fci, compute_hf_stress, compute_mmf_stress,
    compute_lending_shortfall,

    # Shock Profiles (Sprint 44)
    ShockProfile, shock_magnitude_at_quarter,
    gfc_2008_profile, euro_2010_profile, taper_2013_profile,
    covid_2020_profile, energy_2022_profile,
    
    # Ledger
    Ledger, LedgerEntry, transfer!, create_loan!, repay_loan!,
    issue_bond!, pay_interest!, verify_sfc!, entry_count,
    
    # Simulation
    GUHMMSimulation, SimulationConfig, SimulationResults,
    run_simulation, step!, record_results!, init_simulation,
    init_agents_from_data, init_simulation_from_data,
    
    # Multi-country + contagion coupling (Sprint 45)
    CountryConfig, MultiCountrySimulation, MultiCountryResults,
    run_multi_country, compute_hierarchy_tax_report, DEFAULT_COUNTRIES,
    extract_country_state!, apply_contagion_effects!,
    
    # Monte Carlo
    Scenario, MonteCarloConfig, MonteCarloResults,
    run_monte_carlo, DEFAULT_SCENARIOS, summarize_results,
    # Sprint 36 — Trajectory Monte Carlo
    TrajectoryConfig, TrajectoryResults, PercentileBand,
    run_trajectory_monte_carlo, compute_percentile_bands,
    # Sprint 37 — Compute info
    compute_info,
    # Sprint 38 — Forward projection
    ForwardProjectionConfig, run_forward_projection,

    # Statistical tests (Sprint 37)
    KSResult, WelchResult, DMResult,
    ks_test, welch_t_test, cohens_d,
    crps, crps_ensemble, dm_test,

    # Benchmark models (Sprint 37)
    BenchmarkForecast, BenchmarkComparison,
    random_walk_forecast, ar1_forecast, mean_forecast,
    compare_benchmarks, compute_auroc,

    # Evidence system (Sprint 29) + RFC 3161 (Sprint 30)
    SRMMetadata, SimulationRunManifest,
    serialize_config, serialize_results, build_srm,
    compute_integrity_hash, export_srm_to_file, srm_to_json,
    request_rfc3161_timestamp,
    write_srm_to_db!, list_runs, verify_db_integrity, db_available,

    # Validation exercises (Sprint 30)
    run_val_009, run_val_006, run_val_010,
    detect_minsky_cycle, MinskyResult,

    # Campaign engine (Sprint 37)
    CrisisValidation, CrossValidationEntry, CampaignResults,
    run_crisis_validation, run_cross_validation, run_leave_one_out,
    run_expanding_window, compute_batting_average, aggregate_crps,
    build_campaign_summary,

    # Risk analytics (Sprint 34)
    OptionType, CALL, PUT, black_scholes, option_greeks, implied_volatility,
    VaRResult, historical_var, parametric_var, expected_shortfall,
    component_var, stress_var, portfolio_var_from_returns,
    RiskParityResult, risk_parity_weights, portfolio_risk, risk_contributions,

    # Black-Litterman optimizer (Sprint 35)
    BlackLittermanResult, black_litterman_posterior,
    implied_equilibrium_returns, he_litterman_omega,

    # Pattern matching (Sprint 38)
    DTWResult, PatternMatchResult,
    state_vector, cosine_similarity, dtw_distance,
    pre_crisis_library, historical_pattern_match,
    noise_to_signal_ratio,

    # ML corpus export (Sprint 39)
    CorpusConfig, CorpusEntry, build_corpus_entry, export_corpus_batch,
    CORPUS_METRICS, detect_crisis_quarter,

    # Contagion engine (Sprint 40)
    ExposureMatrix, TradeMatrix, build_default_exposure_matrix, build_default_trade_matrix,
    exposure, trade_share, N_CONTAGION_COUNTRIES, CONTAGION_COUNTRY_CODES,
    C6_INDICES, is_c6_country, country_index,
    GlobalCycleState, update_global_cycle!, global_risk_factor, compute_pc1_variance,
    SuddenStopState, check_sudden_stop!, is_in_sudden_stop,
    sudden_stop_flow_multiplier, reset_sudden_stop!,
    ContagionConfig, ContagionState, CountryState,
    init_contagion, apply_financial_contagion!,
    apply_trade_contagion!, apply_portfolio_contagion!,
    apply_fx_contagion!, run_contagion_step!, contagion_summary

end # module GUHMM
