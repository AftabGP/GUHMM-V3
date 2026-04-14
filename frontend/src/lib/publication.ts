/**
 * Publication mode flag.
 *
 * When true, pages render explanatory text instead of raw numerical
 * values where IP protection applies (exact calibration parameter
 * values, exposure matrix entries, contagion channel weights, etc.).
 */
export const PUBLICATION_MODE = true;

/**
 * Honest caveat that MUST appear on the landing page and /accuracy.
 */
export const SYNTHETIC_DATA_CAVEAT =
  "Current AUROC scores use synthetic evaluation data generated from the model's own crisis catalog. Real out-of-sample calibration runs against historical data are Sprint 41 scope. The accuracy engine infrastructure is complete and publication-ready; the evidence base is not yet populated with real predictions.";
