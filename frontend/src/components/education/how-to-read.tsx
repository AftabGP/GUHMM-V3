/**
 * "How To Read This" component — a bullet list explaining each column,
 * axis, or colour in the adjacent visualisation.
 */

interface HowToReadProps {
  items: string[];
}

export function HowToRead({ items }: HowToReadProps) {
  return (
    <div className="mt-4 rounded-lg border border-border/50 bg-muted/20 px-4 py-3">
      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        How To Read This
      </h4>
      <ul className="space-y-1.5 text-sm text-muted-foreground">
        {items.map((item, i) => (
          <li key={i} className="flex gap-2">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/60" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
