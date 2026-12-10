#!/usr/bin/env python3
"""Refit adoption sensitivity cases without editing methodology.yaml."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.analysis.manuscript.sensitivity import write_sensitivity  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    path = write_sensitivity(Paths(ROOT))
    print(path)


if __name__ == "__main__":
    main()
