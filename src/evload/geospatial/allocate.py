"""Part 5 — tract → block → substation EV allocation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.ids import standardize_block_geoid
from evload.paths import Paths, load_methodology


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


def prepare_block_crosswalk(mapping: pd.DataFrame) -> pd.DataFrame:
    df = mapping.copy()
    df["GEOID"] = df["GEOID"].map(standardize_block_geoid)
    df = df[df["GEOID"].notna()].copy()
    df = df.drop_duplicates(subset=["GEOID"], keep="first")
    df["tract_id"] = df["GEOID"].str[:11]
    df["county_id"] = df["GEOID"].str[:5]
    n_blocks = df.groupby("tract_id")["GEOID"].transform("nunique")
    df["N_blocks"] = n_blocks
    return df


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
) -> tuple[pd.DataFrame, pd.DataFrame]:
    blocks = prepare_block_crosswalk(mapping)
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
    check = county_sub.groupby(["Voronoi_ID", "SERVICE", "scenario", "year"], as_index=False)["EV_sub_c"].sum()
    check = check.merge(sub, on=["Voronoi_ID", "SERVICE", "scenario", "year"], how="left")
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
    return allocate_substation_evs(forecast, mapping, float(methodology["conservation_rel_tol"]))
