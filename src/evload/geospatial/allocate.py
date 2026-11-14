"""Part 5 — tract → block → substation EV allocation.

Block → Voronoi assignment is the prebuilt geospatial product
(`{ST}_mapping.csv`). Duplicate GEOIDs are resolved the same way as
`docs-pre-rebuild` `aggregate_ev_by_substation.py`: prefer the row whose
SERVICE matches the Voronoi_ID territory prefix, otherwise keep first.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.ids import standardize_block_geoid
from evload.paths import Paths, load_methodology

PREBUILT_SUBSTATIONS = "prebuilt_substations.parquet"


def load_mappings(paths: Paths, states: list[str] | None = None) -> pd.DataFrame:
    frames = []
    files = sorted(paths.mappings_dir.glob("*_mapping.csv"))
    for f in files:
        st = f.name.split("_")[0]
        if states is not None and st not in states:
            continue
        df = pd.read_csv(f, dtype=str)
        df["STATE"] = df.get("STATE", st)
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["GEOID", "Voronoi_ID", "STATE", "SERVICE"])
    return pd.concat(frames, ignore_index=True)


def load_prebuilt_substations(paths: Paths) -> pd.DataFrame:
    """Frozen (SERVICE, Voronoi_ID) universe from the prebuilt mapping resolver."""
    path = paths.geography_inputs / PREBUILT_SUBSTATIONS
    if not path.exists():
        return pd.DataFrame(columns=["SERVICE", "Voronoi_ID"])
    df = pd.read_parquet(path)
    need = {"SERVICE", "Voronoi_ID"}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"{path} missing columns {sorted(missing)}")
    out = df[list(need)].copy()
    out["SERVICE"] = out["SERVICE"].astype(str).str.strip()
    out["Voronoi_ID"] = out["Voronoi_ID"].astype(str).str.strip()
    return out.drop_duplicates()


def resolve_block_assignments(mapping: pd.DataFrame) -> pd.DataFrame:
    """One Voronoi per census block, matching the pre-rebuild integrator."""
    df = mapping.copy()
    df["GEOID"] = df["GEOID"].map(standardize_block_geoid)
    df = df[df["GEOID"].notna()].copy()
    df["Voronoi_ID"] = df["Voronoi_ID"].astype(str).str.strip()
    df["SERVICE"] = df["SERVICE"].astype(str).str.strip()
    df["STATE"] = df["STATE"].astype(str).str.strip().str.upper()
    prefix = df["Voronoi_ID"].str.split("-", n=1).str[0]
    mismatch = prefix != df["SERVICE"]
    df.loc[mismatch, "SERVICE"] = prefix.loc[mismatch]
    dup = df.duplicated(subset=["GEOID"], keep=False)
    if dup.any():
        df["_service_match"] = (df["SERVICE"] == prefix).astype(int)
        df = (
            df.sort_values(
                ["GEOID", "_service_match", "Voronoi_ID"],
                ascending=[True, False, True],
            )
            .drop_duplicates(subset=["GEOID"], keep="first")
            .drop(columns=["_service_match"])
        )
    else:
        df = df.drop_duplicates(subset=["GEOID"], keep="first")
    df["tract_id"] = df["GEOID"].str[:11]
    df["county_id"] = df["GEOID"].str[:5]
    df["N_blocks"] = df.groupby("tract_id")["GEOID"].transform("nunique")
    return df


def prepare_block_crosswalk(mapping: pd.DataFrame) -> pd.DataFrame:
    return resolve_block_assignments(mapping)


def duplicate_assignment_qa(mapping: pd.DataFrame) -> pd.DataFrame:
    df = mapping.copy()
    df["GEOID"] = df["GEOID"].map(standardize_block_geoid)
    df = df[df["GEOID"].notna()].copy()
    counts = df.groupby("GEOID", as_index=False).agg(
        n_voronoi=("Voronoi_ID", "nunique"),
        n_rows=("Voronoi_ID", "size"),
    )
    dups = counts[counts["n_voronoi"] > 1].copy()
    dups["check"] = "duplicate_assignments"
    dups["status"] = "failed_duplicate_geoid"
    return dups


def allocate_substation_evs(
    forecast: pd.DataFrame,
    mapping: pd.DataFrame,
    rel_tol: float,
    prebuilt: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    blocks = resolve_block_assignments(mapping)
    if prebuilt is not None and not prebuilt.empty:
        keys = prebuilt[["SERVICE", "Voronoi_ID"]].drop_duplicates()
        blocks = blocks.merge(keys, on=["SERVICE", "Voronoi_ID"], how="inner")
        if not blocks.empty:
            blocks = blocks.copy()
            blocks["N_blocks"] = blocks.groupby("tract_id")["GEOID"].transform("nunique")
    n_by_tract = blocks.groupby("tract_id", as_index=False).agg(N_blocks=("GEOID", "nunique"))
    fc = forecast.merge(n_by_tract, on="tract_id", how="left")
    missing_blocks = fc[fc["N_blocks"].isna()].copy()
    fc = fc[fc["N_blocks"].notna() & (fc["N_blocks"] > 0)].copy()
    fc["EV_block"] = fc["EV_count"] / fc["N_blocks"]

    block_ev = blocks.merge(
        fc[["tract_id", "scenario", "scenario_label", "year", "EV_block", "N_blocks", "state_name"]],
        on="tract_id",
        how="inner",
    )
    tract_recon = (
        block_ev.groupby(["tract_id", "scenario", "year"], as_index=False)
        .agg(EV_blocks=("EV_block", "sum"), N=("GEOID", "nunique"))
        .merge(fc[["tract_id", "scenario", "year", "EV_count"]], on=["tract_id", "scenario", "year"], how="left")
    )
    tract_recon["rel_diff"] = np.divide(
        (tract_recon["EV_blocks"] - tract_recon["EV_count"]).abs(),
        tract_recon["EV_count"].abs(),
        out=np.zeros(len(tract_recon)),
        where=tract_recon["EV_count"].abs() > 0,
    )
    tract_recon["status"] = np.where(tract_recon["rel_diff"] <= rel_tol, "ok", "failed_tract_block")

    county_sub = (
        block_ev.groupby(
            ["Voronoi_ID", "SERVICE", "STATE", "county_id", "scenario", "scenario_label", "year"],
            as_index=False,
        )["EV_block"]
        .sum()
        .rename(columns={"EV_block": "EV_sub_c"})
    )
    sub = (
        county_sub.groupby(
            ["Voronoi_ID", "SERVICE", "STATE", "scenario", "scenario_label", "year"],
            as_index=False,
        )
        .agg(EV_sub=("EV_sub_c", "sum"))
    )
    check = county_sub.groupby(["Voronoi_ID", "SERVICE", "STATE", "scenario", "year"], as_index=False)["EV_sub_c"].sum()
    check = check.merge(sub, on=["Voronoi_ID", "SERVICE", "STATE", "scenario", "year"], how="left")
    check["rel_diff"] = np.divide(
        (check["EV_sub_c"] - check["EV_sub"]).abs(),
        check["EV_sub"].abs(),
        out=np.zeros(len(check)),
        where=check["EV_sub"].abs() > 0,
    )
    check["status"] = np.where(check["rel_diff"] <= rel_tol, "ok", "failed_substation_sum")

    dup_qa = duplicate_assignment_qa(mapping)
    qa = pd.concat(
        [
            tract_recon.assign(check="tract_block"),
            check.assign(check="county_substation"),
            dup_qa,
        ],
        ignore_index=True,
        sort=False,
    )
    if not missing_blocks.empty:
        qa = pd.concat(
            [
                qa,
                pd.DataFrame(
                    {
                        "check": ["missing_block_mapping"] * len(missing_blocks),
                        "status": ["failed_no_blocks"] * len(missing_blocks),
                        "tract_id": missing_blocks["tract_id"].to_numpy(),
                    }
                ),
            ],
            ignore_index=True,
            sort=False,
        )
    return county_sub.merge(sub, on=["Voronoi_ID", "SERVICE", "STATE", "scenario", "scenario_label", "year"], how="left"), qa


def run_allocation(forecast: pd.DataFrame, paths: Paths | None = None, states: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    paths = paths or Paths()
    methodology = load_methodology(paths)
    mapping = load_mappings(paths, states=states)
    prebuilt = load_prebuilt_substations(paths)
    return allocate_substation_evs(forecast, mapping, float(methodology["conservation_rel_tol"]), prebuilt=prebuilt)
