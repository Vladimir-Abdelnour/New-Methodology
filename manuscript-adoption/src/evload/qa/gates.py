"""Hard pre-run QA gates. Fail the run for scientifically invalid conditions."""

from __future__ import annotations

import pandas as pd

from evload.progress import log


class QAGateError(RuntimeError):
    """Raised when a production QA gate fails."""


def _fail(check: str, detail: str) -> None:
    raise QAGateError(f"QA gate failed ({check}): {detail}")


def _unit_interval(series: pd.Series, name: str, *, lo: float = 0.0, hi: float = 1.0) -> None:
    s = pd.to_numeric(series, errors="coerce")
    bad = s.dropna()
    n_lo = int((bad < lo - 1e-9).sum())
    n_hi = int((bad > hi + 1e-9).sum())
    if n_lo or n_hi:
        _fail(name, f"{n_lo} values < {lo}, {n_hi} values > {hi}; min={float(bad.min())} max={float(bad.max())}")


def run_adoption_gates(
    features: pd.DataFrame,
    historic: pd.DataFrame,
    forecast: pd.DataFrame,
    hist_qa: pd.DataFrame,
    scen_qa: pd.DataFrame,
) -> dict:
    """Validate EAPI, historical penetration, K_i, forecast f, and conservation."""
    log("QA gates: adoption")
    if features.empty:
        _fail("eapi", "tract_features is empty")
    _unit_interval(features["R_i"], "R_i")
    for col in ("income_index", "education_index", "incentive_index"):
        if col in features.columns:
            _unit_interval(features[col], col)

    if not historic.empty:
        dups = historic.duplicated(["tract_id", "year"]).sum()
        if dups:
            _fail("historic_duplicates", f"{int(dups)} duplicated tract-year records")
        _unit_interval(historic["penetration"], "historical_penetration")
        summary = {
            "n_tract_years": int(len(historic)),
            "n_penetration_lt_0": int((historic["penetration"] < -1e-12).sum()),
            "n_penetration_gt_1": int((historic["penetration"] > 1 + 1e-9).sum()),
            "max_historical_penetration": float(pd.to_numeric(historic["penetration"], errors="coerce").max()),
        }
        log(
            f"  historical penetration: n={summary['n_tract_years']:,}  "
            f"min={float(historic['penetration'].min()):.4f}  max={summary['max_historical_penetration']:.4f}"
        )
    else:
        summary = {"n_tract_years": 0, "n_penetration_lt_0": 0, "n_penetration_gt_1": 0}

    if not forecast.empty:
        dups = forecast.duplicated(["tract_id", "scenario", "year"]).sum()
        if dups:
            _fail("forecast_duplicates", f"{int(dups)} duplicated tract-scenario-year records")
        _unit_interval(forecast["K_i_S"], "K_i")
        _unit_interval(forecast["penetration"], "forecast_f")

    if not hist_qa.empty and "status" in hist_qa.columns:
        cons = hist_qa[hist_qa["status"].astype(str).eq("failed_conservation")]
        if not cons.empty:
            _fail("parent_conservation", f"{len(cons)} parent geographies failed conservation")

    if not scen_qa.empty:
        if "attained" in scen_qa.columns and "achieved_share" in scen_qa.columns:
            for rec in scen_qa.itertuples(index=False):
                if bool(rec.attained) and abs(float(rec.achieved_share) - float(rec.target_share)) > 1e-6:
                    _fail(
                        "national_scenario_conservation",
                        f"{rec.scenario_label} achieved {rec.achieved_share} != target {rec.target_share}",
                    )

    log("  adoption gates passed")
    return summary


def run_geospatial_gates(allocation: pd.DataFrame, qa: pd.DataFrame) -> None:
    log("QA gates: geospatial")
    if allocation.empty:
        _fail("allocation", "substation allocation is empty")
    if not qa.empty and "check" in qa.columns:
        dups = qa[qa["check"].astype(str).eq("duplicate_assignments")]
        if not dups.empty:
            log(f"  warning: {len(dups):,} duplicate block GEOIDs listed in QA (first assignment kept)")
        missing = qa[qa["status"].astype(str).eq("failed_no_blocks")]
        if not missing.empty:
            log(f"  warning: {len(missing):,} forecast rows with no block mapping (recorded, not allocated)")
        failed_cons = qa[qa["status"].astype(str).isin(["failed_tract_block", "failed_substation_sum"])]
        if not failed_cons.empty:
            _fail("tract_block_substation_conservation", f"{len(failed_cons)} conservation failures")
    log("  geospatial gates passed")


def run_charging_gates(lib_qa: dict, county_qa: pd.DataFrame | None = None) -> None:
    log("QA gates: charging / EVI-Pro library")
    if not lib_qa.get("ok", False):
        _fail("evi_library", str(lib_qa.get("issues")))
    if lib_qa.get("unmanaged_not_min_delay") or lib_qa.get("managed_not_max_delay"):
        _fail("strategy_mapping", "unmanaged must be min_delay and managed must be max_delay")
    if county_qa is not None and not county_qa.empty and "weight" in county_qa.columns:
        if "ok" in county_qa.columns and (~county_qa["ok"].astype(bool)).any():
            n = int((~county_qa["ok"].astype(bool)).sum())
            log(f"  warning: {n} county weight-sum QA rows are not ok")
    log("  charging gates passed")
