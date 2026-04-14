# FXEnergySystem — Exchange rate dynamics + energy pricing.
# Single-country FX: domestic currency vs USD with UIP, PPP mean-reversion,
# cross-currency basis, and trade balance channel.
#
# Exchange rate: Dornbusch (1976) overshooting + Fama (1984) forward premium puzzle
# (β < 0: high interest rates predict DEPRECIATION). PPP mean-reversion per
# Rogoff (1996): half-life 3-5 years (γ ≈ 0.04 quarterly).
#
# Cross-currency basis: Du, Tepper & Verdelhan (2018) CIP deviations.
# C6 swap lines compress basis (Bahaj & Reis 2022).
#
# Energy: Hamilton (2009) mean-reverting oil prices. Trade balance channel:
# energy imports (USD-denominated) → trade deficit → depreciation.
# Corden & Neary (1982) Dutch disease in reverse for energy importers.
#
# Capital flows: activates RestOfWorld.capital_flow() (dormant since Sprint 22).
# ON-SFC: sovereign bond transfers between RoW and banking system.
module FXEnergyMod

export FXMarket, EnergyMarket, FXEnergySystem,
       fx_reset_quarterly!, update_energy_price!, compute_trade_balance!,
       update_exchange_rate!, update_xccy_basis!, execute_capital_flows!

using Random
using ..BankingSystemMod
using ..RestOfWorldMod
using ..LedgerMod

# ── Structs ──

"""
    FXMarket

Exchange rate state for a single domestic currency vs USD.
Dornbusch (1976) overshooting with Fama (1984) β < 0 and Rogoff (1996) PPP
mean-reversion. Cross-currency basis from Du, Tepper & Verdelhan (2018).
"""
mutable struct FXMarket
    # Exchange rate (domestic currency per USD; higher = weaker domestic)
    exchange_rate::Float64
    exchange_rate_history::Vector{Float64}
    ppp_fundamental::Float64             # PPP equilibrium rate
    # Risk & basis
    risk_premium::Float64                # time-varying (hierarchy-driven)
    xccy_basis::Float64                  # CIP deviation (negative = dollar funding pressure)
    # Country classification
    is_c6::Bool                          # permanent swap line access
    # Parameters
    beta_uip::Float64                    # -0.5 (Fama 1984: forward premium puzzle)
    gamma_ppp::Float64                   # 0.04 (Rogoff 1996: 3-5yr half-life)
    phi_tb::Float64                      # 0.3 (Marshall-Lerner trade balance elasticity)
    basis_base::Float64                  # -0.001 (C6: -10bps) or -0.005 (EM: -50bps)
    foreign_rate::Float64                # foreign (USD) policy rate
end

"""
    EnergyMarket

Global energy price dynamics following Hamilton (2009) mean-reversion.
Trade balance channel links energy prices to FX via Corden & Neary (1982).
"""
mutable struct EnergyMarket
    # Energy price (index, base = 100, mean-reverting)
    energy_price::Float64
    energy_price_history::Vector{Float64}
    # Parameters (Hamilton 2009)
    theta::Float64                       # mean-reversion speed (0.05 quarterly)
    sigma::Float64                       # volatility (0.10 quarterly ≈ 20% annualized)
    # Trade balance
    energy_import_share::Float64         # fraction of GDP spent on energy imports (0.05)
    export_share::Float64                # non-energy exports as fraction of GDP (0.08)
    trade_balance::Float64               # net exports (flow, computed each quarter)
end

"""
    FXEnergySystem

Composite system coupling FX market and energy pricing through trade balance.
Follows composition pattern from RealEstateSystem (Sprint 26).
"""
mutable struct FXEnergySystem
    fx::FXMarket
    energy::EnergyMarket
    quarterly_capital_flow::Float64      # net capital inflow (+) / outflow (-)
    quarterly_fx_intervention::Float64   # CB FX intervention amount
end

# ── Constructors ──

"""
    FXEnergySystem(cb; rng)

Construct FXEnergySystem from CentralBank (uses has_swap_lines for C6/EM).
C6 countries: tight basis (-10bps), swap line stabilization.
EM countries: wide basis (-50bps), no swap line access.
"""
function FXEnergySystem(cb; rng::AbstractRNG=MersenneTwister(42))
    is_c6 = cb.has_swap_lines
    basis_base = is_c6 ? -0.001 : -0.005  # -10bps C6, -50bps EM

    fx = FXMarket(
        1.0,                            # exchange_rate (parity at init)
        Float64[1.0],                   # history
        1.0,                            # ppp_fundamental
        0.0,                            # risk_premium (evolves endogenously)
        basis_base,                     # xccy_basis (initial = structural)
        is_c6,                          # is_c6
        -0.5,                           # beta_uip (Fama 1984)
        0.04,                           # gamma_ppp (Rogoff 1996: quarterly)
        0.3,                            # phi_tb (Marshall-Lerner)
        basis_base,                     # basis_base
        0.03,                           # foreign_rate (USD rate)
    )

    energy = EnergyMarket(
        100.0,                          # energy_price (index base)
        Float64[100.0],                 # history
        0.05,                           # theta (Hamilton 2009 mean-reversion)
        0.10,                           # sigma (quarterly vol)
        0.05,                           # energy_import_share (5% GDP, Eurostat)
        0.08,                           # export_share (8% GDP)
        0.0,                            # trade_balance (computed)
    )

    FXEnergySystem(fx, energy, 0.0, 0.0)
end

"""Construct an empty FXEnergySystem (for enable_fx=false)."""
function FXEnergySystem()
    fx = FXMarket(
        1.0, Float64[1.0], 1.0,
        0.0, 0.0, true,
        -0.5, 0.04, 0.3, -0.001, 0.03,
    )
    energy = EnergyMarket(
        100.0, Float64[100.0],
        0.05, 0.10, 0.05, 0.08, 0.0,
    )
    FXEnergySystem(fx, energy, 0.0, 0.0)
end

# ── Energy Price Dynamics ──

"""
    update_energy_price!(fxe, energy_shock_quarter, energy_shock_magnitude, step, rng)

Update energy price via Hamilton (2009) mean-reversion:
    p_e = p_e_prev + θ * (100 - p_e_prev) + σ * ε + shock

Energy price is OFF-SFC (price index, not balance sheet item).
Exogenous shock for crisis testing (e.g., 2022 Russian gas supply cut).
"""
function update_energy_price!(fxe::FXEnergySystem,
                               energy_shock_quarter::Int,
                               energy_shock_magnitude::Float64,
                               step::Int, rng::AbstractRNG)
    e = fxe.energy
    # Mean-reversion (Hamilton 2009)
    dp = e.theta * (100.0 - e.energy_price) + e.sigma * randn(rng) * 10.0

    # Exogenous shock (multiplicative)
    if energy_shock_quarter > 0 && step == energy_shock_quarter
        # Shock: price jumps by magnitude factor (e.g., 2.0 = doubles)
        shock = e.energy_price * (energy_shock_magnitude - 1.0)
        dp += shock
    end

    e.energy_price = clamp(e.energy_price + dp, 10.0, 500.0)
    push!(e.energy_price_history, e.energy_price)
    return nothing
end

# ── Trade Balance ──

"""
    compute_trade_balance!(fxe, gdp_level)

Compute net trade balance. Energy imports are USD-denominated, so a weaker
domestic currency (higher exchange_rate) increases the import bill.
Non-energy exports benefit from depreciation (cheaper domestic goods).

    TB = export_share * GDP / e - energy_import_share * GDP * (p_e / 100) * e

This creates the petrodollar channel: energy price up → imports up → TB down → depreciation.
Corden & Neary (1982): reverse Dutch disease for energy importers.
"""
function compute_trade_balance!(fxe::FXEnergySystem, gdp_level::Float64)
    fx = fxe.fx
    e = fxe.energy
    er = fx.exchange_rate

    # Non-energy exports (benefit from depreciation — Marshall-Lerner)
    exports = e.export_share * gdp_level / max(er, 0.1)

    # Energy imports (USD-denominated, cost rises with weaker currency)
    imports = e.energy_import_share * gdp_level * (e.energy_price / 100.0) * er

    e.trade_balance = exports - imports
    return nothing
end

# ── Exchange Rate Dynamics ──

"""
    update_exchange_rate!(fxe, policy_rate, yield_stress_premium, rng)

Update exchange rate via Dornbusch (1976) + Fama (1984) + Rogoff (1996):

    Δe = β * (r_dom - r_for - risk_prem) + γ * (e_ppp - e) + φ * TB/GDP + noise

Key heterodox feature: β = -0.5 (negative). Higher domestic rates predict
DEPRECIATION, not appreciation. This is the Fama (1984) forward premium puzzle,
confirmed by Engel (2016) across 40 years of data. In the post-Keynesian
framework (Harvey 2009), this reflects capital flow responses to risk-off
episodes, not rational UIP.
"""
function update_exchange_rate!(fxe::FXEnergySystem, policy_rate::Float64,
                                yield_stress_premium::Float64, rng::AbstractRNG)
    fx = fxe.fx
    e = fxe.energy

    # Update risk premium: structural hierarchy + yield stress
    fx.risk_premium = (fx.is_c6 ? 0.0 : 0.02) + yield_stress_premium * 0.5

    # UIP component (Fama 1984: β < 0)
    rate_diff = policy_rate - fx.foreign_rate - fx.risk_premium
    uip_term = fx.beta_uip * rate_diff

    # PPP mean-reversion (Rogoff 1996)
    ppp_term = fx.gamma_ppp * (fx.ppp_fundamental - fx.exchange_rate)

    # Trade balance channel (Marshall-Lerner)
    # Normalize by scale to get a percentage effect
    tb_term = fx.phi_tb * e.trade_balance / max(abs(e.trade_balance) + 100.0, 1.0)

    # Noise (FX vol ~3% quarterly for EUR/USD)
    noise = 0.03 * randn(rng)

    # Exchange rate change
    delta_e = uip_term + ppp_term + tb_term + noise
    delta_e = clamp(delta_e, -0.10, 0.10)  # max ±10% quarterly move

    fx.exchange_rate = clamp(fx.exchange_rate + delta_e, 0.5, 2.0)
    push!(fx.exchange_rate_history, fx.exchange_rate)

    return nothing
end

# ── Cross-Currency Basis ──

"""
    update_xccy_basis!(fxe, yield_stress_premium, rng)

Update cross-currency basis following Du, Tepper & Verdelhan (2018).
CIP deviations are structural: -10bps for G10/C6, -50bps for EM.
Stress widens basis for all, but C6 swap lines compress excess
(Bahaj & Reis 2022: swap lines halve excess widening).
"""
function update_xccy_basis!(fxe::FXEnergySystem, yield_stress_premium::Float64,
                             rng::AbstractRNG)
    fx = fxe.fx

    # Base structural level
    basis = fx.basis_base

    # Stress widening (50x multiplier: 1% yield stress → 50bps basis widening)
    stress_widening = -50.0 * yield_stress_premium  # negative = wider

    # Swap line stabilization (C6 only): halves excess widening (Bahaj & Reis 2022)
    if fx.is_c6 && stress_widening < 0.0
        stress_widening *= 0.5
    end

    basis += stress_widening / 10000.0  # convert bps to decimal

    # Small noise
    basis += 0.0002 * randn(rng)

    # Clamp basis (never positive for dollar funding; floor at -200bps)
    fx.xccy_basis = clamp(basis, -0.02, 0.001)

    return nothing
end

# ── Capital Flows ──

"""
    execute_capital_flows!(fxe, row, bs, ledger, policy_rate, bond_yield, step)

Execute capital flows based on interest rate differential and risk premium.
This ACTIVATES RestOfWorld.capital_flow() which has been dormant since Sprint 22.

ON-SFC: sovereign bond transfers between RoW and banking system.
Positive flow = inflow (RoW buys domestic bonds, banks sell).
Negative flow = outflow (RoW sells domestic bonds, banks absorb).
Net sovereign bond total unchanged — SFC identity 3 preserved.
"""
function execute_capital_flows!(fxe::FXEnergySystem, row::RestOfWorldMod.RestOfWorld,
                                 bs::BankingSystemMod.BankingSystem,
                                 ledger::LedgerMod.Ledger,
                                 policy_rate::Float64, bond_yield::Float64,
                                 step::Int)
    fx = fxe.fx

    # Capital flow from rate differential + risk premium
    # Uses the existing RestOfWorld.capital_flow formula
    effective_rate = max(bond_yield, policy_rate)
    row.risk_premium = fx.risk_premium + abs(fx.xccy_basis) * 10.0
    flow = RestOfWorldMod.capital_flow(row, effective_rate)

    # Scale: flow represents bond demand change (quarterly)
    dt = 0.25
    bond_delta = flow * dt * 0.01  # scale to bond market size

    # Clamp: RoW can't sell more bonds than it holds, banks can't sell below 10.0
    if bond_delta < 0.0
        # Outflow: RoW sells bonds
        bond_delta = max(bond_delta, -(row.sovereign_bonds_held - 1.0))
    else
        # Inflow: RoW buys bonds from banks
        bank_sov = BankingSystemMod.total_sovereign_bonds(bs)
        bond_delta = min(bond_delta, bank_sov - 10.0)
    end
    bond_delta = clamp(bond_delta, -5.0, 5.0)  # max ±5 per quarter

    if abs(bond_delta) > 0.01
        # ON-SFC transfer: RoW ↔ banking system
        row.sovereign_bonds_held += bond_delta

        # Distribute bank-side symmetrically
        if bond_delta > 0.0
            # RoW buying → banks selling (allocate proportionally)
            alloc = BankingSystemMod.allocate_bond_purchase(bs, bond_delta)
            for (i, bank) in enumerate(bs.banks)
                bank.sovereign_bonds -= alloc[i]
            end
        else
            # RoW selling → banks buying (allocate proportionally)
            alloc = BankingSystemMod.allocate_bond_purchase(bs, -bond_delta)
            for (i, bank) in enumerate(bs.banks)
                bank.sovereign_bonds += alloc[i]
            end
        end

        push!(ledger.entries, LedgerMod.LedgerEntry(
            :rest_of_world, :sovereign_bonds, :banking_system, :sovereign_bonds,
            abs(bond_delta), step, :capital_flow
        ))
    end

    fxe.quarterly_capital_flow = bond_delta
    return nothing
end

# ── Quarterly Reset ──

"""Reset quarterly flow state."""
function fx_reset_quarterly!(fxe::FXEnergySystem)
    fxe.quarterly_capital_flow = 0.0
    fxe.quarterly_fx_intervention = 0.0
    fxe.energy.trade_balance = 0.0
    return nothing
end

end # module FXEnergyMod
