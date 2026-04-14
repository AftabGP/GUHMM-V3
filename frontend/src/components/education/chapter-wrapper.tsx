/**
 * ChapterWrapper — wraps every chapter page with:
 *   - Chapter number + title + PI attribution
 *   - "What This Shows" summary
 *   - "Why This Matters vs Standard Models" bridge
 *   - Previous/Next navigation footer
 */

import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight } from "lucide-react";
import {
  getChapter,
  getPrevChapter,
  getNextChapter,
} from "@/lib/chapters";

interface ChapterWrapperProps {
  /** The route path, e.g. "/ontology". Used to look up chapter data. */
  chapterPath: string;
  children: React.ReactNode;
  /** Override the "What This Shows" text (for detail pages). */
  whatThisShows?: string;
  /** Override the "Why This Matters" text. */
  whyItMatters?: string;
  /** For detail pages that don't appear in chapter list. */
  fallbackTitle?: string;
  /** For detail pages — the parent chapter path for prev/next. */
  parentPath?: string;
}

export function ChapterWrapper({
  chapterPath,
  children,
  whatThisShows,
  whyItMatters,
  fallbackTitle,
  parentPath,
}: ChapterWrapperProps) {
  const chapter = getChapter(chapterPath);
  const navPath = parentPath ?? chapterPath;
  const prev = getPrevChapter(navPath);
  const next = getNextChapter(navPath);

  const title = chapter?.title ?? fallbackTitle ?? "";
  const num = chapter?.number ?? "";
  const showWhat = whatThisShows ?? chapter?.whatThisShows;
  const showWhy = whyItMatters ?? chapter?.whyItMatters;

  return (
    <div className="space-y-6">
      {/* Chapter header */}
      <div>
        <div className="mb-1 text-xs text-muted-foreground">
          {chapter?.part ?? "GUHMM Interactive Evidence System"}
        </div>
        <h2 className="text-xl font-semibold tracking-tight">
          {num ? `Chapter ${num}: ` : ""}
          {title}
        </h2>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Muhammad Aftab Ali
        </p>
      </div>

      {/* What This Shows */}
      {showWhat && (
        <div className="rounded-lg border border-primary/20 bg-primary/5 px-4 py-3">
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wider text-primary">
            What This Shows
          </h3>
          <p className="text-sm leading-relaxed text-muted-foreground">
            {showWhat}
          </p>
        </div>
      )}

      {/* Why This Matters */}
      {showWhy && (
        <div className="rounded-lg border border-border/50 bg-muted/20 px-4 py-3">
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Why This Matters vs Standard Models
          </h3>
          <p className="text-sm leading-relaxed text-muted-foreground">
            {showWhy}
          </p>
        </div>
      )}

      {/* Page content */}
      {children}

      {/* Navigation footer */}
      <div className="flex items-center justify-between border-t border-border/50 pt-4 mt-6">
        {prev ? (
          <Link
            to={prev.path}
            className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <ChevronLeft className="h-4 w-4" />
            <span>
              {prev.number ? `Chapter ${prev.number}: ` : ""}
              {prev.title}
            </span>
          </Link>
        ) : (
          <div />
        )}
        {next ? (
          <Link
            to={next.path}
            className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <span>
              {next.number ? `Chapter ${next.number}: ` : ""}
              {next.title}
            </span>
            <ChevronRight className="h-4 w-4" />
          </Link>
        ) : (
          <div />
        )}
      </div>
    </div>
  );
}
