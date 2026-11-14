#!/usr/bin/env python3
"""Generate Figure 8 ArcGIS-style symbology previews (does not touch publication fig 8)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.figures.fig08_symbology import FIG08_ARCGIS_MODES, fig08_regular_vs_smart50_arcgis
from evload.figures.geo import GeoBundle
from evload.figures.style import apply_style, maybe_mpl
from evload.paths import Paths
from evload.progress import log


def main() -> None:
    p = argparse.ArgumentParser(description="Figure 8 ArcGIS symbology previews")
    p.add_argument(
        "--mode",
        choices=list(FIG08_ARCGIS_MODES),
        nargs="*",
        default=list(FIG08_ARCGIS_MODES),
        help="Symbology mode(s) to render",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "analysis" / "figures" / "previews",
        help="Output directory for preview PNG/PDF/SVG",
    )
    args = p.parse_args()

    paths = Paths(ROOT)
    apply_style()
    plt = maybe_mpl()
    geo = GeoBundle(paths)
    args.out.mkdir(parents=True, exist_ok=True)

    for mode in args.mode:
        log(f"Figure 8 preview: {mode}")
        meta = fig08_regular_vs_smart50_arcgis(paths, geo, plt, mode=mode, preview_dir=args.out)
        log(f"  wrote {meta['filename']}")


if __name__ == "__main__":
    main()
