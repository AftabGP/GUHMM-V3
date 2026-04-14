# Evidence system database layer — Sprint 29.
# Writes SRM records to PostgreSQL when LibPQ is available and DB configured.
# Connection via ENV["GUHMM_DB_URL"] or composed from GUHMM_DB_* vars.
#
# Design: DB writing is opt-in. The module provides the interface; actual
# PostgreSQL persistence requires LibPQ.jl installed and GUHMM_DB_URL set.
# Tests always pass without a database connection.
module EvidenceDBMod

export write_srm_to_db!, list_runs, verify_db_integrity, db_available

using JSON3
using Dates
using SHA
using ..SerializationMod

"""Check if database connection is configured (GUHMM_DB_URL env var set)."""
function db_available()::Bool
    haskey(ENV, "GUHMM_DB_URL")
end

function get_connection_string()::String
    if haskey(ENV, "GUHMM_DB_URL")
        return ENV["GUHMM_DB_URL"]
    end
    host = get(ENV, "GUHMM_DB_HOST", "localhost")
    port = get(ENV, "GUHMM_DB_PORT", "5432")
    db   = get(ENV, "GUHMM_DB_NAME", "guhmm_v2")
    user = get(ENV, "GUHMM_DB_USER", "postgres")
    "host=$host port=$port dbname=$db user=$user"
end

"""
    write_srm_to_db!(srm::SimulationRunManifest; validation_id=nothing) -> String

Write a SimulationRunManifest to the PostgreSQL database.
Returns the run_id string. Logs warning and returns run_id if DB not available.

Requires: LibPQ.jl installed, GUHMM_DB_URL env var set, evidence tables created.
"""
function write_srm_to_db!(srm::SimulationRunManifest;
                          validation_id::Union{String,Nothing} = nothing)::String
    if !db_available()
        @warn "Database not available — SRM not persisted. Set GUHMM_DB_URL to enable."
        return srm.metadata.run_id
    end

    # Dynamic import — only when DB is actually needed
    LP = try
        @eval import LibPQ
        LibPQ
    catch e
        @warn "LibPQ not available — SRM not persisted. Install with Pkg.add(\"LibPQ\")." exception=e
        return srm.metadata.run_id
    end

    conn = LP.Connection(get_connection_string())
    try
        srm_json = SerializationMod.srm_to_json(srm)

        # Layer 4: simulation_runs
        LP.execute(conn,
            """INSERT INTO simulation_runs
               (run_id, timestamp_utc, run_type, validation_id, git_commit,
                julia_version, seed, quarters, wall_clock_seconds,
                sha256_hash, config_json)
               VALUES (\$1, \$2, \$3, \$4, \$5, \$6, \$7, \$8, \$9, \$10, \$11::jsonb)""",
            [srm.metadata.run_id,
             srm.metadata.timestamp_utc,
             srm.metadata.run_type,
             validation_id,
             srm.metadata.guhmm_commit,
             srm.metadata.julia_version,
             string(srm.metadata.seed),
             string(srm.metadata.quarters),
             string(srm.metadata.wall_clock_seconds),
             srm.integrity["sha256"],
             srm_json])

        # Layer 2: simulation_analysis
        ts_json = JSON3.write(srm.results["time_series"])
        fs_json = JSON3.write(srm.results["final_state"])
        LP.execute(conn,
            """INSERT INTO simulation_analysis
               (run_id, time_series_json, final_state_json,
                sfc_all_passed, sfc_max_imbalance, ledger_entry_count)
               VALUES (\$1, \$2::jsonb, \$3::jsonb, \$4, \$5, \$6)""",
            [srm.metadata.run_id,
             ts_json, fs_json,
             string(srm.sfc_verification["all_steps_passed"]),
             string(srm.sfc_verification["max_imbalance"]),
             string(srm.results["ledger_entry_count"])])
    finally
        LP.close(conn)
    end

    return srm.metadata.run_id
end

"""
    list_runs(; limit=50, run_type=nothing, validation_id=nothing) -> Vector{Dict}

Query Layer 4 registry. Returns empty vector if DB not available.
"""
function list_runs(; limit::Int=50,
                    run_type::Union{String,Nothing}=nothing,
                    validation_id::Union{String,Nothing}=nothing)::Vector{Dict{String,Any}}
    if !db_available()
        return Dict{String,Any}[]
    end

    LP = try
        @eval import LibPQ
        LibPQ
    catch
        return Dict{String,Any}[]
    end

    conn = LP.Connection(get_connection_string())
    try
        # Build parameterized query with optional filters
        params = Any[string(limit)]
        conditions = String[]
        if run_type !== nothing
            push!(conditions, "run_type = \$$(length(params) + 1)")
            push!(params, run_type)
        end
        if validation_id !== nothing
            push!(conditions, "validation_id = \$$(length(params) + 1)")
            push!(params, validation_id)
        end
        where_clause = isempty(conditions) ? "" : " WHERE " * join(conditions, " AND ")
        query = "SELECT run_id, timestamp_utc, run_type, validation_id, " *
                "sha256_hash, wall_clock_seconds, seed, quarters " *
                "FROM simulation_runs" * where_clause *
                " ORDER BY timestamp_utc DESC LIMIT \$1"
        result = LP.execute(conn, query, params)
        runs = Dict{String,Any}[]
        for row in LP.rowtable(result)
            push!(runs, Dict{String,Any}(
                "run_id" => row.run_id,
                "timestamp_utc" => row.timestamp_utc,
                "run_type" => row.run_type,
                "validation_id" => row.validation_id,
                "sha256_hash" => row.sha256_hash,
                "wall_clock_seconds" => row.wall_clock_seconds,
                "seed" => row.seed,
                "quarters" => row.quarters,
            ))
        end
        return runs
    catch e
        @warn "list_runs query failed" exception=e
        return Dict{String,Any}[]
    finally
        LP.close(conn)
    end
end

"""
    verify_db_integrity(run_id::String) -> Bool

Retrieve stored SRM JSON and SHA-256 hash from database, recompute hash,
and compare. Returns false if DB not available or hashes don't match.
"""
function verify_db_integrity(run_id::String)::Bool
    if !db_available()
        return false
    end

    LP = try
        @eval import LibPQ
        LibPQ
    catch
        return false
    end

    conn = LP.Connection(get_connection_string())
    try
        result = LP.execute(conn,
            "SELECT sha256_hash, config_json FROM simulation_runs WHERE run_id = \$1",
            [run_id])
        rows = LP.rowtable(result)
        isempty(rows) && return false

        stored_hash = rows[1].sha256_hash
        config_json = rows[1].config_json

        # Recompute SHA-256 from stored JSON config
        recomputed = bytes2hex(sha256(Vector{UInt8}(config_json)))
        return recomputed == stored_hash
    catch e
        @warn "verify_db_integrity failed" exception=e
        return false
    finally
        LP.close(conn)
    end
end

end # module EvidenceDBMod
