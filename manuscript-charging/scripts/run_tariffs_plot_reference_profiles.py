"""Write the reference min_delay vs max_delay charging profile chart."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.extensions.tariffs.plot_reference_profiles import plot_min_max_delay_reference  # noqa: E402
from evload.paths import Paths  # noqa: E402


def main() -> None:
    png, parquet = plot_min_max_delay_reference(Paths(ROOT))
    print(f"Wrote {png}")
    print(f"Wrote {parquet}")


if __name__ == "__main__":
    main()
