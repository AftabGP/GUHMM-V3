/**
 * Graph visualization utilities for the Network Visualizer (Sprint 33).
 *
 * Color palettes follow ECB (2025) macroprudential visualization conventions.
 * Tier ring positioning reflects GUHMM's 17-tier institutional hierarchy.
 */

/** Institution type → color category mapping. */
const TYPE_CATEGORY: Record<string, string> = {
  // Banks (red)
  g_sib: "banks",
  d_sib: "banks",
  // Central Banks (green)
  central_bank: "central_banks",
  monetary_union_cb: "central_banks",
  currency_board: "central_banks",
  // Regulators (blue)
  integrated_regulator: "regulators",
  prudential_regulator: "regulators",
  securities_regulator: "regulators",
  resolution_authority: "regulators",
  aml_authority: "regulators",
  sanctions_authority: "regulators",
  pension_regulator: "regulators",
  // Market infrastructure (purple)
  ccp: "market_infra",
  csd: "market_infra",
  icsd: "market_infra",
  rtgs: "market_infra",
  payment_system: "market_infra",
  fx_settlement: "market_infra",
  messaging_network: "market_infra",
  benchmark_administrator: "market_infra",
  trade_repository: "market_infra",
  credit_rating_agency: "market_infra",
  derivatives_exchange: "market_infra",
  swap_execution_facility: "market_infra",
  // NBFI (orange)
  asset_manager: "nbfi",
  hedge_fund: "nbfi",
  money_market_fund: "nbfi",
  sovereign_wealth_fund: "nbfi",
  prime_broker: "nbfi",
  etf_issuer: "nbfi",
  private_credit: "nbfi",
  swap_dealer: "nbfi",
  insurer: "nbfi",
  reinsurer: "nbfi",
  pension_fund: "nbfi",
  gse: "nbfi",
  // Real estate (cyan)
  reit: "real_estate",
  mortgage_insurer: "real_estate",
  mortgage_servicer: "real_estate",
  fx_dealer: "real_estate",
  fx_benchmark: "real_estate",
  // Production (lime)
  production_sector: "production",
};

/** Category → hex color. */
export const CATEGORY_COLORS: Record<string, string> = {
  banks: "#ef4444",
  central_banks: "#22c55e",
  regulators: "#3b82f6",
  market_infra: "#a855f7",
  nbfi: "#f97316",
  real_estate: "#06b6d4",
  production: "#84cc16",
  other: "#6b7280",
};

/** Category → readable label. */
export const CATEGORY_LABELS: Record<string, string> = {
  banks: "Banks (G-SIB / D-SIB)",
  central_banks: "Central Banks",
  regulators: "Regulators",
  market_infra: "Market Infrastructure",
  nbfi: "NBFI",
  real_estate: "Real Estate & FX",
  production: "Production Sectors",
  other: "Other",
};

/** Get color for an institution type. */
export function getTypeColor(institutionType: string): string {
  const category = TYPE_CATEGORY[institutionType] ?? "other";
  return CATEGORY_COLORS[category];
}

/** Get category for an institution type. */
export function getTypeCategory(institutionType: string): string {
  return TYPE_CATEGORY[institutionType] ?? "other";
}

/** Jurisdiction → color for jurisdiction coloring mode. */
const JURISDICTION_COLORS: Record<string, string> = {
  US: "#3b82f6",
  GB: "#ef4444",
  EU: "#eab308",
  DE: "#f97316",
  FR: "#a855f7",
  JP: "#ec4899",
  CA: "#22c55e",
  CH: "#06b6d4",
  CN: "#dc2626",
  INTL: "#6b7280",
};

export function getJurisdictionColor(jurisdiction: string): string {
  return JURISDICTION_COLORS[jurisdiction] ?? "#9ca3af";
}

/** Tier → color gradient (warm center → cool periphery). */
export function getTierColor(tier: number): string {
  const colors = [
    "#dc2626", // 1 - treaty bodies (core)
    "#ef4444", // 2
    "#f97316", // 3
    "#f59e0b", // 4
    "#eab308", // 5
    "#84cc16", // 6
    "#22c55e", // 7
    "#10b981", // 8
    "#14b8a6", // 9
    "#06b6d4", // 10
    "#0ea5e9", // 11
    "#3b82f6", // 12
    "#6366f1", // 13
    "#8b5cf6", // 14
    "#a855f7", // 15
    "#d946ef", // 16
    "#ec4899", // 17 - periphery
  ];
  return colors[Math.min(tier - 1, colors.length - 1)] ?? "#6b7280";
}

/** Community index → color (for Louvain community coloring). */
const COMMUNITY_PALETTE = [
  "#ef4444", "#3b82f6", "#22c55e", "#f97316", "#a855f7",
  "#06b6d4", "#eab308", "#ec4899", "#84cc16", "#14b8a6",
  "#f59e0b", "#6366f1", "#dc2626", "#0ea5e9", "#d946ef",
];

export function getCommunityColor(community: number): string {
  return COMMUNITY_PALETTE[community % COMMUNITY_PALETTE.length];
}

/** Compute concentric ring positions for tier-based layout. */
export function tierRingPosition(
  tier: number,
  indexInTier: number,
  totalInTier: number,
): { x: number; y: number } {
  const radius = tier * 2.5;
  const angle = (2 * Math.PI * indexInTier) / Math.max(totalInTier, 1);
  return {
    x: radius * Math.cos(angle),
    y: radius * Math.sin(angle),
  };
}

/** Compute node size based on degree or centrality. */
export function computeNodeSize(
  value: number,
  min: number,
  max: number,
  minSize: number = 3,
  maxSize: number = 20,
): number {
  if (max <= min) return (minSize + maxSize) / 2;
  const normalized = (value - min) / (max - min);
  return minSize + normalized * (maxSize - minSize);
}

/** Relationship type categories for edge coloring. */
const EDGE_CATEGORIES: Record<string, string> = {
  supervises: "#3b82f6",
  coordinates_with: "#22c55e",
  interbank_lending: "#ef4444",
  trades_derivatives_with: "#f97316",
  provides_swap_line_to: "#a855f7",
  is_primary_dealer_for: "#ec4899",
  clears_for: "#06b6d4",
  clears_derivatives_through: "#06b6d4",
  holds_sovereign_bonds_of: "#eab308",
  supplies_input_to: "#84cc16",
};

export function getEdgeColor(relationshipType: string): string {
  return EDGE_CATEGORIES[relationshipType] ?? "#4b5563";
}
