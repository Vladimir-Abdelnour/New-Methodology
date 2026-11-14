"""Level 3A peak-window tariff alignment tables and figures."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.run_alignment import main

if __name__ == "__main__":
    main()
