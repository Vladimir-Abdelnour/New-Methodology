"""Zip pipeline tabular outputs and publication images for sharing."""

from __future__ import annotations

import zipfile
from pathlib import Path

from evload.paths import Paths
from evload.progress import log

_DATA_ROOTS = ("adoption", "geospatial", "charging", "metrics", "qa")
_SKIP_DIR_NAMES = {"_cache", "__pycache__", ".DS_Store"}


def _should_skip_dir(name: str) -> bool:
    return name in _SKIP_DIR_NAMES or name.startswith(".")


def _add_file(zf: zipfile.ZipFile, path: Path, arcname: str) -> None:
    zf.write(path, arcname)


def _add_tree(
    zf: zipfile.ZipFile,
    root: Path,
    *,
    arc_prefix: str,
    suffixes: set[str] | None = None,
) -> int:
    if not root.exists():
        return 0
    n = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(_should_skip_dir(part) for part in path.relative_to(root).parts[:-1]):
            continue
        if path.suffix.lower() == ".zip":
            continue
        if suffixes is not None and path.suffix.lower() not in suffixes:
            continue
        rel = path.relative_to(root).as_posix()
        _add_file(zf, path, f"{arc_prefix}/{rel}" if arc_prefix else rel)
        n += 1
    return n


def package_output_zips(paths: Paths) -> dict[str, Path]:
    """Write ``outputs_data.zip`` and ``outputs_images.zip`` under ``data/outputs/``.

    - **images**: PNGs under ``figures/images/`` (plus figure README/FIGURES.md if present)
    - **data**: adoption, geospatial, charging, metrics, qa, and ``figures/data/`` parquets
    """
    out = paths.data_outputs
    out.mkdir(parents=True, exist_ok=True)
    images_zip = out / "outputs_images.zip"
    data_zip = out / "outputs_data.zip"

    log("Packaging: outputs_images.zip")
    with zipfile.ZipFile(images_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        n_img = _add_tree(
            zf,
            paths.out_figures_images,
            arc_prefix="figures/images",
            suffixes={".png"},
        )
        for name in ("README.md", "FIGURES.md"):
            md = paths.out_figures / name
            if md.is_file():
                _add_file(zf, md, f"figures/{name}")
                n_img += 1
    log(f"  {images_zip.name}: {n_img:,} files")

    log("Packaging: outputs_data.zip")
    with zipfile.ZipFile(data_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        n_data = 0
        for name in _DATA_ROOTS:
            n_data += _add_tree(zf, out / name, arc_prefix=name)
        n_data += _add_tree(
            zf,
            paths.out_figures_data,
            arc_prefix="figures/data",
            suffixes={".parquet"},
        )
    log(f"  {data_zip.name}: {n_data:,} files")
    return {"images": images_zip, "data": data_zip}
