"""Part 4 — logistic adoption trajectories."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from evload.adoption.fleet import fleet_for_year
from evload.progress import log
from evload.workers import n_workers


def gamma0(R: np.ndarray, gamma_min: float, gamma_max: float) -> np.ndarray:
    return gamma_min + (gamma_max - gamma_min) * R


def logistic_f(year: np.ndarray | float, K: float, gamma: float, y_half: float) -> np.ndarray | float:
    return K / (1.0 + np.exp(-gamma * (np.asarray(year, dtype=float) - y_half)))


def fit_gamma(
    years: np.ndarray,
    penetration: np.ndarray,
    K: float,
    gamma_init: float,
    y_half: float,
    gamma_min: float,
    gamma_max: float,
) -> tuple[float, str, float]:
    mask = np.isfinite(years) & np.isfinite(penetration)
    years = years[mask]
    penetration = penetration[mask]
    lo = float(gamma_min)
    hi = float(gamma_max)
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        raise ValueError("gamma_min and gamma_max must be finite with gamma_max > gamma_min")
    gamma_init = float(np.clip(gamma_init, lo, hi))
    if len(years) < 2 or K <= 0:
        return gamma_init, "init_only", np.nan

    def resid(x):
        return logistic_f(years, K, float(x[0]), y_half) - penetration

    try:
        res = least_squares(resid, x0=[gamma_init], bounds=(lo, hi), max_nfev=200)
        gamma = float(res.x[0])
        rmse = float(np.sqrt(np.mean(res.fun**2)))
        status = "ok" if res.success else "solver_fail_recovered"
        return gamma, status, rmse
    except Exception:
        return float(gamma_init), "solver_fail_init", np.nan


def _rows_for_record(
    rec: dict,
    hist_map: dict[str, tuple[np.ndarray, np.ndarray]],
    fleet_lookup: dict[str, tuple[float, float, float]],
    methodology: dict,
    years: list[int],
    y_half: float,
    gmin: float,
    gmax: float,
) -> list[dict]:
    tid = rec["tract_id"]
    R = float(rec["R_i"])
    K = float(rec["K_i_S"])
    S = float(rec["scenario"])
    g0 = float(gamma0(np.array([R]), gmin, gmax)[0])
    hy, hp = hist_map.get(str(tid), (np.array([]), np.array([])))
    gamma, status, rmse = fit_gamma(hy, hp, K, g0, y_half, gmin, gmax)
    v2024, v2050, v_early = fleet_lookup.get(str(tid), (np.nan, np.nan, np.nan))
    f2050 = float(logistic_f(2050.0, K, gamma, y_half))
    rows = []
    for y in years:
        V = float(fleet_for_year(np.array([v_early]), np.array([v2024]), np.array([v2050]), y, methodology)[0])
        f = float(logistic_f(float(y), K, gamma, y_half))
        rows.append(
            {
                "tract_id": tid,
                "county_id": rec["county_id"],
                "state_id": rec["state_id"],
                "state_name": rec["state_name"],
                "scenario": S,
                "scenario_label": rec["scenario_label"],
                "year": y,
                "R_i": R,
                "K_i_S": K,
                "alpha_S": rec["alpha_S"],
                "gamma_0": g0,
                "gamma_i_S": gamma,
                "fit_status": status,
                "rmse": rmse,
                "penetration": f,
                "V_i_y": V,
                "EV_count": V * f,
                "saturation_gap_2050": K - f2050,
            }
        )
    return rows


def _logistic_chunk(payload: tuple) -> list[dict]:
    recs, hist_map, fleet_lookup, methodology, years, y_half, gmin, gmax = payload
    out: list[dict] = []
    for rec in recs:
        out.extend(_rows_for_record(rec, hist_map, fleet_lookup, methodology, years, y_half, gmin, gmax))
    return out


def forecast_trajectories(
    calibrated: pd.DataFrame,
    historic: pd.DataFrame,
    fleet: pd.DataFrame,
    methodology: dict,
) -> pd.DataFrame:
    y_half = float(methodology["logistic"]["y_half"])
    gmin = float(methodology["logistic"]["gamma_min"])
    gmax = float(methodology["logistic"]["gamma_max"])
    years = [int(y) for y in methodology["forecast_years"]]

    hist_map: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    if not historic.empty:
        for tid, h in historic.groupby("tract_id"):
            hist_map[str(tid)] = (
                h["year"].to_numpy(dtype=float),
                h["penetration"].to_numpy(dtype=float),
            )
    fleet_lookup: dict[str, tuple[float, float, float]] = {}
    for rec in fleet.itertuples(index=False):
        v_early = float(getattr(rec, "V_earliest", rec.V_2024))
        fleet_lookup[str(rec.tract_id)] = (float(rec.V_2024), float(rec.V_2050), v_early)

    recs = calibrated[
        ["tract_id", "county_id", "state_id", "state_name", "R_i", "K_i_S", "scenario", "scenario_label", "alpha_S"]
    ].to_dict("records")
    n = len(recs)
    workers = n_workers()
    if n == 0:
        return pd.DataFrame()
    chunk = max(200, int(np.ceil(n / max(1, workers * 4))))
    chunks = [recs[i : i + chunk] for i in range(0, n, chunk)]
    log(f"  logistic {n:,} tract-scenario rows  workers={workers}  chunks={len(chunks)}")
    rows: list[dict] = []
    if workers == 1 or n < 500:
        for rec in recs:
            rows.extend(_rows_for_record(rec, hist_map, fleet_lookup, methodology, years, y_half, gmin, gmax))
        return pd.DataFrame(rows)

    payloads = [(c, hist_map, fleet_lookup, methodology, years, y_half, gmin, gmax) for c in chunks]
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_logistic_chunk, p) for p in payloads]
        for fut in as_completed(futs):
            rows.extend(fut.result())
            done += 1
            log(f"  logistic chunks {done}/{len(chunks)}")
    return pd.DataFrame(rows)
