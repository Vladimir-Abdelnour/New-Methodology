"""Charging-manuscript pipeline. Tract EV counts are an input, not a fitted stage."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from evload.charging.county_profiles import run_county_profiles
from evload.charging.library import load_profile_library, verify_library
from evload.charging.substation_profiles import run_substation_profiles
from evload.checkpoints import (
    log_skip,
    mark_stage,
    run_fingerprint,
    stage_complete,
)
from evload.geospatial.allocate import load_mappings, run_allocation
from evload.ids import ABBR_TO_STATE_FIPS
from evload.metrics.substation import run_metrics
from evload.package_outputs import package_output_zips
from evload.paths import Paths
from evload.progress import log
from evload.qa.gates import run_charging_gates, run_geospatial_gates
from evload.qa.manifest import write_reproducibility_manifest
from evload.workers import n_workers, set_ram_budget_override, set_worker_override


def _filter_states(df: pd.DataFrame, states: list[str] | None, col: str = "state_id") -> pd.DataFrame:
    if not states:
        return df
    fips = [ABBR_TO_STATE_FIPS[s] for s in states if s in ABBR_TO_STATE_FIPS]
    if col in df.columns:
        return df[df[col].isin(fips)].copy()
    if "STATE" in df.columns:
        return df[df["STATE"].isin(states)].copy()
    return df


def load_adoption_forecast(paths: Paths, states: list[str] | None = None) -> pd.DataFrame:
    """Read Manuscript 1 tract counts. Does not fit adoption."""
    path = paths.adoption_forecast
    if not path.exists():
        raise FileNotFoundError(
            "Manuscript 2 requires Manuscript 1 tract_adoption_forecast.parquet at "
            f"{path}. Copy or link that file into data/inputs/adoption_forecast/."
        )
    forecast = pd.read_parquet(path)
    return _filter_states(forecast, states)


def run_geospatial(
    forecast: pd.DataFrame,
    paths: Paths,
    states: list[str] | None = None,
    force: bool = False,
    fingerprint: str | None = None,
) -> dict:
    required = [paths.out_geospatial / "substation_ev_allocation.parquet"]
    if fingerprint and not force and stage_complete(paths, fingerprint, "geospatial", required):
        log_skip("Geospatial")
        alloc = pd.read_parquet(required[0])
        qa_path = paths.out_qa / "tract_block_substation_conservation.parquet"
        qa = pd.read_parquet(qa_path) if qa_path.exists() else pd.DataFrame()
        return {"allocation": alloc, "qa": qa}
    log("Geospatial: tract → block → substation allocation")
    alloc, qa = run_allocation(forecast, paths, states=states)
    n_sub = int(alloc["Voronoi_ID"].nunique()) if not alloc.empty else 0
    log(f"  allocation rows: {len(alloc):,}  substations: {n_sub:,}")
    paths.out_geospatial.mkdir(parents=True, exist_ok=True)
    alloc.to_parquet(paths.out_geospatial / "substation_ev_allocation.parquet", index=False)
    qa.to_parquet(paths.out_qa / "tract_block_substation_conservation.parquet", index=False)
    run_geospatial_gates(alloc, qa)
    if fingerprint:
        mark_stage(paths, fingerprint, "geospatial")
    return {"allocation": alloc, "qa": qa}


def run_charging(
    allocation: pd.DataFrame,
    paths: Paths,
    states: list[str] | None = None,
    force: bool = False,
    fingerprint: str | None = None,
) -> dict:
    log(f"Charging: load EVI-Pro Lite library from {paths.library_dir} (no API)")
    library = load_profile_library(paths)
    lib_qa = verify_library(library)
    log(f"  unique profiles: {lib_qa.get('n_profile_id')}  ok={lib_qa.get('ok')}")
    lib_qa_row = dict(lib_qa)
    issues = lib_qa_row.get("issues") or []
    lib_qa_row["issues"] = "; ".join(str(x) for x in issues) if isinstance(issues, (list, tuple)) else issues
    pd.DataFrame([lib_qa_row]).to_parquet(paths.out_qa / "library_verification.parquet", index=False)
    run_charging_gates(lib_qa)
    if not lib_qa["ok"]:
        raise RuntimeError(f"EVI basis library failed verification: {lib_qa['issues']}")
    needed_states = states or sorted(allocation["STATE"].dropna().astype(str).unique().tolist())
    needed_states = [s for s in needed_states if s not in {"AK", "HI"}]
    county_files = [paths.out_county_profiles / f"{st}.parquet" for st in needed_states]
    county_on_disk = (
        not force
        and bool(county_files)
        and all(f.exists() and f.stat().st_size > 0 for f in county_files)
    )
    if county_on_disk:
        log("Charging: skip county blend (parquet on disk)")
        county_profiles = pd.DataFrame()
        qa_path = paths.out_qa / "county_weight_sums.parquet"
        county_qa = pd.read_parquet(qa_path) if qa_path.exists() else pd.DataFrame()
    else:
        log("Charging: blend county U/M profiles")
        county_profiles, county_qa = run_county_profiles(library, paths, states=states)
        log(f"  county profile rows: {len(county_profiles):,}")
        paths.out_county_profiles.mkdir(parents=True, exist_ok=True)
        if county_profiles.empty:
            raise RuntimeError("No county profiles produced; check nClimGrid coverage for the requested states")
        if states and len(states) == 1:
            county_profiles.to_parquet(paths.out_county_profiles / f"{states[0]}.parquet", index=False)
        else:
            for st, g in county_profiles.groupby("state"):
                g.to_parquet(paths.out_county_profiles / f"{st}.parquet", index=False)
        county_qa.to_parquet(paths.out_qa / "county_weight_sums.parquet", index=False)
    log("Charging: substation mix + write full X series for every S, year, day, interval")
    profiles, mismatch = run_substation_profiles(
        allocation, county_profiles, paths, force=force, fingerprint=fingerprint
    )
    log("  substation profiles written in RAM-capped chunks (completed states skipped)")
    if not mismatch.empty:
        mismatch.to_parquet(paths.out_qa / "county_substation_mismatch.parquet", index=False)
    if fingerprint:
        from evload.checkpoints import scenario_labels, state_profiles_complete

        labels = scenario_labels()
        needed = sorted(allocation["STATE"].dropna().astype(str).unique())

        def _charging_state_done(st: str) -> bool:
            if state_profiles_complete(paths, st, labels):
                return True
            # AK/HI (and any state without nClimGrid) are skipped, not blended.
            return not (paths.out_county_profiles / f"{st}.parquet").exists()

        if all(_charging_state_done(st) for st in needed):
            mark_stage(paths, fingerprint, "charging")
    return {"county_profiles": county_profiles, "profiles": profiles, "mismatch": mismatch, "lib_qa": lib_qa}


def run_metrics_and_figures(
    profiles: pd.DataFrame,
    paths: Paths,
    figures: bool = True,
    allocation: pd.DataFrame | None = None,
    county_profiles: pd.DataFrame | None = None,
    force: bool = False,
    fingerprint: str | None = None,
    states: list[str] | None = None,
) -> dict:
    required = [
        paths.out_metrics / "substation_metrics.parquet",
        paths.out_metrics / "substation_deferral.parquet",
        paths.out_metrics / "aggregate_metrics.parquet",
    ]
    if fingerprint and not force and stage_complete(paths, fingerprint, "metrics", required):
        log_skip("Metrics")
        metrics = pd.read_parquet(required[0])
        defer = pd.read_parquet(required[1])
        agg = pd.read_parquet(required[2])
        return {"metrics": metrics, "deferral": defer, "aggregate": agg}
    # Prefer on-disk partitions so a national run stays under the RAM budget.
    metrics, defer, agg = run_metrics(
        pd.DataFrame(),
        paths,
        allocation=allocation,
        county_profiles=county_profiles,
        states=states,
    )
    log(f"Metrics: {len(metrics):,} substation rows  deferral {len(defer):,}")
    paths.out_metrics.mkdir(parents=True, exist_ok=True)
    metrics.to_parquet(paths.out_metrics / "substation_metrics.parquet", index=False)
    defer.to_parquet(paths.out_metrics / "substation_deferral.parquet", index=False)
    agg.to_parquet(paths.out_metrics / "aggregate_metrics.parquet", index=False)
    if figures:
        from evload.figures.plot import write_all_figures

        try:
            log("Figures: writing publication figures 1–15")
            write_all_figures(paths)
            log("  figures written")
        except Exception as exc:
            log(f"  figure generation skipped/failed: {exc}")
    if fingerprint:
        mark_stage(paths, fingerprint, "metrics")
    return {"metrics": metrics, "deferral": defer, "aggregate": agg}



def run_pipeline(
    states: list[str] | None = None,
    figures: bool = True,
    root: Path | None = None,
    forecast_years: list[int] | None = None,
    force: bool = False,
    workers: int | None = None,
    ram_budget_gb: float | None = None,
) -> dict:
    """Assign an adoption forecast to substations and build charging loads."""
    paths = Paths(root)
    paths.ensure_output_dirs()
    if ram_budget_gb is not None:
        set_ram_budget_override(ram_budget_gb)
    if workers is not None:
        set_worker_override(workers)
    elif ram_budget_gb is not None:
        set_worker_override(n_workers(paths, ram_budget_gb=ram_budget_gb))
    fp = run_fingerprint(paths, states, forecast_years)
    nw = n_workers(paths, ram_budget_gb=ram_budget_gb)
    scope = ", ".join(states) if states else "states present in the adoption forecast"
    log(f"Charging pipeline  scope={scope}  figures={figures}  force={force}  workers={nw}  fingerprint={fp}")
    forecast = load_adoption_forecast(paths, states)
    if forecast_years:
        forecast = forecast[forecast["year"].isin([int(y) for y in forecast_years])].copy()
    log(f"Adoption input: {paths.adoption_forecast}  rows={len(forecast):,}")
    geo = run_geospatial(forecast, paths, states=states, force=force, fingerprint=fp)
    charging = run_charging(geo["allocation"], paths, states=states, force=force, fingerprint=fp)
    mets = run_metrics_and_figures(
        charging["profiles"],
        paths,
        figures=figures,
        allocation=geo["allocation"],
        county_profiles=charging["county_profiles"],
        force=force,
        fingerprint=fp,
        states=states,
    )
    alloc = geo["allocation"]
    coverage = {
        "n_tracts": int(forecast["tract_id"].nunique()) if not forecast.empty and "tract_id" in forecast.columns else 0,
        "n_substations": int(alloc["Voronoi_ID"].nunique()) if not alloc.empty else 0,
        "n_voronoi_polygons": int(alloc["Voronoi_ID"].nunique()) if not alloc.empty else 0,
        "n_utilities": int(alloc["SERVICE"].nunique()) if not alloc.empty and "SERVICE" in alloc.columns else 0,
        "adoption_forecast": str(paths.adoption_forecast),
    }
    mapping_n = 0
    if paths.mappings_dir.exists():
        mapping = load_mappings(paths, states=states)
        mapping_n = int(mapping["GEOID"].nunique()) if not mapping.empty and "GEOID" in mapping.columns else 0
    coverage["n_census_blocks"] = mapping_n
    write_reproducibility_manifest(
        paths,
        extra={
            "states": states,
            "forecast_years": forecast_years,
            "n_tracts": coverage["n_tracts"],
            "n_substations": coverage["n_substations"],
            "fingerprint": fp,
            "run_id": fp,
            "geographic_coverage": coverage,
            "manuscript": "charging",
        },
    )
    zips = package_output_zips(paths)
    log(f"Done. Outputs in {paths.data_outputs}")
    log(f"  archives: {zips['data'].name}, {zips['images'].name}")
    return {"forecast": forecast, **geo, **charging, **mets, "zips": zips}
