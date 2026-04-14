"""CLI script — export GUHMM ontology as OWL/RDF-XML for Protege validation.

Usage::

    python scripts/export_owl.py
    python scripts/export_owl.py --output exports/guhmm_v2.owl
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Allow running as a script without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from guhmm.export.owl_exporter import GUHMMOntology

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("export_owl")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Export GUHMM ontology as OWL/RDF-XML")
    p.add_argument(
        "--output",
        default="exports/guhmm_v2.owl",
        help="Output file path (default: exports/guhmm_v2.owl)",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()

    onto = GUHMMOntology()
    summary = onto.build()
    out_path = onto.export(args.output)

    sep = "-" * 45
    print(f"\n{sep}")
    print("  OWL Export Summary")
    print(sep)
    print(f"  Institutions : {summary['institutions']:>6,}")
    print(f"  Legal bases  : {summary['legal_bases']:>6,}")
    print(f"  Parameters   : {summary['parameters']:>6,}")
    print(f"  Relationships: {summary['relationships']:>6,}")
    print(f"  RDF triples  : {summary['triples']:>6,}")
    print(f"  Output file  : {out_path}")
    print(f"{sep}\n")


if __name__ == "__main__":
    main()
