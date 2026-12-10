#!/usr/bin/env python3
"""Build the year-end Atlas ZIP battery-electric panel used by historical downscaling."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.adoption.atlas_zip import build_atlas_zip_panel  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    path = build_atlas_zip_panel(Paths(ROOT).adoption_inputs)
    print(path)


if __name__ == "__main__":
    main()
