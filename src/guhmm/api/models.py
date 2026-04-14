"""Pydantic response models for GUHMM API — Sprint 36."""

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str = "5.0.0"
    sprint: int = 36


class RunSummary(BaseModel):
    """Summary of a simulation run (Layer 4 registry)."""

    run_id: str
    timestamp_utc: str
    run_type: str
    quarters: int
    seed: int
    validation_id: Optional[str] = None
    sha256: str
    wall_clock_seconds: float = 0.0


class RunDetail(BaseModel):
    """Full run detail including config and results summary."""

    run_id: str
    timestamp_utc: str
    run_type: str
    config: dict[str, Any]
    sfc_verification: dict[str, Any]
    integrity: dict[str, Any]
    wall_clock_seconds: float


class AnalysisResponse(BaseModel):
    """Analysis results for a specific run."""

    run_id: str
    time_series: dict[str, Any]
    final_state: dict[str, Any]
    statistical_tests: Optional[dict[str, Any]] = None
    acceptance_criteria: Optional[dict[str, Any]] = None


class SRMResponse(BaseModel):
    """Full SRM export."""

    srm_version: str
    run_id: str
    timestamp_utc: str
    run_type: str
    environment: dict[str, Any]
    configuration: dict[str, Any]
    results: dict[str, Any]
    sfc_verification: dict[str, Any]
    integrity: dict[str, Any]
    wall_clock_seconds: float


class RunListResponse(BaseModel):
    """Paginated list of runs."""

    runs: list[RunSummary]
    total: int
    offset: int = 0
    limit: int = 50


# ── Sprint 31: Benchmark comparison models ──────────────────────


class BenchmarkEntry(BaseModel):
    """Single benchmark comparison row."""

    benchmark_model: str
    metric_name: str
    guhmm_value: Optional[float] = None
    benchmark_value: Optional[float] = None
    difference: Optional[float] = None
    source_reference: Optional[str] = None


class BenchmarkListResponse(BaseModel):
    """List of benchmark comparisons for a run."""

    run_id: str
    benchmarks: list[BenchmarkEntry]
    total: int


# ── Sprint 31: Monte Carlo distribution models ─────────────────


class DistributionEntry(BaseModel):
    """Monte Carlo distribution summary for one scenario-metric pair."""

    scenario_name: str
    metric_name: str
    mean: Optional[float] = None
    std: Optional[float] = None
    ci_lower: Optional[float] = None
    ci_upper: Optional[float] = None


class DistributionListResponse(BaseModel):
    """List of distributions for a run."""

    run_id: str
    distributions: list[DistributionEntry]
    total: int


# ── Sprint 31: Calibration provenance models ───────────────────


class ProvenanceEntry(BaseModel):
    """Single calibration provenance record."""

    parameter_name: str
    parameter_value: float
    source_type: Optional[str] = None
    source_reference: Optional[str] = None


class ProvenanceListResponse(BaseModel):
    """Provenance chain for a run."""

    run_id: str
    provenance: list[ProvenanceEntry]
    total: int


# ── Sprint 31: Simulation event models ─────────────────────────


class EventEntry(BaseModel):
    """Single simulation event."""

    quarter: int
    event_type: str
    agent_type: Optional[str] = None
    agent_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None


class EventListResponse(BaseModel):
    """List of simulation events for a run."""

    run_id: str
    events: list[EventEntry]
    total: int


# ── Sprint 31: Macro data models ───────────────────────────────


class MacroSourceInfo(BaseModel):
    """Description of a macro data source and its available series."""

    source: str
    series_count: int
    series_ids: list[str]


class MacroSeriesResponse(BaseModel):
    """Time series data from macro_series table."""

    series_id: str
    source: str
    country: Optional[str] = None
    dates: list[date]
    values: list[float]
    unit: Optional[str] = None
    frequency: Optional[str] = None


# ── Sprint 31: Regime classification models ─────────────────────


class RegimeClassifyRequest(BaseModel):
    """Request body for single-quarter regime classification."""

    country: str
    quarter_date: date
    gdp_growth: float
    cpi_inflation: float
    credit_gap: float


class RegimeSequenceRequest(BaseModel):
    """Request body for multi-quarter regime classification."""

    country: str
    quarters: list[date]
    gdp_values: list[float]
    cpi_values: list[float]
    credit_values: list[float]


class RegimeResponse(BaseModel):
    """Regime classification result."""

    country: str
    date: date
    gdp_growth: float
    cpi_inflation: float
    credit_gap: float
    gdp_regime: str
    inflation_regime: str
    credit_regime: str
    composite_code: str
    is_crisis: bool


# ── Sprint 31: Academic view (Layer 3a) ─────────────────────────


class AcademicViewResponse(BaseModel):
    """Layer 3a academic view — publishable, no source code or agent internals.

    Structured per ODD Protocol (Grimm et al. 2006, 2010, 2020),
    TRACE (Schmolke et al. 2010), and FAIR Data Principles (Wilkinson et al. 2016).
    """

    run_id: str
    methodology: dict[str, Any]
    calibration_provenance: list[ProvenanceEntry]
    results: dict[str, Any]
    benchmarks: list[BenchmarkEntry]
    uncertainty: dict[str, Any]
    reproducibility: dict[str, Any]


# ── Sprint 32: Ontology Explorer models ────────────────────────


class InstitutionSummary(BaseModel):
    """Institution list entry for the Ontology Explorer."""

    id: str
    name: str
    acronym: str
    institution_type: str
    tier: int
    jurisdiction: str
    is_gsib: bool = False
    gsib_bucket: Optional[int] = None


class InstitutionDetail(InstitutionSummary):
    """Full institution detail with identifiers."""

    lei: Optional[str] = None
    bic: Optional[str] = None
    notes: Optional[str] = None


class InstitutionListResponse(BaseModel):
    """Paginated institution list."""

    institutions: list[InstitutionSummary]
    total: int
    offset: int = 0
    limit: int = 50


class ParameterSummary(BaseModel):
    """Parameter list entry."""

    id: str
    name: str
    value: Any
    unit: Optional[str] = None
    parameter_type: str
    jurisdiction: str
    legal_basis_name: Optional[str] = None


class ParameterDetail(ParameterSummary):
    """Full parameter detail with legal basis info."""

    legal_basis_id: Optional[str] = None
    legal_basis_citation: Optional[str] = None
    legal_basis_url: Optional[str] = None
    notes: Optional[str] = None


class ParameterListResponse(BaseModel):
    """Paginated parameter list."""

    parameters: list[ParameterSummary]
    total: int
    offset: int = 0
    limit: int = 50


class RelationshipSummary(BaseModel):
    """Relationship list entry with resolved institution names."""

    id: str
    source_acronym: str
    source_name: str
    target_acronym: str
    target_name: str
    relationship_type: str
    value: Optional[float] = None
    notes: Optional[str] = None


class RelationshipListResponse(BaseModel):
    """Paginated relationship list."""

    relationships: list[RelationshipSummary]
    total: int
    offset: int = 0
    limit: int = 50


class LegalBasisSummary(BaseModel):
    """Legal basis list entry."""

    id: str
    name: str
    citation: Optional[str] = None
    document_type: str
    jurisdiction: str
    effective_date: Optional[str] = None
    url: Optional[str] = None


class LegalBasisDetail(LegalBasisSummary):
    """Legal basis detail with linked parameters."""

    parameters: list[ParameterSummary] = []


class LegalBasisListResponse(BaseModel):
    """Paginated legal basis list."""

    legal_bases: list[LegalBasisSummary]
    total: int
    offset: int = 0
    limit: int = 50


class OntologySummaryResponse(BaseModel):
    """Aggregate ontology statistics for the dashboard."""

    total_institutions: int
    total_parameters: int
    total_relationships: int
    total_legal_bases: int
    gsib_count: int
    institutions_by_tier: dict[str, int]
    institutions_by_type: dict[str, int]
    institutions_by_jurisdiction: dict[str, int]


# ── Sprint 33: Network Visualizer models ─────────────────────────


class NetworkNode(BaseModel):
    """Node in the network graph (institution with optional metrics)."""

    id: str
    label: str
    acronym: str
    institution_type: str
    tier: int
    jurisdiction: str
    is_gsib: bool = False
    gsib_bucket: Optional[int] = None
    degree: int = 0
    pagerank: Optional[float] = None
    betweenness: Optional[float] = None
    community: Optional[int] = None


class NetworkEdge(BaseModel):
    """Edge in the network graph (relationship between institutions)."""

    id: str
    source: str
    target: str
    relationship_type: str
    value: Optional[float] = None
    notes: Optional[str] = None


class NetworkGraphResponse(BaseModel):
    """Full network graph with nodes, edges, and metadata."""

    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    metadata: dict[str, Any]


class CentralityResult(BaseModel):
    """Centrality scores for a single institution."""

    id: str
    acronym: str
    name: str
    pagerank: float = 0.0
    betweenness: float = 0.0
    degree: int = 0


class CentralityResponse(BaseModel):
    """Centrality scores for all institutions."""

    algorithm: str
    results: list[CentralityResult]
    total: int


class CommunityResult(BaseModel):
    """Community assignment for a single institution."""

    id: str
    acronym: str
    name: str
    community: int
    institution_type: str
    tier: int
    jurisdiction: str


class CommunityResponse(BaseModel):
    """Community detection results."""

    algorithm: str
    community_count: int
    results: list[CommunityResult]
    total: int


class ContagionPathNode(BaseModel):
    """Single node in a contagion path."""

    id: str
    acronym: str
    name: str
    institution_type: str
    tier: int
    step: int


class ContagionPathEdge(BaseModel):
    """Single edge in a contagion path."""

    source_acronym: str
    target_acronym: str
    relationship_type: str
    step: int


class ContagionPath(BaseModel):
    """A single contagion path from source to target."""

    path_index: int
    length: int
    nodes: list[ContagionPathNode]
    edges: list[ContagionPathEdge]


class ContagionPathResponse(BaseModel):
    """Contagion path analysis between two institutions."""

    source_id: str
    target_id: str
    paths: list[ContagionPath]
    total_paths: int


class NeighborhoodNode(BaseModel):
    """Node in an ego network neighborhood."""

    id: str
    acronym: str
    name: str
    institution_type: str
    tier: int
    jurisdiction: str
    is_gsib: bool = False
    relationship_to_center: Optional[str] = None
    direction: Optional[str] = None


class NeighborhoodResponse(BaseModel):
    """Ego network for a selected institution."""

    center_id: str
    center_acronym: str
    hops: int
    neighbors: list[NeighborhoodNode]
    edges: list[NetworkEdge]
    total_neighbors: int


# ── Sprint 34: Risk Analytics models ───────────────────────────


class OptionPriceResponse(BaseModel):
    """Black-Scholes option pricing result."""

    option_type: str
    spot: float
    strike: float
    time_to_expiry: float
    risk_free_rate: float
    volatility: float
    price: float


class GreeksResponse(BaseModel):
    """Option Greeks (Hull 2021)."""

    option_type: str
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


class VaRResponse(BaseModel):
    """Value-at-Risk and Expected Shortfall results."""

    run_id: str
    var_95: float
    var_99: float
    cvar_95: float
    cvar_99: float
    method: str


class SRISKEntry(BaseModel):
    """SRISK for a single institution (Brownlees & Engle 2017)."""

    institution_id: str
    institution_name: str
    jurisdiction: str
    equity: float
    debt: float
    lrmes: float
    srisk: float
    srisk_pct: float


class CoVaREntry(BaseModel):
    """CoVaR for a single institution (Adrian & Brunnermeier 2016)."""

    institution_id: str
    institution_name: str
    covar_95: float
    delta_covar_95: float


class MESEntry(BaseModel):
    """Marginal Expected Shortfall (Acharya et al. 2017)."""

    institution_id: str
    institution_name: str
    mes: float


class SystemicRiskResponse(BaseModel):
    """Complete systemic risk report for all G-SIBs."""

    srisk: list[SRISKEntry]
    covar: list[CoVaREntry]
    mes: list[MESEntry]
    total_srisk: float
    system_var_95: float


# ── Sprint 34: Export models ───────────────────────────────────


class ExportResponse(BaseModel):
    """Regulatory export result metadata."""

    format_name: str
    filename: str
    row_count: int
    content_type: str


class GovernmentViewResponse(BaseModel):
    """Layer 3c government view — official, tamper-evident."""

    classification: str
    run_id: str
    format_version: str
    model: dict[str, Any]
    scenario: dict[str, Any]
    policy_inputs: dict[str, Any]
    policy_outputs: dict[str, Any]
    time_series: dict[str, Any]
    sfc_verification: dict[str, Any]
    integrity: dict[str, Any]
    open_data_formats: list[str]
    limitations: list[str]


# ── Sprint 34: Simulation Lab models ──────────────────────────


class SimulationParameter(BaseModel):
    """Tunable simulation parameter with bounds."""

    name: str
    label: str
    description: str
    default: float
    min_value: float
    max_value: float
    step: float
    unit: str


class CounterfactualRequest(BaseModel):
    """Request body for counterfactual simulation."""

    base_scenario: str = "baseline"
    parameter_overrides: dict[str, float] = {}
    quarters: int = 80


class CounterfactualResponse(BaseModel):
    """Counterfactual simulation comparison."""

    base_scenario: str
    modified_parameters: dict[str, float]
    baseline_summary: dict[str, float]
    counterfactual_summary: dict[str, float]
    delta: dict[str, float]


# ── Sprint 35: Commercial security models ────────────────────


class CommercialViewResponse(BaseModel):
    """Layer 3b commercial view — watermarked + perturbed.

    IP-protected: output perturbation (Dwork & Roth 2014) +
    watermarking (Agrawal & Kiernan 2002).
    """

    run_id: str
    client_id: str
    data: dict[str, float]
    watermark_id: str
    fields_marked: int
    total_fields: int
    epsilon_spent: float
    epsilon_remaining: float


class EpsilonBudgetResponse(BaseModel):
    """Client privacy budget status (sequential composition theorem)."""

    client_id: str
    total_epsilon: float
    max_epsilon: float
    queries: int
    remaining: float


class SavedScenarioResponse(BaseModel):
    """Persisted named scenario."""

    scenario_id: str
    name: str
    description: str
    parameters: dict[str, float]
    created_at: str


class ScenarioComparisonResponse(BaseModel):
    """Comparison of multiple saved scenarios."""

    scenarios: list[dict[str, Any]]
    metrics: list[str]
    comparison_matrix: dict[str, dict[str, float]]


# ── Sprint 36: Scenario Pipeline models ────────────────────────


class ScenarioLibraryEntry(BaseModel):
    """Single scenario from the historical library."""

    id: str
    name: str
    description: str
    date_range: list[str]
    severity: str
    region: str
    pillars_tested: int
    acceptance_criteria_count: int


class ScenarioDetailResponse(BaseModel):
    """Full scenario detail including data mappings and criteria."""

    id: str
    name: str
    description: str
    date_range: list[str]
    pre_crisis_end: Optional[str] = None
    crisis_peak: Optional[str] = None
    severity: str
    region: str
    pillars_tested: list[int]
    data_mappings: list[dict[str, Any]]
    initial_conditions: dict[str, float]
    acceptance_criteria: list[dict[str, Any]]
    calibration_targets: dict[str, float]
    notes: str = ""


class ScenarioRunRequest(BaseModel):
    """Request to run a historical scenario."""

    scenario_id: str = Field(..., pattern=r"^[a-z0-9_]{3,50}$")
    replications: int = Field(default=100, ge=1, le=5000)
    quarters: Optional[int] = Field(default=None, ge=4, le=160)


class PipelineJobSummary(BaseModel):
    """Summary of a running/completed pipeline job."""

    job_id: str
    scenario_id: str
    scenario_name: str
    status: str
    overall_verdict: str
    wall_clock_seconds: float
    started_at: str
    completed_at: Optional[str] = None


class PipelineStageResponse(BaseModel):
    """Single stage result in the pipeline."""

    stage: str
    success: bool
    duration_seconds: float
    message: str = ""


class ValidationVerdictResponse(BaseModel):
    """Validation result for a single acceptance criterion."""

    criterion: str
    metric: str
    expected: float
    actual: float
    passed: bool
    description: str = ""


class PipelineResultResponse(BaseModel):
    """Complete pipeline execution result."""

    job_id: str
    scenario_id: str
    scenario_name: str
    status: str
    started_at: str
    completed_at: Optional[str] = None
    wall_clock_seconds: float
    stages: list[PipelineStageResponse]
    calibrated_params: dict[str, float]
    simulation_summary: dict[str, float]
    validation_verdicts: list[ValidationVerdictResponse]
    overall_verdict: str
    pass_count: int
    fail_count: int
    total_criteria: int
    srm_hash: str
    error: Optional[str] = None


class TrajectoryResponse(BaseModel):
    """Percentile trajectory bands for a scenario run."""

    job_id: str
    scenario_id: str
    quarters: int
    metrics: dict[str, dict[str, list[float]]]


class CalibrationParameterResponse(BaseModel):
    """Calibration parameter with bounds and metadata."""

    name: str
    description: str
    group: str
    default: float
    min_value: float
    max_value: float
    unit: str
