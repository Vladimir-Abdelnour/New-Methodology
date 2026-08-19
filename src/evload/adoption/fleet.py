"""AFDC state fleet totals and tract allocation by R_i."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.ids import STATE_NAME_TO_FIPS, standardize_state_fips
from evload.paths import Paths, load_methodology


def load_state_fleet_by_year(path) -> pd.DataFrame:
    xl = pd.ExcelFile(path)
    rows = []
    for sheet in xl.sheet_names:
        digits = "".join(ch for ch in sheet if ch.isdigit())
        if len(digits) != 4:
            continue
        year = int(digits)
        df = pd.read_excel(path, sheet_name=sheet)
        state_col = next((c for c in df.columns if str(c).lower() == "state"), df.columns[0])
        numeric = [c for c in df.columns if c != state_col]
        df["state_name"] = df[state_col].astype(str).str.strip()
        df["state_id"] = df["state_name"].map(STATE_NAME_TO_FIPS)
        df["state_id"] = df["state_id"].fillna(df["state_name"].map(standardize_state_fips))
        df["total_vehicles"] = df[numeric].apply(pd.to_numeric, errors="coerce").sum(axis=1)
        ev_col = next((c for c in df.columns if "Electric (EV)" in str(c)), None)
        df["ev_state"] = pd.to_numeric(df[ev_col], errors="coerce") if ev_col else np.nan
        part = df.loc[df["state_id"].notna(), ["state_id", "state_name", "total_vehicles", "ev_state"]].copy()
        part["year"] = year
        rows.append(part)
    if not rows:
        return pd.DataFrame(columns=["state_id", "state_name", "year", "total_vehicles", "ev_state"])
    return pd.concat(rows, ignore_index=True)


def project_state_fleet_2050(state_year: pd.DataFrame, base_year: int = 2024, target_year: int = 2050) -> pd.DataFrame:
    rows = []
    for state_id, g in state_year.groupby("state_id"):
        g2 = g.sort_values("year")
        x = g2["year"].astype(float).to_numpy()
        y = g2["total_vehicles"].astype(float).to_numpy()
        mask = np.isfinite(x) & np.isfinite(y)
        x, y = x[mask], y[mask]
        base = g2[g2["year"] == base_year]
        if base.empty or len(x) < 2:
            continue
        fleet_base = float(base["total_vehicles"].iloc[0])
        slope, _ = np.polyfit(x, y, 1)
        g_state = slope / fleet_base if fleet_base else 0.0
        fleet_2050 = max(0.0, fleet_base * (1.0 + g_state * (target_year - base_year)))
        rows.append(
            {
                "state_id": state_id,
                "state_name": g2["state_name"].iloc[0],
                "fleet_total_state_2024": fleet_base,
                "fleet_total_state_2050": fleet_2050,
                "g_state": g_state,
            }
        )
    return pd.DataFrame(rows)


def r_shares(eapi: pd.DataFrame) -> pd.DataFrame:
    df = eapi.copy()
    df["R_i"] = pd.to_numeric(df["R_i"], errors="coerce").fillna(0.0)
    df["sum_R"] = df.groupby("state_id")["R_i"].transform("sum")
    df["R_share"] = np.divide(df["R_i"], df["sum_R"], out=np.zeros(len(df)), where=df["sum_R"] > 0)
    zero = df["sum_R"] == 0
    if zero.any():
        n = df.groupby("state_id")["tract_id"].transform("size")
        df.loc[zero, "R_share"] = 1.0 / n[zero]
    return df


def allocate_tract_fleet(eapi: pd.DataFrame, state_fleet: pd.DataFrame) -> pd.DataFrame:
    right = state_fleet.drop(columns=[c for c in ("state_name",) if c in state_fleet.columns])
    df = r_shares(eapi).merge(right, on="state_id", how="left")
    # Territories (e.g. Puerto Rico) are in the tract universe but not in AFDC.
    df["V_2024"] = (df["fleet_total_state_2024"] * df["R_share"]).fillna(0.0)
    df["V_2050"] = (df["fleet_total_state_2050"] * df["R_share"]).fillna(0.0)
    return df


def tract_fleet_for_year(tracts: pd.DataFrame, state_year: pd.DataFrame, year: int, earliest: int) -> pd.DataFrame:
    """Allocate the AFDC state light-duty fleet for `year` by R_i shares.

    Years before the first AFDC sheet use the earliest observed fleet.
    """
    use_year = max(int(year), int(earliest))
    available = set(int(y) for y in state_year["year"].unique())
    if use_year not in available:
        use_year = min(available, key=lambda y: abs(y - use_year))
    st = state_year.loc[state_year["year"] == use_year, ["state_id", "total_vehicles"]].rename(
        columns={"total_vehicles": "fleet_total_state"}
    )
    df = tracts.merge(st, on="state_id", how="left")
    if "R_share" not in df.columns:
        df = r_shares(df)
    df["V_i"] = df["fleet_total_state"].fillna(0.0) * df["R_share"]
    df["fleet_year_used"] = use_year
    return df


def fleet_for_year(
    v_earliest: np.ndarray,
    v_2024: np.ndarray,
    v_2050: np.ndarray,
    year: int,
    methodology: dict,
) -> np.ndarray:
    earliest = int(methodology["fleet"]["earliest_observed_year"])
    base = int(methodology["fleet"]["base_year"])
    target = int(methodology["fleet"]["target_year"])
    if year <= earliest:
        return np.asarray(v_earliest, dtype=float)
    if year <= base:
        return np.asarray(v_2024, dtype=float)
    if year >= target:
        return np.asarray(v_2050, dtype=float)
    t = (year - base) / (target - base)
    return np.asarray(v_2024, dtype=float) + t * (np.asarray(v_2050, dtype=float) - np.asarray(v_2024, dtype=float))


def load_and_allocate_fleet(eapi: pd.DataFrame, paths: Paths | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    paths = paths or Paths()
    methodology = load_methodology(paths)
    state_year = load_state_fleet_by_year(paths.adoption_inputs / "EV_counts_state.xlsx")
    projected = project_state_fleet_2050(
        state_year,
        base_year=int(methodology["fleet"]["base_year"]),
        target_year=int(methodology["fleet"]["target_year"]),
    )
    fleet = allocate_tract_fleet(eapi, projected)
    earliest = int(methodology["fleet"]["earliest_observed_year"])
    y_early = state_year.loc[state_year["year"] == earliest, ["state_id", "total_vehicles"]].rename(
        columns={"total_vehicles": "fleet_total_state_earliest"}
    )
    fleet = fleet.merge(y_early, on="state_id", how="left")
    fleet["V_earliest"] = (fleet["fleet_total_state_earliest"].fillna(0.0) * fleet["R_share"]).fillna(0.0)
    if "state_name" not in fleet.columns:
        from evload.ids import STATE_FIPS_TO_NAME

        fleet["state_name"] = fleet["state_id"].map(STATE_FIPS_TO_NAME)
    return fleet, state_year
