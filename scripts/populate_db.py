"""CLI entry point — populate PostgreSQL (and optionally Neo4j) with GUHMM ontology data.

Usage::

    # PostgreSQL (production)
    python scripts/populate_db.py \\
        --db postgresql://guhmm:secret@localhost/guhmm_v2 \\
        --neo4j bolt://localhost:7687 \\
        --neo4j-user neo4j \\
        --neo4j-password secret

    # SQLite in-memory (offline dev / CI)
    python scripts/populate_db.py

    # Clear existing graph before loading
    python scripts/populate_db.py --clear

Environment variable alternative (avoids passing credentials on command line)::

    GUHMM_DB_URL=postgresql://...  GUHMM_NEO4J_URI=bolt://...
    GUHMM_NEO4J_USER=neo4j         GUHMM_NEO4J_PASSWORD=secret
    python scripts/populate_db.py
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

# Allow running as a script without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from guhmm.data.loader import OntologyLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("populate_db")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Populate GUHMM ontology databases")
    p.add_argument(
        "--db",
        default=os.environ.get("GUHMM_DB_URL"),
        help="PostgreSQL connection string (omit for SQLite in-memory)",
    )
    p.add_argument(
        "--neo4j",
        default=os.environ.get("GUHMM_NEO4J_URI"),
        help="Neo4j bolt URI, e.g. bolt://localhost:7687 (omit to skip Neo4j)",
    )
    p.add_argument(
        "--neo4j-user",
        default=os.environ.get("GUHMM_NEO4J_USER", "neo4j"),
        help="Neo4j username (default: neo4j)",
    )
    p.add_argument(
        "--neo4j-password",
        default=os.environ.get("GUHMM_NEO4J_PASSWORD", "neo4j"),
        help="Neo4j password",
    )
    p.add_argument(
        "--clear",
        action="store_true",
        help="Clear the Neo4j graph before loading",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()

    if args.db:
        logger.info("Target database: PostgreSQL at %s", args.db.split("@")[-1])
    else:
        logger.info("Target database: SQLite in-memory (offline mode)")

    if args.neo4j:
        logger.info("Neo4j: %s (user=%s)", args.neo4j, args.neo4j_user)
    else:
        logger.info("Neo4j: skipped")

    loader = OntologyLoader(
        db_url=args.db,
        neo4j_uri=args.neo4j,
        neo4j_auth=(args.neo4j_user, args.neo4j_password),
    )

    try:
        # Optionally wipe the Neo4j graph first
        if args.clear and loader._neo4j is not None:
            logger.warning("Clearing Neo4j graph (--clear specified)")
            loader._neo4j.clear_graph()

        summary = loader.load_all()

        sep = "-" * 45
        print(f"\n{sep}")
        print("  Load Summary")
        print(sep)
        print(f"  Institutions : {summary['institutions']:>6,}")
        print(f"  Legal bases  : {summary['legal_bases']:>6,}")
        print(f"  Parameters   : {summary['parameters']:>6,}")
        print(f"  Relationships: {summary['relationships']:>6,}")
        print(f"{sep}\n")

        # Verify via backend counts (cross-check)
        db = loader._backend
        db_inst = db.count_institutions()
        db_params = db.count_parameters()
        db_rels = db.count_relationships()

        print(f"{sep}")
        print("  Database Verification")
        print(sep)
        print(f"  DB institutions : {db_inst:>6,}")
        print(f"  DB parameters   : {db_params:>6,}")
        print(f"  DB relationships: {db_rels:>6,}")

        tier_counts = db.count_institutions_by_tier()
        print("\n  Institutions by tier:")
        for tier, count in sorted(tier_counts.items()):
            print(f"    Tier {tier:>2}: {count:>4,}")
        print(f"{sep}\n")

        # Sprint 21 verification criteria (superset of Sprint 20)
        _verify_sprint21(db_inst, db_params, db_rels)

    finally:
        loader.close()


def _verify_sprint21(institutions: int, parameters: int, relationships: int) -> None:
    """Assert Sprint 21 minimum counts are met.

    Sprint 21 targets (same entity counts as S20, +9 legal bases):
      Institutions:  767 (unchanged)
      Parameters:    235 (unchanged)
      Relationships: 1840 (unchanged)
    """
    failures: list[str] = []

    if institutions < 767:
        failures.append(
            f"Institution count {institutions} < 767"
        )
    if parameters < 235:
        failures.append(
            f"Parameter count {parameters} < 235"
        )
    if relationships < 1840:
        failures.append(
            f"Relationship count {relationships} < 1840"
        )

    if failures:
        logger.error("Sprint 21 verification FAILED:")
        for f in failures:
            logger.error("  ✗ %s", f)
        sys.exit(1)
    else:
        logger.info(
            "Sprint 21 verification PASSED — %d inst, %d params, %d rels",
            institutions, parameters, relationships,
        )


if __name__ == "__main__":
    main()
