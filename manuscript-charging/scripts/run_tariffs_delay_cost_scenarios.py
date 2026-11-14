"""Local delay cost across all adoption scenarios S."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.run_delay_cost_scenarios import main

if __name__ == "__main__":
    main()
