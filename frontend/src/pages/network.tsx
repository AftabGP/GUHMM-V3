/**
 * Network Visualizer page — interactive institutional network graph.
 *
 * Renders 767 institutions and 1,840 relationships using Sigma.js (WebGL).
 * Supports centrality analysis, community detection, and contagion path
 * visualization backed by Neo4j GDS (with in-memory fallback).
 *
 * Academic references:
 *   - Battiston et al. (2012) "DebtRank: Too Central to Fail?" Scientific Reports
 *   - Jacomy et al. (2014) "ForceAtlas2" PLOS ONE
 *   - ECB (2025) "Integrating contagion risk into EU-wide stress test"
 *
 * Sprint 33 — Network Visualizer.
 */

import { useState, useMemo, useCallback, useRef } from "react";
import { SigmaContainer } from "@react-sigma/core";
import { MultiDirectedGraph } from "graphology";
import "@react-sigma/core/lib/style.css";
import { Skeleton } from "@/components/ui/skeleton";
import { ChapterWrapper } from "@/components/education/chapter-wrapper";
import { useNetworkGraph, useCommunities, useContagionPath } from "@/hooks/use-network";
import { GraphLoader, type ColorMode, type SizeMode } from "@/components/network/graph-container";
import { GraphEvents } from "@/components/network/graph-events";
import { GraphControls, type LayoutMode } from "@/components/network/graph-controls";
import { NodeDetailPanel } from "@/components/network/node-detail-panel";
import { GraphLegend } from "@/components/network/graph-legend";
import { ContagionPathOverlay } from "@/components/network/contagion-path";
import type { NetworkNode } from "@/lib/api";

export function NetworkPage() {
  // Graph state
  const [colorMode, setColorMode] = useState<ColorMode>("type");
  const [sizeMode, setSizeMode] = useState<SizeMode>("degree");
  const [layoutMode, setLayoutMode] = useState<LayoutMode>("tier-rings");
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  // Filters
  const [jurisdictionFilter, setJurisdictionFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");

  // Contagion path
  const [contagionSource, setContagionSource] = useState<string | null>(null);
  const [contagionTarget, setContagionTarget] = useState<string | null>(null);

  // Determine if we need centrality data
  const needsCentrality = sizeMode === "pagerank" || sizeMode === "betweenness";

  // Fetch graph data
  const { data: graphData, isLoading, isError } = useNetworkGraph({
    jurisdiction: jurisdictionFilter || undefined,
    institution_type: typeFilter || undefined,
    include_centrality: needsCentrality,
  });

  // Fetch communities when color mode is "community"
  const { data: communityData } = useCommunities();

  // Fetch contagion path
  const { data: contagionData } = useContagionPath(
    contagionSource,
    contagionTarget,
  );

  // Build community map
  const communityMap = useMemo(() => {
    if (!communityData) return undefined;
    const map: Record<string, number> = {};
    for (const r of communityData.results) {
      map[r.id] = r.community;
    }
    return map;
  }, [communityData]);

  // Find selected node data
  const selectedNodeData: NetworkNode | undefined = useMemo(
    () => graphData?.nodes.find((n) => n.id === selectedNode),
    [graphData, selectedNode],
  );

  // Build highlighted path node set for contagion visualization
  const highlightedPath = useMemo(() => {
    if (!contagionData || contagionData.total_paths === 0) return undefined;
    const nodeIds = new Set<string>();
    for (const path of contagionData.paths) {
      for (const node of path.nodes) {
        nodeIds.add(node.id);
      }
    }
    return nodeIds;
  }, [contagionData]);

  // Handle node click
  const handleNodeClick = useCallback((nodeId: string | null) => {
    setSelectedNode(nodeId);
  }, []);

  // Handle contagion source/target selection
  const handleContagionSource = useCallback((id: string) => {
    setContagionSource(id);
  }, []);

  const handleContagionTarget = useCallback((id: string) => {
    setContagionTarget(id);
  }, []);

  const clearContagion = useCallback(() => {
    setContagionSource(null);
    setContagionTarget(null);
  }, []);

  // Stable multi-directed graph for Sigma (supports duplicate edges between nodes)
  const graph = useMemo(() => new MultiDirectedGraph(), []);

  // Search highlighting (via sigma camera)
  const sigmaRef = useRef<HTMLDivElement>(null);

  if (isLoading) {
    return (
      <ChapterWrapper chapterPath="/network">
        <Skeleton className="h-[600px] w-full" />
      </ChapterWrapper>
    );
  }

  if (isError || !graphData) {
    return (
      <ChapterWrapper chapterPath="/network">
        <div className="rounded-lg border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
          Failed to load network data. Ensure the API server is running.
        </div>
      </ChapterWrapper>
    );
  }

  return (
    <div className="flex h-full flex-col">
      <div className="mb-2">
        <div className="text-xs text-muted-foreground">Part I: The Architecture</div>
        <h2 className="text-xl font-semibold tracking-tight">Chapter 4: Who Connects to Whom</h2>
        <p className="text-xs text-muted-foreground">
          {graphData.metadata.node_count as number} institutions, {graphData.metadata.edge_count as number} relationships | Muhammad Aftab Ali
        </p>
      </div>

      <div className="flex flex-1 gap-3 overflow-hidden">
        {/* Left: Controls */}
        <div className="w-48 shrink-0 overflow-y-auto">
          <GraphControls
            colorMode={colorMode}
            onColorModeChange={setColorMode}
            sizeMode={sizeMode}
            onSizeModeChange={setSizeMode}
            layoutMode={layoutMode}
            onLayoutModeChange={setLayoutMode}
            jurisdictionFilter={jurisdictionFilter}
            onJurisdictionFilterChange={setJurisdictionFilter}
            typeFilter={typeFilter}
            onTypeFilterChange={setTypeFilter}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            nodeCount={graphData.metadata.node_count as number}
            edgeCount={graphData.metadata.edge_count as number}
          />
        </div>

        {/* Center: Graph */}
        <div className="relative flex-1 overflow-hidden rounded-lg border bg-background" ref={sigmaRef}>
          <SigmaContainer
            graph={graph}
            style={{ height: "100%", width: "100%" }}
            settings={{
              allowInvalidContainer: true,
              defaultEdgeType: "arrow",
              renderEdgeLabels: false,
              labelRenderedSizeThreshold: 6,
              labelDensity: 0.15,
              labelSize: 10,
              labelColor: { color: "#d4d4d8" },
              defaultNodeColor: "#6b7280",
              defaultEdgeColor: "#4b556340",
              enableEdgeEvents: false,
              zIndex: true,
            }}
          >
            <GraphLoader
              data={graphData}
              colorMode={colorMode}
              sizeMode={sizeMode}
              communityMap={communityMap}
            />
            <GraphEvents
              onNodeClick={handleNodeClick}
              selectedNode={selectedNode}
              highlightedPath={highlightedPath}
            />
          </SigmaContainer>

          {/* Legend overlay */}
          <div className="absolute bottom-3 left-3">
            <GraphLegend
              colorMode={colorMode}
              communityCount={communityData?.community_count}
            />
          </div>

          {/* Contagion path overlay */}
          {contagionData && contagionSource && contagionTarget && (
            <div className="absolute bottom-3 right-3">
              <ContagionPathOverlay
                data={contagionData}
                onClear={clearContagion}
              />
            </div>
          )}
        </div>

        {/* Right: Node detail sidebar */}
        {selectedNodeData && (
          <NodeDetailPanel
            node={selectedNodeData}
            onClose={() => setSelectedNode(null)}
            onSelectContagionSource={handleContagionSource}
            onSelectContagionTarget={handleContagionTarget}
            contagionSource={contagionSource}
            contagionTarget={contagionTarget}
          />
        )}
      </div>
    </div>
  );
}
