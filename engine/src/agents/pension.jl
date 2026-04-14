# Pension agent — LDI duration matching drives structural sovereign demand.
module PensionMod

export PensionAgent, funding_ratio, net_worth,
       financial_assets, financial_liabilities, total_sovereign_demand

"""
    PensionAgent

LDI pension fund. Long-duration pension obligations require matching
long-duration sovereign bonds — the pension pillar of the privilege stack.
"""
mutable struct PensionAgent
    # Assets
    sovereign_bonds::Float64
    equities::Float64
    cash_collateral::Float64
    # Liabilities
    pension_obligations::Float64
    # Parameters
    haircut::Float64   # 0.0 baseline, 0.25 for CF-Pension
end

function PensionAgent(;
    sovereign_bonds=200.0, equities=100.0, cash_collateral=20.0,
    pension_obligations=280.0,
    haircut=0.0,
)
    PensionAgent(sovereign_bonds, equities, cash_collateral,
                 pension_obligations, haircut)
end

financial_assets(pen::PensionAgent)::Float64 =
    pen.sovereign_bonds + pen.equities + pen.cash_collateral

financial_liabilities(pen::PensionAgent)::Float64 = pen.pension_obligations

net_worth(pen::PensionAgent)::Float64 = financial_assets(pen) - financial_liabilities(pen)

"""Funding ratio = assets / liabilities."""
funding_ratio(pen::PensionAgent)::Float64 =
    financial_assets(pen) / pen.pension_obligations

total_sovereign_demand(pen::PensionAgent)::Float64 = pen.sovereign_bonds

end # module PensionMod
