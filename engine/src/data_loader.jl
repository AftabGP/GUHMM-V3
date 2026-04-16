"""
    DataLoaderMod

Data loader — reads initial conditions JSON produced by the Python orchestrator
(src/guhmm/fetchers/initial_conditions.py) and converts to Julia types for
simulation engine consumption. Sprint 53: Real Initial Conditions.

SFC invariant: Every BankInitData record satisfies Assets = Liabilities + Equity
by construction — the Python side enforces this via verify_sfc() and force-adjusts
equity if needed. validate_bank_data() re-checks within 0.1% tolerance on the
Julia side as a parsing integrity gate.

Design decisions (approved Sprint 53 plan):
  D1: Extends BankingSystem via new constructor method (Julia multiple dispatch)
      — see agents/banking_system.jl BankingSystem(bank_data::Vector{BankInitData})
  D2: All amounts in USD millions — Python handles FX conversion before JSON output
  D3: hqla_other = asset-side residual, interbank_borrowing = liability-side residual
      — residuals chosen for low model impact (BCBS d128 Level 1 HQLA, no haircut)

References:
  - Adrian & Shin (2010): heterogeneous bank balance sheets drive procyclicality
  - Cont & Schaanning (2017): initial conditions matter for fire sale dynamics
  - BCBS d128 (2013): Basel III LCR, HQLA classification
  - BCBS d283 (2014): Basel III NSFR, required/available stable funding factors
  - BCBS d424 (2017): Basel III finalisation, standardised approach risk weights
"""
module DataLoaderMod

export BankInitData, load_initial_conditions, InitialConditions,
       validate_bank_data, bank_data_to_agent

using JSON3
using ..BankMod
using ..GSIBRegistryMod

"""
    BankInitData

Parsed initial condition data for one bank from the Python orchestrator JSON.
All monetary values in USD millions (D2: Python handles FX conversion).
Regulatory parameters preserved from GSIBRecord (agents/gsib_registry.jl).

Balance sheet fields satisfy SFC identity by construction:
  loans + sovereign_bonds + reserves + hqla_other
  = deposits + interbank_borrowing + cb_borrowing + equity

Fields:
  code            — GSIBRecord code (e.g., :JPM, :DB), matches gsib_registry.jl
  name            — Full institution name
  jurisdiction    — :US, :GB, :EU, :CH, :JP, :CA, :CN (ISO 3166-1 alpha-2)
  gsib_bucket     — FSB bucket 1-5, determines surcharge (BCBS d445)
  gsib_surcharge  — G-SIB capital surcharge (1.0-3.5%, from BUCKET_SURCHARGES)
  cet1_min        — Minimum CET1 ratio (4.5% per BCBS d424 para. 128)
  rw_corporate    — Corporate loan risk weight under SA (0.65 default, BCBS d424)
  sovereign_risk_weight — Sovereign bond risk weight (0% for C6, BCBS d424 para. 40)
  loans           — Gross loan portfolio (corporate + consumer, FFIEC RC-C / EBA)
  sovereign_bonds — Government bond holdings (HTM + AFS, FFIEC RC-B / EBA sovereign)
  reserves        — Central bank reserves (4% heuristic or FFIEC RCFD0010)
  hqla_other      — Asset-side residual (D3): total_assets - loans - sov - reserves
                     Level 1 HQLA, no haircut per BCBS d128 Annex 4
  deposits        — Customer deposits (FFIEC RC-E / EBA / EDGAR)
  interbank_borrowing — Liability-side residual (D3): total_liabilities - deposits - cb
                        Semantically: all non-deposit, non-CB wholesale funding
  cb_borrowing    — Central bank borrowing (discount window / TLTRO)
  equity          — Regulatory equity (FFIEC / derived from CET1 × RWA)
  rwa             — Risk-weighted assets (FFIEC RCFAA223 / EBA)
  cet1_ratio      — CET1 capital ratio (equity / RWA, decimal e.g. 0.152)
  leverage_ratio  — Tier 1 leverage ratio (decimal, Basel III min 3%)
  derivative_notional — Notional derivative exposure (FFIEC RC-L / EDGAR)
  market_share    — Share of system total_assets (computed by Python orchestrator)
  confidence      — Data quality score [0,1] from _compute_confidence() in Python.
                     < 0.5 = primarily fallback-driven; recommend ≥ 0.75 for publication.
"""
struct BankInitData
    # Identity (matches GSIBRecord in agents/gsib_registry.jl)
    code::Symbol
    name::String
    jurisdiction::Symbol
    gsib_bucket::Int

    # Regulatory parameters (from GSIBRecord or derived)
    gsib_surcharge::Float64
    cet1_min::Float64
    rw_corporate::Float64
    sovereign_risk_weight::Float64

    # Balance sheet (USD millions, SFC: assets = liabilities + equity)
    loans::Float64
    sovereign_bonds::Float64
    reserves::Float64
    hqla_other::Float64          # asset-side residual (D3)
    deposits::Float64
    interbank_borrowing::Float64 # liability-side residual (D3)
    cb_borrowing::Float64
    equity::Float64

    # Supplementary regulatory metrics
    rwa::Float64
    cet1_ratio::Float64
    leverage_ratio::Float64
    derivative_notional::Float64
    market_share::Float64

    # Data provenance
    confidence::Float64
end

"""
    InitialConditions

Complete parsed initial conditions file with metadata.
"""
struct InitialConditions
    reference_date::String
    bank_count::Int
    overall_confidence::Float64
    banks::Vector{BankInitData}
end

"""
    validate_bank_data(d::BankInitData) -> (valid::Bool, issues::Vector{String})

Bounds checking on bank initial condition data after JSON parsing.
Returns (true, []) if valid, (false, [...issues]) otherwise.

Bounds rationale (all from Basel III regulatory framework):
  - CET1 ratio [0%, 30%]: 4.5% minimum + up to 3.5% G-SIB surcharge + buffers;
    30% upper bound accommodates well-capitalized custody banks (BCBS d424)
  - Leverage ratio [0%, 15%]: 3% Basel III minimum; 15% upper bound for extreme
    stress scenarios (Baqaee & Farhi 2019, capital accumulation under uncertainty)
  - Balance sheet items ≥ 0: no negative stocks (Ledger conservation law, ledger.jl)
  - SFC identity within 0.1%: tighter than Python-side 0.01% tolerance, serves as
    parsing integrity gate. Divergence >0.1% indicates JSON parsing error or
    floating-point corruption, logged as @warn (non-fatal, bank still loaded)
  - Market share [0, 1]: normalized share of system total_assets
  - G-SIB bucket [1, 5]: FSB G-SIB assessment methodology (BCBS d445)
"""
function validate_bank_data(d::BankInitData)::Tuple{Bool, Vector{String}}
    issues = String[]

    # CET1 ratio bounds: 0% to 30%
    if d.cet1_ratio < 0.0 || d.cet1_ratio > 0.30
        push!(issues, "cet1_ratio $(d.cet1_ratio) outside [0, 0.30]")
    end

    # Leverage ratio bounds: 0% to 15%
    if d.leverage_ratio < 0.0 || d.leverage_ratio > 0.15
        push!(issues, "leverage_ratio $(d.leverage_ratio) outside [0, 0.15]")
    end

    # No negative balance sheet items
    for (name, val) in [
        ("loans", d.loans), ("sovereign_bonds", d.sovereign_bonds),
        ("reserves", d.reserves), ("hqla_other", d.hqla_other),
        ("deposits", d.deposits), ("interbank_borrowing", d.interbank_borrowing),
        ("cb_borrowing", d.cb_borrowing), ("equity", d.equity),
    ]
        if val < 0.0
            push!(issues, "$name is negative: $val")
        end
    end

    # SFC check: assets ≈ liabilities + equity
    assets = d.loans + d.sovereign_bonds + d.reserves + d.hqla_other
    liabilities = d.deposits + d.interbank_borrowing + d.cb_borrowing
    net_worth = assets - liabilities
    if d.equity > 0.0
        pct_diff = abs(net_worth - d.equity) / d.equity * 100.0
        if pct_diff > 0.1  # 0.1% tolerance
            push!(issues, "SFC imbalance: assets-liabilities=$(net_worth), equity=$(d.equity), diff=$(pct_diff)%")
        end
    end

    # Market share in [0, 1]
    if d.market_share < 0.0 || d.market_share > 1.0
        push!(issues, "market_share $(d.market_share) outside [0, 1]")
    end

    # GSIBRecord must exist
    if d.gsib_bucket < 1 || d.gsib_bucket > 5
        push!(issues, "gsib_bucket $(d.gsib_bucket) outside [1, 5]")
    end

    return (isempty(issues), issues)
end

"""
    bank_data_to_agent(d::BankInitData) -> BankAgent

Convert BankInitData to a BankAgent struct for simulation.
All balance sheet fields transfer directly. Supplementary liquidity fields
(net cash outflows, RSF, ASF) are estimated from the balance sheet snapshot
because regulatory filings do not publish these intermediate LCR/NSFR inputs.

LCR net cash outflow estimation (BCBS d283, Annex 6 — 30-day stress scenario):
  NCO = 30% × deposits + 100% × interbank_borrowing
  - Deposits: 30% blended runoff (5-10% retail + 40-100% wholesale, Gorton & Metrick 2012)
  - Interbank: 100% runoff (unsecured wholesale, highest stress category)

NSFR required stable funding estimation (BCBS d295, Table 1):
  RSF = 65% × loans + 5% × sovereign_bonds + 50% × hqla_other
  - Loans: 65% RSF factor for ≤1yr corporate credit (BCBS d295 para. 41)
  - Sovereign bonds: 5% RSF factor — Pillar 2 privilege (Adrian & Shin 2010)
  - Other HQLA: 50% RSF factor (Level 2A/2B assets, BCBS d295 para. 38)

NSFR available stable funding estimation (BCBS d295, Table 2):
  ASF = 47.5% × deposits + 47.5% × deposits + 50% × interbank + 100% × equity
  Simplified: treats half of deposits as retail (95% ASF) and half as wholesale
  (50% ASF), consistent with typical G-SIB funding mix.

Note: These are balance sheet estimates. True LCR/NSFR are computed dynamically
each quarter in BankMod.lcr() and BankMod.nsfr() (agents/bank.jl).
"""
function bank_data_to_agent(d::BankInitData)::BankAgent
    # LCR net cash outflows (BCBS d283 Annex 6, 30-day stress)
    nco = 0.30 * d.deposits + d.interbank_borrowing

    # NSFR required stable funding (BCBS d295 Table 1)
    rsf = 0.65 * d.loans + 0.05 * d.sovereign_bonds + 0.50 * d.hqla_other

    # NSFR available stable funding (BCBS d295 Table 2)
    asf = 0.95 * d.deposits * 0.5 + 0.50 * d.deposits * 0.5 +
          0.50 * d.interbank_borrowing + 1.00 * d.equity

    BankAgent(
        loans              = d.loans,
        sovereign_bonds    = d.sovereign_bonds,
        reserves           = d.reserves,
        hqla_other         = d.hqla_other,
        deposits           = d.deposits,
        interbank_borrowing = d.interbank_borrowing,
        cb_borrowing       = d.cb_borrowing,
        equity             = d.equity,
        sovereign_risk_weight = d.sovereign_risk_weight,
        rw_corporate       = d.rw_corporate,
        cet1_min           = d.cet1_min,
        gsib_surcharge     = d.gsib_surcharge,
        net_cash_outflows  = max(nco, 1.0),   # avoid zero
        required_stable_funding  = max(rsf, 1.0),
        available_stable_funding = max(asf, 1.0),
        name          = d.name,
        code          = d.code,
        jurisdiction  = d.jurisdiction,
        gsib_bucket   = d.gsib_bucket,
    )
end

"""
    load_initial_conditions(filepath::String) -> InitialConditions

Read the initial conditions JSON written by the Python orchestrator
(src/guhmm/fetchers/initial_conditions.py). Validates bounds and SFC
consistency for each bank via validate_bank_data().

Non-fatal: banks with validation issues are loaded with @warn (data quality
may be insufficient for publication-grade analysis — recommend filtering
confidence ≥ 0.75). Market shares are verified to sum to ~1.0 (±0.01).

Throws ArgumentError if the file is missing or malformed (JSON parse error).
"""
function load_initial_conditions(filepath::String)::InitialConditions
    isfile(filepath) || throw(ArgumentError("File not found: $filepath"))

    raw = read(filepath, String)
    data = JSON3.read(raw)

    reference_date = String(data[:reference_date])
    metadata = data[:metadata]
    bank_count = Int(metadata[:bank_count])
    overall_confidence = Float64(metadata[:overall_confidence])

    banks = BankInitData[]

    for b in data[:banks]
        d = BankInitData(
            Symbol(b[:code]),
            String(b[:name]),
            Symbol(b[:jurisdiction]),
            Int(b[:gsib_bucket]),
            Float64(b[:gsib_surcharge]),
            Float64(b[:cet1_min]),
            Float64(b[:rw_corporate]),
            Float64(b[:sovereign_risk_weight]),
            Float64(b[:loans]),
            Float64(b[:sovereign_bonds]),
            Float64(b[:reserves]),
            Float64(b[:hqla_other]),
            Float64(b[:deposits]),
            Float64(b[:interbank_borrowing]),
            Float64(b[:cb_borrowing]),
            Float64(b[:equity]),
            Float64(get(b, :rwa, 0.0)),
            Float64(get(b, :cet1_ratio, 0.0)),
            Float64(get(b, :leverage_ratio, 0.0)),
            Float64(get(b, :derivative_notional, 0.0)),
            Float64(get(b, :market_share, 0.0)),
            Float64(get(b, :confidence, 0.0)),
        )

        valid, issues = validate_bank_data(d)
        if !valid
            @warn "Validation issues for $(d.code): $(join(issues, "; "))"
        end

        push!(banks, d)
    end

    @assert length(banks) == bank_count "Expected $bank_count banks, got $(length(banks))"

    # Verify market shares sum to ~1.0
    share_sum = sum(d.market_share for d in banks)
    if abs(share_sum - 1.0) > 0.01
        @warn "Market shares sum to $share_sum, expected ~1.0"
    end

    return InitialConditions(reference_date, bank_count, overall_confidence, banks)
end

end # module DataLoaderMod
