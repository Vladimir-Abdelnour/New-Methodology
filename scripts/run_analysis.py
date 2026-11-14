"""Run post-pipeline exploratory and manuscript-support analysis."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from evload.analysis.exploratory.peak_energy import peak_energy_section
from evload.analysis.exploratory.rank_stability import rank_stability_section
from evload.analysis.exploratory.separability import separability_section
from evload.analysis.manuscript.coverage import write_coverage_flag
from evload.analysis.manuscript.distributions import write_distribution_tables
from evload.analysis.manuscript.early_adoption import write_early_adoption_tables
from evload.analysis.manuscript.peak_window import write_peak_window_tables
from evload.analysis.manuscript.threshold_crossing import write_threshold_summary
from evload.analysis.manuscript.utility_growth import write_utility_growth_table
from evload.paths import Paths


def _write_exploratory(paths: Paths, out_md: Path) -> None:
    m = pd.read_parquet(paths.out_metrics / "substation_metrics.parquet")
    body = [
        "# Exploratory findings",
        "",
        "Category-2 questions on corrected national outputs. Does **not** change the production model.",
        "",
        f"Metrics table: `{len(m):,}` rows in `data/outputs/metrics/substation_metrics.parquet`.",
        "All correlations and ranks aggregate to one row per Voronoi polygon before computation.",
        "",
    ]
    body += peak_energy_section(m)
    body += rank_stability_section(m)
    body += separability_section(m)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(body))
    print(f"wrote {out_md}")


def _write_manuscript_tables(paths: Paths, tables_dir: Path) -> None:
    tables_dir.mkdir(parents=True, exist_ok=True)
    write_coverage_flag(paths, tables_dir)
    write_early_adoption_tables(paths, tables_dir)
    write_utility_growth_table(paths, tables_dir)
    write_threshold_summary(paths, tables_dir)
    write_distribution_tables(paths, tables_dir)
    write_peak_window_tables(paths, tables_dir)
    print(f"wrote tables under {tables_dir}")


def main() -> None:
    p = argparse.ArgumentParser(description="Post-pipeline analysis (exploratory + manuscript support)")
    p.add_argument("--exploratory", action="store_true", help="Write analysis/findings/exploratory.md")
    p.add_argument("--manuscript", action="store_true", help="Regenerate analysis/tables/*.parquet")
    p.add_argument("--all", action="store_true", help="Run both exploratory and manuscript steps")
    args = p.parse_args()
    if not (args.exploratory or args.manuscript or args.all):
        args.all = True

    paths = Paths(ROOT)
    analysis = ROOT / "analysis"
    if args.exploratory or args.all:
        _write_exploratory(paths, analysis / "findings" / "exploratory.md")
    if args.manuscript or args.all:
        _write_manuscript_tables(paths, analysis / "tables")


if __name__ == "__main__":
    main()
