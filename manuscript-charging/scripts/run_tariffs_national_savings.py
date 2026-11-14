"""Nationwide consumer savings from managed charging (Section 3.3)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.run_national_savings import main

if __name__ == "__main__":
    main()
