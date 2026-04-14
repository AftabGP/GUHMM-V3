/**
 * IP protection wrapper.
 *
 * When PUBLICATION_MODE is true, renders the `explanation` text instead
 * of `children`. Used to hide exact calibration values, exposure matrix
 * numbers, and agent decision function extensions.
 */

import { PUBLICATION_MODE } from "@/lib/publication";

interface PublicationGateProps {
  /** Content to show when PUBLICATION_MODE is off. */
  children: React.ReactNode;
  /** Explanatory text shown when PUBLICATION_MODE is on. */
  explanation: string;
}

export function PublicationGate({ children, explanation }: PublicationGateProps) {
  if (PUBLICATION_MODE) {
    return (
      <span className="text-sm italic text-muted-foreground">
        {explanation}
      </span>
    );
  }
  return <>{children}</>;
}
