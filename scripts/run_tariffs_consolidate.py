"""Merge Level 2 tariff sources into consolidated utility tables."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.consolidate_level2 import main

if __name__ == "__main__":
    main()
