/**
 * Tooltip component for inline explanations.
 * Extracted from historical-accuracy.tsx and standardised for all pages.
 */

interface TipProps {
  /** The text shown inside the tooltip popup. */
  text: string;
}

export function Tip({ text }: TipProps) {
  return (
    <span className="relative ml-1 inline-block cursor-help group">
      <span className="text-xs text-muted-foreground">[?]</span>
      <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-1 hidden w-64 -translate-x-1/2 rounded bg-popover p-2 text-xs text-popover-foreground shadow-lg group-hover:block">
        {text}
      </span>
    </span>
  );
}
