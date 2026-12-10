#!/usr/bin/env python3
"""Compare two exploratory logistic searches. Does not change the production fitter.

Joint search: rate and midpoint both move.
Midpoint-only search: the rate stays at the EAP guess and only the midpoint moves.

The midpoint window is the exploration bound in docs/logistic-search-record.md.
It is not a methodology.yaml parameter. Gamma limits are read from that YAML.
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.adoption.logistic import gamma0  # noqa: E402
from evload.paths import Paths, load_methodology  # noqa: E402

# Exploration window from the search record. Not written to methodology.yaml.
HALF_LO = 2025.0
HALF_HI = 2045.0
HALF_START = 2035.0
TARGET_YEAR = 2050.0
EVAL_YEARS = (2024.0, 2030.0, 2040.0, 2050.0)
WORKERS = 4
CHUNK_TRACTS = 400

# Section 8 of the search record, S60. Tolerances are 0.01 on the rate and 0.5 year.
PAGE1_EXPECTED = {
    "36061002100": (0.541, 2028.8, 0.283, 2033.6),
    "36119006900": (0.525, 2026.4, 0.328, 2028.3),
    "36119013104": (0.536, 2025.9, 0.353, 2027.3),
    "08014031403": (0.542, 2028.6, 0.390, 2030.7),
    "36061000900": (0.535, 2026.9, 0.530, 2027.0),
    "01097003203": (0.298, 2037.0, 0.538, 2032.0),
    "01067030500": (0.327, 2036.9, 0.461, 2034.0),
    "01101005411": (0.398, 2037.1, 0.530, 2035.9),
    "01089010904": (0.441, 2034.4, 0.461, 2033.9),
    "02020000801": (0.346, 2036.0, 0.417, 2034.2),
    "02170000701": (0.366, 2035.6, 0.417, 2034.2),
    "02020001702": (0.388, 2036.6, 0.457, 2035.4),
}


def logistic_curve(year: np.ndarray, k_value: float, gamma: float, half: float) -> np.ndarray:
    return k_value / (1.0 + np.exp(-gamma * (np.asarray(year, dtype=float) - half)))


def historical_rmse(years: np.ndarray, penetration: np.ndarray, k_value: float, gamma: float, half: float) -> float:
    pred = logistic_curve(years, k_value, gamma, half)
    return float(np.sqrt(np.mean((pred - penetration) ** 2)))


def _fit_half(y_all: np.ndarray, p_all: np.ndarray, k_value: float, gamma: float) -> tuple[float, bool]:
    def resid(x: np.ndarray) -> np.ndarray:
        return logistic_curve(y_all, k_value, gamma, float(x[0])) - p_all

    def jac(x: np.ndarray) -> np.ndarray:
        half = float(x[0])
        gap = y_all - half
        ratio = np.exp(-gamma * gap)
        fitted = k_value / (1.0 + ratio)
        slope = -fitted * gamma * ratio / (1.0 + ratio)
        return slope.reshape(-1, 1)

    res = least_squares(resid, x0=[HALF_START], jac=jac, bounds=(HALF_LO, HALF_HI), max_nfev=200)
    return float(res.x[0]), bool(res.success)


def _fit_joint(
    y_all: np.ndarray,
    p_all: np.ndarray,
    k_value: float,
    gamma_init: float,
    gamma_min: float,
    gamma_max: float,
) -> tuple[float, float, bool]:
    def resid(x: np.ndarray) -> np.ndarray:
        return logistic_curve(y_all, k_value, float(x[0]), float(x[1])) - p_all

    def jac(x: np.ndarray) -> np.ndarray:
        gamma = float(x[0])
        half = float(x[1])
        gap = y_all - half
        ratio = np.exp(-gamma * gap)
        fitted = k_value / (1.0 + ratio)
        share = ratio / (1.0 + ratio)
        d_gamma = fitted * gap * share
        d_half = -fitted * gamma * share
        return np.column_stack((d_gamma, d_half))

    res = least_squares(
        resid,
        x0=[gamma_init, HALF_START],
        jac=jac,
        bounds=([gamma_min, HALF_LO], [gamma_max, HALF_HI]),
        max_nfev=400,
    )
    return float(res.x[0]), float(res.x[1]), bool(res.success)


def fit_one(
    years: np.ndarray,
    penetration: np.ndarray,
    k_value: float,
    r_value: float,
    gamma_min: float,
    gamma_max: float,
) -> dict:
    blank = {
        "gamma_eap": np.nan,
        "half_eap": np.nan,
        "rmse_eap": np.nan,
        "gamma_joint": np.nan,
        "half_joint": np.nan,
        "rmse_joint": np.nan,
        "rmse_drop": np.nan,
        "f2024_eap": np.nan,
        "f2030_eap": np.nan,
        "f2040_eap": np.nan,
        "f2050_eap": np.nan,
        "f2024_joint": np.nan,
        "f2030_joint": np.nan,
        "f2040_joint": np.nan,
        "f2050_joint": np.nan,
        "gap_2024": np.nan,
        "gap_2030": np.nan,
        "gap_2040": np.nan,
        "gap_2050": np.nan,
        "d_gamma": np.nan,
        "d_half": np.nan,
    }
    if years.size < 2 or not np.isfinite(k_value) or k_value <= 0 or not np.isfinite(r_value):
        return {"status": "insufficient_history", **blank}
    g0 = float(gamma0(np.array([r_value]), gamma_min, gamma_max)[0])
    g0 = float(np.clip(g0, gamma_min, gamma_max))
    y_all = np.concatenate([years, [TARGET_YEAR]])
    p_all = np.concatenate([penetration, [k_value]])
    try:
        half_eap, ok_eap = _fit_half(y_all, p_all, k_value, g0)
        gamma_joint, half_joint, ok_joint = _fit_joint(y_all, p_all, k_value, g0, gamma_min, gamma_max)
    except Exception:
        return {"status": "solver_fail", **blank}
    eval_years = np.array(EVAL_YEARS, dtype=float)
    f_eap = logistic_curve(eval_years, k_value, g0, half_eap)
    f_joint = logistic_curve(eval_years, k_value, gamma_joint, half_joint)
    rmse_eap = historical_rmse(years, penetration, k_value, g0, half_eap)
    rmse_joint = historical_rmse(years, penetration, k_value, gamma_joint, half_joint)
    status = "ok" if ok_eap and ok_joint else "solver_fail_recovered"
    return {
        "status": status,
        "gamma_eap": g0,
        "half_eap": half_eap,
        "rmse_eap": rmse_eap,
        "gamma_joint": gamma_joint,
        "half_joint": half_joint,
        "rmse_joint": rmse_joint,
        "rmse_drop": rmse_eap - rmse_joint,
        "f2024_eap": float(f_eap[0]),
        "f2030_eap": float(f_eap[1]),
        "f2040_eap": float(f_eap[2]),
        "f2050_eap": float(f_eap[3]),
        "f2024_joint": float(f_joint[0]),
        "f2030_joint": float(f_joint[1]),
        "f2040_joint": float(f_joint[2]),
        "f2050_joint": float(f_joint[3]),
        "gap_2024": float(abs(f_eap[0] - f_joint[0])),
        "gap_2030": float(abs(f_eap[1] - f_joint[1])),
        "gap_2040": float(abs(f_eap[2] - f_joint[2])),
        "gap_2050": float(abs(f_eap[3] - f_joint[3])),
        "d_gamma": gamma_joint - g0,
        "d_half": half_joint - half_eap,
    }


def fit_chunk(payload: dict) -> list[dict]:
    gamma_min = float(payload["gamma_min"])
    gamma_max = float(payload["gamma_max"])
    rows: list[dict] = []
    for tract in payload["tracts"]:
        years = tract["years"]
        penetration = tract["penetration"]
        r_value = float(tract["R_i"])
        for scenario, k_value in tract["scenarios"]:
            fitted = fit_one(years, penetration, float(k_value), r_value, gamma_min, gamma_max)
            rows.append(
                {
                    "tract_id": tract["tract_id"],
                    "scenario": float(scenario),
                    "R_i": r_value,
                    "K": float(k_value),
                    "n_hist": int(years.size),
                    **fitted,
                }
            )
    return rows


def load_inputs(paths: Paths) -> tuple[pd.DataFrame, dict[str, tuple[np.ndarray, np.ndarray]]]:
    forecast = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["tract_id", "scenario", "R_i", "K_i_S"],
    )
    forecast["tract_id"] = forecast["tract_id"].astype(str)
    forecast["scenario"] = forecast["scenario"].astype(float)
    forecast = forecast.drop_duplicates(["tract_id", "scenario"])
    hist = pd.read_parquet(
        paths.out_adoption / "historical_tract_adoption.parquet",
        columns=["tract_id", "year", "penetration"],
    )
    hist["tract_id"] = hist["tract_id"].astype(str)
    hist = hist[np.isfinite(hist["year"]) & np.isfinite(hist["penetration"])]
    grouped: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for tract_id, frame in hist.groupby("tract_id", sort=False):
        ordered = frame.sort_values("year")
        grouped[str(tract_id)] = (
            ordered["year"].to_numpy(dtype=float),
            ordered["penetration"].to_numpy(dtype=float),
        )
    return forecast, grouped


def tract_payloads(forecast: pd.DataFrame, history: dict[str, tuple[np.ndarray, np.ndarray]]) -> list[dict]:
    payloads: list[dict] = []
    for tract_id, frame in forecast.groupby("tract_id", sort=False):
        years, penetration = history.get(str(tract_id), (np.array([], dtype=float), np.array([], dtype=float)))
        payloads.append(
            {
                "tract_id": str(tract_id),
                "R_i": float(frame["R_i"].iloc[0]),
                "years": years,
                "penetration": penetration,
                "scenarios": [(float(row.scenario), float(row.K_i_S)) for row in frame.itertuples(index=False)],
            }
        )
    return payloads


def check_page1(forecast: pd.DataFrame, history: dict[str, tuple[np.ndarray, np.ndarray]], gamma_min: float, gamma_max: float) -> pd.DataFrame:
    rows = []
    mismatches = []
    s60 = forecast[np.isclose(forecast["scenario"], 0.60)]
    for tract_id, expected in PAGE1_EXPECTED.items():
        frame = s60[s60["tract_id"] == tract_id]
        if frame.empty:
            raise SystemExit(f"Page-1 tract {tract_id} is missing from the S60 forecast.")
        years, penetration = history[tract_id]
        fitted = fit_one(years, penetration, float(frame["K_i_S"].iloc[0]), float(frame["R_i"].iloc[0]), gamma_min, gamma_max)
        g_eap, h_eap, g_joint, h_joint = expected
        gaps = {
            "g_eap": abs(fitted["gamma_eap"] - g_eap),
            "h_eap": abs(fitted["half_eap"] - h_eap),
            "g_joint": abs(fitted["gamma_joint"] - g_joint),
            "h_joint": abs(fitted["half_joint"] - h_joint),
        }
        ok = gaps["g_eap"] <= 0.01 and gaps["h_eap"] <= 0.5 and gaps["g_joint"] <= 0.01 and gaps["h_joint"] <= 0.5
        if not ok:
            mismatches.append((tract_id, gaps, fitted))
        rows.append({"tract_id": tract_id, "match": ok, **fitted})
    table = pd.DataFrame(rows)
    if mismatches:
        for tract_id, gaps, fitted in mismatches:
            print(
                f"MISMATCH {tract_id} gaps={gaps} "
                f"eap=({fitted['gamma_eap']:.4f}, {fitted['half_eap']:.2f}) "
                f"joint=({fitted['gamma_joint']:.4f}, {fitted['half_joint']:.2f})"
            )
        raise SystemExit("Page-1 tracts do not match the search record. National run not started.")
    print("Page-1 check matched the record on all 12 tracts.")
    return table


def _dist(values: np.ndarray) -> dict[str, float]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return {"mean": np.nan, "median": np.nan, "p90": np.nan, "p95": np.nan, "max": np.nan}
    return {
        "mean": float(np.mean(finite)),
        "median": float(np.median(finite)),
        "p90": float(np.quantile(finite, 0.90)),
        "p95": float(np.quantile(finite, 0.95)),
        "max": float(np.max(finite)),
    }


def summarize(frame: pd.DataFrame, label: str) -> dict:
    fitted = frame[frame["status"].isin(["ok", "solver_fail_recovered"])].copy()
    rmse_eap = _dist(fitted["rmse_eap"].to_numpy(dtype=float))
    rmse_joint = _dist(fitted["rmse_joint"].to_numpy(dtype=float))
    drop = fitted["rmse_drop"].to_numpy(dtype=float)
    drop_dist = _dist(drop)
    n = int(np.isfinite(drop).sum())
    def share(mask: np.ndarray) -> float:
        return float(np.mean(mask)) if n else np.nan

    finite_drop = np.isfinite(drop)
    base = drop[finite_drop]
    gaps = {year: _dist(fitted[f"gap_{year}"].to_numpy(dtype=float)) for year in (2024, 2030, 2040, 2050)}
    k_value = fitted["K"].to_numpy(dtype=float)
    return {
        "scope": label,
        "n_rows": int(len(frame)),
        "n_fitted": int(len(fitted)),
        "n_insufficient": int((frame["status"] == "insufficient_history").sum()),
        "n_solver_fail": int(frame["status"].isin(["solver_fail", "solver_fail_recovered"]).sum()),
        "rmse_eap": rmse_eap,
        "rmse_joint": rmse_joint,
        "rmse_drop": drop_dist,
        "share_drop_ge_0_01": share(base >= 0.01),
        "share_drop_ge_0_005": share(base >= 0.005),
        "share_drop_lt_0_001": share(base < 0.001),
        "share_rate_diff_gt_0_05": share(np.abs(fitted["d_gamma"].to_numpy(dtype=float)[finite_drop]) > 0.05),
        "share_half_diff_gt_1": share(np.abs(fitted["d_half"].to_numpy(dtype=float)[finite_drop]) > 1.0),
        "share_eap_within_2pp": share(np.abs(fitted["f2050_eap"].to_numpy(dtype=float) - k_value)[finite_drop] <= 0.02),
        "share_joint_within_2pp": share(np.abs(fitted["f2050_joint"].to_numpy(dtype=float) - k_value)[finite_drop] <= 0.02),
        "gaps": gaps,
    }


def _fmt_dist(dist: dict[str, float], digits: int = 5) -> str:
    return (
        f"mean {dist['mean']:.{digits}f}, median {dist['median']:.{digits}f}, "
        f"p90 {dist['p90']:.{digits}f}, p95 {dist['p95']:.{digits}f}, max {dist['max']:.{digits}f}"
    )


def write_summary(frame: pd.DataFrame, out_dir: Path, findings: Path) -> None:
    scopes = [("all scenarios", frame)]
    for scenario in sorted(frame["scenario"].unique()):
        scopes.append((f"S{int(round(scenario * 100))}", frame[np.isclose(frame["scenario"], scenario)]))
    stats = [summarize(part, label) for label, part in scopes]
    flat_rows = []
    for item in stats:
        flat = {
            "scope": item["scope"],
            "n_rows": item["n_rows"],
            "n_fitted": item["n_fitted"],
            "n_insufficient": item["n_insufficient"],
            "n_solver_fail": item["n_solver_fail"],
            "share_drop_ge_0_01": item["share_drop_ge_0_01"],
            "share_drop_ge_0_005": item["share_drop_ge_0_005"],
            "share_drop_lt_0_001": item["share_drop_lt_0_001"],
            "share_rate_diff_gt_0_05": item["share_rate_diff_gt_0_05"],
            "share_half_diff_gt_1": item["share_half_diff_gt_1"],
            "share_eap_within_2pp": item["share_eap_within_2pp"],
            "share_joint_within_2pp": item["share_joint_within_2pp"],
        }
        for prefix, dist in (
            ("rmse_eap", item["rmse_eap"]),
            ("rmse_joint", item["rmse_joint"]),
            ("rmse_drop", item["rmse_drop"]),
        ):
            for key, value in dist.items():
                flat[f"{prefix}_{key}"] = value
        for year, dist in item["gaps"].items():
            for key, value in dist.items():
                flat[f"gap_{year}_{key}"] = value
        flat_rows.append(flat)
    pd.DataFrame(flat_rows).to_csv(out_dir / "error_summary.csv", index=False)

    lines = [
        "# Logistic search errors",
        "",
        "Two searches, same ceiling K, same historical years, and one added observation at 2050 equal to K. The midpoint stays inside 2025–2045. The EAP search holds the rate at the EAP guess. The joint search may move the rate inside the YAML band and the midpoint. The error below is the historical root-mean-square error, with the 2050 point left out of the error.",
        "",
        "This file reports both errors. It does not choose a search, and the 1 percentage point share is a description, not a rule.",
        "",
    ]
    for item in stats:
        lines.extend(
            [
                f"## {item['scope']}",
                "",
                f"Fitted tract-scenarios: {item['n_fitted']:,} of {item['n_rows']:,}. Insufficient history: {item['n_insufficient']:,}. Solver warnings: {item['n_solver_fail']:,}.",
                "",
                f"Historical RMSE, EAP rate held fixed: {_fmt_dist(item['rmse_eap'])}.",
                "",
                f"Historical RMSE, joint search: {_fmt_dist(item['rmse_joint'])}.",
                "",
                f"RMSE drop (EAP minus joint): {_fmt_dist(item['rmse_drop'])}.",
                "",
                (
                    f"Share of fitted rows with drop at least 0.01: {item['share_drop_ge_0_01']:.3f}. "
                    f"At least 0.005: {item['share_drop_ge_0_005']:.3f}. "
                    f"Under 0.001: {item['share_drop_lt_0_001']:.3f}."
                ),
                "",
                (
                    f"Share with rates more than 0.05 apart: {item['share_rate_diff_gt_0_05']:.3f}. "
                    f"Share with midpoints more than 1 year apart: {item['share_half_diff_gt_1']:.3f}."
                ),
                "",
                (
                    f"Within 2 percentage points of K in 2050: EAP search {item['share_eap_within_2pp']:.3f}, "
                    f"joint search {item['share_joint_within_2pp']:.3f}."
                ),
                "",
                "Absolute gap between the two curves:",
                "",
            ]
        )
        for year in (2024, 2030, 2040, 2050):
            lines.append(f"- {year}: {_fmt_dist(item['gaps'][year])}.")
        lines.append("")
    lines.extend(
        [
            "The tract-scenario file is `analysis/curves/tract_search.parquet`. The same figures are in `analysis/curves/error_summary.csv`. Column `rmse_drop` is the EAP-rate error minus the free-rate error. Which curve to keep, overall or tract by tract, is still open.",
            "",
        ]
    )
    findings.parent.mkdir(parents=True, exist_ok=True)
    findings.write_text("\n".join(lines))


def main() -> None:
    paths = Paths(ROOT)
    methodology = load_methodology(paths)
    gamma_min = float(methodology["logistic"]["gamma_min"])
    gamma_max = float(methodology["logistic"]["gamma_max"])
    forecast, history = load_inputs(paths)
    page1 = check_page1(forecast, history, gamma_min, gamma_max)
    out_dir = paths.analysis / "curves"
    out_dir.mkdir(parents=True, exist_ok=True)
    page1.to_csv(out_dir / "page1_check.csv", index=False)
    if "--check-only" in sys.argv:
        print(page1[["tract_id", "gamma_eap", "half_eap", "gamma_joint", "half_joint", "rmse_eap", "rmse_joint"]].to_string(index=False))
        return

    payloads = tract_payloads(forecast, history)
    chunks = []
    for start in range(0, len(payloads), CHUNK_TRACTS):
        chunks.append({"gamma_min": gamma_min, "gamma_max": gamma_max, "tracts": payloads[start : start + CHUNK_TRACTS]})
    print(f"National search: {len(payloads):,} tracts, {len(chunks)} chunks, {WORKERS} workers", flush=True)
    rows: list[dict] = []
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(fit_chunk, chunk) for chunk in chunks]
        for future in as_completed(futures):
            rows.extend(future.result())
            done += 1
            print(f"  chunks {done}/{len(chunks)}  rows {len(rows):,}", flush=True)
    frame = pd.DataFrame(rows)
    frame.to_parquet(out_dir / "tract_search.parquet", index=False)
    findings = paths.analysis / "findings" / "curve_errors.md"
    write_summary(frame, out_dir, findings)
    print(f"Wrote {out_dir / 'tract_search.parquet'}")
    print(f"Wrote {findings}")


if __name__ == "__main__":
    main()
