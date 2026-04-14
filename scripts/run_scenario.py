#!/usr/bin/env python3
"""One-click scenario runner CLI — Sprint 36.

Usage:
    python scripts/run_scenario.py gfc_2008
    python scripts/run_scenario.py covid_2020 --replications 1000
    python scripts/run_scenario.py --list

Runs the full pipeline: fetch → calibrate → simulate → validate → store.
"""

import argparse
import json
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))


def main():
    parser = argparse.ArgumentParser(
        description="GUHMM One-Click Scenario Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/run_scenario.py gfc_2008
    python scripts/run_scenario.py covid_2020 --replications 500
    python scripts/run_scenario.py --list
    python scripts/run_scenario.py --list --severity extreme
        """,
    )
    parser.add_argument("scenario", nargs="?", help="Scenario ID (e.g., gfc_2008)")
    parser.add_argument("--list", action="store_true", help="List all available scenarios")
    parser.add_argument("--replications", "-n", type=int, default=100,
                        help="Number of Monte Carlo replications (default: 100)")
    parser.add_argument("--quarters", "-q", type=int, default=None,
                        help="Override simulation horizon (quarters)")
    parser.add_argument("--severity", type=str, default=None,
                        help="Filter scenarios by severity (low/medium/high/extreme)")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")

    args = parser.parse_args()

    from config.scenarios.scenario_library import list_scenarios, SCENARIO_LIBRARY

    if args.list:
        scenarios = list_scenarios()
        if args.severity:
            scenarios = [s for s in scenarios if s["severity"] == args.severity]

        if args.json:
            print(json.dumps(scenarios, indent=2))
        else:
            print(f"\n{'='*70}")
            print(f"  GUHMM Historical Scenario Library — {len(scenarios)} scenarios")
            print(f"{'='*70}\n")
            for s in scenarios:
                severity_badge = {
                    "low": "[LOW]", "medium": "[MED]",
                    "high": "[HIGH]", "extreme": "[!!!]",
                }.get(s["severity"], "")
                print(f"  {s['id']:<25} {severity_badge:<7} {s['name']}")
                print(f"  {'':25} {s['date_range'][0]} to {s['date_range'][1]}")
                print(f"  {'':25} Pillars: {s['pillars_tested']}, "
                      f"Criteria: {s['acceptance_criteria_count']}")
                print()
        return

    if not args.scenario:
        parser.print_help()
        sys.exit(1)

    if args.scenario not in SCENARIO_LIBRARY:
        print(f"Error: Unknown scenario '{args.scenario}'")
        print(f"Available: {', '.join(SCENARIO_LIBRARY.keys())}")
        sys.exit(1)

    # Run the pipeline
    from guhmm.pipeline.scenario_runner import ScenarioRunner

    print(f"\n{'='*70}")
    print(f"  GUHMM Scenario Runner — {args.scenario}")
    print(f"  Replications: {args.replications}")
    print(f"{'='*70}\n")

    runner = ScenarioRunner(
        scenario_id=args.scenario,
        n_replications=args.replications,
        quarters=args.quarters,
    )

    result = runner.run()

    if args.json:
        output = {
            "job_id": result.job_id,
            "scenario_id": result.scenario_id,
            "scenario_name": result.scenario_name,
            "status": result.status.value,
            "wall_clock_seconds": result.wall_clock_seconds,
            "overall_verdict": result.overall_verdict,
            "pass_count": result.pass_count,
            "fail_count": result.fail_count,
            "total_criteria": result.total_criteria,
            "srm_hash": result.srm_hash,
            "stages": [
                {"stage": s.stage.value, "success": s.success,
                 "duration": s.duration_seconds}
                for s in result.stages
            ],
        }
        print(json.dumps(output, indent=2))
    else:
        # Pretty print results
        for stage in result.stages:
            status = "OK" if stage.success else "FAIL"
            print(f"  [{status}] {stage.stage.value:<15} {stage.duration_seconds:>6.3f}s")
            if stage.data:
                for k, v in stage.data.items():
                    print(f"         {k}: {v}")

        print(f"\n{'─'*50}")
        print(f"  Verdict: {result.overall_verdict.upper()}")
        print(f"  Criteria: {result.pass_count}/{result.total_criteria} passed")
        print(f"  Time: {result.wall_clock_seconds:.3f}s")
        print(f"  SRM Hash: {result.srm_hash[:16]}...")

        if result.validation_verdicts:
            print(f"\n  Validation Details:")
            for v in result.validation_verdicts:
                icon = "PASS" if v.passed else "FAIL"
                print(f"    [{icon}] {v.description}")
                print(f"           Expected: {v.expected}, Actual: {v.actual}")

        if result.error:
            print(f"\n  ERROR: {result.error}")

    print()


if __name__ == "__main__":
    main()
