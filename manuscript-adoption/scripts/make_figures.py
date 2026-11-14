"""Generate publication figures from rebuilt methodology outputs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.figures.publication import write_publication_figures  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description="Publication figures from data/outputs")
    p.add_argument("--only", nargs="*", default=None, help="Figure ids, e.g. 01 06 10a 15")
    p.add_argument("--force-geo", action="store_true", help="Rebuild census/Voronoi geometry caches")
    args = p.parse_args()
    write_publication_figures(Paths(ROOT), only=args.only, force_geo=args.force_geo)


if __name__ == "__main__":
    main()
