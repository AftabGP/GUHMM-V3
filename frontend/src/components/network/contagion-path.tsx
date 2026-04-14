/**
 * Contagion path overlay — displays path analysis results.
 *
 * Shows the shortest path(s) between source and target institutions,
 * with intermediate nodes and relationship types along the path.
 *
 * Reference: Battiston et al. (2012) — contagion propagates through
 * bilateral exposures in the interbank network.
 *
 * Sprint 33 — Network Visualizer.
 */

import { ArrowRight, X } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { ContagionPathResponse } from "@/lib/api";

interface ContagionPathOverlayProps {
  data: ContagionPathResponse;
  onClear: () => void;
}

export function ContagionPathOverlay({
  data,
  onClear,
}: ContagionPathOverlayProps) {
  if (data.total_paths === 0) {
    return (
      <Card className="w-64">
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>No Path Found</CardTitle>
            <button
              onClick={onClear}
              className="rounded p-1 text-muted-foreground hover:bg-muted"
            >
              <X className="h-3 w-3" />
            </button>
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-muted-foreground">
            No contagion path exists between the selected institutions.
            They may be in disconnected components.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="w-64">
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>
            Contagion Paths ({data.total_paths})
          </CardTitle>
          <button
            onClick={onClear}
            className="rounded p-1 text-muted-foreground hover:bg-muted"
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {data.paths.map((path) => (
            <div key={path.path_index} className="space-y-1">
              <div className="flex items-center gap-1">
                <Badge variant="outline" className="text-[10px]">
                  Path {path.path_index + 1}
                </Badge>
                <span className="text-[10px] text-muted-foreground">
                  {path.length} hop{path.length !== 1 ? "s" : ""}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-0.5 text-[10px]">
                {path.nodes.map((node, i) => (
                  <span key={node.id} className="flex items-center gap-0.5">
                    <span className="font-mono font-medium">
                      {node.acronym}
                    </span>
                    {i < path.edges.length && (
                      <span className="flex items-center text-muted-foreground">
                        <ArrowRight className="h-2.5 w-2.5" />
                      </span>
                    )}
                  </span>
                ))}
              </div>
              <div className="text-[10px] text-muted-foreground">
                {path.edges.map((e, i) => (
                  <span key={i}>
                    {i > 0 && " → "}
                    {e.relationship_type}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
