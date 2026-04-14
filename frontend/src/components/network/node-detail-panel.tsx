/**
 * Node detail sidebar — shows institution info on node click.
 *
 * Displays metadata, centrality scores, and neighborhood summary.
 *
 * Sprint 33 — Network Visualizer.
 */

import { X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useNeighborhood } from "@/hooks/use-network";
import type { NetworkNode } from "@/lib/api";

interface NodeDetailPanelProps {
  node: NetworkNode;
  onClose: () => void;
  onSelectContagionSource: (id: string) => void;
  onSelectContagionTarget: (id: string) => void;
  contagionSource: string | null;
  contagionTarget: string | null;
}

export function NodeDetailPanel({
  node,
  onClose,
  onSelectContagionSource,
  onSelectContagionTarget,
  contagionSource,
  contagionTarget,
}: NodeDetailPanelProps) {
  const { data: neighborhood } = useNeighborhood(node.id, 1);

  return (
    <div className="flex w-72 flex-col gap-3 overflow-y-auto rounded-lg border bg-card p-3">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h3 className="text-sm font-semibold">{node.acronym}</h3>
          <p className="text-xs text-muted-foreground">{node.label}</p>
        </div>
        <button
          onClick={onClose}
          className="rounded p-1 text-muted-foreground hover:bg-muted"
        >
          <X className="h-3 w-3" />
        </button>
      </div>

      {/* Badges */}
      <div className="flex flex-wrap gap-1">
        <Badge variant="outline">{node.institution_type}</Badge>
        <Badge variant="secondary">Tier {node.tier}</Badge>
        <Badge variant="secondary">{node.jurisdiction}</Badge>
        {node.is_gsib && <Badge>G-SIB B{node.gsib_bucket}</Badge>}
      </div>

      {/* Metrics */}
      <Card>
        <CardHeader>
          <CardTitle>Network Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="space-y-1 text-xs">
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Degree</dt>
              <dd className="font-mono">{node.degree}</dd>
            </div>
            {node.pagerank != null && (
              <div className="flex justify-between">
                <dt className="text-muted-foreground">PageRank</dt>
                <dd className="font-mono">{node.pagerank.toFixed(6)}</dd>
              </div>
            )}
            {node.betweenness != null && (
              <div className="flex justify-between">
                <dt className="text-muted-foreground">Betweenness</dt>
                <dd className="font-mono">{node.betweenness.toFixed(6)}</dd>
              </div>
            )}
          </dl>
        </CardContent>
      </Card>

      {/* Neighborhood summary */}
      {neighborhood && (
        <Card>
          <CardHeader>
            <CardTitle>
              Neighbors ({neighborhood.total_neighbors})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="max-h-40 space-y-1 overflow-y-auto text-xs">
              {neighborhood.neighbors.slice(0, 20).map((n) => (
                <div
                  key={n.id}
                  className="flex items-center justify-between gap-1"
                >
                  <span className="truncate font-mono">{n.acronym}</span>
                  <span className="text-muted-foreground">
                    {n.relationship_to_center}
                  </span>
                </div>
              ))}
              {neighborhood.total_neighbors > 20 && (
                <p className="text-muted-foreground">
                  +{neighborhood.total_neighbors - 20} more
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Contagion path selection */}
      <Card>
        <CardHeader>
          <CardTitle>Contagion Path</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-2">
            <button
              onClick={() => onSelectContagionSource(node.id)}
              className={`rounded px-2 py-1 text-xs transition-colors ${
                contagionSource === node.id
                  ? "bg-red-500/20 text-red-400"
                  : "bg-muted text-muted-foreground hover:text-foreground"
              }`}
            >
              {contagionSource === node.id
                ? `Source: ${node.acronym}`
                : "Set as Source"}
            </button>
            <button
              onClick={() => onSelectContagionTarget(node.id)}
              className={`rounded px-2 py-1 text-xs transition-colors ${
                contagionTarget === node.id
                  ? "bg-blue-500/20 text-blue-400"
                  : "bg-muted text-muted-foreground hover:text-foreground"
              }`}
            >
              {contagionTarget === node.id
                ? `Target: ${node.acronym}`
                : "Set as Target"}
            </button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
