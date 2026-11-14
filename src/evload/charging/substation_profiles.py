"""Parts 10–11 — county-weighted substation profiles with full X series."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from evload.checkpoints import (
    scenario_labels,
    state_profiles_complete,
)
from evload.paths import Paths, load_methodology
from evload.progress import log

GROUP_KEYS = ["Voronoi_ID", "SERVICE", "STATE", "scenario", "scenario_label", "year"]

PROFILE_SCHEMA = pa.schema(
    [
        ("Voronoi_ID", pa.string()),
        ("SERVICE", pa.string()),
        ("STATE", pa.string()),
        ("scenario", pa.float64()),
        ("scenario_label", pa.string()),
        ("year", pa.int32()),
        ("smart_pct", pa.float64()),
        ("day_type", pa.string()),
        ("time_index", pa.int16()),
        ("kw_per_ev", pa.float64()),
        ("load_kw", pa.float64()),
        ("EV_sub", pa.float64()),
    ]
)

# pandas object columns inflate well beyond packed numpy; stay conservative.
_BYTES_PER_PROFILE_ROW = 400
_CHUNK_RAM_FRACTION = 0.10


def _county_profile_map(county_profiles: pd.DataFrame) -> dict[tuple[str, str, str], np.ndarray]:
    cp: dict[tuple[str, str, str], np.ndarray] = {}
    if county_profiles is None or county_profiles.empty or "county_fips" not in county_profiles.columns:
        return cp
    frame = county_profiles.copy()
    frame["county_fips"] = frame["county_fips"].astype(str).str.zfill(5)
    for (cf, strategy, day_type), grp in frame.groupby(["county_fips", "strategy", "day_type"]):
        vals = grp.sort_values("time_index")["kw_per_ev"].to_numpy(dtype=float)
        if len(vals) == 96:
            cp[(str(cf), strategy, day_type)] = vals
    return cp


def voronoi_chunk_size(
    ram_budget_gb: float,
    n_scenarios: int,
    n_years: int,
    n_x: int,
) -> int:
    """How many substations to blend at once so the chunk stays inside the RAM budget."""
    rows_per_voronoi = max(1, int(n_scenarios) * int(n_years) * int(n_x) * 2 * 96)
    bytes_per_voronoi = rows_per_voronoi * _BYTES_PER_PROFILE_ROW
    cap = min(2.0e9, float(ram_budget_gb) * _CHUNK_RAM_FRACTION * 1e9)
    return max(1, int(cap / max(bytes_per_voronoi, 1)))


def _iter_chunks(values: np.ndarray, size: int) -> Iterator[np.ndarray]:
    for i in range(0, len(values), size):
        yield values[i : i + size]


def _blend_groups(
    ev: pd.DataFrame,
    cp: dict[tuple[str, str, str], np.ndarray],
    smart_pcts: list[float],
    mismatch_tol: float,
    progress: bool = False,
    n_groups: int | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Blend EV-weighted U/M profiles for the substations in `ev`."""
    work = ev.copy()
    work["county_fips"] = work["county_id"].astype(str).str.zfill(5)
    mismatches: list[dict] = []
    bag: dict[str, list[np.ndarray]] = {
        "Voronoi_ID": [],
        "SERVICE": [],
        "STATE": [],
        "scenario": [],
        "scenario_label": [],
        "year": [],
        "smart_pct": [],
        "day_type": [],
        "time_index": [],
        "kw_per_ev": [],
        "load_kw": [],
        "EV_sub": [],
    }
    grouped = work.groupby(GROUP_KEYS, sort=False)
    total = n_groups if n_groups is not None else grouped.ngroups
    n_x = len(smart_pcts)
    t_index = np.arange(96, dtype=np.int16)
    days = ("weekday", "weekend")

    for i, (key, sub) in enumerate(grouped, start=1):
        if progress and (i == 1 or i % max(1, total // 10) == 0 or i == total):
            log(f"    {i:,}/{total:,}")
        ev_sub = float(sub["EV_sub"].iloc[0]) if "EV_sub" in sub.columns else float(sub["EV_sub_c"].sum())
        county_sum = float(sub["EV_sub_c"].sum())
        if ev_sub > 0:
            rel = abs(county_sum - ev_sub) / ev_sub
            if rel > mismatch_tol:
                mismatches.append(
                    {
                        "Voronoi_ID": key[0],
                        "SERVICE": key[1],
                        "STATE": key[2],
                        "scenario": key[3],
                        "year": key[5],
                        "EV_sub": ev_sub,
                        "county_sum": county_sum,
                        "rel_diff": rel,
                        "status": "mismatch_gt_0.1pct",
                    }
                )
        if ev_sub <= 0:
            continue
        u_wd = np.zeros(96)
        u_we = np.zeros(96)
        m_wd = np.zeros(96)
        m_we = np.zeros(96)
        for row in sub.itertuples(index=False):
            cf = str(row.county_fips).zfill(5)
            w = float(row.EV_sub_c)
            uu = cp.get((cf, "unmanaged", "weekday"))
            um = cp.get((cf, "unmanaged", "weekend"))
            mu = cp.get((cf, "managed", "weekday"))
            mm = cp.get((cf, "managed", "weekend"))
            if uu is None or um is None or mu is None or mm is None:
                continue
            u_wd += w * uu
            u_we += w * um
            m_wd += w * mu
            m_we += w * mm
        u_wd /= ev_sub
        u_we /= ev_sub
        m_wd /= ev_sub
        m_we /= ev_sub
        voronoi, service, state, scenario, scenario_label, year = key
        n_rows = n_x * 2 * 96
        voronoi_s = np.repeat(str(voronoi), n_rows)
        service_s = np.repeat(str(service), n_rows)
        state_s = np.repeat(str(state), n_rows)
        scenario_v = np.repeat(float(scenario), n_rows)
        label_s = np.repeat(str(scenario_label), n_rows)
        year_v = np.repeat(int(year), n_rows).astype(np.int32)
        smart_v = np.empty(n_rows, dtype=np.float64)
        day_v = np.empty(n_rows, dtype=object)
        time_v = np.tile(t_index, n_x * 2)
        kw = np.empty(n_rows, dtype=np.float64)
        load = np.empty(n_rows, dtype=np.float64)
        ev_v = np.repeat(ev_sub, n_rows)
        cursor = 0
        for x in smart_pcts:
            for day_type, u, m in ((days[0], u_wd, m_wd), (days[1], u_we, m_we)):
                ell = (1.0 - x) * u + x * m
                smart_v[cursor : cursor + 96] = float(x)
                day_v[cursor : cursor + 96] = day_type
                kw[cursor : cursor + 96] = ell
                load[cursor : cursor + 96] = ev_sub * ell
                cursor += 96
        bag["Voronoi_ID"].append(voronoi_s)
        bag["SERVICE"].append(service_s)
        bag["STATE"].append(state_s)
        bag["scenario"].append(scenario_v)
        bag["scenario_label"].append(label_s)
        bag["year"].append(year_v)
        bag["smart_pct"].append(smart_v)
        bag["day_type"].append(day_v)
        bag["time_index"].append(time_v)
        bag["kw_per_ev"].append(kw)
        bag["load_kw"].append(load)
        bag["EV_sub"].append(ev_v)
    if not bag["Voronoi_ID"]:
        return pd.DataFrame(), pd.DataFrame(mismatches)
    profiles = pd.DataFrame({name: np.concatenate(parts) for name, parts in bag.items()})
    return profiles, pd.DataFrame(mismatches)


def build_substation_profiles(
    county_sub_ev: pd.DataFrame,
    county_profiles: pd.DataFrame,
    smart_pcts: list[float],
    mismatch_tol: float,
    progress: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Materialize ℓ and L for every X, substation, scenario, year, day type, interval."""
    cp = _county_profile_map(county_profiles)
    if progress:
        n_groups = county_sub_ev.groupby(GROUP_KEYS, sort=False).ngroups
        log(f"  blending {n_groups:,} substation-scenario-year groups")
    else:
        n_groups = None
    return _blend_groups(county_sub_ev, cp, smart_pcts, mismatch_tol, progress=progress, n_groups=n_groups)


def _load_county_profiles_for_state(state: str, county_profiles: pd.DataFrame, paths: Paths) -> pd.DataFrame:
    path = paths.out_county_profiles / f"{state}.parquet"
    if path.exists() and path.stat().st_size > 0:
        return pd.read_parquet(path)
    if county_profiles.empty:
        return county_profiles
    if "state" in county_profiles.columns:
        cp = county_profiles[county_profiles["state"] == state]
        return cp if not cp.empty else county_profiles
    return county_profiles


def _write_chunk(writers: dict[str, pq.ParquetWriter], profiles: pd.DataFrame) -> None:
    if profiles.empty:
        return
    table = pa.Table.from_pandas(profiles, schema=PROFILE_SCHEMA, preserve_index=False)
    labels = profiles["scenario_label"].astype(str).unique()
    for slabel in labels:
        part = table.filter(pc.equal(table["scenario_label"], slabel))
        if part.num_rows:
            writers[str(slabel)].write_table(part)


def write_state_profiles_chunked(
    state: str,
    ev_state: pd.DataFrame,
    county_profiles: pd.DataFrame,
    smart_pcts: list[float],
    mismatch_tol: float,
    labels: list[str],
    paths: Paths,
    ram_budget_gb: float,
    n_scenarios: int,
    n_years: int,
) -> pd.DataFrame:
    """Blend and stream-write one state so peak RAM stays inside the budget."""
    voronoi_ids = pd.Index(ev_state["Voronoi_ID"].astype(str).unique())
    chunk_n = voronoi_chunk_size(ram_budget_gb, n_scenarios, n_years, len(smart_pcts))
    n_chunks = int(np.ceil(len(voronoi_ids) / chunk_n)) if len(voronoi_ids) else 0
    log(
        f"  blending {len(voronoi_ids):,} substations in {n_chunks} chunk(s) "
        f"({chunk_n} substations/chunk, RAM budget {ram_budget_gb:.1f} GB)"
    )
    cp = _county_profile_map(county_profiles)
    writers: dict[str, pq.ParquetWriter] = {}
    tmps: dict[str, Path] = {}
    mismatch_parts: list[pd.DataFrame] = []
    try:
        for lab in labels:
            dest = paths.out_substation_profiles / lab / f"{state}.parquet"
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".tmp")
            if tmp.exists():
                tmp.unlink()
            tmps[lab] = tmp
            writers[lab] = pq.ParquetWriter(tmp, PROFILE_SCHEMA, compression="snappy")
        ids = voronoi_ids.to_numpy()
        for ci, chunk_ids in enumerate(_iter_chunks(ids, chunk_n), start=1):
            log(f"    chunk {ci}/{n_chunks}")
            piece = ev_state[ev_state["Voronoi_ID"].astype(str).isin(chunk_ids)]
            profiles, qa = _blend_groups(piece, cp, smart_pcts, mismatch_tol, progress=False)
            _write_chunk(writers, profiles)
            if not qa.empty:
                mismatch_parts.append(qa)
            del profiles
        for w in writers.values():
            w.close()
        writers.clear()
        for lab, tmp in tmps.items():
            dest = paths.out_substation_profiles / lab / f"{state}.parquet"
            tmp.replace(dest)
    except Exception:
        for w in writers.values():
            try:
                w.close()
            except Exception:
                pass
        for tmp in tmps.values():
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
        raise
    return pd.concat(mismatch_parts, ignore_index=True) if mismatch_parts else pd.DataFrame()


def run_substation_profiles(
    county_sub_ev: pd.DataFrame,
    county_profiles: pd.DataFrame,
    paths: Paths | None = None,
    force: bool = False,
    fingerprint: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Blend and write one state at a time.

    Skip a state's parquet only when this run fingerprint still matches the
    checkpoint (so a methodology change cannot reuse stale EV-weighted profiles).
    """
    paths = paths or Paths()
    methodology = load_methodology(paths)
    smart = [float(x) for x in methodology["smart_participation"]]
    tol = float(methodology["energy"]["mismatch_rel_tol"])
    labels = scenario_labels(methodology)
    from evload.checkpoints import stage_complete
    from evload.workers import effective_ram_budget_gb

    ram_budget = effective_ram_budget_gb(paths)
    n_scenarios = len(methodology["scenarios"])
    n_years = len(methodology["forecast_years"])
    paths.out_substation_profiles.mkdir(parents=True, exist_ok=True)

    charging_done = bool(fingerprint) and stage_complete(paths, fingerprint, "charging", [])

    ev = county_sub_ev
    states = sorted(ev["STATE"].dropna().astype(str).unique())
    mismatch_parts: list[pd.DataFrame] = []

    for i, st in enumerate(states, start=1):
        if not force and charging_done and state_profiles_complete(paths, st, labels):
            log(f"  skip {st} profiles ({i}/{len(states)} already on disk)")
            continue
        log(f"  {st} profiles ({i}/{len(states)})")
        sub = ev[ev["STATE"] == st]
        cp = _load_county_profiles_for_state(st, county_profiles, paths)
        if cp.empty or "county_fips" not in cp.columns:
            n_sub = int(sub["Voronoi_ID"].nunique()) if not sub.empty else 0
            log(f"  skip {st} profiles (no nClimGrid county blend; missing_nclimgrid; {n_sub:,} substations)")
            mismatch_parts.append(
                pd.DataFrame(
                    [
                        {
                            "STATE": st,
                            "check": "missing_nclimgrid",
                            "status": "skipped_no_temp",
                            "ok": False,
                            "n_substations": n_sub,
                        }
                    ]
                )
            )
            continue
        qa = write_state_profiles_chunked(
            st,
            sub,
            cp,
            smart,
            tol,
            labels,
            paths,
            ram_budget,
            n_scenarios,
            n_years,
        )
        if not qa.empty:
            mismatch_parts.append(qa)
        del sub, cp

    qa = pd.concat(mismatch_parts, ignore_index=True) if mismatch_parts else pd.DataFrame()
    return pd.DataFrame(), qa
