"""Tests for output archive packaging."""

from __future__ import annotations

import zipfile
from pathlib import Path

from evload.package_outputs import package_output_zips
from evload.paths import Paths


def test_package_output_zips(tmp_path: Path):
    root = tmp_path
    (root / "config").mkdir()
    (root / "config" / "methodology.yaml").write_text("scenarios: [1.0]\n")
    paths = Paths(root)
    paths.ensure_output_dirs()

    (paths.out_adoption / "tract_features.parquet").write_bytes(b"PAR1")
    (paths.out_metrics / "substation_metrics.parquet").write_bytes(b"PAR2")
    (paths.out_figures_data / "figure_01_ev_adoption_rate_2050.parquet").write_bytes(b"PAR3")
    (paths.out_figures_images / "figure_01_ev_adoption_rate_2050.png").write_bytes(b"PNG1")
    (paths.out_figures_images / "stale.pdf").write_bytes(b"PDF")
    (paths.out_figures / "README.md").write_text("# figures\n")
    (paths.out_figures / "_cache" / "skip.bin").parent.mkdir(parents=True, exist_ok=True)
    (paths.out_figures / "_cache" / "skip.bin").write_bytes(b"NO")

    zips = package_output_zips(paths)
    assert zips["data"].is_file()
    assert zips["images"].is_file()

    with zipfile.ZipFile(zips["images"]) as zf:
        names = set(zf.namelist())
    assert "figures/images/figure_01_ev_adoption_rate_2050.png" in names
    assert "figures/README.md" in names
    assert not any(n.endswith(".pdf") for n in names)

    with zipfile.ZipFile(zips["data"]) as zf:
        names = set(zf.namelist())
    assert "adoption/tract_features.parquet" in names
    assert "metrics/substation_metrics.parquet" in names
    assert "figures/data/figure_01_ev_adoption_rate_2050.parquet" in names
    assert not any("images/" in n for n in names)
    assert not any("_cache" in n for n in names)
