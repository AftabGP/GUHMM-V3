/**
 * Typed fetch wrapper for GUHMM API.
 * All endpoints are GET-only reads from the evidence system.
 */

const BASE = "/api/v1";

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

// ── Health ────────────────────────────────────────────────────────

export interface HealthResponse {
  status: string;
  version: string;
  sprint: number;
}

export function fetchHealth(): Promise<HealthResponse> {
  return fetchJson("/health");
}

// ── Runs ──────────────────────────────────────────────────────────

export interface RunSummary {
  run_id: string;
  timestamp_utc: string;
  run_type: string;
  quarters: number;
  seed: number;
  validation_id: string | null;
  sha256: string;
  wall_clock_seconds: number;
}

export interface RunListResponse {
  runs: RunSummary[];
  total: number;
  offset: number;
  limit: number;
}

export interface RunDetail {
  run_id: string;
  timestamp_utc: string;
  run_type: string;
  config: Record<string, unknown>;
  sfc_verification: Record<string, unknown>;
  integrity: Record<string, unknown>;
  wall_clock_seconds: number;
}

export interface AnalysisResponse {
  run_id: string;
  time_series: Record<string, unknown>;
  final_state: Record<string, unknown>;
  statistical_tests: Record<string, unknown> | null;
  acceptance_criteria: Record<string, unknown> | null;
}

export function fetchRuns(
  offset = 0,
  limit = 50,
  runType?: string,
): Promise<RunListResponse> {
  let path = `/runs?offset=${offset}&limit=${limit}`;
  if (runType) path += `&run_type=${encodeURIComponent(runType)}`;
  return fetchJson(path);
}

export function fetchRunDetail(runId: string): Promise<RunDetail> {
  return fetchJson(`/runs/${encodeURIComponent(runId)}`);
}

export function fetchAnalysis(runId: string): Promise<AnalysisResponse> {
  return fetchJson(`/runs/${encodeURIComponent(runId)}/analysis`);
}

// ── Benchmarks ────────────────────────────────────────────────────

export interface BenchmarkEntry {
  benchmark_model: string;
  metric_name: string;
  guhmm_value: number | null;
  benchmark_value: number | null;
  difference: number | null;
  source_reference: string | null;
}

export interface BenchmarkListResponse {
  run_id: string;
  benchmarks: BenchmarkEntry[];
  total: number;
}

export function fetchBenchmarks(runId: string): Promise<BenchmarkListResponse> {
  return fetchJson(`/runs/${encodeURIComponent(runId)}/benchmarks`);
}

// ── Distributions ─────────────────────────────────────────────────

export interface DistributionEntry {
  scenario_name: string;
  metric_name: string;
  mean: number | null;
  std: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
}

export interface DistributionListResponse {
  run_id: string;
  distributions: DistributionEntry[];
  total: number;
}

export function fetchDistributions(
  runId: string,
): Promise<DistributionListResponse> {
  return fetchJson(`/runs/${encodeURIComponent(runId)}/distributions`);
}

// ── Events ────────────────────────────────────────────────────────

export interface EventEntry {
  quarter: number;
  event_type: string;
  agent_type: string | null;
  agent_id: string | null;
  details: Record<string, unknown> | null;
}

export interface EventListResponse {
  run_id: string;
  events: EventEntry[];
  total: number;
}

export function fetchEvents(runId: string): Promise<EventListResponse> {
  return fetchJson(`/runs/${encodeURIComponent(runId)}/events`);
}

// ── Ontology ──────────────────────────────────────────────────────

export interface OntologySummaryResponse {
  total_institutions: number;
  total_parameters: number;
  total_relationships: number;
  total_legal_bases: number;
  gsib_count: number;
  institutions_by_tier: Record<string, number>;
  institutions_by_type: Record<string, number>;
  institutions_by_jurisdiction: Record<string, number>;
}

export interface InstitutionSummary {
  id: string;
  name: string;
  acronym: string;
  institution_type: string;
  tier: number;
  jurisdiction: string;
  is_gsib: boolean;
  gsib_bucket: number | null;
}

export interface InstitutionDetail extends InstitutionSummary {
  lei: string | null;
  bic: string | null;
  notes: string | null;
}

export interface InstitutionListResponse {
  institutions: InstitutionSummary[];
  total: number;
  offset: number;
  limit: number;
}

export interface ParameterSummary {
  id: string;
  name: string;
  value: unknown;
  unit: string | null;
  parameter_type: string;
  jurisdiction: string;
  legal_basis_name: string | null;
}

export interface ParameterDetail extends ParameterSummary {
  legal_basis_id: string | null;
  legal_basis_citation: string | null;
  legal_basis_url: string | null;
  notes: string | null;
}

export interface ParameterListResponse {
  parameters: ParameterSummary[];
  total: number;
  offset: number;
  limit: number;
}

export interface RelationshipSummary {
  id: string;
  source_acronym: string;
  source_name: string;
  target_acronym: string;
  target_name: string;
  relationship_type: string;
  value: number | null;
  notes: string | null;
}

export interface RelationshipListResponse {
  relationships: RelationshipSummary[];
  total: number;
  offset: number;
  limit: number;
}

export interface LegalBasisSummary {
  id: string;
  name: string;
  citation: string | null;
  document_type: string;
  jurisdiction: string;
  effective_date: string | null;
  url: string | null;
}

export interface LegalBasisDetail extends LegalBasisSummary {
  parameters: ParameterSummary[];
}

export interface LegalBasisListResponse {
  legal_bases: LegalBasisSummary[];
  total: number;
  offset: number;
  limit: number;
}

export function fetchOntologySummary(): Promise<OntologySummaryResponse> {
  return fetchJson("/ontology/summary");
}

export function fetchInstitutions(
  params: {
    tier?: number;
    jurisdiction?: string;
    institution_type?: string;
    is_gsib?: boolean;
    search?: string;
    offset?: number;
    limit?: number;
  } = {},
): Promise<InstitutionListResponse> {
  const sp = new URLSearchParams();
  if (params.tier != null) sp.set("tier", String(params.tier));
  if (params.jurisdiction) sp.set("jurisdiction", params.jurisdiction);
  if (params.institution_type)
    sp.set("institution_type", params.institution_type);
  if (params.is_gsib != null) sp.set("is_gsib", String(params.is_gsib));
  if (params.search) sp.set("search", params.search);
  sp.set("offset", String(params.offset ?? 0));
  sp.set("limit", String(params.limit ?? 50));
  return fetchJson(`/ontology/institutions?${sp}`);
}

export function fetchInstitutionDetail(
  id: string,
): Promise<InstitutionDetail> {
  return fetchJson(`/ontology/institutions/${encodeURIComponent(id)}`);
}

export function fetchParameters(
  params: {
    parameter_type?: string;
    jurisdiction?: string;
    offset?: number;
    limit?: number;
  } = {},
): Promise<ParameterListResponse> {
  const sp = new URLSearchParams();
  if (params.parameter_type) sp.set("parameter_type", params.parameter_type);
  if (params.jurisdiction) sp.set("jurisdiction", params.jurisdiction);
  sp.set("offset", String(params.offset ?? 0));
  sp.set("limit", String(params.limit ?? 50));
  return fetchJson(`/ontology/parameters?${sp}`);
}

export function fetchParameterDetail(id: string): Promise<ParameterDetail> {
  return fetchJson(`/ontology/parameters/${encodeURIComponent(id)}`);
}

export function fetchRelationships(
  params: {
    relationship_type?: string;
    offset?: number;
    limit?: number;
  } = {},
): Promise<RelationshipListResponse> {
  const sp = new URLSearchParams();
  if (params.relationship_type)
    sp.set("relationship_type", params.relationship_type);
  sp.set("offset", String(params.offset ?? 0));
  sp.set("limit", String(params.limit ?? 50));
  return fetchJson(`/ontology/relationships?${sp}`);
}

export function fetchLegalBases(
  params: {
    jurisdiction?: string;
    document_type?: string;
    offset?: number;
    limit?: number;
  } = {},
): Promise<LegalBasisListResponse> {
  const sp = new URLSearchParams();
  if (params.jurisdiction) sp.set("jurisdiction", params.jurisdiction);
  if (params.document_type) sp.set("document_type", params.document_type);
  sp.set("offset", String(params.offset ?? 0));
  sp.set("limit", String(params.limit ?? 50));
  return fetchJson(`/ontology/legal-bases?${sp}`);
}

export function fetchLegalBasisDetail(id: string): Promise<LegalBasisDetail> {
  return fetchJson(`/ontology/legal-bases/${encodeURIComponent(id)}`);
}

// ── Network Visualizer (Sprint 33) ──────────────────────────────

export interface NetworkNode {
  id: string;
  label: string;
  acronym: string;
  institution_type: string;
  tier: number;
  jurisdiction: string;
  is_gsib: boolean;
  gsib_bucket: number | null;
  degree: number;
  pagerank: number | null;
  betweenness: number | null;
  community: number | null;
}

export interface NetworkEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
  value: number | null;
  notes: string | null;
}

export interface NetworkGraphResponse {
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  metadata: Record<string, unknown>;
}

export interface CentralityResult {
  id: string;
  acronym: string;
  name: string;
  pagerank: number;
  betweenness: number;
  degree: number;
}

export interface CentralityResponse {
  algorithm: string;
  results: CentralityResult[];
  total: number;
}

export interface CommunityResult {
  id: string;
  acronym: string;
  name: string;
  community: number;
  institution_type: string;
  tier: number;
  jurisdiction: string;
}

export interface CommunityResponse {
  algorithm: string;
  community_count: number;
  results: CommunityResult[];
  total: number;
}

export interface ContagionPathNode {
  id: string;
  acronym: string;
  name: string;
  institution_type: string;
  tier: number;
  step: number;
}

export interface ContagionPathEdge {
  source_acronym: string;
  target_acronym: string;
  relationship_type: string;
  step: number;
}

export interface ContagionPath {
  path_index: number;
  length: number;
  nodes: ContagionPathNode[];
  edges: ContagionPathEdge[];
}

export interface ContagionPathResponse {
  source_id: string;
  target_id: string;
  paths: ContagionPath[];
  total_paths: number;
}

export interface NeighborhoodNode {
  id: string;
  acronym: string;
  name: string;
  institution_type: string;
  tier: number;
  jurisdiction: string;
  is_gsib: boolean;
  relationship_to_center: string | null;
  direction: string | null;
}

export interface NeighborhoodResponse {
  center_id: string;
  center_acronym: string;
  hops: number;
  neighbors: NeighborhoodNode[];
  edges: NetworkEdge[];
  total_neighbors: number;
}

export function fetchNetworkGraph(
  params: {
    tier?: number;
    min_tier?: number;
    max_tier?: number;
    jurisdiction?: string;
    institution_type?: string;
    relationship_type?: string;
    include_centrality?: boolean;
  } = {},
): Promise<NetworkGraphResponse> {
  const sp = new URLSearchParams();
  if (params.tier != null) sp.set("tier", String(params.tier));
  if (params.min_tier != null) sp.set("min_tier", String(params.min_tier));
  if (params.max_tier != null) sp.set("max_tier", String(params.max_tier));
  if (params.jurisdiction) sp.set("jurisdiction", params.jurisdiction);
  if (params.institution_type) sp.set("institution_type", params.institution_type);
  if (params.relationship_type) sp.set("relationship_type", params.relationship_type);
  if (params.include_centrality) sp.set("include_centrality", "true");
  return fetchJson(`/network/graph?${sp}`);
}

export function fetchCentrality(
  algorithm: string = "all",
): Promise<CentralityResponse> {
  return fetchJson(`/network/centrality?algorithm=${encodeURIComponent(algorithm)}`);
}

export function fetchCommunities(): Promise<CommunityResponse> {
  return fetchJson("/network/communities");
}

export function fetchContagionPath(
  source: string,
  target: string,
  k: number = 3,
): Promise<ContagionPathResponse> {
  const sp = new URLSearchParams();
  sp.set("source", source);
  sp.set("target", target);
  sp.set("k", String(k));
  return fetchJson(`/network/contagion-path?${sp}`);
}

export function fetchNeighborhood(
  nodeId: string,
  hops: number = 1,
): Promise<NeighborhoodResponse> {
  return fetchJson(
    `/network/node/${encodeURIComponent(nodeId)}/neighborhood?hops=${hops}`,
  );
}

// ── Risk Analytics (Sprint 34) ────────────────────────────────────

export interface OptionPriceResponse {
  option_type: string;
  spot: number;
  strike: number;
  time_to_expiry: number;
  risk_free_rate: number;
  volatility: number;
  price: number;
}

export interface GreeksResponse {
  option_type: string;
  delta: number;
  gamma: number;
  vega: number;
  theta: number;
  rho: number;
}

export interface VaRResponse {
  run_id: string;
  var_95: number;
  var_99: number;
  cvar_95: number;
  cvar_99: number;
  method: string;
}

export interface SRISKEntry {
  institution_id: string;
  institution_name: string;
  jurisdiction: string;
  equity: number;
  debt: number;
  lrmes: number;
  srisk: number;
  srisk_pct: number;
}

export interface CoVaREntry {
  institution_id: string;
  institution_name: string;
  covar_95: number;
  delta_covar_95: number;
}

export interface MESEntry {
  institution_id: string;
  institution_name: string;
  mes: number;
}

export interface SystemicRiskResponse {
  srisk: SRISKEntry[];
  covar: CoVaREntry[];
  mes: MESEntry[];
  total_srisk: number;
  system_var_95: number;
}

export interface SimulationParameter {
  name: string;
  label: string;
  description: string;
  default: number;
  min_value: number;
  max_value: number;
  step: number;
  unit: string;
}

export interface CounterfactualResponse {
  base_scenario: string;
  modified_parameters: Record<string, number>;
  baseline_summary: Record<string, number>;
  counterfactual_summary: Record<string, number>;
  delta: Record<string, number>;
}

export interface GovernmentViewResponse {
  classification: string;
  run_id: string;
  format_version: string;
  model: Record<string, unknown>;
  scenario: Record<string, unknown>;
  policy_inputs: Record<string, unknown>;
  policy_outputs: Record<string, unknown>;
  time_series: Record<string, unknown>;
  sfc_verification: Record<string, unknown>;
  integrity: Record<string, unknown>;
  open_data_formats: string[];
  limitations: string[];
}

export function fetchOptionPrice(params: {
  spot: number;
  strike: number;
  time_to_expiry: number;
  risk_free_rate?: number;
  volatility: number;
  option_type?: string;
}): Promise<OptionPriceResponse> {
  const sp = new URLSearchParams();
  sp.set("spot", String(params.spot));
  sp.set("strike", String(params.strike));
  sp.set("time_to_expiry", String(params.time_to_expiry));
  if (params.risk_free_rate != null) sp.set("risk_free_rate", String(params.risk_free_rate));
  sp.set("volatility", String(params.volatility));
  if (params.option_type) sp.set("option_type", params.option_type);
  return fetchJson(`/risk/options/price?${sp}`);
}

export function fetchGreeks(params: {
  spot: number;
  strike: number;
  time_to_expiry: number;
  risk_free_rate?: number;
  volatility: number;
  option_type?: string;
}): Promise<GreeksResponse> {
  const sp = new URLSearchParams();
  sp.set("spot", String(params.spot));
  sp.set("strike", String(params.strike));
  sp.set("time_to_expiry", String(params.time_to_expiry));
  if (params.risk_free_rate != null) sp.set("risk_free_rate", String(params.risk_free_rate));
  sp.set("volatility", String(params.volatility));
  if (params.option_type) sp.set("option_type", params.option_type);
  return fetchJson(`/risk/options/greeks?${sp}`);
}

export function fetchSystemicRisk(): Promise<SystemicRiskResponse> {
  return fetchJson("/risk/systemic");
}

export function fetchSimulationParameters(): Promise<SimulationParameter[]> {
  return fetchJson("/simulation/parameters");
}

export function fetchScenarioPresets(): Promise<Record<string, Record<string, number>>> {
  return fetchJson("/simulation/presets");
}

export async function postCounterfactual(body: {
  base_scenario: string;
  parameter_overrides: Record<string, number>;
}): Promise<CounterfactualResponse> {
  const res = await fetch(`${BASE}/simulation/counterfactual`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<CounterfactualResponse>;
}

// ── Sprint 35: Saved Scenarios ──────────────────────────────────

export interface SavedScenarioResponse {
  scenario_id: string;
  name: string;
  description: string;
  parameters: Record<string, number>;
  created_at: string;
}

export interface ScenarioComparisonResponse {
  scenarios: Array<{ scenario_id: string; name: string }>;
  metrics: string[];
  comparison_matrix: Record<string, Record<string, number>>;
}

export async function postSaveScenario(body: {
  name: string;
  description: string;
  parameters: Record<string, number>;
}): Promise<SavedScenarioResponse> {
  const res = await fetch(`${BASE}/simulation/scenarios/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<SavedScenarioResponse>;
}

export function fetchSavedScenarios(): Promise<SavedScenarioResponse[]> {
  return fetchJson("/simulation/scenarios");
}

// ── Sprint 36: Scenario Pipeline ──────────────────────────────────

export interface ScenarioLibraryEntry {
  id: string;
  name: string;
  description: string;
  date_range: [string, string];
  severity: string;
  region: string;
  pillars_tested: number;
  acceptance_criteria_count: number;
}

export interface PipelineJobSummary {
  job_id: string;
  scenario_id: string;
  scenario_name: string;
  status: string;
  overall_verdict: string;
  wall_clock_seconds: number;
  started_at: string;
  completed_at: string | null;
}

export interface PipelineStageResult {
  stage: string;
  success: boolean;
  duration_seconds: number;
  message: string;
}

export interface ValidationVerdict {
  criterion: string;
  metric: string;
  expected: number;
  actual: number;
  passed: boolean;
  description: string;
}

export interface PipelineResultResponse {
  job_id: string;
  scenario_id: string;
  scenario_name: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  wall_clock_seconds: number;
  stages: PipelineStageResult[];
  calibrated_params: Record<string, number>;
  simulation_summary: Record<string, number>;
  validation_verdicts: ValidationVerdict[];
  overall_verdict: string;
  pass_count: number;
  fail_count: number;
  total_criteria: number;
  srm_hash: string;
  error: string | null;
}

export interface TrajectoryResponse {
  job_id: string;
  scenario_id: string;
  quarters: number;
  metrics: Record<string, Record<string, number[]>>;
}

export function fetchScenarioLibrary(params?: {
  severity?: string;
  region?: string;
}): Promise<ScenarioLibraryEntry[]> {
  const sp = new URLSearchParams();
  if (params?.severity) sp.set("severity", params.severity);
  if (params?.region) sp.set("region", params.region);
  const qs = sp.toString();
  return fetchJson(`/scenarios${qs ? `?${qs}` : ""}`);
}

export function fetchScenarioDetail(
  scenarioId: string,
): Promise<Record<string, unknown>> {
  return fetchJson(`/scenarios/${encodeURIComponent(scenarioId)}`);
}

export async function postRunScenario(body: {
  scenario_id: string;
  replications?: number;
  quarters?: number;
}): Promise<PipelineJobSummary> {
  const res = await fetch(`${BASE}/scenarios/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<PipelineJobSummary>;
}

export function fetchJobStatus(jobId: string): Promise<PipelineJobSummary> {
  return fetchJson(`/scenarios/jobs/${encodeURIComponent(jobId)}/status`);
}

export function fetchJobResults(jobId: string): Promise<PipelineResultResponse> {
  return fetchJson(`/scenarios/jobs/${encodeURIComponent(jobId)}/results`);
}

export function fetchJobTrajectories(jobId: string): Promise<TrajectoryResponse> {
  return fetchJson(`/scenarios/jobs/${encodeURIComponent(jobId)}/trajectories`);
}

export function fetchPipelineJobs(): Promise<PipelineJobSummary[]> {
  return fetchJson("/scenarios/jobs");
}

// ── Validation Campaign (Sprint 37) ──────────────────────────────

export interface CrisisResultResponse {
  scenario_id: string;
  guhmm_rmse: number;
  rw_rmse: number;
  ar1_rmse: number;
  mean_rmse: number;
  guhmm_wins: boolean;
  best_model: string;
  crps_score: number;
  cohens_d: number;
  dm_statistic: number;
  dm_pvalue: number;
  statistically_significant: boolean;
  pass_verdict: boolean;
}

export interface CampaignStatusResponse {
  campaign_id: string;
  state: string;
  scenarios_total: number;
  scenarios_complete: number;
  current_scenario: string;
  started_at: string;
  completed_at: string;
  wall_clock_seconds: number;
  batting_average: number;
  auroc: number;
  aggregate_crps: number;
  per_crisis: CrisisResultResponse[];
}

export interface BattingAverageResponse {
  batting_average: number;
  scenarios_evaluated: number;
  wins: number;
  losses: number;
  auroc: number;
  aggregate_crps: number;
  confidence_interval: [number, number];
}

export interface BenchmarkComparisonResponse {
  per_crisis: CrisisResultResponse[];
  n_scenarios: number;
  overall_guhmm_win_rate: number;
}

export interface CrossValidationMatrixResponse {
  matrix: number[][];
  scenario_ids: string[];
  n_scenarios: number;
  mean_diagonal: number;
  mean_off_diagonal: number;
}

export interface ComputeStatusResponse {
  cpu_threads: number;
  cpu_logical_cores: number;
  gpu_available: boolean;
  gpu_name: string;
  parallelism_mode: string;
  estimated_speedup: string;
}

export function fetchCampaignStatus(
  campaignId?: string,
): Promise<CampaignStatusResponse> {
  const qs = campaignId ? `?campaign_id=${encodeURIComponent(campaignId)}` : "";
  return fetchJson(`/validation/campaign/status${qs}`);
}

export function fetchBattingAverage(): Promise<BattingAverageResponse> {
  return fetchJson("/validation/batting-average");
}

export function fetchBenchmarkComparison(): Promise<BenchmarkComparisonResponse> {
  return fetchJson("/validation/benchmark-comparison");
}

export function fetchCrossValidationMatrix(): Promise<CrossValidationMatrixResponse> {
  return fetchJson("/validation/matrix");
}

export function fetchComputeStatus(): Promise<ComputeStatusResponse> {
  return fetchJson("/compute/status");
}

export async function postStartCampaign(body: {
  n_replications?: number;
  scenarios?: string;
}): Promise<{ campaign_id: string; state: string; scenarios_total: number; message: string }> {
  const params = new URLSearchParams();
  if (body.n_replications) params.set("n_replications", String(body.n_replications));
  if (body.scenarios) params.set("scenarios", body.scenarios);
  const res = await fetch(`${BASE}/validation/campaign?${params}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json();
}

// ── Sprint 38: Live Monitoring + Early Warning ──

export interface EWSIndicatorResponse {
  credit_gap: number;
  dsr: number;
  hpi_deviation: number;
  srisk_share: number;
  minsky_stage: string;
  vix: number;
  gar_5th: number;
}

export interface TrafficLightResponse {
  composite: string;
  credit_gap: string;
  dsr: string;
  hpi_deviation: string;
  srisk_share: string;
  minsky: string;
  vix: string;
  n_red: number;
  n_amber: number;
  n_green: number;
}

export interface RegimeResponse {
  gdp_regime: string;
  inflation_regime: string;
  credit_regime: string;
  composite_code: string;
  is_crisis: boolean;
}

export interface PatternMatchResponse {
  crisis_id: string;
  crisis_name: string;
  similarity: number;
  dtw_distance: number;
  rank: number;
}

export interface CountryMonitoringResponse {
  country_code: string;
  country_name: string;
  tier: string;
  timestamp: string;
  regime: RegimeResponse;
  ews_indicators: EWSIndicatorResponse;
  traffic_light: TrafficLightResponse;
  pattern_matches: PatternMatchResponse[];
  forward_projection: Record<string, unknown>;
}

export interface MonitoringOverviewResponse {
  countries: CountryMonitoringResponse[];
  last_update: string | null;
  total_countries: number;
  countries_red: number;
  countries_amber: number;
  countries_green: number;
}

export interface TrafficLightGridEntry {
  country_code: string;
  country_name: string;
  tier: string;
  composite: string;
  credit_gap: string;
  dsr: string;
  hpi_deviation: string;
  srisk_share: string;
  minsky: string;
  vix: string;
}

export interface TrafficLightGridResponse {
  countries: TrafficLightGridEntry[];
  indicators: string[];
}

export interface AlertResponse {
  alert_id: string;
  timestamp: string;
  country_code: string;
  level: string;
  indicator: string;
  message: string;
  previous_light: string;
  current_light: string;
  value: number;
}

export interface AlertListResponse {
  alerts: AlertResponse[];
  total: number;
}

export interface ForwardProjectionResponse {
  country_code: string;
  horizon_quarters: number;
  metrics: Record<string, { p5: number[]; p25?: number[]; p50: number[]; p75?: number[]; p95: number[] }>;
}

export interface IngestionSourceStatus {
  frequency: string;
  interval_seconds: number;
  series_count: number;
  last_fetch: string | null;
  last_success: boolean | null;
  last_duration_seconds: number | null;
}

export interface IngestionStatusResponse {
  running: boolean;
  sources: Record<string, IngestionSourceStatus>;
  total_log_entries: number;
}

export interface IngestionTriggerResponse {
  triggered: boolean;
  sources_fetched: number;
  results: { source: string; success: boolean; series_fetched: number; duration_seconds: number }[];
}

export function fetchMonitoringState(): Promise<MonitoringOverviewResponse> {
  return fetchJson("/monitoring/state");
}

export function fetchCountryState(countryCode: string): Promise<CountryMonitoringResponse> {
  return fetchJson(`/monitoring/state/${encodeURIComponent(countryCode)}`);
}

export function fetchTrafficLightGrid(): Promise<TrafficLightGridResponse> {
  return fetchJson("/monitoring/traffic-lights");
}

export function fetchTrafficLightDetail(countryCode: string): Promise<Record<string, unknown>> {
  return fetchJson(`/monitoring/traffic-lights/${encodeURIComponent(countryCode)}`);
}

export function fetchAlerts(opts?: {
  country_code?: string;
  level?: string;
  limit?: number;
}): Promise<AlertListResponse> {
  const params = new URLSearchParams();
  if (opts?.country_code) params.set("country_code", opts.country_code);
  if (opts?.level) params.set("level", opts.level);
  if (opts?.limit) params.set("limit", String(opts.limit));
  const qs = params.toString();
  return fetchJson(`/monitoring/alerts${qs ? `?${qs}` : ""}`);
}

export function fetchForwardProjection(
  countryCode: string,
  horizon?: number,
): Promise<ForwardProjectionResponse> {
  const qs = horizon ? `?horizon=${horizon}` : "";
  return fetchJson(`/monitoring/forward/${encodeURIComponent(countryCode)}${qs}`);
}

export function fetchPatternMatch(countryCode: string): Promise<{
  country_code: string;
  matches: PatternMatchResponse[];
}> {
  return fetchJson(`/monitoring/pattern-match/${encodeURIComponent(countryCode)}`);
}

export function fetchIngestionStatus(): Promise<IngestionStatusResponse> {
  return fetchJson("/monitoring/ingestion/status");
}

export async function postIngestionTrigger(source?: string): Promise<IngestionTriggerResponse> {
  const params = new URLSearchParams();
  if (source) params.set("source", source);
  const qs = params.toString();
  const res = await fetch(`${BASE}/monitoring/ingestion/trigger${qs ? `?${qs}` : ""}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json();
}

// ── ML Meta-Layer (Sprint 39) ────────────────────────────────

export interface SurrogateStatusResponse {
  is_trained: boolean;
  model_type: string;
  n_features: number;
  n_outputs: number;
  r_squared: number | null;
  rmse: number | null;
  mae: number | null;
  inference_time_ms: number | null;
  n_train: number;
  n_test: number;
}

export interface SurrogatePredictionResponse {
  metrics: Record<string, number>;
  inference_time_ms: number;
  n_parameters: number;
}

export interface MLFeatureImportance {
  feature: string;
  importance: number;
  label: string;
}

export interface CrisisProbabilityResponse {
  country_code: string;
  country_name: string;
  probabilities: Record<string, number>;
  top_features: MLFeatureImportance[];
  model_type: string;
}

export interface CrisisProbabilityOverviewResponse {
  countries: CrisisProbabilityResponse[];
  model_type: string;
  auroc: number;
  n_countries: number;
  countries_at_risk: number;
  average_crisis_probability: number;
}

export interface RegimeTransitionEntry {
  next_regime: string;
  probability: number;
  label: string;
}

export interface RegimeTransitionResponse {
  current_regime: string;
  transitions: RegimeTransitionEntry[];
  crisis_entry_prob: number;
  most_likely_path: string[];
  horizon_quarters: number;
}

export interface OpportunityEntry {
  country_code: string;
  country_name: string;
  asset_class: string;
  asset_label: string;
  direction: string;
  direction_label: string;
  conviction: number;
  model_view: number;
  market_implied: number;
  divergence: number;
  divergence_bps: number;
  horizon_quarters: number;
  rationale: string;
}

export interface OpportunityResponse {
  opportunities: OpportunityEntry[];
  n_opportunities: number;
  n_countries: number;
  average_conviction: number;
}

export interface TradeSignalEntry {
  country_code: string;
  country_name: string;
  asset_class: string;
  asset_label: string;
  direction: string;
  direction_label: string;
  conviction: number;
  position_size: number;
  position_pct: string;
  expected_return: number;
  expected_volatility: number;
  sharpe_ratio: number;
  kelly_fraction: number;
  rationale: string;
}

export interface TradeSignalResponse {
  signals: TradeSignalEntry[];
  n_signals: number;
  total_position: number;
  kelly_fraction: number;
  max_position: number;
}

export interface BacktestResultsResponse {
  sharpe_ratio: number;
  deflated_sharpe: number;
  pbo: number;
  calmar_ratio: number;
  max_drawdown: number;
  total_return: number;
  annualized_return: number;
  n_trades: number;
  win_rate: number;
  avg_holding_quarters: number;
  equity_curve: number[];
  is_overfitted: boolean;
}

export function fetchSurrogateStatus(): Promise<SurrogateStatusResponse> {
  return fetchJson("/ml/surrogate/status");
}

export function fetchEarlyWarningOverview(): Promise<CrisisProbabilityOverviewResponse> {
  return fetchJson("/ml/early-warning/overview");
}

export function fetchEarlyWarningCountry(countryCode: string): Promise<CrisisProbabilityResponse> {
  return fetchJson(`/ml/early-warning/${encodeURIComponent(countryCode)}`);
}

export function fetchRegimeTransitions(opts?: {
  current_regime?: string;
  horizon?: number;
}): Promise<RegimeTransitionResponse> {
  const params = new URLSearchParams();
  if (opts?.current_regime) params.set("current_regime", opts.current_regime);
  if (opts?.horizon) params.set("horizon", String(opts.horizon));
  const qs = params.toString();
  return fetchJson(`/ml/regime/transitions${qs ? `?${qs}` : ""}`);
}

export function fetchOpportunities(minConviction?: number): Promise<OpportunityResponse> {
  const qs = minConviction != null ? `?min_conviction=${minConviction}` : "";
  return fetchJson(`/ml/opportunities${qs}`);
}

export function fetchTradeSignals(opts?: {
  kelly_fraction?: number;
  max_position?: number;
}): Promise<TradeSignalResponse> {
  const params = new URLSearchParams();
  if (opts?.kelly_fraction) params.set("kelly_fraction", String(opts.kelly_fraction));
  if (opts?.max_position) params.set("max_position", String(opts.max_position));
  const qs = params.toString();
  return fetchJson(`/ml/signals${qs ? `?${qs}` : ""}`);
}

export function fetchBacktestResults(): Promise<BacktestResultsResponse> {
  return fetchJson("/ml/backtest");
}

// ── Accuracy Evaluation (Sprint 40) ──────────────────────────

export interface AccuracyAUROCResponse {
  auroc: number;
  ci_lower: number;
  ci_upper: number;
  n_positive: number;
  n_negative: number;
  bootstrap_n: number;
}

export interface AccuracyDeLongResponse {
  auroc_guhmm: number;
  auroc_benchmark: number;
  z_statistic: number;
  p_value: number;
  significant: boolean;
}

export interface AccuracyCrisisResponse {
  episode_id: string;
  name: string;
  predicted_probability: number;
  actual_crisis: boolean;
  rmse: number;
  crps: number;
  pass_verdict: boolean;
}

export interface AccuracyChannelAblation {
  channel: string;
  full_auroc: number;
  ablated_auroc: number;
  delta_auroc: number;
  delta_ci_lower: number;
  delta_ci_upper: number;
  significant: boolean;
}

export interface AccuracyModelSnapshot {
  sprint: number;
  auroc_4q: number;
  auroc_8q: number;
  description: string;
  date: string;
}

export interface AccuracyForbesRigobon {
  crisis_pair: string;
  raw_correlation: number;
  adjusted_correlation: number;
  tranquil_correlation: number;
  is_contagion: boolean;
  p_value: number;
}

export interface AccuracyReportResponse {
  auroc_4q: AccuracyAUROCResponse;
  auroc_8q: AccuracyAUROCResponse;
  auroc_4q_verdict: string;
  bis_credit_gap_auroc: number;
  ecb_dsri_auroc: number;
  delong_vs_bis: AccuracyDeLongResponse | null;
  batting_average: number;
  mean_rmse: number;
  mean_crps: number;
  rmse_reduction_pct: number;
  rmse_reduction_p_value: number;
  staging_episodes_passed: number;
  staging_episodes_tested: number;
  global_cycle_pc1_variance: number;
  hierarchy_tax_embi_correlation: number;
  hierarchy_tax_embi_p_value: number;
  significant_channels: number;
  overall_verdict: string;
  data_source: string;
  n_crises: number;
  n_countries: number;
  evaluation_date: string;
  wall_clock_seconds: number;
}

export interface AccuracyAUROCComparisonEntry {
  model: string;
  auroc_4q: number;
  auroc_8q: number;
  description: string;
}

export interface AccuracyAUROCComparisonResponse {
  models: AccuracyAUROCComparisonEntry[];
  guhmm_beats_bis: boolean;
  delong_p_value: number;
}

export interface AccuracyContagionDiagnosticsResponse {
  forbes_rigobon: AccuracyForbesRigobon[];
  global_cycle_pc1_pct: number;
  hierarchy_tax_embi_r: number;
  hierarchy_tax_embi_p: number;
  n_sudden_stops_simulated: number;
}

export interface AccuracyModelEvolutionResponse {
  snapshots: AccuracyModelSnapshot[];
  trend: string;
}

export function fetchAccuracyReport(): Promise<AccuracyReportResponse> {
  return fetchJson("/accuracy/report");
}

export function fetchAccuracyPerCrisis(): Promise<AccuracyCrisisResponse[]> {
  return fetchJson("/accuracy/per-crisis");
}

export function fetchAccuracyAUROCComparison(): Promise<AccuracyAUROCComparisonResponse> {
  return fetchJson("/accuracy/auroc-comparison");
}

export function fetchAccuracyChannelDecomposition(): Promise<AccuracyChannelAblation[]> {
  return fetchJson("/accuracy/channel-decomposition");
}

export function fetchAccuracyModelEvolution(): Promise<AccuracyModelEvolutionResponse> {
  return fetchJson("/accuracy/model-evolution");
}

export function fetchAccuracyContagionDiagnostics(): Promise<AccuracyContagionDiagnosticsResponse> {
  return fetchJson("/accuracy/contagion-diagnostics");
}
