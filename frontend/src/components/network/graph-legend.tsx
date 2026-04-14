/**
 * Color legend for the network graph.
 *
 * Sprint 33 — Network Visualizer.
 */

import type { ColorMode } from "./graph-container";
import {
  CATEGORY_COLORS,
  CATEGORY_LABELS,
  getJurisdictionColor,
  getTierColor,
  getCommunityColor,
} from "@/lib/graph-utils";

interface GraphLegendProps {
  colorMode: ColorMode;
  communityCount?: number;
}

const JURISDICTION_ENTRIES = [
  { code: "US", label: "United States" },
  { code: "GB", label: "United Kingdom" },
  { code: "EU", label: "European Union" },
  { code: "JP", label: "Japan" },
  { code: "CA", label: "Canada" },
  { code: "CH", label: "Switzerland" },
  { code: "CN", label: "China" },
  { code: "INTL", label: "International" },
];

export function GraphLegend({ colorMode, communityCount = 5 }: GraphLegendProps) {
  return (
    <div className="rounded-lg border bg-card/90 p-2 backdrop-blur-sm">
      <p className="mb-1 text-[10px] font-medium text-muted-foreground uppercase">
        {colorMode === "type" && "Institution Type"}
        {colorMode === "jurisdiction" && "Jurisdiction"}
        {colorMode === "tier" && "Tier"}
        {colorMode === "community" && "Community"}
      </p>
      <div className="flex flex-col gap-0.5">
        {colorMode === "type" &&
          Object.entries(CATEGORY_COLORS).map(([key, color]) => (
            <LegendItem key={key} color={color} label={CATEGORY_LABELS[key]} />
          ))}

        {colorMode === "jurisdiction" &&
          JURISDICTION_ENTRIES.map(({ code, label }) => (
            <LegendItem
              key={code}
              color={getJurisdictionColor(code)}
              label={`${code} — ${label}`}
            />
          ))}

        {colorMode === "tier" &&
          [1, 3, 6, 10, 13, 16, 17].map((tier) => (
            <LegendItem
              key={tier}
              color={getTierColor(tier)}
              label={`Tier ${tier}`}
            />
          ))}

        {colorMode === "community" &&
          Array.from({ length: Math.min(communityCount, 10) }, (_, i) => (
            <LegendItem
              key={i}
              color={getCommunityColor(i)}
              label={`Community ${i}`}
            />
          ))}
      </div>
    </div>
  );
}

function LegendItem({ color, label }: { color: string; label: string }) {
  return (
    <div className="flex items-center gap-1.5">
      <span
        className="inline-block h-2 w-2 shrink-0 rounded-full"
        style={{ backgroundColor: color }}
      />
      <span className="text-[10px] text-muted-foreground">{label}</span>
    </div>
  );
}
