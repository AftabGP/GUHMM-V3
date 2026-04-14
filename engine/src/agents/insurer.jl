# Insurance agent — Solvency II with 0% sovereign spread charge (THE privilege).
module InsurerMod

export InsuranceAgent, own_funds, scr, solvency_ratio, net_worth,
       financial_assets, financial_liabilities, total_sovereign_demand

"""
    InsuranceAgent

Solvency II insurer. Sovereign bonds receive 0% spread charge in SCR
(the insurance pillar of the sovereign privilege stack).
"""
mutable struct InsuranceAgent
    # Assets
    sovereign_bonds::Float64
    corporate_bonds::Float64
    equities::Float64
    # Liabilities
    technical_provisions::Float64
    # Regulatory parameters
    sovereign_spread_charge::Float64    # 0.0 baseline, 0.10 for CF-Insurance
    corporate_spread_charge::Float64
    equity_charge::Float64
end

function InsuranceAgent(;
    sovereign_bonds=200.0, corporate_bonds=100.0, equities=50.0,
    technical_provisions=200.0,
    sovereign_spread_charge=0.0, corporate_spread_charge=0.10, equity_charge=0.39,
)
    InsuranceAgent(sovereign_bonds, corporate_bonds, equities,
                   technical_provisions,
                   sovereign_spread_charge, corporate_spread_charge, equity_charge)
end

"""Own funds = total assets - technical provisions."""
own_funds(ins::InsuranceAgent)::Float64 =
    (ins.sovereign_bonds + ins.corporate_bonds + ins.equities) - ins.technical_provisions

"""SCR: capital charge on each asset class (sovereign at 0% = THE privilege)."""
scr(ins::InsuranceAgent)::Float64 =
    ins.sovereign_bonds * ins.sovereign_spread_charge +
    ins.corporate_bonds * ins.corporate_spread_charge +
    ins.equities * ins.equity_charge

"""Solvency ratio = own funds / SCR."""
solvency_ratio(ins::InsuranceAgent)::Float64 = own_funds(ins) / scr(ins)

financial_assets(ins::InsuranceAgent)::Float64 =
    ins.sovereign_bonds + ins.corporate_bonds + ins.equities

financial_liabilities(ins::InsuranceAgent)::Float64 = ins.technical_provisions

net_worth(ins::InsuranceAgent)::Float64 = financial_assets(ins) - financial_liabilities(ins)

total_sovereign_demand(ins::InsuranceAgent)::Float64 = ins.sovereign_bonds

end # module InsurerMod
