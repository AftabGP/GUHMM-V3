# ProductionNetwork — 20-sector Leontief IO decomposition layer.
# Operates between Keen ODE (Step 1) and wage payment (Step 2) as a
# real-economy modulation layer. OFF-SFC: no financial stocks created.
#
# Leontief (1941): x = (I - A)^{-1} d — gross output from final demand.
# Ghosh (1958): x' = v' (I - B)^{-1} — gross output from primary inputs (supply-push).
# Acemoglu, Carvalho, Ozdaglar & Tahbaz-Salehi (2012): asymmetric IO
# networks amplify microeconomic shocks to macroeconomic fluctuations.
# Baqaee & Farhi (2019): nonlinear amplification through complementarities.
# Gabaix (2011): granular origins — large sectors drive aggregate dynamics.
# Bigio & La'O (2020): financial frictions distort sectoral credit allocation.
#
# IO coefficients from Sprint 19 ontology (OECD ICIO 2021 stylized).
# 20 ISIC Rev.4 sectors matching tier_16_production.py taxonomy.
module ProductionNetworkMod

export ProductionNetwork, SectorState, N_SECTORS,
       pn_reset_quarterly!, compute_sectoral_output!, propagate_supply_shock!,
       propagate_supply_push!, build_ghosh_matrix,
       compute_credit_allocation!, apply_sector_shock!,
       total_sectoral_output, sector_output_shares,
       sector_gdp_share, sector_utilization

using LinearAlgebra

const N_SECTORS = 20

# ── Sector indices (matching Sprint 19 ontology ISIC Rev.4 aggregation) ──

const AGRI         = 1   # A: Agriculture, Forestry and Fishing
const MINING       = 2   # B: Mining and Quarrying
const FOOD         = 3   # C10-C12: Food, Beverages and Tobacco
const TEXTILES     = 4   # C13-C15: Textiles, Apparel and Leather
const WOOD         = 5   # C16-C18: Wood, Paper and Printing
const CHEM         = 6   # C19-C23: Chemicals, Pharmaceuticals, Rubber
const METALS       = 7   # C24-C25: Basic Metals and Fabricated Products
const ELECTRONICS  = 8   # C26-C27: Electronics and Electrical Equipment
const MACHINERY    = 9   # C28-C30: Machinery, Vehicles, Transport Equipment
const OTHER_MFG    = 10  # C31-C33: Other Manufacturing and Repair
const UTILITIES    = 11  # D-E: Electricity, Gas, Water, Waste
const CONSTRUCTION = 12  # F: Construction
const TRADE        = 13  # G: Wholesale and Retail Trade
const TRANSPORT    = 14  # H: Transport and Storage
const HOSPITALITY  = 15  # I: Accommodation and Food Services
const ICT          = 16  # J: Information and Communication
const FINANCE      = 17  # K: Financial and Insurance Activities
const REAL_ESTATE  = 18  # L: Real Estate Activities
const BIZ_SERVICES = 19  # M-N: Professional, Scientific, Business Services
const PUBLIC       = 20  # O-U: Public Administration, Education, Health

const SECTOR_NAMES = [
    "Agriculture", "Mining", "Food", "Textiles", "Wood",
    "Chemicals", "Metals", "Electronics", "Machinery", "Other Manufacturing",
    "Utilities", "Construction", "Trade", "Transport", "Hospitality",
    "ICT", "Finance", "Real Estate", "Business Services", "Public",
]

# ── GDP shares (stylized OECD STAN averages for advanced economies) ──

const DEFAULT_GDP_SHARES = [
    0.02,  # AGRI
    0.02,  # MINING
    0.03,  # FOOD
    0.01,  # TEXTILES
    0.02,  # WOOD
    0.04,  # CHEM
    0.02,  # METALS
    0.03,  # ELECTRONICS
    0.04,  # MACHINERY
    0.02,  # OTHER_MFG
    0.03,  # UTILITIES
    0.06,  # CONSTRUCTION
    0.11,  # TRADE
    0.05,  # TRANSPORT
    0.03,  # HOSPITALITY
    0.06,  # ICT
    0.08,  # FINANCE
    0.11,  # REAL_ESTATE
    0.12,  # BIZ_SERVICES
    0.10,  # PUBLIC
]

# ── Recovery rates (quarterly mean-reversion toward capacity 1.0) ──
# Manufacturing: 0.15/q (~5q half-life), Services: 0.10/q (~7q), Hospitality: 0.07/q (~10q)

const DEFAULT_RECOVERY_RATES = [
    0.12,  # AGRI (agriculture)
    0.12,  # MINING
    0.15,  # FOOD (manufacturing)
    0.15,  # TEXTILES
    0.15,  # WOOD
    0.15,  # CHEM
    0.15,  # METALS
    0.15,  # ELECTRONICS
    0.15,  # MACHINERY
    0.15,  # OTHER_MFG
    0.12,  # UTILITIES (essential)
    0.12,  # CONSTRUCTION
    0.10,  # TRADE (services)
    0.10,  # TRANSPORT
    0.07,  # HOSPITALITY (slowest recovery)
    0.12,  # ICT (fast recovery)
    0.10,  # FINANCE
    0.08,  # REAL_ESTATE (slow)
    0.10,  # BIZ_SERVICES
    0.10,  # PUBLIC
]

# ── Structs ──

"""
    SectorState

State of a single production sector. Tracks real output decomposition,
capacity utilization, supply chain shocks, and credit allocation.
"""
mutable struct SectorState
    code::Int
    name::String
    # Output decomposition
    gdp_share::Float64              # share of aggregate GDP (sums to 1.0)
    output::Float64                 # sectoral output level
    capacity_utilization::Float64   # [0.01, 1.2] — 1.0 = full capacity
    # Shock state
    direct_shock::Float64           # exogenous sector-specific shock
    indirect_shock::Float64         # propagated via Leontief inverse
    total_shock::Float64            # combined effective shock
    # Credit channel (Bigio & La'O 2020)
    credit_share::Float64           # share of new lending to this sector
    credit_constraint::Float64      # [0.1, 1.0] — binding under banking stress
    # Recovery
    recovery_rate::Float64          # quarterly mean-reversion rate
end

function SectorState(code::Int, name::String, gdp_share::Float64, recovery_rate::Float64)
    SectorState(code, name, gdp_share, 0.0, 1.0, 0.0, 0.0, 0.0,
                gdp_share, 1.0, recovery_rate)
end

"""
    ProductionNetwork

20-sector Leontief IO decomposition of aggregate production.
A[i,j] = sector i's output used per unit of sector j's output (demand-pull).
L = (I - A)^{-1} = Leontief inverse (total requirements matrix).
B[i,j] = sector i's output allocated to sector j (supply-push, Ghosh 1958).
G = (I - B)^{-1} = Ghosh inverse (output distribution matrix).
"""
mutable struct ProductionNetwork
    sectors::Vector{SectorState}
    n_sectors::Int
    # IO matrices — demand-pull (Leontief 1941)
    A::Matrix{Float64}              # 20×20 technical coefficient matrix
    L::Matrix{Float64}              # Leontief inverse: (I - A)^{-1}
    # IO matrices — supply-push (Ghosh 1958)
    B::Matrix{Float64}              # 20×20 output coefficient matrix
    G::Matrix{Float64}              # Ghosh inverse: (I - B)^{-1}
    # Working vectors
    demand_vector::Vector{Float64}
    output_vector::Vector{Float64}
    shock_vector::Vector{Float64}
    # Aggregate feedback
    aggregate_output_multiplier::Float64
    quarterly_credit_allocation::Vector{Float64}
end

# ── IO Technical Coefficient Matrix ──
# From Sprint 19 ontology (relationships_production.py _IO_STRUCTURE):
# Top-2 intermediate input suppliers per sector + diagonal self-use.
# A[supplier, consumer] = coefficient (how much supplier i needed per unit of consumer j).

function build_io_matrix()::Matrix{Float64}
    A = zeros(N_SECTORS, N_SECTORS)

    # Diagonal self-use (each sector uses some of its own output)
    for i in 1:N_SECTORS
        A[i, i] = 0.05
    end
    # Manufacturing sectors have higher self-use
    for i in [FOOD, CHEM, METALS, ELECTRONICS, MACHINERY, OTHER_MFG]
        A[i, i] = 0.08
    end

    # Sprint 19 ontology IO edges: A[supplier, consumer] = coefficient
    # AGRI consumes from: CHEM (0.15), BIZ_SERVICES (0.08)
    A[CHEM, AGRI] = 0.15;           A[BIZ_SERVICES, AGRI] = 0.08
    # MINING consumes from: BIZ_SERVICES (0.12), MACHINERY (0.10)
    A[BIZ_SERVICES, MINING] = 0.12; A[MACHINERY, MINING] = 0.10
    # FOOD consumes from: AGRI (0.28), TRADE (0.08)
    A[AGRI, FOOD] = 0.28;           A[TRADE, FOOD] = 0.08
    # TEXTILES consumes from: CHEM (0.12), TRADE (0.09)
    A[CHEM, TEXTILES] = 0.12;       A[TRADE, TEXTILES] = 0.09
    # WOOD consumes from: AGRI (0.18), CHEM (0.10)
    A[AGRI, WOOD] = 0.18;           A[CHEM, WOOD] = 0.10
    # CHEM consumes from: MINING (0.20), UTILITIES (0.08)
    A[MINING, CHEM] = 0.20;         A[UTILITIES, CHEM] = 0.08
    # METALS consumes from: MINING (0.22), UTILITIES (0.10)
    A[MINING, METALS] = 0.22;       A[UTILITIES, METALS] = 0.10
    # ELECTRONICS consumes from: METALS (0.14), CHEM (0.10)
    A[METALS, ELECTRONICS] = 0.14;  A[CHEM, ELECTRONICS] = 0.10
    # MACHINERY consumes from: METALS (0.18), ELECTRONICS (0.12)
    A[METALS, MACHINERY] = 0.18;    A[ELECTRONICS, MACHINERY] = 0.12
    # OTHER_MFG consumes from: METALS (0.12), WOOD (0.10)
    A[METALS, OTHER_MFG] = 0.12;    A[WOOD, OTHER_MFG] = 0.10
    # UTILITIES consumes from: MINING (0.25), BIZ_SERVICES (0.08)
    A[MINING, UTILITIES] = 0.25;    A[BIZ_SERVICES, UTILITIES] = 0.08
    # CONSTRUCTION consumes from: METALS (0.15), WOOD (0.12)
    A[METALS, CONSTRUCTION] = 0.15; A[WOOD, CONSTRUCTION] = 0.12
    # TRADE consumes from: TRANSPORT (0.12), BIZ_SERVICES (0.10)
    A[TRANSPORT, TRADE] = 0.12;     A[BIZ_SERVICES, TRADE] = 0.10
    # TRANSPORT consumes from: CHEM (0.18), MACHINERY (0.08)
    A[CHEM, TRANSPORT] = 0.18;      A[MACHINERY, TRANSPORT] = 0.08
    # HOSPITALITY consumes from: FOOD (0.20), REAL_ESTATE (0.12)
    A[FOOD, HOSPITALITY] = 0.20;    A[REAL_ESTATE, HOSPITALITY] = 0.12
    # ICT consumes from: BIZ_SERVICES (0.12), ELECTRONICS (0.10)
    A[BIZ_SERVICES, ICT] = 0.12;    A[ELECTRONICS, ICT] = 0.10
    # FINANCE consumes from: BIZ_SERVICES (0.15), ICT (0.10)
    A[BIZ_SERVICES, FINANCE] = 0.15; A[ICT, FINANCE] = 0.10
    # REAL_ESTATE consumes from: CONSTRUCTION (0.18), FINANCE (0.12)
    A[CONSTRUCTION, REAL_ESTATE] = 0.18; A[FINANCE, REAL_ESTATE] = 0.12
    # BIZ_SERVICES consumes from: ICT (0.10), FINANCE (0.08)
    A[ICT, BIZ_SERVICES] = 0.10;    A[FINANCE, BIZ_SERVICES] = 0.08
    # PUBLIC consumes from: BIZ_SERVICES (0.12), CONSTRUCTION (0.08)
    A[BIZ_SERVICES, PUBLIC] = 0.12; A[CONSTRUCTION, PUBLIC] = 0.08

    return A
end

# ── Ghosh Output Coefficient Matrix (Sprint 30) ──

"""
    build_ghosh_matrix(A::Matrix{Float64}, x::Vector{Float64}) -> Matrix{Float64}

Construct the Ghosh (1958) output coefficient matrix B from the Leontief
technical coefficient matrix A and gross output vector x.

B[i,j] = A[i,j] * x[j] / x[i] — fraction of sector i's output allocated to sector j.
At equilibrium, B encodes the supply-push dual of Leontief demand-pull.

Relationship: B = diag(1/x) * Z where Z[i,j] = z_ij = A[i,j] * x[j] (intermediate flow i→j).
B[i,j] = z_ij / x_i — share of sector i's gross output delivered to sector j.
"""
function build_ghosh_matrix(A::Matrix{Float64}, x::Vector{Float64})::Matrix{Float64}
    n = size(A, 1)
    B = zeros(n, n)
    for i in 1:n
        if x[i] > 1e-10
            for j in 1:n
                # z_ij = A[i,j] * x[j]: intermediate flow from sector i to sector j
                # B[i,j] = z_ij / x_i: share of i's output going to j
                B[i, j] = A[i, j] * x[j] / x[i]
            end
        end
    end
    return B
end

# ── Constructors ──

"""
    ProductionNetwork()

Empty production network (toggle off). No sectors, identity matrices.
"""
function ProductionNetwork()
    ProductionNetwork(
        SectorState[], 0,
        zeros(0, 0), zeros(0, 0),
        zeros(0, 0), zeros(0, 0),
        Float64[], Float64[], Float64[],
        1.0, Float64[],
    )
end

"""
    ProductionNetwork(aggregate_gdp::Float64)

Active production network with 20 ISIC sectors.
Computes L = (I - A)^{-1} (Leontief) and G = (I - B)^{-1} (Ghosh) at initialization.
"""
function ProductionNetwork(aggregate_gdp::Float64)
    # Build sectors
    sectors = [SectorState(i, SECTOR_NAMES[i], DEFAULT_GDP_SHARES[i],
                           DEFAULT_RECOVERY_RATES[i]) for i in 1:N_SECTORS]

    # Build IO matrix and Leontief inverse
    A = build_io_matrix()
    I_mat = Matrix{Float64}(I, N_SECTORS, N_SECTORS)
    L = inv(I_mat - A)

    # Initialize demand and output vectors
    demand_vector = [s.gdp_share * aggregate_gdp for s in sectors]
    output_vector = L * demand_vector

    # Build Ghosh output coefficient matrix and Ghosh inverse (Sprint 30)
    B = build_ghosh_matrix(A, output_vector)
    G = inv(I_mat - B)

    # Set initial sector outputs
    for (i, s) in enumerate(sectors)
        s.output = max(output_vector[i], 0.0)
    end

    ProductionNetwork(
        sectors, N_SECTORS,
        A, L,
        B, G,
        demand_vector, output_vector, zeros(N_SECTORS),
        1.0, zeros(N_SECTORS),
    )
end

# ── Quarterly Reset ──

"""
    pn_reset_quarterly!(pn::ProductionNetwork)

Clear shock vectors and credit allocation for the new quarter.
"""
function pn_reset_quarterly!(pn::ProductionNetwork)
    pn.n_sectors == 0 && return nothing
    for s in pn.sectors
        s.direct_shock = 0.0
        s.indirect_shock = 0.0
        s.total_shock = 0.0
    end
    pn.shock_vector .= 0.0
    pn.aggregate_output_multiplier = 1.0
    pn.quarterly_credit_allocation .= 0.0
    return nothing
end

# ── Sectoral Output Computation ──

"""
    compute_sectoral_output!(pn::ProductionNetwork, aggregate_gdp::Float64)

Distribute aggregate GDP across sectors via Leontief model: x = L × d.
Capacity utilization modulates each sector's share of aggregate demand.
"""
function compute_sectoral_output!(pn::ProductionNetwork, aggregate_gdp::Float64)
    pn.n_sectors == 0 && return nothing
    for (i, s) in enumerate(pn.sectors)
        pn.demand_vector[i] = s.gdp_share * aggregate_gdp * s.capacity_utilization
    end
    # Leontief: gross output = L × final demand
    mul!(pn.output_vector, pn.L, pn.demand_vector)
    for (i, s) in enumerate(pn.sectors)
        s.output = max(pn.output_vector[i], 0.0)
    end
    return nothing
end

# ── Shock Application ──

"""
    apply_sector_shock!(pn::ProductionNetwork, sector_idx::Int, magnitude::Float64)

Apply an exogenous shock to a specific sector. Negative = contraction.
"""
function apply_sector_shock!(pn::ProductionNetwork, sector_idx::Int, magnitude::Float64)
    pn.n_sectors == 0 && return nothing
    1 <= sector_idx <= pn.n_sectors || return nothing
    pn.sectors[sector_idx].direct_shock = magnitude
    pn.shock_vector[sector_idx] = magnitude
    return nothing
end

# ── Supply Chain Shock Propagation (Acemoglu et al. 2012) ──

"""
    propagate_supply_shock!(pn::ProductionNetwork, aggregate_gdp::Float64)

Propagate sector-specific shocks through the Leontief inverse.
Shocked demand → L × d_shocked → indirect effects on all sectors.
Computes aggregate_output_multiplier for feedback to macro GDP.
"""
function propagate_supply_shock!(pn::ProductionNetwork, aggregate_gdp::Float64)
    pn.n_sectors == 0 && return nothing

    # Baseline output (before shocks)
    baseline_total = sum(pn.output_vector)

    # Apply direct shocks to demand
    shocked_demand = copy(pn.demand_vector)
    for (i, s) in enumerate(pn.sectors)
        if s.direct_shock != 0.0
            shocked_demand[i] *= (1.0 + s.direct_shock)
            shocked_demand[i] = max(shocked_demand[i], 0.0)
        end
    end

    # Propagate through Leontief inverse
    shocked_output = pn.L * shocked_demand

    # Compute indirect shocks and update capacity
    for (i, s) in enumerate(pn.sectors)
        baseline_i = pn.output_vector[i]
        if baseline_i > 1e-10
            s.indirect_shock = (shocked_output[i] - baseline_i) / baseline_i - s.direct_shock
        else
            s.indirect_shock = 0.0
        end
        s.total_shock = s.direct_shock + s.indirect_shock
        s.capacity_utilization = clamp(1.0 + s.total_shock, 0.01, 1.2)
        s.output = max(shocked_output[i], 0.0)
    end

    # Aggregate feedback
    shocked_total = sum(s.output for s in pn.sectors)
    pn.aggregate_output_multiplier = baseline_total > 1e-10 ?
        shocked_total / baseline_total : 1.0

    return nothing
end

# ── Supply-Push Propagation (Ghosh 1958, Sprint 30) ──

"""
    propagate_supply_push!(pn::ProductionNetwork, aggregate_gdp::Float64)

Propagate supply-side constraints downstream through the Ghosh inverse.
When a sector's capacity is constrained (direct_shock < 0), all downstream
sectors receiving its output are affected proportionally via G = (I-B)^{-1}.

The supply-push multiplier captures how supply bottlenecks propagate forward
through the production chain — the dual of Leontief demand-pull propagation.

After both demand-pull and supply-push run, the binding constraint is:
    aggregate_output_multiplier = min(demand_pull, supply_push)
"""
function propagate_supply_push!(pn::ProductionNetwork, aggregate_gdp::Float64)
    pn.n_sectors == 0 && return nothing

    # Only propagate if shocks exist
    any_shock = any(s -> s.direct_shock != 0.0, pn.sectors)
    any_shock || return nothing

    # Build primary input (value-added) vector: v_i = x_i - sum_j(z_ji)
    # = x_i * (1 - sum_j B[i,j])  for the supply-push model
    baseline_total = sum(pn.output_vector)

    # Apply supply shocks to primary inputs
    # A negative direct_shock means reduced supply capacity
    shocked_value_added = zeros(pn.n_sectors)
    for (i, s) in enumerate(pn.sectors)
        shocked_value_added[i] = pn.output_vector[i] * (1.0 + s.direct_shock)
        shocked_value_added[i] = max(shocked_value_added[i], 0.0)
    end

    # Propagate downstream through Ghosh inverse: x' = G' * v_shocked
    # G' (transpose) maps supply constraints forward through the chain
    supply_pushed_output = pn.G' * shocked_value_added

    # Compute supply-push multiplier
    pushed_total = sum(max(x, 0.0) for x in supply_pushed_output)
    supply_push_multiplier = baseline_total > 1e-10 ?
        pushed_total / baseline_total : 1.0

    # The binding constraint: min of demand-pull (already computed) and supply-push
    demand_pull_multiplier = pn.aggregate_output_multiplier
    pn.aggregate_output_multiplier = min(demand_pull_multiplier, supply_push_multiplier)

    return nothing
end

# ── Capacity Recovery ──

"""
    recover_capacity!(pn::ProductionNetwork)

Mean-revert capacity_utilization toward 1.0 at sector-specific rates.
Creates K-shaped recovery: ICT fast, hospitality slow.
"""
function recover_capacity!(pn::ProductionNetwork)
    pn.n_sectors == 0 && return nothing
    for s in pn.sectors
        if abs(s.capacity_utilization - 1.0) > 1e-6
            s.capacity_utilization += s.recovery_rate * (1.0 - s.capacity_utilization)
            s.capacity_utilization = clamp(s.capacity_utilization, 0.01, 1.2)
        end
    end
    return nothing
end

# ── Credit Allocation (Bigio & La'O 2020) ──

"""
    compute_credit_allocation!(pn::ProductionNetwork, total_lending::Float64,
                                banking_stress::Float64)

Allocate credit across sectors proportional to output share, constrained
by banking system stress. Under stress, credit allocation tightens —
smaller sectors face binding credit constraints (Bigio & La'O 2020).
"""
function compute_credit_allocation!(pn::ProductionNetwork, total_lending::Float64,
                                     banking_stress::Float64)
    pn.n_sectors == 0 && return nothing
    total_output = sum(s.output for s in pn.sectors)

    for (i, s) in enumerate(pn.sectors)
        output_share = total_output > 1e-10 ? s.output / total_output : s.gdp_share
        # Credit constraint tightens under stress
        s.credit_constraint = clamp(1.0 - banking_stress * 2.0, 0.1, 1.0)
        s.credit_share = output_share * s.credit_constraint
        pn.quarterly_credit_allocation[i] = s.credit_share * total_lending
    end

    # Normalize to ensure sum == total_lending
    alloc_sum = sum(pn.quarterly_credit_allocation)
    if alloc_sum > 1e-10
        pn.quarterly_credit_allocation .*= total_lending / alloc_sum
    end
    return nothing
end

# ── Aggregation Helpers ──

"""Total output across all sectors."""
total_sectoral_output(pn::ProductionNetwork)::Float64 =
    pn.n_sectors > 0 ? sum(s.output for s in pn.sectors) : 0.0

"""Output shares vector (sums to 1.0)."""
function sector_output_shares(pn::ProductionNetwork)::Vector{Float64}
    pn.n_sectors == 0 && return Float64[]
    total = total_sectoral_output(pn)
    total > 1e-10 ? [s.output / total for s in pn.sectors] : [s.gdp_share for s in pn.sectors]
end

"""GDP share for a specific sector."""
sector_gdp_share(pn::ProductionNetwork, idx::Int)::Float64 =
    1 <= idx <= pn.n_sectors ? pn.sectors[idx].gdp_share : 0.0

"""Capacity utilization for a specific sector."""
sector_utilization(pn::ProductionNetwork, idx::Int)::Float64 =
    1 <= idx <= pn.n_sectors ? pn.sectors[idx].capacity_utilization : 1.0

end # module ProductionNetworkMod
