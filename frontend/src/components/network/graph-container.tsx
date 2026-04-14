/**
 * SigmaContainer wrapper — loads graph data from API into graphology.
 *
 * Uses concentric tier rings for initial layout (GUHMM's 17-tier hierarchy),
 * then optionally refines with ForceAtlas2 (Jacomy et al. 2014, PLOS ONE).
 *
 * Sprint 33 — Network Visualizer.
 */

import { useEffect, useMemo } from "react";
import Graph from "graphology";
import { useLoadGraph, useSigma } from "@react-sigma/core";
import type { NetworkGraphResponse } from "@/lib/api";
import {
  getTypeColor,
  getJurisdictionColor,
  getTierColor,
  getCommunityColor,
  tierRingPosition,
  computeNodeSize,
} from "@/lib/graph-utils";

export type ColorMode = "type" | "jurisdiction" | "tier" | "community";
export type SizeMode = "degree" | "pagerank" | "betweenness" | "fixed";

interface GraphLoaderProps {
  data: NetworkGraphResponse;
  colorMode: ColorMode;
  sizeMode: SizeMode;
  communityMap?: Record<string, number>;
}

export function GraphLoader({
  data,
  colorMode,
  sizeMode,
  communityMap,
}: GraphLoaderProps) {
  const loadGraph = useLoadGraph();
  const sigma = useSigma();

  // Group nodes by tier for ring layout
  const tierGroups = useMemo(() => {
    const groups: Record<number, typeof data.nodes> = {};
    for (const node of data.nodes) {
      const tier = node.tier;
      if (!groups[tier]) groups[tier] = [];
      groups[tier].push(node);
    }
    return groups;
  }, [data.nodes]);

  useEffect(() => {
    const graph = new Graph({ multi: true, type: "directed" });

    // Compute size range
    const sizeValues = data.nodes.map((n) => {
      switch (sizeMode) {
        case "pagerank":
          return n.pagerank ?? 0;
        case "betweenness":
          return n.betweenness ?? 0;
        case "fixed":
          return 1;
        default:
          return n.degree;
      }
    });
    const minVal = Math.min(...sizeValues);
    const maxVal = Math.max(...sizeValues);

    // Add nodes with tier ring positions
    for (const node of data.nodes) {
      const tier = node.tier;
      const group = tierGroups[tier] ?? [];
      const indexInTier = group.indexOf(node);
      const pos = tierRingPosition(tier, indexInTier, group.length);

      let color: string;
      switch (colorMode) {
        case "jurisdiction":
          color = getJurisdictionColor(node.jurisdiction);
          break;
        case "tier":
          color = getTierColor(node.tier);
          break;
        case "community":
          color = getCommunityColor(communityMap?.[node.id] ?? 0);
          break;
        default:
          color = getTypeColor(node.institution_type);
      }

      const rawSize =
        sizeMode === "pagerank"
          ? (node.pagerank ?? 0)
          : sizeMode === "betweenness"
            ? (node.betweenness ?? 0)
            : sizeMode === "fixed"
              ? 1
              : node.degree;

      const size = computeNodeSize(rawSize, minVal, maxVal, 3, 20);

      graph.addNode(node.id, {
        label: node.acronym,
        x: pos.x,
        y: pos.y,
        size,
        color,
        // Store metadata for tooltips/sidebar
        fullLabel: node.label,
        institutionType: node.institution_type,
        tier: node.tier,
        jurisdiction: node.jurisdiction,
        isGsib: node.is_gsib,
        gsbBucket: node.gsib_bucket,
        degree: node.degree,
        pagerank: node.pagerank,
        betweenness: node.betweenness,
      });
    }

    // Add edges
    for (const edge of data.edges) {
      if (graph.hasNode(edge.source) && graph.hasNode(edge.target)) {
        graph.addEdgeWithKey(edge.id, edge.source, edge.target, {
          label: edge.relationship_type,
          size: 1,
          color: "#4b556380",
          relationshipType: edge.relationship_type,
          value: edge.value,
        });
      }
    }

    loadGraph(graph);

    return () => {
      sigma.getGraph().clear();
    };
  }, [data, colorMode, sizeMode, communityMap, tierGroups, loadGraph, sigma]);

  return null;
}
