/**
 * Collapsible panel for the theoretical foundation + citation.
 * Used in "The Economics" section of each chapter page.
 */

import { useState } from "react";

interface EconomicsPanelProps {
  /** Paragraph of theoretical context. */
  content: string;
  /** Full academic citation (APA 7th). */
  citation: string;
  /** Optional equation rendered as styled text. */
  equation?: string;
  /** Whether panel starts expanded (default true). */
  defaultOpen?: boolean;
}

export function EconomicsPanel({
  content,
  citation,
  equation,
  defaultOpen = true,
}: EconomicsPanelProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="mt-6 rounded-lg border border-border/50 bg-muted/30">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-medium text-foreground hover:bg-muted/50 transition-colors"
      >
        <span>The Economics</span>
        <span className="text-xs text-muted-foreground">
          {open ? "collapse" : "expand"}
        </span>
      </button>
      {open && (
        <div className="border-t border-border/50 px-4 py-3 space-y-3">
          <p className="text-sm leading-relaxed text-muted-foreground">
            {content}
          </p>
          {equation && (
            <div className="rounded bg-background/50 px-3 py-2 font-mono text-sm text-foreground">
              {equation}
            </div>
          )}
          <p className="text-xs italic text-muted-foreground">{citation}</p>
        </div>
      )}
    </div>
  );
}
