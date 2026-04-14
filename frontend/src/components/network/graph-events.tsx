/**
 * Graph event handlers — hover highlighting + click selection.
 *
 * Uses Sigma.js reducer pattern (nodeReducer/edgeReducer) for dynamic
 * visual feedback without mutating the underlying graphology graph.
 *
 * Sprint 33 — Network Visualizer.
 */

import { useEffect, useState, useCallback } from "react";
import { useRegisterEvents, useSetSettings, useSigma } from "@react-sigma/core";

interface GraphEventsProps {
  onNodeClick: (nodeId: string | null) => void;
  selectedNode: string | null;
  highlightedPath?: Set<string>;
}

export function GraphEvents({
  onNodeClick,
  selectedNode,
  highlightedPath,
}: GraphEventsProps) {
  const sigma = useSigma();
  const registerEvents = useRegisterEvents();
  const setSettings = useSetSettings();
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

  const handleClickNode = useCallback(
    (event: { node: string }) => {
      onNodeClick(event.node);
    },
    [onNodeClick],
  );

  const handleClickStage = useCallback(() => {
    onNodeClick(null);
  }, [onNodeClick]);

  useEffect(() => {
    registerEvents({
      clickNode: handleClickNode,
      enterNode: (e) => setHoveredNode(e.node),
      leaveNode: () => setHoveredNode(null),
      clickStage: handleClickStage,
    });
  }, [registerEvents, handleClickNode, handleClickStage]);

  useEffect(() => {
    const activeNode = hoveredNode ?? selectedNode;

    setSettings({
      nodeReducer: (node, data) => {
        const graph = sigma.getGraph();

        // If a path is highlighted, dim non-path nodes
        if (highlightedPath && highlightedPath.size > 0) {
          if (highlightedPath.has(node)) {
            return { ...data, highlighted: true, zIndex: 2 };
          }
          return { ...data, color: "#1f2937", label: "", zIndex: 0 };
        }

        // If a node is active (hovered or selected), highlight its neighborhood
        if (activeNode) {
          if (
            node === activeNode ||
            graph.neighbors(activeNode).includes(node)
          ) {
            return { ...data, highlighted: true, zIndex: 1 };
          }
          return { ...data, color: "#1f2937", label: "", zIndex: 0 };
        }

        return data;
      },
      edgeReducer: (edge, data) => {
        const graph = sigma.getGraph();

        // Path highlighting mode
        if (highlightedPath && highlightedPath.size > 0) {
          const [source, target] = graph.extremities(edge);
          if (highlightedPath.has(source) && highlightedPath.has(target)) {
            return { ...data, color: "#ef4444", size: 3, zIndex: 2 };
          }
          return { ...data, hidden: true };
        }

        // Neighborhood highlighting
        if (activeNode) {
          const [source, target] = graph.extremities(edge);
          if (source === activeNode || target === activeNode) {
            return { ...data, color: "#9ca3af", size: 2 };
          }
          return { ...data, hidden: true };
        }

        return data;
      },
    });
  }, [hoveredNode, selectedNode, highlightedPath, setSettings, sigma]);

  // Update cursor on hover
  useEffect(() => {
    const container = sigma.getContainer();
    container.style.cursor = hoveredNode ? "pointer" : "default";
  }, [hoveredNode, sigma]);

  return null;
}
