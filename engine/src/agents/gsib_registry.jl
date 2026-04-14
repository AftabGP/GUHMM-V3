# G-SIB Registry — 29 Global Systemically Important Banks.
# Static data mirroring the ontology (PostgreSQL) for test independence.
# Source: FSB 2023 G-SIB list, market shares from total asset data.
module GSIBRegistryMod

export GSIBRecord, get_gsib_registry, get_gsib_by_code,
       get_gsibs_by_jurisdiction, gsib_count

"""
    GSIBRecord

Static configuration for a single G-SIB institution.
Regulatory parameters sourced from: CRR Art. 114 (risk weights),
FSB G-SIB framework (bucket surcharges), Basel III (CET1 minimum).
"""
struct GSIBRecord
    name::String
    code::Symbol
    jurisdiction::Symbol      # :US, :GB, :EU, :JP, :CA, :CH, :EM
    gsib_bucket::Int          # 1-4 (FSB systemic importance)
    gsib_surcharge::Float64   # bucket-derived: 1→0.01, 2→0.015, 3→0.02, 4→0.025
    cet1_min::Float64         # 4.5% base (jurisdiction adjustments possible)
    rw_corporate::Float64     # standardised approach risk weight
    sovereign_risk_weight::Float64  # 0.0 for C6 domestic (THE privilege)
    market_share::Float64     # approximate global total-asset share
end

# Bucket → additional CET1 requirement (FSB framework)
const BUCKET_SURCHARGES = Dict{Int,Float64}(
    1 => 0.010,
    2 => 0.015,
    3 => 0.020,
    4 => 0.025,
    5 => 0.035,  # unused in current G-SIB list
)

# ── The 29 G-SIBs ──

const _GSIB_DATA = GSIBRecord[
    # ── United States (8 banks) ──
    GSIBRecord("JPMorgan Chase",             :JPM,          :US, 4, 0.025, 0.045, 0.65, 0.0, 0.080),
    GSIBRecord("Bank of America",            :BAC,          :US, 3, 0.020, 0.045, 0.65, 0.0, 0.052),
    GSIBRecord("Citigroup",                  :CITI,         :US, 3, 0.020, 0.045, 0.65, 0.0, 0.048),
    GSIBRecord("Wells Fargo",                :WFC,          :US, 2, 0.015, 0.045, 0.65, 0.0, 0.042),
    GSIBRecord("Goldman Sachs",              :GS,           :US, 2, 0.015, 0.045, 0.65, 0.0, 0.032),
    GSIBRecord("Morgan Stanley",             :MS,           :US, 2, 0.015, 0.045, 0.65, 0.0, 0.028),
    GSIBRecord("BNY Mellon",                 :BNYM,         :US, 1, 0.010, 0.045, 0.65, 0.0, 0.015),
    GSIBRecord("State Street",               :STATE_STREET, :US, 1, 0.010, 0.045, 0.65, 0.0, 0.012),

    # ── United Kingdom (3 banks) ──
    GSIBRecord("HSBC",                       :HSBC,         :GB, 2, 0.015, 0.045, 0.65, 0.0, 0.045),
    GSIBRecord("Barclays",                   :BARCLAYS,     :GB, 2, 0.015, 0.045, 0.65, 0.0, 0.030),
    GSIBRecord("Standard Chartered",         :STAN,         :GB, 2, 0.015, 0.045, 0.65, 0.0, 0.015),

    # ── European Union (8 banks) ──
    GSIBRecord("BNP Paribas",                :BNP,          :EU, 2, 0.015, 0.045, 0.65, 0.0, 0.042),
    GSIBRecord("Deutsche Bank",              :DB,           :EU, 2, 0.015, 0.045, 0.65, 0.0, 0.028),
    GSIBRecord("Société Générale",           :SOCGEN,       :EU, 2, 0.015, 0.045, 0.65, 0.0, 0.025),
    GSIBRecord("Crédit Agricole Group",      :CA_GROUP,     :EU, 1, 0.010, 0.045, 0.65, 0.0, 0.032),
    GSIBRecord("Banco Santander",            :SANTANDER,    :EU, 1, 0.010, 0.045, 0.65, 0.0, 0.025),
    GSIBRecord("Groupe BPCE",                :BPCE,         :EU, 1, 0.010, 0.045, 0.65, 0.0, 0.020),
    GSIBRecord("UniCredit",                  :UNICREDIT,    :EU, 1, 0.010, 0.045, 0.65, 0.0, 0.018),
    GSIBRecord("ING Group",                  :ING,          :EU, 1, 0.010, 0.045, 0.65, 0.0, 0.016),

    # ── Japan (3 banks) ──
    GSIBRecord("Mitsubishi UFJ",             :MUFG,         :JP, 1, 0.010, 0.045, 0.65, 0.0, 0.038),
    GSIBRecord("Mizuho Financial",           :MIZUHO,       :JP, 1, 0.010, 0.045, 0.65, 0.0, 0.028),
    GSIBRecord("Sumitomo Mitsui",            :SMFG,         :JP, 1, 0.010, 0.045, 0.65, 0.0, 0.025),

    # ── Canada (2 banks) ──
    GSIBRecord("Royal Bank of Canada",       :RBC,          :CA, 1, 0.010, 0.045, 0.65, 0.0, 0.018),
    GSIBRecord("Toronto-Dominion Bank",      :TD,           :CA, 1, 0.010, 0.045, 0.65, 0.0, 0.016),

    # ── Switzerland (1 bank) ──
    GSIBRecord("UBS Group",                  :UBS,          :CH, 1, 0.010, 0.045, 0.65, 0.0, 0.022),

    # ── Emerging Markets — CN proxies (4 banks) ──
    GSIBRecord("Industrial & Commercial Bank of China", :ICBC, :EM, 1, 0.010, 0.045, 0.75, 0.0, 0.042),
    GSIBRecord("China Construction Bank",    :CCB,          :EM, 1, 0.010, 0.045, 0.75, 0.0, 0.040),
    GSIBRecord("Bank of China",              :BOC_BANK,     :EM, 1, 0.010, 0.045, 0.75, 0.0, 0.038),
    GSIBRecord("Agricultural Bank of China", :ABC,          :EM, 1, 0.010, 0.045, 0.75, 0.0, 0.035),
]

# Normalize market shares to sum to exactly 1.0
const _TOTAL_SHARE = sum(r.market_share for r in _GSIB_DATA)
const GSIB_REGISTRY = [
    GSIBRecord(r.name, r.code, r.jurisdiction, r.gsib_bucket,
               r.gsib_surcharge, r.cet1_min, r.rw_corporate,
               r.sovereign_risk_weight, r.market_share / _TOTAL_SHARE)
    for r in _GSIB_DATA
]

"""Return the full 29-bank G-SIB registry with normalized market shares."""
get_gsib_registry()::Vector{GSIBRecord} = GSIB_REGISTRY

"""Look up a single G-SIB by code symbol (e.g., :JPM, :DB, :RBC)."""
function get_gsib_by_code(code::Symbol)::GSIBRecord
    idx = findfirst(r -> r.code == code, GSIB_REGISTRY)
    idx === nothing && throw(ArgumentError("Unknown G-SIB code: $code"))
    return GSIB_REGISTRY[idx]
end

"""Return all G-SIBs for a given jurisdiction (e.g., :US → 8 banks)."""
get_gsibs_by_jurisdiction(jurisdiction::Symbol)::Vector{GSIBRecord} =
    filter(r -> r.jurisdiction == jurisdiction, GSIB_REGISTRY)

"""Total number of G-SIBs in the registry."""
gsib_count()::Int = length(GSIB_REGISTRY)

end # module GSIBRegistryMod
