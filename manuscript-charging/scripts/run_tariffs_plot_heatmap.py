"""Level 2 tariff archetype and hourly-price heatmap figures."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.plot_price_heatmap import main

if __name__ == "__main__":
    main()
