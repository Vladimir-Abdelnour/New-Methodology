#!/usr/bin/env python3
"""Write Manuscript 1 result tables from the fitted adoption outputs."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.analysis.annual import write_annual_tracts  # noqa: E402
from evload.analysis.manuscript.adoption_results import write_result_tables  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> int:
    paths = Paths(ROOT)
    annual = paths.out_adoption / "tract_adoption_annual.parquet"
    forecast = paths.out_adoption / "tract_adoption_forecast.parquet"
    if not annual.exists() or annual.stat().st_mtime < forecast.stat().st_mtime:
        print(write_annual_tracts(paths))
    written, problems = write_result_tables(paths, paths.analysis_tables)
    for name, path in written.items():
        print(f"{name}: {path}")
    if problems:
        print("Result checks failed:")
        for item in problems:
            print(f"  {item}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
