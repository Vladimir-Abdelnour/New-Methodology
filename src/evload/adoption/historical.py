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
        return pd.DataFrame(columns=["zip5", "EV_parent", "source_state"])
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
            df["source_state"] = state_dir.name
            frames.append(df.loc[df["zip5"].notna(), ["zip5", "EV_parent", "source_state"]])
    if not frames:
        return pd.DataFrame(columns=["zip5", "EV_parent", "source_state"])
    return (
        pd.concat(frames, ignore_index=True)
        .groupby("zip5", as_index=False)
        .agg(EV_parent=("EV_parent", "sum"), source_state=("source_state", "first"))
    )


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


AFDC_EV_YOY_RATIO_MAX = 3.0
AFDC_EV_YOY_MIN_COUNT = 20_000
ZIP_COLLAPSE_FRACTION = 0.20
ZIP_COLLAPSE_PREV_MIN = 500.0


def load_state_ev_panel(paths: Paths) -> pd.DataFrame:
    """AFDC Electric (EV) by state-year, with implausible 2024-style mix-ups sanitized.

    A handful of AFDC 2024 rows have scrambled fuel columns (EV inflated, PHEV/HEV
    collapsed). Those rows are documented source exceptions: STATE-parent EV uses
    the previous year's Electric (EV) count rather than the corrupted cell.
    Total light-duty stock (all fuel columns) is not altered here.
    """
    path = paths.adoption_inputs / "EV_counts_state.xlsx"
    if not path.exists():
        return pd.DataFrame(
            columns=["state_id", "year", "EV_parent", "EV_parent_raw", "phev_raw", "hev_raw", "afdc_exception"]
        )
    xl = pd.ExcelFile(path)
    rows = []
    for sheet in xl.sheet_names:
        digits = "".join(ch for ch in sheet if ch.isdigit())
        if len(digits) != 4:
            continue
        df = pd.read_excel(path, sheet_name=sheet)
        ev_col = next((c for c in df.columns if str(c).strip() in {"Electric (EV)", "EV Count", "EV_Count"}), None)
        if ev_col is None:
            continue
        phev_col = next((c for c in df.columns if "Plug-In Hybrid" in str(c)), None)
        hev_col = next((c for c in df.columns if str(c).startswith("Hybrid Electric")), None)
        part = pd.DataFrame(
            {
                "state_id": df["State"].astype(str).str.strip().map(STATE_NAME_TO_FIPS),
                "EV_parent_raw": pd.to_numeric(df[ev_col], errors="coerce").fillna(0.0),
                "phev_raw": pd.to_numeric(df[phev_col], errors="coerce").fillna(0.0) if phev_col else 0.0,
                "hev_raw": pd.to_numeric(df[hev_col], errors="coerce").fillna(0.0) if hev_col else 0.0,
                "year": int(digits),
            }
        )
        rows.append(part.loc[part["state_id"].notna()])
    if not rows:
        return pd.DataFrame(
            columns=["state_id", "year", "EV_parent", "EV_parent_raw", "phev_raw", "hev_raw", "afdc_exception"]
        )
    panel = pd.concat(rows, ignore_index=True)
    panel = panel.groupby(["state_id", "year"], as_index=False).agg(
        EV_parent_raw=("EV_parent_raw", "sum"),
        phev_raw=("phev_raw", "sum"),
        hev_raw=("hev_raw", "sum"),
    )
    panel.sort_values(["state_id", "year"], inplace=True)
    panel["prev_ev"] = panel.groupby("state_id")["EV_parent_raw"].shift(1)
    panel["phev_hev"] = panel["phev_raw"] + panel["hev_raw"]
    panel["prev_phev_hev"] = panel.groupby("state_id")["phev_hev"].shift(1)
    ratio = np.divide(
        panel["EV_parent_raw"],
        panel["prev_ev"],
        out=np.ones(len(panel)),
        where=panel["prev_ev"].fillna(0) > 0,
    )
    yoy_spike = (
        panel["prev_ev"].notna()
        & (panel["prev_ev"] > 0)
        & (ratio > AFDC_EV_YOY_RATIO_MAX)
        & (panel["EV_parent_raw"] >= AFDC_EV_YOY_MIN_COUNT)
    )
    mix_collapse = (
        panel["prev_ev"].notna()
        & (panel["prev_phev_hev"] >= 5_000)
        & ((panel["phev_raw"] + panel["hev_raw"]) < 0.1 * panel["prev_phev_hev"])
        & (ratio > 1.5)
    )
    implausible = yoy_spike | mix_collapse
    panel["EV_parent"] = panel["EV_parent_raw"]
    panel.loc[implausible, "EV_parent"] = panel.loc[implausible, "prev_ev"]
    panel["afdc_exception"] = np.where(implausible, "implausible_yoy_ev", "")
    return panel.drop(columns=["prev_ev", "prev_phev_hev"])


def filter_collapsed_zip_extracts(
    zip_ev: pd.DataFrame,
    prev_state_totals: dict[str, float],
) -> tuple[pd.DataFrame, list[dict], dict[str, float]]:
    """Drop a state-year ZIP extract that collapsed relative to the previous year.

    Atlas-style ZIP files sometimes switch to a near-empty extract (failed source
    update). Those ZIPs would otherwise take precedence with near-zero counts.
    """
    if zip_ev.empty or "source_state" not in zip_ev.columns:
        return zip_ev, [], {}
    cur = zip_ev.groupby("source_state")["EV_parent"].sum()
    drop_states: list[str] = []
    notes: list[dict] = []
    for st, tot in cur.items():
        prev = prev_state_totals.get(str(st))
        if prev is not None and prev >= ZIP_COLLAPSE_PREV_MIN and float(tot) < ZIP_COLLAPSE_FRACTION * prev:
            drop_states.append(str(st))
            notes.append(
                {
                    "source_state": str(st),
                    "zip_total": float(tot),
                    "prev_zip_total": float(prev),
                    "status": "source_exception_zip_collapse",
                }
            )
    if drop_states:
        zip_ev = zip_ev[~zip_ev["source_state"].astype(str).isin(drop_states)].copy()
    return zip_ev, notes, {str(k): float(v) for k, v in cur.items()}


def _share_and_assign(df: pd.DataFrame) -> pd.DataFrame:
    """Allocate parent EV totals by W_i = V_i R_i shares."""
    out = df.copy()
    if out.empty:
        out["W_i"] = pd.Series(dtype=float)
        out["sum_W"] = pd.Series(dtype=float)
        out["s_i"] = pd.Series(dtype=float)
        out["zero_weight_parent"] = pd.Series(dtype=bool)
        out["EV_i_y"] = pd.Series(dtype=float)
        return out
    out["W_i"] = out["V_i"].fillna(0.0) * out["R_i"].fillna(0.0)
    gcols = ["year", "parent_type", "parent_id"]
    out["sum_W"] = out.groupby(gcols)["W_i"].transform("sum")
    out["s_i"] = np.divide(
        out["W_i"], out["sum_W"], out=np.zeros(len(out)), where=out["sum_W"] > 0
    )
    zero_w = out["sum_W"] <= 0
    if zero_w.any():
        n = out.groupby(gcols)["tract_id"].transform("size")
        out.loc[zero_w, "s_i"] = 1.0 / n[zero_w]
        out["zero_weight_parent"] = False
        out.loc[zero_w, "zero_weight_parent"] = True
    else:
        out["zero_weight_parent"] = False
    out["EV_i_y"] = out["s_i"] * out["EV_parent"]
    return out


def waterfill_capacity(ev: np.ndarray, V: np.ndarray, W: np.ndarray) -> tuple[np.ndarray, float, bool]:
    """Place as much of ``ev`` as fits under ``V``, redistributing leftover by ``W``.

    Returns (allocated, unallocated, applied). This is the documented source
    exception for parent totals that would otherwise imply EV_i > V_i.
    """
    ev = np.asarray(ev, dtype=float)
    V = np.maximum(np.asarray(V, dtype=float), 0.0)
    W = np.asarray(W, dtype=float)
    if ev.size == 0:
        return ev, 0.0, False
    if np.all(ev <= V + 1e-12):
        return ev.copy(), 0.0, False
    demand = float(np.nansum(ev))
    out = np.zeros_like(ev)
    active = (V > 0) & np.isfinite(V)
    applied = True
    while demand > 1e-12 and active.any():
        w = W[active].copy()
        w = np.where(np.isfinite(w) & (w > 0), w, 0.0)
        if w.sum() <= 0:
            w = np.ones_like(w)
        trial = (w / w.sum()) * demand
        cap = V[active]
        overflow = trial > cap + 1e-9
        idx = np.flatnonzero(active)
        if not overflow.any():
            out[idx] = trial
            demand = 0.0
            break
        sat = idx[overflow]
        out[sat] = cap[overflow]
        demand -= float(out[sat].sum())
        active[sat] = False
    return out, max(0.0, demand), applied


def _apply_capacity_constraint(allocated: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if allocated.empty:
        return allocated, pd.DataFrame()
    allocated = allocated.copy()
    allocated["EV_i_y_raw"] = allocated["EV_i_y"]
    allocated["capacity_applied"] = False
    allocated["unallocated_ev"] = 0.0
    cap_rows = []
    for (year, ptype, pid), g in allocated.groupby(["year", "parent_type", "parent_id"], sort=False):
        ev, una, applied = waterfill_capacity(
            g["EV_i_y"].to_numpy(dtype=float),
            g["V_i"].to_numpy(dtype=float),
            g["W_i"].to_numpy(dtype=float),
        )
        allocated.loc[g.index, "EV_i_y"] = ev
        allocated.loc[g.index, "capacity_applied"] = applied
        allocated.loc[g.index, "unallocated_ev"] = una
        if applied:
            cap_rows.append(
                {
                    "year": year,
                    "parent_type": ptype,
                    "parent_id": pid,
                    "EV_parent": float(g["EV_parent"].iloc[0]),
                    "sum_V": float(np.nansum(g["V_i"])),
                    "unallocated_ev": float(una),
                    "n_tracts": int(len(g)),
                    "status": (
                        "source_exception_parent_exceeds_fleet"
                        if una > 1e-6
                        else "source_exception_capacity"
                    ),
                }
            )
    return allocated, pd.DataFrame(cap_rows)


def _parent_reconciliation(allocated: pd.DataFrame, year: int, rel_tol: float) -> pd.DataFrame:
    if allocated.empty:
        return pd.DataFrame()
    gcols = ["year", "parent_type", "parent_id"]
    recon = (
        allocated.groupby(gcols, as_index=False)
        .agg(
            EV_allocated=("EV_i_y", "sum"),
            EV_allocated_raw=("EV_i_y_raw", "sum") if "EV_i_y_raw" in allocated.columns else ("EV_i_y", "sum"),
            EV_parent=("EV_parent", "first"),
            n_tracts=("tract_id", "size"),
            unallocated_ev=("unallocated_ev", "first") if "unallocated_ev" in allocated.columns else ("EV_i_y", "size"),
        )
    )
    if "EV_i_y_raw" not in allocated.columns:
        recon["EV_allocated_raw"] = recon["EV_allocated"]
    if "unallocated_ev" not in recon.columns:
        recon["unallocated_ev"] = 0.0
    recon["abs_diff"] = (recon["EV_allocated_raw"] - recon["EV_parent"]).abs()
    recon["rel_diff"] = np.divide(
        recon["abs_diff"], recon["EV_parent"].abs(), out=np.zeros(len(recon)), where=recon["EV_parent"].abs() > 0
    )
    recon["status"] = np.where(recon["rel_diff"] <= rel_tol, "ok", "failed_conservation")
    recon.loc[recon["unallocated_ev"].fillna(0) > 1e-6, "status"] = "source_exception_parent_exceeds_fleet"
    recon["year"] = year
    return recon


def allocate_year(
    tracts: pd.DataFrame,
    year: int,
    zip_ev: pd.DataFrame,
    county_ev: pd.DataFrame,
    state_ev: pd.DataFrame,
    precedence: Iterable[str],
    rel_tol: float,
    apply_capacity: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    year_df = tracts.copy()
    year_df["year"] = year
    zip_keys = zip_ev[["zip5", "EV_parent"]].rename(columns={"EV_parent": "EV_parent_zip", "zip5": "primary_zip"}) if not zip_ev.empty else pd.DataFrame(columns=["primary_zip", "EV_parent_zip"])
    county_keys = county_ev.rename(columns={"EV_parent": "EV_parent_county"}) if not county_ev.empty else pd.DataFrame(columns=["county_id", "EV_parent_county"])
    state_keys = state_ev.rename(columns={"EV_parent": "EV_parent_state"}) if not state_ev.empty else pd.DataFrame(columns=["state_id", "EV_parent_state"])
    year_df = year_df.merge(zip_keys, on="primary_zip", how="left")
    year_df = year_df.merge(county_keys, on="county_id", how="left")
    year_df = year_df.merge(state_keys, on="state_id", how="left")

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
                # Placeholder: residual is applied after ZIP/county allocation.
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

    zip_rows = allocated[allocated["parent_type"] == "ZIP"].copy()
    county_rows = allocated[allocated["parent_type"] == "COUNTY"].copy()
    state_rows = allocated[allocated["parent_type"] == "STATE"].copy()
    zip_rows = _share_and_assign(zip_rows)
    county_rows = _share_and_assign(county_rows)

    placed = pd.concat([zip_rows, county_rows], ignore_index=True)
    placed_by_state = (
        placed.groupby("state_id")["EV_i_y"].sum() if not placed.empty else pd.Series(dtype=float)
    )
    afdc = (
        year_df.drop_duplicates("state_id").set_index("state_id")["EV_parent_state"]
        if "EV_parent_state" in year_df.columns
        else pd.Series(dtype=float)
    )
    residual = (afdc.fillna(0.0) - placed_by_state.reindex(afdc.index).fillna(0.0)).clip(lower=0.0)
    if not state_rows.empty:
        state_rows["EV_parent_afdc"] = state_rows["state_id"].map(afdc)
        state_rows["EV_parent"] = state_rows["state_id"].map(residual).fillna(0.0)
        state_rows = _share_and_assign(state_rows)
        state_rows["state_residual"] = True

    parts = [p for p in (zip_rows, county_rows, state_rows) if not p.empty]
    allocated = pd.concat(parts, ignore_index=True) if parts else allocated.iloc[0:0].copy()
    if "EV_parent_afdc" not in allocated.columns:
        allocated["EV_parent_afdc"] = np.nan
    if "state_residual" not in allocated.columns:
        allocated["state_residual"] = allocated["parent_type"].eq("STATE") if not allocated.empty else False

    cap_qa = pd.DataFrame()
    if apply_capacity:
        allocated, cap_qa = _apply_capacity_constraint(allocated)
    else:
        allocated["EV_i_y_raw"] = allocated["EV_i_y"]
        allocated["capacity_applied"] = False
        allocated["unallocated_ev"] = 0.0

    recon = _parent_reconciliation(allocated, year, rel_tol)
    if not cap_qa.empty:
        recon = pd.concat([recon, cap_qa], ignore_index=True, sort=False)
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
        recon = pd.concat([recon, fail_rows], ignore_index=True, sort=False)
    return allocated, recon


def historical_penetration_qa(hist: pd.DataFrame) -> pd.DataFrame:
    """Tract-year diagnostics written before logistic fitting."""
    if hist.empty:
        return pd.DataFrame()
    h = hist.sort_values(["tract_id", "year"]).copy()
    h["d_pen"] = h.groupby("tract_id")["penetration"].diff()
    h["prev_pen"] = h.groupby("tract_id")["penetration"].shift(1)
    h["prev_parent"] = h.groupby("tract_id")["parent_type"].shift(1)
    h["rel_change"] = np.divide(
        h["d_pen"], h["prev_pen"].abs(), out=np.full(len(h), np.nan), where=h["prev_pen"].abs() > 0.05
    )
    keep = [c for c in ("tract_id", "year", "parent_type", "parent_id", "EV_i_y", "EV_i_y_raw", "V_i", "penetration") if c in h.columns]
    parts = []
    for mask, flag in (
        (h["penetration"] < -1e-12, "penetration_lt_0"),
        (h["penetration"] > 1 + 1e-9, "penetration_gt_1"),
        (h["d_pen"].abs() > 0.2, "large_yoy_abs"),
        (h["rel_change"].abs() > 2.0, "large_yoy_rel"),
        (
            h["parent_type"].ne(h["prev_parent"]) & h["prev_parent"].notna() & h["d_pen"].abs().gt(0.2),
            "parent_geography_discontinuity",
        ),
        (h["penetration"].eq(h["prev_pen"]) & h["penetration"].gt(0), "repeated_identical_penetration"),
    ):
        sub = h.loc[mask, keep].copy()
        if not sub.empty:
            parts.append(sub.assign(flags=flag))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=keep + ["flags"])


def penetration_gate_summary(hist: pd.DataFrame) -> dict:
    pen = pd.to_numeric(hist.get("penetration"), errors="coerce") if not hist.empty else pd.Series(dtype=float)
    over = hist.loc[pen > 1 + 1e-9] if not hist.empty else hist
    under = hist.loc[pen < -1e-12] if not hist.empty else hist
    return {
        "n_tract_years": int(len(hist)),
        "n_penetration_lt_0": int(len(under)),
        "n_penetration_gt_1": int(len(over)),
        "max_historical_penetration": float(pen.max()) if len(pen) else np.nan,
        "affected_geoids_gt_1": sorted(over["tract_id"].astype(str).unique().tolist()) if not over.empty else [],
        "affected_years_gt_1": sorted(int(y) for y in over["year"].unique()) if not over.empty else [],
        "parent_types_gt_1": sorted(over["parent_type"].astype(str).unique().tolist()) if not over.empty else [],
    }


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
    state_panel = load_state_ev_panel(paths)
    prev_zip_totals: dict[str, float] = {}
    hist_frames, qa_frames = [], []
    for i, year in enumerate(years, start=1):
        log(f"  historic year {year} ({i}/{len(years)})")
        year_base = tract_fleet_for_year(base, state_year, year, earliest)
        zip_ev = load_zip_ev(paths, year, state_names=state_names)
        zip_ev, zip_notes, cur_zip_totals = filter_collapsed_zip_extracts(zip_ev, prev_zip_totals)
        prev_zip_totals = {**prev_zip_totals, **cur_zip_totals}
        if state_panel.empty:
            state_ev = load_state_ev(paths, year)
            afdc_notes = []
        else:
            part = state_panel[state_panel["year"] == year][["state_id", "EV_parent", "EV_parent_raw", "afdc_exception"]]
            state_ev = part[["state_id", "EV_parent"]].copy()
            afdc_notes = part.loc[part["afdc_exception"].astype(str).ne(""), part.columns.tolist()].to_dict("records")
        allocated, recon = allocate_year(
            year_base,
            year,
            zip_ev,
            load_county_ev(paths, year, state_abbrs=state_abbrs),
            state_ev,
            precedence,
            rel_tol,
        )
        if zip_notes:
            recon = pd.concat([recon, pd.DataFrame(zip_notes).assign(year=year, parent_type="ZIP")], ignore_index=True, sort=False)
        if afdc_notes:
            recon = pd.concat(
                [
                    recon,
                    pd.DataFrame(afdc_notes).assign(year=year, parent_type="STATE", status="source_exception_afdc_implausible"),
                ],
                ignore_index=True,
                sort=False,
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
        "EV_i_y_raw",
        "s_i",
        "capacity_applied",
        "unallocated_ev",
    ]
    hist_out = hist[[c for c in keep if c in hist.columns]].copy()
    hist_out["penetration"] = np.divide(
        hist_out["EV_i_y"], hist_out["V_i"], out=np.zeros(len(hist_out)), where=hist_out["V_i"] > 0
    )
    exception = np.full(len(hist_out), "", dtype=object)
    if "capacity_applied" in hist_out.columns:
        exception = np.where(hist_out["capacity_applied"].fillna(False), "capacity", exception)
    hist_out["source_exception"] = exception
    return hist_out, qa
