#!/usr/bin/env python3
"""Evaluate 2025–2050 tract trajectories from the stored logistic parameters."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.analysis.annual import write_annual_tracts  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    path = write_annual_tracts(Paths(ROOT))
    print(path)


if __name__ == "__main__":
    main()
