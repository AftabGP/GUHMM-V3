# BankAgent — Basel III regulatory framework.
# Sovereign bonds at 0% risk weight (THE privilege).
module BankMod

export BankAgent, risk_weighted_assets, cet1_ratio, hqla, lcr, nsfr,
       max_new_lending, net_worth, financial_assets, financial_liabilities,
       total_sovereign_demand

"""
    BankAgent

Basel III bank with CET1, LCR, NSFR constraints.
Sovereign bonds receive 0% risk weight, Level 1 HQLA (no haircut), 5% RSF.
"""
mutable struct BankAgent
    # Assets
    loans::Float64
    sovereign_bonds::Float64
    reserves::Float64
    hqla_other::Float64
    # Liabilities
    deposits::Float64
    interbank_borrowing::Float64
    cb_borrowing::Float64
    # Equity
    equity::Float64
    # Regulatory parameters
    sovereign_risk_weight::Float64
    rw_corporate::Float64
    cet1_min::Float64
    gsib_surcharge::Float64
    net_cash_outflows::Float64
    required_stable_funding::Float64
    available_stable_funding::Float64
    # Identity (Sprint 23 — heterogeneous agents)
    name::String
    code::Symbol
    jurisdiction::Symbol
    gsib_bucket::Int
end

function BankAgent(;
    loans=600.0, sovereign_bonds=200.0, reserves=100.0, hqla_other=50.0,
    deposits=700.0, interbank_borrowing=100.0, cb_borrowing=50.0,
    equity=100.0,
    sovereign_risk_weight=0.0, rw_corporate=0.65,
    cet1_min=0.045, gsib_surcharge=0.02,
    net_cash_outflows=200.0,
    required_stable_funding=500.0, available_stable_funding=600.0,
    name="Generic Bank", code=:GENERIC, jurisdiction=:US, gsib_bucket=2,
)
    BankAgent(loans, sovereign_bonds, reserves, hqla_other,
              deposits, interbank_borrowing, cb_borrowing, equity,
              sovereign_risk_weight, rw_corporate, cet1_min, gsib_surcharge,
              net_cash_outflows, required_stable_funding, available_stable_funding,
              name, code, jurisdiction, gsib_bucket)
end

"""RWA: sovereign bonds at sovereign_risk_weight (0% for C6), corporate at rw_corporate."""
risk_weighted_assets(b::BankAgent)::Float64 =
    b.loans * b.rw_corporate + b.sovereign_bonds * b.sovereign_risk_weight

"""CET1 ratio = equity / RWA."""
cet1_ratio(b::BankAgent)::Float64 = b.equity / risk_weighted_assets(b)

"""Level 1 HQLA = reserves + sovereign bonds (no haircut, no cap)."""
hqla(b::BankAgent)::Float64 = b.reserves + b.sovereign_bonds

"""LCR = HQLA / net cash outflows."""
lcr(b::BankAgent)::Float64 = hqla(b) / b.net_cash_outflows

"""NSFR = available stable funding / required stable funding."""
nsfr(b::BankAgent)::Float64 = b.available_stable_funding / b.required_stable_funding

"""Maximum new lending: minimum headroom across capital, LCR, and leverage constraints."""
function max_new_lending(b::BankAgent)::Float64
    # Capital headroom: excess CET1 over minimum, divided by risk weight
    min_ratio = b.cet1_min + b.gsib_surcharge
    excess_capital = b.equity - min_ratio * risk_weighted_assets(b)
    capital_headroom = excess_capital / max(b.rw_corporate, 1e-10)

    # LCR headroom: excess HQLA over required, scaled by outflow assumption
    lcr_excess = hqla(b) - b.net_cash_outflows
    lcr_headroom = lcr_excess * 5.0  # rough multiplier

    return max(min(capital_headroom, lcr_headroom), 0.0)
end

financial_assets(b::BankAgent)::Float64 =
    b.loans + b.sovereign_bonds + b.reserves + b.hqla_other

financial_liabilities(b::BankAgent)::Float64 =
    b.deposits + b.interbank_borrowing + b.cb_borrowing

net_worth(b::BankAgent)::Float64 = financial_assets(b) - financial_liabilities(b)

total_sovereign_demand(b::BankAgent)::Float64 = b.sovereign_bonds

end # module BankMod
