"""Adoption-manuscript pipeline: EAPI, historical downscaling, and logistic forecasts."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from evload.adoption.eapi import load_and_compute_eapi
from evload.adoption.fleet import load_and_allocate_fleet
from evload.adoption.historical import downscale_historical, historical_penetration_qa, penetration_gate_summary
from evload.adoption.logistic import forecast_trajectories
from evload.adoption.scenarios import calibrate_scenarios
from evload.checkpoints import (
    log_skip,
    mark_stage,
    run_fingerprint,
    stage_complete,
)
from evload.figures.plot import write_all_figures
from evload.ids import ABBR_TO_STATE_FIPS, standardize_county_id, standardize_tract_id
from evload.paths import Paths, load_methodology
from evload.progress import log
from evload.qa.gates import run_adoption_gates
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



def run_pipeline(
    states: list[str] | None = None,
    figures: bool = True,
    root: Path | None = None,
    forecast_years: list[int] | None = None,
    force: bool = False,
    workers: int | None = None,
    ram_budget_gb: float | None = None,
) -> dict:
    """Fit adoption and write tract features, history, and the forecast."""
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
    log(f"Adoption pipeline  scope={scope}  figures={figures}  force={force}  workers={nw}  fingerprint={fp}")
    adoption = run_adoption(
        paths, states=states, forecast_years=forecast_years, force=force, fingerprint=fp
    )
    features = adoption["features"]
    coverage = {
        "n_states": int(features["state_id"].nunique()) if not features.empty else 0,
        "modeled_states": sorted(features["state_name"].dropna().astype(str).unique().tolist())
        if not features.empty
        else [],
        "n_tracts": int(len(features)),
        "n_counties": int(features["county_id"].nunique()) if not features.empty else 0,
    }
    id_qa = _explicit_id_qa(features, pd.DataFrame())
    paths.out_qa.mkdir(parents=True, exist_ok=True)
    id_qa.to_parquet(paths.out_qa / "explicit_ids.parquet", index=False)
    write_reproducibility_manifest(
        paths,
        extra={
            "states": states if states else coverage["modeled_states"],
            "forecast_years": forecast_years or adoption["methodology"]["forecast_years"],
            "n_tracts": coverage["n_tracts"],
            "fingerprint": fp,
            "run_id": fp,
            "geographic_coverage": coverage,
            "manuscript": "adoption",
        },
    )
    if figures:
        log("Figures: adoption publication set")
        write_all_figures(paths)
    log(f"Done. Outputs in {paths.data_outputs}")
    return {**adoption, "coverage": coverage}
