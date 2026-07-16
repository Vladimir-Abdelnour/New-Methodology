#!/usr/bin/env python3
"""neighboorhood_effect.py

Compute the census-tract "neighborhood effect" for EV adoption using inverse-square distance
weighting among nearby tracts.

Implements:
  Eq. 9 (raw):   r~_i^{neigh} = sum_{n in N(i)} EV_n / D_{n,i}^2
  Eq. 10 (norm): r_i^{neigh}  = (sum_{n} EV_n / D_{n,i}^2) / (sum_{n} 1 / D_{n,i}^2)

Where:
  - EV_n is the EV adoption rate in neighboring tract n for a given year (default: 2023).
  - D_{n,i} is the great-circle distance (km) between tract centroids.
  - N(i) are tracts within a proximity threshold (km) of tract i (default: 100 km; set 25 km
    to match prior hardcoded behavior described in the project notes).

Inputs (project convention):
  - inputs/coordinate_census_tract.csv
      Columns used: 'Tract ID', 'Lat', 'Long'
  - outputs/ev_tract_historic_long.csv
      Columns used: 'tract_id', 'year', 'A_i_y' (adoption rate = EV_i_y / V_i)

Outputs:
  - outputs/tract_neighborhood_effect_<YEAR>.csv
      Columns:
        tract_id          (11-digit GEOID: SSCCCTTTTTT)
        year
        max_distance_km
        n_neighbors
        r_neigh_raw      (Eq. 9)
        r_neigh          (Eq. 10)
        sum_w            (sum 1/D^2)
        min_dist_km      (closest neighbor distance; NaN if none)

Tract GEOID structure (11 digits):
  - first 2 digits  = state FIPS (SS)
  - next 3 digits   = county FIPS (CCC)
  - last 6 digits   = tract code (TTTTTT)

Notes on geometry & performance:
  - Distances are computed as great-circle distances on a sphere (Earth radius 6371 km).
  - For fast neighbor queries, lat/long are mapped to 3D unit vectors (x,y,z) and indexed
    with scipy.spatial.cKDTree.

Usage:
  python neighboorhood_effect.py \
    --coord inputs/coordinate_census_tract.csv \
    --adoption outputs/ev_tract_historic_long.csv \
    --year 2023 \
    --max-distance-km 100 \
    --out outputs/tract_neighborhood_effect_2023.csv

"""

from __future__ import annotations

import argparse
import logging
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

import numpy as np
import pandas as pd

try:
    from scipy.spatial import cKDTree
except Exception as e:  # pragma: no cover
    cKDTree = None


EARTH_RADIUS_KM = 6371.0


# -------------------------------
# Helpers: IDs and geometry
# -------------------------------

def standardize_tract_id(value: object) -> Optional[str]:
    """Return 11-digit tract GEOID as a string, or None if it can't be parsed.

    Handles inputs like:
      - 1400000US04013000100  (ACS style)
      - 04013000100           (already GEOID)
      - 4013000100            (missing leading zero)

    Keeps only digits; if longer than 11, uses the last 11 digits.
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    s = str(value).strip()
    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits:
        return None
    if len(digits) > 11:
        digits = digits[-11:]
    if len(digits) < 11:
        digits = digits.zfill(11)
    return digits


def latlong_to_xyz(lat_deg: np.ndarray, lon_deg: np.ndarray) -> np.ndarray:
    """Convert arrays of (lat, lon) in degrees to Nx3 unit vectors."""
    lat = np.deg2rad(lat_deg.astype(float))
    lon = np.deg2rad(lon_deg.astype(float))
    x = np.cos(lat) * np.cos(lon)
    y = np.cos(lat) * np.sin(lon)
    z = np.sin(lat)
    return np.column_stack([x, y, z]).astype(np.float64)


def arc_distance_km(v: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Great-circle distance (km) between one vector v (3,) and many vectors u (N,3)."""
    # dot in [-1, 1]
    dots = u @ v
    dots = np.clip(dots, -1.0, 1.0)
    angles = np.arccos(dots)
    return angles * EARTH_RADIUS_KM


# -------------------------------
# Core computation
# -------------------------------

@dataclass(frozen=True)
class NeighborhoodEffectConfig:
    coord_path: Path
    adoption_path: Path
    out_path: Path
    year: int = 2023
    max_distance_km: float = 100.0
    # Small epsilon to avoid division-by-zero in rare numerical edge cases
    eps: float = 1e-12
    # If True, uses angular radius (theta) directly as KDTree radius (matches project notes).
    # If False, uses chord radius 2*sin(theta/2) (more geometrically exact).
    use_theta_as_tree_radius: bool = True


def load_coordinates(coord_path: Path) -> pd.DataFrame:
    df = pd.read_csv(coord_path)

    required = {"Tract ID", "Lat", "Long"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            f"{coord_path} is missing required columns: {sorted(missing)}. "
            f"Found columns: {list(df.columns)}"
        )

    df = df[["Tract ID", "Lat", "Long"]].copy()
    df["tract_id"] = df["Tract ID"].map(standardize_tract_id)
    df = df.dropna(subset=["tract_id", "Lat", "Long"]).copy()

    # Ensure numeric
    df["Lat"] = pd.to_numeric(df["Lat"], errors="coerce")
    df["Long"] = pd.to_numeric(df["Long"], errors="coerce")
    df = df.dropna(subset=["Lat", "Long"]).copy()

    df = df.drop_duplicates(subset=["tract_id"], keep="first")
    return df[["tract_id", "Lat", "Long"]]


def load_adoption_rates(adoption_path: Path, year: int) -> pd.DataFrame:
    df = pd.read_csv(adoption_path)

    required = {"tract_id", "year"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            f"{adoption_path} is missing required columns: {sorted(missing)}. "
            f"Found columns: {list(df.columns)}"
        )

    # Choose adoption-rate column.
    if "A_i_y" in df.columns:
        rate_col = "A_i_y"
    elif "adoption_rate" in df.columns:
        rate_col = "adoption_rate"
    elif "penetration_i" in df.columns:
        # fallback for other outputs
        rate_col = "penetration_i"
    else:
        raise ValueError(
            f"{adoption_path} must include an adoption rate column like 'A_i_y' "
            f"(preferred) or 'adoption_rate' or 'penetration_i'."
        )

    df = df[["tract_id", "year", rate_col]].copy()
    df["tract_id"] = df["tract_id"].map(standardize_tract_id)
    df = df.dropna(subset=["tract_id", "year", rate_col]).copy()

    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df[rate_col] = pd.to_numeric(df[rate_col], errors="coerce")
    df = df.dropna(subset=["year", rate_col]).copy()

    df = df[df["year"] == year].copy()
    if df.empty:
        raise ValueError(
            f"No adoption-rate rows found for year={year} in {adoption_path}."
        )

    # If duplicates exist, average them.
    df = (
        df.groupby("tract_id", as_index=False)[rate_col]
        .mean()
        .rename(columns={rate_col: "ev_rate"})
    )

    # Clean: clamp to [0,1] if it looks like a fraction; if values are percentages [0,100],
    # convert to fraction.
    q99 = float(df["ev_rate"].quantile(0.99))
    if q99 > 1.5:  # likely %
        df["ev_rate"] = df["ev_rate"] / 100.0
    df["ev_rate"] = df["ev_rate"].clip(lower=0.0)

    return df


def compute_neighborhood_effect(cfg: NeighborhoodEffectConfig) -> pd.DataFrame:
    if cKDTree is None:  # pragma: no cover
        raise ImportError(
            "scipy is required for cKDTree. Install with: pip install scipy"
        )

    log = logging.getLogger(__name__)

    coords = load_coordinates(cfg.coord_path)
    adoption = load_adoption_rates(cfg.adoption_path, cfg.year)

    df = coords.merge(adoption, on="tract_id", how="inner")

    n_coords = len(coords)
    n_adopt = len(adoption)
    n_used = len(df)
    log.info(
        "Loaded %d tracts with coordinates; %d tracts with adoption rates for %d; using %d after merge.",
        n_coords,
        n_adopt,
        cfg.year,
        n_used,
    )

    if n_used == 0:
        raise ValueError("No tracts remain after merging coordinates with adoption rates.")

    xyz = latlong_to_xyz(df["Lat"].to_numpy(), df["Long"].to_numpy())
    tree = cKDTree(xyz)

    theta = float(cfg.max_distance_km) / EARTH_RADIUS_KM
    if cfg.use_theta_as_tree_radius:
        radius = theta
    else:
        radius = 2.0 * math.sin(theta / 2.0)

    ev = df["ev_rate"].to_numpy(dtype=np.float64)

    out_raw = np.zeros(n_used, dtype=np.float64)
    out_norm = np.zeros(n_used, dtype=np.float64)
    out_n = np.zeros(n_used, dtype=np.int32)
    out_sumw = np.zeros(n_used, dtype=np.float64)
    out_mind = np.full(n_used, np.nan, dtype=np.float64)

    # Loop over tracts
    for i in range(n_used):
        idxs = tree.query_ball_point(xyz[i], r=radius)
        # remove self
        if i in idxs:
            idxs.remove(i)
        if not idxs:
            continue

        nbr_xyz = xyz[idxs]
        d_km = arc_distance_km(xyz[i], nbr_xyz)

        # In practice d_km should always be >0 after removing self; protect anyway
        d2 = d_km * d_km + cfg.eps
        w = 1.0 / d2

        num = float(np.sum(ev[idxs] * w))
        den = float(np.sum(w))

        out_raw[i] = num
        out_sumw[i] = den
        out_n[i] = len(idxs)
        out_mind[i] = float(np.min(d_km)) if len(d_km) else np.nan
        out_norm[i] = num / den if den > 0 else 0.0

        if (i + 1) % 5000 == 0:
            log.info("Processed %d / %d tracts...", i + 1, n_used)

    out = pd.DataFrame(
        {
            "tract_id": df["tract_id"].to_numpy(),
            "year": cfg.year,
            "max_distance_km": float(cfg.max_distance_km),
            "n_neighbors": out_n,
            "r_neigh_raw": out_raw,
            "r_neigh": out_norm,
            "sum_w": out_sumw,
            "min_dist_km": out_mind,
        }
    )

    return out


# -------------------------------
# CLI
# -------------------------------

def build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Compute tract-level neighborhood effect using inverse-square distance weighting.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--coord",
        type=Path,
        default=Path("inputs/coordinate_census_tract.csv"),
        help="Path to coordinate_census_tract.csv",
    )
    p.add_argument(
        "--adoption",
        type=Path,
        default=Path("outputs/ev_tract_historic_long.csv"),
        help="Path to tract-level historic adoption file containing year==YEAR and A_i_y.",
    )
    p.add_argument(
        "--year",
        type=int,
        default=2023,
        help="Year to use for neighbor EV adoption rate EV_n.",
    )
    p.add_argument(
        "--max-distance-km",
        type=float,
        default=100.0,
        help="Maximum neighbor distance in km (N(i) are within this radius).",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output CSV path. Default: outputs/tract_neighborhood_effect_<YEAR>.csv",
    )
    p.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging level",
    )
    p.add_argument(
        "--use-chord-radius",
        action="store_true",
        help="Use chord radius 2*sin(theta/2) for KDTree query instead of theta (closer to exact geometry).",
    )
    return p


def main() -> None:
    args = build_argparser().parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    out_path = args.out
    if out_path is None:
        out_path = Path("outputs") / f"tract_neighborhood_effect_{args.year}.csv"

    cfg = NeighborhoodEffectConfig(
        coord_path=args.coord,
        adoption_path=args.adoption,
        out_path=out_path,
        year=args.year,
        max_distance_km=float(args.max_distance_km),
        use_theta_as_tree_radius=(not args.use_chord_radius),
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)

    result = compute_neighborhood_effect(cfg)
    result.to_csv(cfg.out_path, index=False)

    logging.getLogger(__name__).info("Wrote %d rows to %s", len(result), cfg.out_path)


if __name__ == "__main__":
    main()
