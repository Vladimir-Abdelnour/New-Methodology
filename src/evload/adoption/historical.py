"""Part 2 — historical EV adoption downscaling."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from evload.adoption.fleet import load_state_fleet_by_year, tract_fleet_for_year
from evload.ids import (
    STATE_FIPS_TO_ABBR,
    STATE_NAME_TO_FIPS,
    standardize_county_id,
    standardize_tract_id,
    standardize_zip,
)
from evload.paths import Paths, load_methodology
from evload.progress import log


def load_abnormal_zips(paths: Paths) -> set[str]:
    path = paths.adoption_inputs / "EV_counts_ZIP_code" / "abnormal_zip_codes.xlsx"
    if not path.exists():
        return set()
    df = pd.read_excel(path)
    col = "Abnormal ZIP Code" if "Abnormal ZIP Code" in df.columns else df.columns[0]
    return set(df[col].map(standardize_zip).dropna())


def load_primary_zip(paths: Paths) -> pd.DataFrame:
    df = pd.read_csv(paths.adoption_inputs / "ZIP_tract_spatial_join.csv", dtype=str)
    tract_col = "GEOID" if "GEOID" in df.columns else "Tract ID"
    df["tract_id"] = df[tract_col].map(standardize_tract_id)
    df["zip5"] = df["ZIP code"].map(standardize_zip)
    df = df[df["tract_id"].notna() & df["zip5"].notna()].copy()
    abnormal = load_abnormal_zips(paths)
    df = df[~df["zip5"].isin(abnormal)].copy()
    grp = df.groupby(["tract_id", "zip5"]).size().reset_index(name="n")
    grp.sort_values(["tract_id", "n", "zip5"], ascending=[True, False, True], inplace=True)
    primary = grp.drop_duplicates("tract_id")[["tract_id", "zip5"]].rename(columns={"zip5": "primary_zip"})
    return primary


def load_zip_ev(paths: Paths, year: int, state_names: set[str] | None = None) -> pd.DataFrame:
    base = paths.adoption_inputs / "EV_counts_ZIP_code"
    frames = []
    if not base.exists():
        return pd.DataFrame(columns=["zip5", "EV_parent"])
    for state_dir in base.iterdir():
        if not state_dir.is_dir():
            continue
        if state_names is not None and state_dir.name not in state_names:
            continue
        for file in state_dir.glob(f"EV_Counts_*_{year}.csv"):
            df = pd.read_csv(file, dtype={"ZIP Code": str})
            ev_col = next((c for c in ("EV Count", "EV_Count", "EVCount") if c in df.columns), None)
            if ev_col is None:
                raise KeyError(f"{file} missing EV Count column")
            df["zip5"] = df["ZIP Code"].map(standardize_zip)
            df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
            frames.append(df.loc[df["zip5"].notna(), ["zip5", "EV_parent"]])
    if not frames:
        return pd.DataFrame(columns=["zip5", "EV_parent"])
    return pd.concat(frames, ignore_index=True).groupby("zip5", as_index=False)["EV_parent"].sum()


def load_county_ev(paths: Paths, year: int, state_abbrs: set[str] | None = None) -> pd.DataFrame:
    base = paths.adoption_inputs / "EV_counts_county"
    frames = []
    if not base.exists():
        return pd.DataFrame(columns=["county_id", "EV_parent"])
    for state_dir in base.iterdir():
        if not state_dir.is_dir():
            continue
        if state_abbrs is not None and state_dir.name.lower() not in {s.lower() for s in state_abbrs}:
            continue
        file = state_dir / f"ev_count_by_county_{year}.xlsx"
        if not file.exists():
            continue
        df = pd.read_excel(file, dtype={"County FIPS Code": str})
        ev_col = next((c for c in ("EV Count", "EV_Count", "EVCount") if c in df.columns), None)
        if ev_col is None:
            raise KeyError(f"{file} missing EV Count column")
        df["county_id"] = df["County FIPS Code"].map(standardize_county_id)
        df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
        frames.append(df.loc[df["county_id"].notna(), ["county_id", "EV_parent"]])
    if not frames:
        return pd.DataFrame(columns=["county_id", "EV_parent"])
    return pd.concat(frames, ignore_index=True).groupby("county_id", as_index=False)["EV_parent"].sum()


def load_state_ev(paths: Paths, year: int) -> pd.DataFrame:
    path = paths.adoption_inputs / "EV_counts_state.xlsx"
    if not path.exists():
        return pd.DataFrame(columns=["state_id", "EV_parent"])
    try:
        df = pd.read_excel(path, sheet_name=str(year))
    except (ValueError, KeyError):
        return pd.DataFrame(columns=["state_id", "EV_parent"])
    ev_col = next((c for c in ("Electric (EV)", "EV Count", "EV_Count") if c in df.columns), None)
    if ev_col is None:
        raise KeyError(f"No EV column in state sheet {year}")
    df["state_id"] = df["State"].astype(str).str.strip().map(STATE_NAME_TO_FIPS)
    df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
    return df.loc[df["state_id"].notna(), ["state_id", "EV_parent"]].groupby("state_id", as_index=False).sum()


def allocate_year(
    tracts: pd.DataFrame,
    year: int,
    zip_ev: pd.DataFrame,
    county_ev: pd.DataFrame,
    state_ev: pd.DataFrame,
    precedence: Iterable[str],
    rel_tol: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    year_df = tracts.copy()
    year_df["year"] = year
    year_df = year_df.merge(zip_ev.rename(columns={"EV_parent": "EV_parent_zip", "zip5": "primary_zip"}), on="primary_zip", how="left")
    year_df = year_df.merge(county_ev.rename(columns={"EV_parent": "EV_parent_county"}), on="county_id", how="left")
    year_df = year_df.merge(state_ev.rename(columns={"EV_parent": "EV_parent_state"}), on="state_id", how="left")

    parent_type, parent_id, ev_parent = [], [], []
    for row in year_df.itertuples(index=False):
        chosen = None
        cid = None
        cev = np.nan
        for pt in precedence:
            if pt == "ZIP" and pd.notna(getattr(row, "EV_parent_zip", np.nan)):
                chosen, cid, cev = "ZIP", getattr(row, "primary_zip"), float(row.EV_parent_zip)
                break
            if pt == "COUNTY" and pd.notna(getattr(row, "EV_parent_county", np.nan)):
                chosen, cid, cev = "COUNTY", row.county_id, float(row.EV_parent_county)
                break
            if pt == "STATE" and pd.notna(getattr(row, "EV_parent_state", np.nan)):
                chosen, cid, cev = "STATE", row.state_id, float(row.EV_parent_state)
                break
        parent_type.append(chosen)
        parent_id.append(cid)
        ev_parent.append(cev)
    year_df["parent_type"] = parent_type
    year_df["parent_id"] = parent_id
    year_df["EV_parent"] = ev_parent

    failed = year_df[year_df["parent_type"].isna()].copy()
    failed["status"] = "failed_no_parent"
    allocated = year_df[year_df["parent_type"].notna()].copy()
    allocated["W_i"] = allocated["V_i"].fillna(0.0) * allocated["R_i"].fillna(0.0)
    gcols = ["year", "parent_type", "parent_id"]
    allocated["sum_W"] = allocated.groupby(gcols)["W_i"].transform("sum")
    zero_w = allocated["sum_W"] <= 0
    allocated["s_i"] = np.divide(
        allocated["W_i"], allocated["sum_W"], out=np.zeros(len(allocated)), where=allocated["sum_W"] > 0
    )
    if zero_w.any():
        # Equal shares only when every tract in the parent has W=0; still recorded in QA.
        n = allocated.groupby(gcols)["tract_id"].transform("size")
        allocated.loc[zero_w, "s_i"] = 1.0 / n[zero_w]
        allocated.loc[zero_w, "zero_weight_parent"] = True
    else:
        allocated["zero_weight_parent"] = False
    allocated["EV_i_y"] = allocated["s_i"] * allocated["EV_parent"]

    recon = (
        allocated.groupby(gcols, as_index=False)
        .agg(EV_allocated=("EV_i_y", "sum"), EV_parent=("EV_parent", "first"), n_tracts=("tract_id", "size"))
    )
    recon["abs_diff"] = (recon["EV_allocated"] - recon["EV_parent"]).abs()
    recon["rel_diff"] = np.divide(
        recon["abs_diff"], recon["EV_parent"].abs(), out=np.zeros(len(recon)), where=recon["EV_parent"].abs() > 0
    )
    recon["status"] = np.where(recon["rel_diff"] <= rel_tol, "ok", "failed_conservation")
    recon["year"] = year
    if not failed.empty:
        fail_rows = failed.groupby(["state_id"], as_index=False).size().rename(columns={"size": "n_tracts"})
        fail_rows["parent_type"] = "NONE"
        fail_rows["parent_id"] = fail_rows["state_id"]
        fail_rows["EV_allocated"] = np.nan
        fail_rows["EV_parent"] = np.nan
        fail_rows["abs_diff"] = np.nan
        fail_rows["rel_diff"] = np.nan
        fail_rows["status"] = "failed_no_parent"
        fail_rows["year"] = year
        recon = pd.concat([recon, fail_rows], ignore_index=True)
    return allocated, recon


def downscale_historical(
    tracts: pd.DataFrame,
    paths: Paths | None = None,
    state_year: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    paths = paths or Paths()
    methodology = load_methodology(paths)
    years = [int(y) for y in methodology["historic_years"]]
    precedence = [str(p).upper() for p in methodology["parent_precedence"]]
    rel_tol = float(methodology["conservation_rel_tol"])
    earliest = int(methodology["fleet"]["earliest_observed_year"])
    if state_year is None:
        state_year = load_state_fleet_by_year(paths.adoption_inputs / "EV_counts_state.xlsx")
    primary = load_primary_zip(paths)
    base = tracts.merge(primary, on="tract_id", how="left")
    state_names = set(base["state_name"].dropna().astype(str).unique()) if "state_name" in base.columns else None
    state_abbrs = None
    if "state_id" in base.columns:
        state_abbrs = {STATE_FIPS_TO_ABBR[s] for s in base["state_id"].dropna().unique() if s in STATE_FIPS_TO_ABBR}
        state_abbrs = {a.lower() for a in state_abbrs}
    hist_frames, qa_frames = [], []
    for i, year in enumerate(years, start=1):
        log(f"  historic year {year} ({i}/{len(years)})")
        year_base = tract_fleet_for_year(base, state_year, year, earliest)
        allocated, recon = allocate_year(
            year_base,
            year,
            load_zip_ev(paths, year, state_names=state_names),
            load_county_ev(paths, year, state_abbrs=state_abbrs),
            load_state_ev(paths, year),
            precedence,
            rel_tol,
        )
        hist_frames.append(allocated)
        qa_frames.append(recon)
    hist = pd.concat(hist_frames, ignore_index=True) if hist_frames else pd.DataFrame()
    qa = pd.concat(qa_frames, ignore_index=True) if qa_frames else pd.DataFrame()
    keep = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "year",
        "parent_type",
        "parent_id",
        "R_i",
        "V_i",
        "fleet_year_used",
        "EV_parent",
        "EV_i_y",
        "s_i",
    ]
    hist_out = hist[[c for c in keep if c in hist.columns]].copy()
    hist_out["penetration"] = np.divide(
        hist_out["EV_i_y"], hist_out["V_i"], out=np.zeros(len(hist_out)), where=hist_out["V_i"] > 0
    )
    return hist_out, qa
