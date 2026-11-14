"""Load EIA Form 861 utility ownership (Frame file) for crosswalk."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

EIA861_ZIP_URL = "https://www.eia.gov/electricity/data/eia861/archive/zip/f8612024.zip"
EIA861_DATA_YEAR = 2024


def _normalize_name(name: str) -> str:
    s = str(name).upper()
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return " ".join(s.split())


def primary_ownership_class(ownership: str, ownership_code: str) -> str:
    """Map EIA ownership to manuscript comparison groups; do not fold in other types."""
    own = str(ownership).strip()
    code = str(ownership_code).strip().upper()
    if own == "Investor Owned" or code == "I":
        return "investor_owned"
    if own == "Cooperative" or code == "C":
        return "cooperative"
    if own == "Municipal" or code == "M":
        return "municipal"
    return "other"


def _read_frame_zip(zip_path: Path, data_year: int) -> pd.DataFrame:
    frame_name = f"Frame_{data_year}.xlsx"
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open(frame_name) as handle:
            frame = pd.read_excel(handle, sheet_name="Frame")
    frame = frame.rename(
        columns={
            "Utility Number": "eia_id",
            "Utility Name": "eia_utility_name",
            "Ownership Code": "eia_ownership_code",
            "Ownership": "eia_ownership",
        }
    )
    frame["eia_id"] = pd.to_numeric(frame["eia_id"], errors="coerce").astype("Int64")
    frame = frame[frame["eia_id"].notna()].copy()
    frame["eia_id"] = frame["eia_id"].astype(int)
    frame["eia_data_year"] = int(data_year)
    return frame


def load_eia861_frame(raw_dir: Path, *, download: bool = True) -> pd.DataFrame:
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / f"f861{EIA861_DATA_YEAR}.zip"
    cache_path = raw_dir / f"eia861_frame_{EIA861_DATA_YEAR}.parquet"
    if cache_path.exists():
        return pd.read_parquet(cache_path)

    if not zip_path.exists():
        if not download:
            raise FileNotFoundError(f"Missing EIA-861 archive: {zip_path}")
        import urllib.request

        urllib.request.urlretrieve(EIA861_ZIP_URL, zip_path)

    frame = _read_frame_zip(zip_path, EIA861_DATA_YEAR)
    fallback_year = EIA861_DATA_YEAR - 1
    fallback_zip = raw_dir / f"f861{fallback_year}.zip"
    if not fallback_zip.exists() and download:
        import urllib.request

        urllib.request.urlretrieve(
            f"https://www.eia.gov/electricity/data/eia861/archive/zip/f861{fallback_year}.zip",
            fallback_zip,
        )
    if fallback_zip.exists():
        prior = _read_frame_zip(fallback_zip, fallback_year)
        add = prior[~prior["eia_id"].isin(frame["eia_id"])]
        if not add.empty:
            frame = pd.concat([frame, add], ignore_index=True)

    frame["ownership_class"] = [
        primary_ownership_class(o, c) for o, c in zip(frame["eia_ownership"], frame["eia_ownership_code"])
    ]
    frame["eia_name_norm"] = frame["eia_utility_name"].map(_normalize_name)
    frame = frame.sort_values("eia_data_year", ascending=False).drop_duplicates("eia_id", keep="first")
    frame.to_parquet(cache_path, index=False)
    return frame


def build_crosswalk(
    appendix: pd.DataFrame,
    frame: pd.DataFrame,
    substation_service: pd.DataFrame,
) -> pd.DataFrame:
    """Join Appendix B utilities to EIA ownership and modeled substation counts."""
    app = appendix.copy()
    app["eia_id"] = pd.to_numeric(app["eia_id"], errors="coerce").astype("Int64")
    dup = app["eia_id"].duplicated(keep=False)
    if dup.any():
        raise ValueError(f"Duplicate eia_id in appendix table: {app.loc[dup, 'eia_id'].tolist()}")

    svc = substation_service.copy()
    svc["eia_id"] = pd.to_numeric(svc["SERVICE"], errors="coerce").astype(int)
    svc_agg = (
        svc.groupby("eia_id", as_index=False)
        .agg(
            n_substations=("Voronoi_ID", "nunique"),
            modeled_states=("STATE", lambda s: ",".join(sorted(set(s.astype(str))))),
        )
    )

    out = app.merge(frame, on="eia_id", how="left")
    out = out.merge(svc_agg, on="eia_id", how="left")
    out["n_substations"] = out["n_substations"].fillna(0).astype(int)
    out["modeled_states"] = out["modeled_states"].fillna("")
    out["appendix_name_norm"] = out["utility_name"].map(_normalize_name)
    out["name_match"] = _names_equal(out["appendix_name_norm"], out["eia_name_norm"])
    out["eia_match_status"] = np.where(
        out["eia_utility_name"].isna(),
        "no_eia_frame_match",
        np.where(out["name_match"], "eia_id_and_name_ok", "eia_id_name_mismatch"),
    )
    out["in_modeled_network"] = out["n_substations"] > 0
    out["ownership_class"] = out["ownership_class"].fillna("unmatched")
    out["eia_data_year"] = out.get("eia_data_year")
    return out


def _names_equal(a: pd.Series, b: pd.Series) -> np.ndarray:
    left = a.fillna("").astype(str)
    right = b.fillna("").astype(str)
    eq = left == right
    # Treat one name contained in the other as weak match (multi-state branding).
    weak = np.array(
        [
            (x in y or y in x) if x and y else False
            for x, y in zip(left, right)
        ],
        dtype=bool,
    )
    return eq.to_numpy() | weak
