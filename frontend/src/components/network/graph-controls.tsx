/**
 * Graph control panel — layout, coloring, sizing, and filter controls.
 *
 * Sprint 33 — Network Visualizer.
 */

import { Select } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import type { ColorMode, SizeMode } from "./graph-container";

export type LayoutMode = "tier-rings" | "forceatlas2" | "circular";

interface GraphControlsProps {
  colorMode: ColorMode;
  onColorModeChange: (mode: ColorMode) => void;
  sizeMode: SizeMode;
  onSizeModeChange: (mode: SizeMode) => void;
  layoutMode: LayoutMode;
  onLayoutModeChange: (mode: LayoutMode) => void;
  jurisdictionFilter: string;
  onJurisdictionFilterChange: (value: string) => void;
  typeFilter: string;
  onTypeFilterChange: (value: string) => void;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  nodeCount: number;
  edgeCount: number;
}

export function GraphControls({
  colorMode,
  onColorModeChange,
  sizeMode,
  onSizeModeChange,
  layoutMode,
  onLayoutModeChange,
  jurisdictionFilter,
  onJurisdictionFilterChange,
  typeFilter,
  onTypeFilterChange,
  searchQuery,
  onSearchChange,
  nodeCount,
  edgeCount,
}: GraphControlsProps) {
  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-card p-3">
      <div className="text-xs font-medium text-muted-foreground">
        {nodeCount} nodes / {edgeCount} edges
      </div>

      {/* Search */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Search
        </label>
        <Input
          placeholder="Find institution..."
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          className="h-7 text-xs"
        />
      </div>

      {/* Layout */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Layout
        </label>
        <Select
          value={layoutMode}
          onChange={(e) => onLayoutModeChange(e.target.value as LayoutMode)}
          className="h-7 text-xs"
        >
          <option value="tier-rings">Tier Rings</option>
          <option value="forceatlas2">ForceAtlas2</option>
          <option value="circular">Circular</option>
        </Select>
      </div>

      {/* Color by */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Color by
        </label>
        <Select
          value={colorMode}
          onChange={(e) => onColorModeChange(e.target.value as ColorMode)}
          className="h-7 text-xs"
        >
          <option value="type">Institution Type</option>
          <option value="jurisdiction">Jurisdiction</option>
          <option value="tier">Tier</option>
          <option value="community">Community</option>
        </Select>
      </div>

      {/* Size by */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Size by
        </label>
        <Select
          value={sizeMode}
          onChange={(e) => onSizeModeChange(e.target.value as SizeMode)}
          className="h-7 text-xs"
        >
          <option value="degree">Degree</option>
          <option value="pagerank">PageRank</option>
          <option value="betweenness">Betweenness</option>
          <option value="fixed">Fixed</option>
        </Select>
      </div>

      {/* Jurisdiction filter */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Jurisdiction
        </label>
        <Select
          value={jurisdictionFilter}
          onChange={(e) => onJurisdictionFilterChange(e.target.value)}
          className="h-7 text-xs"
        >
          <option value="">All</option>
          <option value="US">US</option>
          <option value="GB">GB</option>
          <option value="EU">EU</option>
          <option value="JP">JP</option>
          <option value="CA">CA</option>
          <option value="CH">CH</option>
          <option value="DE">DE</option>
          <option value="FR">FR</option>
          <option value="CN">CN</option>
          <option value="INTL">INTL</option>
        </Select>
      </div>

      {/* Type filter */}
      <div>
        <label className="mb-1 block text-xs text-muted-foreground">
          Type
        </label>
        <Select
          value={typeFilter}
          onChange={(e) => onTypeFilterChange(e.target.value)}
          className="h-7 text-xs"
        >
          <option value="">All</option>
          <option value="g_sib">G-SIB</option>
          <option value="d_sib">D-SIB</option>
          <option value="central_bank">Central Bank</option>
          <option value="ccp">CCP</option>
          <option value="asset_manager">Asset Manager</option>
          <option value="hedge_fund">Hedge Fund</option>
          <option value="production_sector">Production Sector</option>
          <option value="reit">REIT</option>
        </Select>
      </div>
    </div>
  );
}
