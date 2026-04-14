"""Sprint 41.C — Run real accuracy evaluation."""
import os
import sys

# Prompt for password if not set
if not os.environ.get("PGPASSWORD"):
    import getpass
    pw = getpass.getpass("PostgreSQL password: ")
    os.environ["PGPASSWORD"] = pw

from guhmm.pipeline.accuracy_engine import AccuracyEngine

print("Starting accuracy evaluation (fast mode)...")
engine = AccuracyEngine(n_bootstrap=200, seed=42, fast_mode=True)
report = engine.run_evaluation()

print(f"\n=== REAL ACCURACY EVALUATION ===")
print(f"Data source: {report.data_source}")
print(f"AUROC 4Q: {report.auroc_4q.auroc:.3f} [{report.auroc_4q.ci_lower:.3f}, {report.auroc_4q.ci_upper:.3f}]")
print(f"AUROC 8Q: {report.auroc_8q.auroc:.3f} [{report.auroc_8q.ci_lower:.3f}, {report.auroc_8q.ci_upper:.3f}]")
print(f"BIS credit gap AUROC: {report.bis_credit_gap_auroc:.3f}")
if report.delong_vs_bis:
    print(f"DeLong vs BIS: z={report.delong_vs_bis.z_statistic:.2f}, p={report.delong_vs_bis.p_value:.4f}")
print(f"Batting average: {report.batting_average:.2f}")
print(f"Overall verdict: {report.overall_verdict}")
print(f"Channels significant: {report.significant_channels}")
print(f"PC1 variance: {report.global_cycle_pc1_variance:.1f}%")
print(f"Hierarchy tax EMBI corr: {report.hierarchy_tax_embi_correlation:.3f} (p={report.hierarchy_tax_embi_p_value:.4f})")
print(f"Wall clock: {report.wall_clock_seconds:.1f}s")

print(f"\nPer-crisis results ({len(report.per_crisis)} episodes):")
for pc in report.per_crisis:
    v = "PASS" if pc.pass_verdict else "FAIL"
    print(f"  {pc.episode_id}: P={pc.predicted_probability:.3f}, actual={pc.actual_crisis}, verdict={v}")

print(f"\nChannel ablation ({len(report.channel_ablation)} channels):")
for ca in report.channel_ablation:
    sig = "*" if ca.significant else " "
    print(f"  {sig} {ca.channel}: full={ca.full_auroc:.3f}, ablated={ca.ablated_auroc:.3f}, delta={ca.delta_auroc:.3f}")

print(f"\nForbes-Rigobon ({len(report.forbes_rigobon_results)} pairs):")
for fr in report.forbes_rigobon_results:
    c = "CONTAGION" if fr.is_contagion else "interdependence"
    print(f"  {fr.crisis_pair}: raw={fr.raw_correlation:.3f}, adj={fr.adjusted_correlation:.3f} -> {c}")

print(f"\nModel evolution ({len(report.model_evolution)} snapshots):")
for ms in report.model_evolution:
    print(f"  Sprint {ms.sprint}: AUROC_4Q={ms.auroc_4q:.3f}, AUROC_8Q={ms.auroc_8q:.3f} — {ms.description}")

print("\n=== DONE ===")
