"""End-to-end pipeline orchestration."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from evload.adoption.eapi import load_and_compute_eapi
from evload.adoption.fleet import load_and_allocate_fleet
from evload.adoption.historical import downscale_historical, historical_penetration_qa, penetration_gate_summary
from evload.adoption.logistic import forecast_trajectories
from evload.adoption.scenarios import calibrate_scenarios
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
from evload.ids import standardize_county_id, standardize_tract_id
from evload.metrics.substation import run_metrics
from evload.paths import Paths, load_methodology
from evload.progress import log
from evload.qa.gates import run_adoption_gates, run_charging_gates, run_geospatial_gates
from evload.qa.manifest import write_reproducibility_manifest
from evload.workers import n_workers, set_ram_budget_override, set_worker_override


def _filter_states(df: pd.DataFrame, states: list[str] | None, col: str = "state_id") -> pd.DataFrame:
    if not states:
        return df
    from evload.ids import ABBR_TO_STATE_FIPS

    fips = [ABBR_TO_STATE_FIPS[s] for s in states if s in ABBR_TO_STATE_FIPS]
    if col in df.columns:
        return df[df[col].isin(fips)].copy()
    if "STATE" in df.columns:
        return df[df["STATE"].isin(states)].copy()
    return df


def _explicit_id_qa(features: pd.DataFrame, allocation: pd.DataFrame) -> pd.DataFrame:
    rows = []
    tract_ok = features["tract_id"].map(lambda x: standardize_tract_id(x) == x and len(str(x)) == 11).all()
    county_ok = features["county_id"].map(lambda x: standardize_county_id(x) == x and len(str(x)) == 5).all()
    rows.append({"check": "explicit_ids", "field": "tract_id", "ok": bool(tract_ok)})
    rows.append({"check": "explicit_ids", "field": "county_id", "ok": bool(county_ok)})
    if not allocation.empty and "county_id" in allocation.columns:
        sub_ok = allocation["county_id"].map(lambda x: standardize_county_id(x) == x).all()
        rows.append({"check": "explicit_ids", "field": "allocation_county_id", "ok": bool(sub_ok)})
    return pd.DataFrame(rows)


def run_adoption(
    paths: Paths,
    states: list[str] | None = None,
    forecast_years: list[int] | None = None,
    force: bool = False,
    fingerprint: str | None = None,
) -> dict[str, pd.DataFrame]:
    methodology = load_methodology(paths)
    if forecast_years is not None:
        methodology = dict(methodology)
        methodology["forecast_years"] = [int(y) for y in forecast_years]
    required = [
        paths.out_adoption / "tract_features.parquet",
        paths.out_adoption / "historical_tract_adoption.parquet",
        paths.out_adoption / "tract_adoption_forecast.parquet",
    ]
    if fingerprint and not force and stage_complete(paths, fingerprint, "adoption", required):
        log_skip("Adoption")
        return {
            "features": pd.read_parquet(required[0]),
            "historic": pd.read_parquet(required[1]),
            "forecast": pd.read_parquet(required[2]),
            "fleet": None,
            "hist_qa": pd.read_parquet(paths.out_qa / "historical_parent_conservation.parquet")
            if (paths.out_qa / "historical_parent_conservation.parquet").exists()
            else pd.DataFrame(),
            "scen_qa": pd.read_parquet(paths.out_qa / "national_scenario_conservation.parquet")
            if (paths.out_qa / "national_scenario_conservation.parquet").exists()
            else pd.DataFrame(),
            "methodology": methodology,
        }
    scope = ", ".join(states) if states else "all states"
    years = methodology["forecast_years"]
    log(f"Adoption: EAPI + income/education/incentives ({scope})")
    eapi_cfg = methodology["eapi"]
    log(
        f"  EAPI weights (resolved): w_inc={float(eapi_cfg['w_inc'])}  "
        f"w_edu={float(eapi_cfg['w_edu'])}  w_state={float(eapi_cfg['w_state'])}"
    )
    eapi = load_and_compute_eapi(paths)
    eapi = _filter_states(eapi, states)
    log(f"  tracts with EAPI: {len(eapi):,}")
    log("Adoption: AFDC fleet → tract V_i by R_i shares")
    fleet, state_year = load_and_allocate_fleet(eapi, paths)
    fleet = _filter_states(fleet, states)
    log(f"  V_2050 total: {float(fleet['V_2050'].sum()):,.0f}  tracts: {len(fleet):,}")
    features = fleet[
        [
            "tract_id",
            "state_id",
            "county_id",
            "state_name",
            "V_2024",
            "V_2050",
            "r_inc",
            "r_edu",
            "r_state",
            "R_i",
            "r_inc_imputed",
            "r_edu_imputed",
            "r_state_imputed",
        ]
    ].rename(
        columns={
            "V_2050": "vehicle_stock",
            "r_inc": "income_index",
            "r_edu": "education_index",
            "r_state": "incentive_index",
        }
    )
    log("Adoption: historical ZIP → county → state downscaling")
    historic, hist_qa = downscale_historical(fleet, paths, state_year=state_year)
    n_fail = int((hist_qa["status"].astype(str).str.startswith("failed")).sum()) if not hist_qa.empty else 0
    log(f"  historic rows: {len(historic):,}  failed geographies in QA: {n_fail:,}")
    pen_summary = penetration_gate_summary(historic)
    log(
        f"  historical penetration QA: lt0={pen_summary['n_penetration_lt_0']}  "
        f"gt1={pen_summary['n_penetration_gt_1']}  max={pen_summary['max_historical_penetration']}"
    )
    traj_qa = historical_penetration_qa(historic)
    log("Adoption: solve alpha_S and K_i,S")
    calibrated, scen_qa = calibrate_scenarios(fleet, [float(s) for s in methodology["scenarios"]])
    log("  " + ", ".join(f"{r.scenario_label} α={r.alpha_S:.3f}" for r in scen_qa.itertuples()))
    log(f"Adoption: logistic γ fit and forecast years {list(years)}")
    forecast = forecast_trajectories(calibrated, historic, fleet, methodology)
    log(f"  forecast rows: {len(forecast):,}")
    log("Adoption: writing parquet")
    paths.out_adoption.mkdir(parents=True, exist_ok=True)
    features.to_parquet(paths.out_adoption / "tract_features.parquet", index=False)
    historic.to_parquet(paths.out_adoption / "historical_tract_adoption.parquet", index=False)
    forecast.to_parquet(paths.out_adoption / "tract_adoption_forecast.parquet", index=False)
    paths.out_qa.mkdir(parents=True, exist_ok=True)
    hist_qa.to_parquet(paths.out_qa / "historical_parent_conservation.parquet", index=False)
    scen_qa.to_parquet(paths.out_qa / "national_scenario_conservation.parquet", index=False)
    traj_qa.to_parquet(paths.out_qa / "historical_penetration_qa.parquet", index=False)
    pd.DataFrame([pen_summary]).to_parquet(paths.out_qa / "historical_penetration_summary.parquet", index=False)
    fit_qa = (
        forecast.drop_duplicates(["tract_id", "scenario"])[
            ["tract_id", "scenario", "fit_status", "rmse", "saturation_gap_2050", "gamma_0", "gamma_i_S"]
        ].assign(check="logistic_fit")
    )
    fit_qa.to_parquet(paths.out_qa / "logistic_fit.parquet", index=False)
    run_adoption_gates(features, historic, forecast, hist_qa, scen_qa)
    if fingerprint:
        mark_stage(paths, fingerprint, "adoption")
    return {
        "features": features,
        "historic": historic,
        "forecast": forecast,
        "fleet": fleet,
        "hist_qa": hist_qa,
        "scen_qa": scen_qa,
        "methodology": methodology,
    }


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
    scope = ", ".join(states) if states else "CONUS + PR (AFDC stock = 0)"
    log(
        f"Pipeline start  scope={scope}  figures={figures}  force={force}  "
        f"workers={nw}  ram_budget={ram_budget_gb or 12} GB  fingerprint={fp}"
    )
    adoption = run_adoption(
        paths, states=states, forecast_years=forecast_years, force=force, fingerprint=fp
    )
    geo = run_geospatial(
        adoption["forecast"], paths, states=states, force=force, fingerprint=fp
    )
    charging = run_charging(
        geo["allocation"], paths, states=states, force=force, fingerprint=fp
    )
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
    id_qa = _explicit_id_qa(adoption["features"], geo["allocation"])
    id_qa.to_parquet(paths.out_qa / "explicit_ids.parquet", index=False)
    alloc = geo["allocation"]
    coverage = {
        "n_states": int(adoption["features"]["state_id"].nunique()) if not adoption["features"].empty else 0,
        "modeled_states": sorted(adoption["features"]["state_name"].dropna().astype(str).unique().tolist())
        if not adoption["features"].empty
        else [],
        "n_tracts": int(len(adoption["features"])),
        "n_counties": int(adoption["features"]["county_id"].nunique()) if not adoption["features"].empty else 0,
        "n_substations": int(alloc["Voronoi_ID"].nunique()) if not alloc.empty else 0,
        "n_voronoi_polygons": int(alloc["Voronoi_ID"].nunique()) if not alloc.empty else 0,
        "n_utilities": int(alloc["SERVICE"].nunique()) if not alloc.empty and "SERVICE" in alloc.columns else 0,
    }
    mapping_n = 0
    if paths.mappings_dir.exists():
        mapping = load_mappings(paths, states=states)
        mapping_n = int(mapping["GEOID"].nunique()) if not mapping.empty and "GEOID" in mapping.columns else 0
    coverage["n_census_blocks"] = mapping_n
    write_reproducibility_manifest(
        paths,
        extra={
            "states": states if states else coverage["modeled_states"],
            "forecast_years": forecast_years or adoption["methodology"]["forecast_years"],
            "n_tracts": coverage["n_tracts"],
            "n_substations": coverage["n_substations"],
            "fingerprint": fp,
            "run_id": fp,
            "geographic_coverage": coverage,
        },
    )
    from evload.package_outputs import package_output_zips

    # Full pipeline completion packages shareable archives of tabular outputs + PNGs.
    zips = package_output_zips(paths)
    log(f"Done. Outputs in {paths.data_outputs}")
    log(f"  archives: {zips['data'].name}, {zips['images'].name}")
    return {**adoption, **geo, **charging, **mets, "zips": zips}
