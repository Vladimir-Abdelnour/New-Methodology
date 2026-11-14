"""Local-profile delay-cost tables and figures (2050 S=1.00 reference)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.run_delay_cost import main

if __name__ == "__main__":
    main()
