"""Parts 7–9 — county basis weights and blended profiles."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.ids import STATE_FIPS_TO_ABBR
from evload.interpolation import weight_column_name
from evload.paths import Paths, load_assumptions
from evload.progress import log


def load_geography_tables(paths: Paths) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.Series]:
    dvmt = pd.read_csv(paths.charging_inputs / "county_dvmt.csv")
    temp = pd.read_csv(paths.charging_inputs / "county_temp.csv")
    pev = pd.read_csv(paths.charging_inputs / "state_pev_type.csv")
    klass = pd.read_csv(paths.charging_inputs / "national_class_dist.csv").iloc[0]
    dvmt["county_fips"] = dvmt["county_fips"].astype(str).str.zfill(5)
    temp["county_fips"] = temp["county_fips"].astype(str).str.zfill(5)
    return dvmt, temp, pev, klass


def interpolation_weight_qa(dvmt: pd.DataFrame, temp: pd.DataFrame) -> pd.DataFrame:
    dvmt_sum = dvmt[["w_25", "w_35", "w_45"]].sum(axis=1)
    tcols = [c for c in temp.columns if c.startswith("w_")]
    temp_sum = temp[tcols].sum(axis=1)
    return pd.DataFrame(
        {
            "table": ["county_dvmt"] * len(dvmt) + ["county_temp"] * len(temp),
            "county_fips": pd.concat([dvmt["county_fips"], temp["county_fips"]], ignore_index=True),
            "weight_sum": pd.concat([dvmt_sum, temp_sum], ignore_index=True),
        }
    )


def class_weight_vec(class_labels: pd.Series, pev_types: pd.Series, class_dist: pd.Series) -> np.ndarray:
    q_bev = float(class_dist["q_suv_bev"])
    q_phev = float(class_dist["q_suv_phev"])
    is_bev = pev_types.isin(["BEV100", "BEV250"]).to_numpy()
    q = np.where(is_bev, q_bev, q_phev)
    is_suv = (class_labels == "SUV").to_numpy()
    return np.where(is_suv, q, 1.0 - q)


def compute_county_weights(
    county_dvmt: pd.DataFrame,
    county_temp: pd.DataFrame,
    state_pev: pd.DataFrame,
    class_dist: pd.Series,
    library_meta: pd.DataFrame,
    assumptions: dict,
    strategies: list[str],
) -> pd.DataFrame:
    meta = library_meta[library_meta["strategy"].isin(strategies)].copy()
    meta_dvmt = meta["mean_dvmt"].to_numpy(dtype=float)
    meta_temp = meta["temp_c"].to_numpy(dtype=float)
    meta_pev = meta["pev_type"].to_numpy()
    meta_strategy = meta["strategy"].to_numpy()
    meta_pid = meta["profile_id"].to_numpy()
    class_w_meta = class_weight_vec(meta["class_dist"], meta["pev_type"], class_dist)

    rho_cols = {"PHEV20": "rho_phev20", "PHEV50": "rho_phev50", "BEV100": "rho_bev100", "BEV250": "rho_bev250"}
    counties = county_dvmt.merge(county_temp, on="county_fips", how="inner")
    counties["state"] = counties["county_fips"].str[:2].map(STATE_FIPS_TO_ABBR)
    counties = counties.merge(state_pev, on="state", how="inner")

    frames = []
    n_prof = len(meta)
    for state, cdf in counties.groupby("state"):
        n_c = len(cdf)
        w_dvmt = np.zeros((n_c, n_prof))
        w_temp = np.zeros((n_c, n_prof))
        for b in assumptions["dvmt_bins"]:
            col = cdf[weight_column_name(b)].to_numpy(dtype=float)[:, None]
            w_dvmt += col * np.isclose(meta_dvmt[None, :], float(b))
        for b in assumptions["temp_bins"]:
            col = cdf[weight_column_name(b)].to_numpy(dtype=float)[:, None]
            w_temp += col * np.isclose(meta_temp[None, :], float(b))
        w_rho = np.zeros((n_c, n_prof))
        for pev, colname in rho_cols.items():
            w_rho += cdf[colname].to_numpy(dtype=float)[:, None] * (meta_pev[None, :] == pev)
        w = w_dvmt * w_temp * w_rho * class_w_meta[None, :]
        for strategy in strategies:
            mask = meta_strategy == strategy
            w_s = w[:, mask].copy()
            totals = w_s.sum(axis=1, keepdims=True)
            totals[totals == 0] = np.nan
            w_s = w_s / totals
            pids = meta_pid[mask]
            ci, pi = np.nonzero(np.nan_to_num(w_s) > 0)
            if len(ci) == 0:
                continue
            frames.append(
                pd.DataFrame(
                    {
                        "county_fips": cdf["county_fips"].to_numpy()[ci],
                        "state": state,
                        "strategy": strategy,
                        "profile_id": pids[pi],
                        "weight": w_s[ci, pi],
                    }
                )
            )
    if not frames:
        return pd.DataFrame(columns=["county_fips", "state", "strategy", "profile_id", "weight"])
    return pd.concat(frames, ignore_index=True)


def blend_county_profiles(weights: pd.DataFrame, library: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for (county, state, strategy), cw in weights.groupby(["county_fips", "state", "strategy"]):
        wmap = dict(zip(cw["profile_id"], cw["weight"]))
        for day_type in ("weekday", "weekend"):
            blended = np.zeros(96)
            for pid, w in wmap.items():
                sub = library[(library["profile_id"] == pid) & (library["day_type"] == day_type)].sort_values(
                    "time_index"
                )
                if len(sub) == 96:
                    blended += w * sub["kw_per_ev"].to_numpy(dtype=float)
            frames.append(
                pd.DataFrame(
                    {
                        "county_fips": county,
                        "state": state,
                        "strategy": strategy,
                        "day_type": day_type,
                        "time_index": np.arange(96, dtype=np.int16),
                        "kw_per_ev": blended,
                    }
                )
            )
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def blend_county_profiles_vectorized(weights: pd.DataFrame, library: pd.DataFrame) -> pd.DataFrame:
    """Faster county blend using profile matrices per state."""
    frames = []
    lib = library.sort_values(["profile_id", "day_type", "time_index"])
    n_states = weights["state"].nunique()
    for i, (state, sw) in enumerate(weights.groupby("state"), start=1):
        log(f"  county blend {state} ({i}/{n_states})")
        pids = sorted(sw["profile_id"].unique())
        index = {pid: j for j, pid in enumerate(pids)}
        mats = {}
        for strategy in sw["strategy"].unique():
            for day_type in ("weekday", "weekend"):
                mat = np.zeros((len(pids), 96))
                sub = lib[(lib["strategy"] == strategy) & (lib["day_type"] == day_type)]
                for pid, grp in sub.groupby("profile_id"):
                    if pid in index:
                        vals = grp["kw_per_ev"].to_numpy(dtype=float)
                        if len(vals) == 96:
                            mat[index[pid]] = vals
                mats[(strategy, day_type)] = mat
        for (county, strategy), cw in sw.groupby(["county_fips", "strategy"]):
            w = np.zeros(len(pids))
            w[[index[p] for p in cw["profile_id"]]] = cw["weight"].to_numpy(dtype=float)
            for day_type in ("weekday", "weekend"):
                blended = w @ mats[(strategy, day_type)]
                frames.append(
                    pd.DataFrame(
                        {
                            "county_fips": county,
                            "state": state,
                            "strategy": strategy,
                            "day_type": day_type,
                            "time_index": np.arange(96, dtype=np.int16),
                            "kw_per_ev": blended,
                        }
                    )
                )
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def run_county_profiles(
    library: pd.DataFrame,
    paths: Paths | None = None,
    states: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    paths = paths or Paths()
    assumptions = load_assumptions(paths)
    dvmt, temp, pev, klass = load_geography_tables(paths)
    if states is not None:
        fips = [k for k, v in STATE_FIPS_TO_ABBR.items() if v in states]
        dvmt = dvmt[dvmt["county_fips"].str[:2].isin(fips)]
        temp = temp[temp["county_fips"].str[:2].isin(fips)]
        pev = pev[pev["state"].isin(states)]
    dvmt_ids = set(dvmt["county_fips"])
    temp_ids = set(temp["county_fips"])
    missing_temp = sorted(dvmt_ids - temp_ids)
    skip_rows = []
    for cf in missing_temp:
        st = cf[:2]
        skip_rows.append(
            {
                "check": "missing_nclimgrid",
                "county_fips": cf,
                "state": STATE_FIPS_TO_ABBR.get(st, st),
                "status": "skipped_no_temp",
                "ok": False,
            }
        )
    qa_w = interpolation_weight_qa(dvmt, temp)
    clipped = []
    if "dvmt" in dvmt.columns and "dvmt_clipped" in dvmt.columns:
        flag = ~np.isclose(dvmt["dvmt"].to_numpy(dtype=float), dvmt["dvmt_clipped"].to_numpy(dtype=float))
        clipped = dvmt.loc[flag, ["county_fips"]].assign(check="clipped_dvmt", ok=True, status="clipped")
    imputed = pev.loc[pev["imputed"].astype(bool) if "imputed" in pev.columns else [], ["state"]].copy() if "imputed" in pev.columns else pd.DataFrame()
    if not imputed.empty:
        imputed = imputed.assign(check="imputed_range_mix", ok=True, status="imputed")
    meta = library.groupby("profile_id", as_index=False).first()
    weights = compute_county_weights(
        dvmt, temp, pev, klass, meta, assumptions, strategies=["unmanaged", "managed"]
    )
    wsum = weights.groupby(["county_fips", "strategy"], as_index=False)["weight"].sum()
    wsum["ok"] = (wsum["weight"] - 1.0).abs() < 1e-6
    profiles = blend_county_profiles_vectorized(weights, library)
    qa = wsum.assign(check="county_omega_sum")
    parts = [qa, qa_w.assign(check="interpolation_weight_sum")]
    if skip_rows:
        parts.append(pd.DataFrame(skip_rows))
    if len(clipped):
        parts.append(clipped)
    if not imputed.empty:
        parts.append(imputed)
    return profiles, pd.concat(parts, ignore_index=True, sort=False)
