# Rest of world agent — capital flows driven by interest rate differentials.
module RestOfWorldMod

export RestOfWorld, capital_flow, net_worth, financial_assets, financial_liabilities

"""
    RestOfWorld

Balance sheet: foreign reserves + sovereign bonds held (assets).
Capital flow = sensitivity * (domestic_rate - foreign_rate + risk_premium).
"""
mutable struct RestOfWorld
    # Assets
    foreign_reserves::Float64
    sovereign_bonds_held::Float64
    # Liabilities
    external_debt::Float64
    # Parameters
    foreign_rate::Float64
    flow_sensitivity::Float64
    risk_premium::Float64
end

function RestOfWorld(;
    foreign_reserves=100.0, sovereign_bonds_held=50.0,
    external_debt=0.0,
    foreign_rate=0.03, flow_sensitivity=100.0, risk_premium=0.0,
)
    RestOfWorld(foreign_reserves, sovereign_bonds_held, external_debt,
                foreign_rate, flow_sensitivity, risk_premium)
end

"""Capital flow: positive = inflow (domestic rate attractive)."""
capital_flow(r::RestOfWorld, domestic_rate::Float64)::Float64 =
    r.flow_sensitivity * (domestic_rate - r.foreign_rate + r.risk_premium)

financial_assets(r::RestOfWorld)::Float64 = r.foreign_reserves + r.sovereign_bonds_held

financial_liabilities(r::RestOfWorld)::Float64 = r.external_debt

net_worth(r::RestOfWorld)::Float64 = financial_assets(r) - financial_liabilities(r)

end # module RestOfWorldMod
