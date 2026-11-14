#!/usr/bin/env python3
"""Build substation charging loads from a Manuscript 1 adoption forecast."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.pipeline import run_pipeline  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description="Charging and substation loads (Manuscript 2)")
    p.add_argument("--states", nargs="*", default=None, help="Two-letter state codes, e.g. VT CO")
    p.add_argument("--years", nargs="*", type=int, default=None, help="Forecast years to retain after adoption")
    p.add_argument("--no-figures", action="store_true")
    p.add_argument("--force", action="store_true", help="Recompute even if outputs already exist")
    p.add_argument("--workers", type=int, default=None, help="Process workers (default: fit in 12 GB RAM)")
    p.add_argument("--ram-gb", type=float, default=12.0, help="RAM budget for worker sizing")
    args = p.parse_args()
    scope = " ".join(args.states) if args.states else "all states (CONUS)"
    print(f"evload  {scope}", flush=True)
    run_pipeline(
        states=args.states,
        figures=not args.no_figures,
        root=ROOT,
        forecast_years=args.years,
        force=args.force,
        workers=args.workers,
        ram_budget_gb=args.ram_gb,
    )


if __name__ == "__main__":
    main()
