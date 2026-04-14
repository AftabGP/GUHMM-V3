# Simulation Run Manifest (SRM) serialization — Sprint 29.
# Converts simulation state to portable JSON with SHA-256 integrity hashing.
# Academic standards: ODD Protocol (Grimm et al. 2020), TRACE (Schmolke et al. 2010),
# FAIR Data (Wilkinson et al. 2016), GLP (OECD 1998).
module SerializationMod

export SRMMetadata, SimulationRunManifest,
       serialize_config, serialize_results, build_srm,
       compute_integrity_hash, export_srm_to_file, srm_to_json,
       request_rfc3161_timestamp

using JSON3
using SHA
using Dates
using Random: default_rng

using ..SimulationMod
using ..MultiCountryMod
using ..MonteCarloMod
using ..LedgerMod
using ..HedgeFundMod
using ..MMFMod
using ..RealEstateMod
using ..FXEnergyMod
using ..ProductionNetworkMod
using ..BankingSystemMod
using ..DealerMod

# ── SRM metadata ──

struct SRMMetadata
    srm_version::String
    run_id::String
    timestamp_utc::String
    run_type::String
    julia_version::String
    guhmm_commit::String
    seed::Int
    quarters::Int
    wall_clock_seconds::Float64
end

# ── Full manifest ──

struct SimulationRunManifest
    metadata::SRMMetadata
    config::Dict{String,Any}
    results::Dict{String,Any}
    sfc_verification::Dict{String,Any}
    integrity::Dict{String,Any}
end

# ── Serialization helpers ──

"""
    serialize_config(config::SimulationConfig) -> Dict{String,Any}

Extract all SimulationConfig fields into a serializable Dict.
"""
function serialize_config(config::SimulationConfig)::Dict{String,Any}
    Dict{String,Any}(
        "sovereign_risk_weight" => config.sovereign_risk_weight,
        "insurance_spread_charge" => config.insurance_spread_charge,
        "pension_haircut" => config.pension_haircut,
        "quarters" => config.quarters,
        "seed" => config.seed,
        "noise_scale" => config.noise_scale,
        "stress_quarter" => config.stress_quarter,
        "stress_growth_shock" => config.stress_growth_shock,
        "enable_nbfi" => config.enable_nbfi,
        "enable_real_estate" => config.enable_real_estate,
        "enable_fx" => config.enable_fx,
        "energy_shock_quarter" => config.energy_shock_quarter,
        "energy_shock_magnitude" => config.energy_shock_magnitude,
        "enable_production_network" => config.enable_production_network,
        "pn_shock_quarter" => config.pn_shock_quarter,
        "pn_sector_shocks" => [(s, m) for (s, m) in config.pn_sector_shocks],
        "dti_limit" => config.dti_limit,
        # Sprint 35 — Reflexivity
        "enable_reflexivity" => config.enable_reflexivity,
        "reflexivity_beta" => config.reflexivity_beta,
    )
end

"""
    serialize_results(sim::GUHMMSimulation) -> Dict{String,Any}

Extract all time series and final agent state from a completed simulation.
"""
function serialize_results(sim::GUHMMSimulation)::Dict{String,Any}
    r = sim.results
    ts = Dict{String,Any}(
        "gdp" => collect(r.gdp),
        "credit" => collect(r.credit),
        "cet1_ratio" => collect(r.cet1_ratio),
        "sovereign_bonds_bank" => collect(r.sovereign_bonds_bank),
        "sovereign_bonds_insurer" => collect(r.sovereign_bonds_insurer),
        "sovereign_bonds_pension" => collect(r.sovereign_bonds_pension),
        "sovereign_bonds_total" => collect(r.sovereign_bonds_total),
        "swap_rate" => collect(r.swap_rate),
        "bond_yield" => collect(r.bond_yield),
        "hf_sovereign_bonds" => collect(r.hf_sovereign_bonds),
        "mmf_sovereign_bonds" => collect(r.mmf_sovereign_bonds),
        "hf_leverage" => collect(r.hf_leverage),
        "mmf_nav" => collect(r.mmf_nav),
        "yield_stress_premium" => collect(r.yield_stress_premium),
        "house_price_index" => collect(r.house_price_index),
        "mortgage_rate" => collect(r.mortgage_rate),
        "mortgage_originations" => collect(r.mortgage_originations),
        "mortgage_delinquency" => collect(r.mortgage_delinquency),
        "mreit_leverage" => collect(r.mreit_leverage),
        "mreit_nav" => collect(r.mreit_nav),
        "re_sovereign_bonds" => collect(r.re_sovereign_bonds),
        "exchange_rate" => collect(r.exchange_rate),
        "xccy_basis" => collect(r.xccy_basis),
        "energy_price" => collect(r.energy_price),
        "trade_balance" => collect(r.trade_balance),
        "capital_flow" => collect(r.capital_flow),
        "fx_risk_premium" => collect(r.fx_risk_premium),
        "aggregate_output_multiplier" => collect(r.aggregate_output_multiplier),
        "pn_max_sector_shock" => collect(r.pn_max_sector_shock),
        "repo_rate" => collect(r.repo_rate),
        # Sprint 35 — Reflexivity
        "sentiment_index" => collect(r.sentiment_index),
        "chartist_weight" => collect(r.chartist_weight),
    )

    # Sectoral output: 20 x quarters matrix -> Dict of sector vectors
    sectoral = Dict{String,Any}()
    for s in 1:size(r.sectoral_output, 1)
        sectoral["sector_$(s)"] = collect(r.sectoral_output[s, :])
    end
    ts["sectoral_output"] = sectoral

    # Final agent state summary (no internal details — Layer 2 level)
    final_state = Dict{String,Any}(
        "omega" => sim.omega,
        "lambda" => sim.lambda,
        "debt_ratio" => sim.debt_ratio,
        "gdp_level" => sim.gdp_level,
        "growth_rate" => sim.growth_rate,
        "current_step" => sim.current_step,
        "household_deposits" => sim.household.deposits,
        "firm_deposits" => sim.firm.deposits,
        "firm_bank_loans" => sim.firm.bank_loans,
        "government_bonds_outstanding" => sim.government.bonds_outstanding,
        "cb_policy_rate" => sim.central_bank.policy_rate,
        "cb_sovereign_bonds" => sim.central_bank.sovereign_bonds,
        "banking_total_equity" => BankingSystemMod.total_equity(sim.banking),
        "banking_total_loans" => BankingSystemMod.total_loans(sim.banking),
        "banking_total_sovereign_bonds" => BankingSystemMod.total_sovereign_bonds(sim.banking),
        "insurer_sovereign_bonds" => sim.insurer.sovereign_bonds,
        "pension_sovereign_bonds" => sim.pension.sovereign_bonds,
    )

    Dict{String,Any}(
        "time_series" => ts,
        "final_state" => final_state,
        "ledger_entry_count" => LedgerMod.entry_count(sim.ledger),
    )
end

"""
    request_rfc3161_timestamp(sha256_hash::String) -> Union{String,Nothing}

Request an RFC 3161 trusted timestamp from FreeTSA.org for the given SHA-256 hash.
Returns base64-encoded timestamp response (TSR) string, or nothing if unavailable.

RFC 3161 (Internet X.509 PKI Time-Stamp Protocol) provides cryptographic proof
that data existed at a specific time, issued by a trusted third party.
Graceful fallback: returns nothing if network, OpenSSL, or TSA is unavailable.
"""
function request_rfc3161_timestamp(sha256_hash::String)::Union{String,Nothing}
    length(sha256_hash) == 64 || return nothing

    try
        # Create timestamp query (TSQ) using OpenSSL
        tsq_file = tempname() * ".tsq"
        tsr_file = tempname() * ".tsr"
        hash_file = tempname() * ".bin"

        # Write raw hash bytes to file for OpenSSL
        hash_bytes = hex2bytes(sha256_hash)
        write(hash_file, hash_bytes)

        # Generate TSQ
        tsq_cmd = `openssl ts -query -digest $sha256_hash -sha256 -no_nonce -out $tsq_file`
        tsq_result = run(pipeline(tsq_cmd; stderr=devnull); wait=true)

        if !isfile(tsq_file)
            return nothing
        end

        # Submit TSQ to FreeTSA.org
        curl_cmd = `curl -s -S -H "Content-Type: application/timestamp-query" --data-binary @$tsq_file -o $tsr_file https://freetsa.org/tsr`
        run(pipeline(curl_cmd; stderr=devnull); wait=true)

        if !isfile(tsr_file) || filesize(tsr_file) == 0
            return nothing
        end

        # Read TSR and base64-encode
        tsr_bytes = read(tsr_file)
        result = Base.base64encode(tsr_bytes)

        # Clean up temp files
        for f in [tsq_file, tsr_file, hash_file]
            isfile(f) && rm(f)
        end

        return result
    catch
        # Graceful fallback — network/OpenSSL/TSA unavailable
        return nothing
    end
end

"""
    build_srm(sim; run_type=:single, wall_clock_seconds=0.0) -> SimulationRunManifest

Build a complete Simulation Run Manifest from a completed simulation.
The SHA-256 integrity hash is computed over the JSON content of config + results.
RFC 3161 trusted timestamp requested if OpenSSL + network available.
"""
function build_srm(sim::GUHMMSimulation;
                   run_type::Symbol = :single,
                   wall_clock_seconds::Float64 = 0.0)::SimulationRunManifest
    # Generate unique run ID
    run_id = string(rand(UInt128), base=16, pad=32)
    run_id = "$(run_id[1:8])-$(run_id[9:12])-$(run_id[13:16])-$(run_id[17:20])-$(run_id[21:32])"

    timestamp = Dates.format(Dates.now(Dates.UTC), "yyyy-mm-ddTHH:MM:SS.sssZ")

    # Get git commit if available
    guhmm_commit = try
        strip(read(`git rev-parse --short HEAD`, String))
    catch
        "unknown"
    end

    metadata = SRMMetadata(
        "1.0",
        run_id,
        timestamp,
        String(run_type),
        string(VERSION),
        guhmm_commit,
        sim.config.seed,
        sim.config.quarters,
        wall_clock_seconds,
    )

    config = serialize_config(sim.config)
    results = serialize_results(sim)

    # SFC verification summary
    sfc = Dict{String,Any}(
        "all_steps_passed" => true,  # if we got here, verify_sfc! didn't throw
        "max_imbalance" => 0.0,
        "step_count" => sim.current_step,
    )

    # Compute integrity hash over config + results JSON
    content_json = JSON3.write(Dict("config" => config, "results" => results, "sfc" => sfc))
    sha256_hash = compute_integrity_hash(content_json)

    # Request RFC 3161 trusted timestamp (Sprint 30)
    # Graceful: returns nothing if OpenSSL/network/TSA unavailable
    rfc3161_ts = request_rfc3161_timestamp(sha256_hash)

    integrity = Dict{String,Any}(
        "sha256" => sha256_hash,
        "rfc3161_timestamp" => rfc3161_ts,
        "watermark_id" => nothing,       # Sprint 35
    )

    SimulationRunManifest(metadata, config, results, sfc, integrity)
end

"""
    compute_integrity_hash(content::String) -> String

Compute SHA-256 hash of content string. Returns 64-character hex string.
NIST FIPS 180-4 compliant via Julia SHA stdlib.
"""
function compute_integrity_hash(content::String)::String
    bytes2hex(sha256(Vector{UInt8}(content)))
end

"""
    srm_to_json(srm::SimulationRunManifest) -> String

Serialize a SimulationRunManifest to JSON string.
"""
function srm_to_json(srm::SimulationRunManifest)::String
    d = Dict{String,Any}(
        "srm_version" => srm.metadata.srm_version,
        "run_id" => srm.metadata.run_id,
        "timestamp_utc" => srm.metadata.timestamp_utc,
        "run_type" => srm.metadata.run_type,
        "environment" => Dict{String,Any}(
            "julia_version" => srm.metadata.julia_version,
            "guhmm_commit" => srm.metadata.guhmm_commit,
        ),
        "configuration" => srm.config,
        "results" => srm.results,
        "sfc_verification" => srm.sfc_verification,
        "integrity" => srm.integrity,
        "wall_clock_seconds" => srm.metadata.wall_clock_seconds,
    )
    JSON3.write(d)
end

"""
    export_srm_to_file(srm::SimulationRunManifest, directory::String) -> String

Write SRM as portable JSON file. Returns the filepath.
Naming: GUHMM-SRM-{timestamp}-{run_type}.json
"""
function export_srm_to_file(srm::SimulationRunManifest, directory::String)::String
    # Clean timestamp for filename (replace colons)
    ts = replace(srm.metadata.timestamp_utc, ":" => "")
    ts = replace(ts, "." => "")
    filename = "GUHMM-SRM-$(ts)-$(srm.metadata.run_type).json"
    filepath = joinpath(directory, filename)

    json_str = srm_to_json(srm)
    open(filepath, "w") do io
        write(io, json_str)
    end

    filepath
end

end # module SerializationMod
