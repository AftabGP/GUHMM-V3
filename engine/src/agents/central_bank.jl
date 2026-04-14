# Central bank agent — Taylor rule + QE/QT + swap lines.
module CentralBankMod

export CentralBank, net_worth, financial_assets, financial_liabilities

"""
    CentralBank

Balance sheet: sovereign bonds + advances (assets) vs reserves issued (liabilities).
Policy: Taylor rule, QE bond purchases, C6 swap line provision.
"""
mutable struct CentralBank
    # Assets
    sovereign_bonds::Float64
    advances_to_banks::Float64
    # Liabilities
    reserves_issued::Float64
    # Policy
    policy_rate::Float64
    has_swap_lines::Bool
    # Taylor rule parameters
    inflation_target::Float64
    output_gap_weight::Float64
    inflation_weight::Float64
    neutral_rate::Float64
end

function CentralBank(;
    sovereign_bonds=300.0, advances_to_banks=50.0,
    reserves_issued=350.0,
    policy_rate=0.035, has_swap_lines=true,
    inflation_target=0.02, output_gap_weight=0.5,
    inflation_weight=0.5, neutral_rate=0.02,
)
    CentralBank(sovereign_bonds, advances_to_banks, reserves_issued,
                policy_rate, has_swap_lines,
                inflation_target, output_gap_weight, inflation_weight, neutral_rate)
end

financial_assets(cb::CentralBank)::Float64 = cb.sovereign_bonds + cb.advances_to_banks

financial_liabilities(cb::CentralBank)::Float64 = cb.reserves_issued

net_worth(cb::CentralBank)::Float64 = financial_assets(cb) - financial_liabilities(cb)

end # module CentralBankMod
