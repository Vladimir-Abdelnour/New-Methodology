#!/usr/bin/env python3
"""Plot the Manuscript 1 results package from analysis tables."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.figures.adoption_results import write_adoption_result_figures  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    paths = Paths(ROOT)
    write_adoption_result_figures(paths, paths.analysis_tables)
    print(paths.out_figures_images)


if __name__ == "__main__":
    main()
