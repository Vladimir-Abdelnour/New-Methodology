"""Part 3 — 2050 scenario saturation K_{i,S}."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq


def saturation_fraction(R: np.ndarray, alpha: float) -> np.ndarray:
    return np.minimum(1.0, alpha * R)


def achieved_national_share(V: np.ndarray, R: np.ndarray, alpha: float) -> float:
    total = float(np.sum(V))
    if total <= 0 or not np.isfinite(total):
        return 0.0
    return float(np.sum(V * saturation_fraction(R, alpha)) / total)


def _finite_stock(V: np.ndarray, R: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    V = np.nan_to_num(np.asarray(V, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    R = np.nan_to_num(np.asarray(R, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    R = np.clip(R, 0.0, 1.0)
    return V, R


def solve_alpha(V: np.ndarray, R: np.ndarray, S: float) -> tuple[float, bool]:
    """Return (alpha_S, attained). attained is False if S cannot be reached (e.g. some R_i=0 and S=1)."""
    V, R = _finite_stock(V, R)
    if np.sum(V) <= 0:
        raise ValueError("Total vehicle stock must be positive")
    if S <= 0:
        return 0.0, True
    r_pos = R[(R > 0) & (V > 0)]
    if len(r_pos) == 0:
        return 0.0, S <= 0
    alpha_hi = 1.0 / float(r_pos.min())
    g_hi = achieved_national_share(V, R, alpha_hi) - S
    if g_hi < -1e-12:
        return alpha_hi, False

    def g(a: float) -> float:
        return achieved_national_share(V, R, a) - S

    g0 = g(0.0)
    if not np.isfinite(g0):
        raise ValueError("National share residual is not finite")
    if g0 >= 0:
        return 0.0, True
    return float(brentq(g, 0.0, alpha_hi, xtol=1e-12)), True


def calibrate_scenarios(tracts: pd.DataFrame, scenarios: list[float], v_col: str = "V_2050") -> tuple[pd.DataFrame, pd.DataFrame]:
    V = pd.to_numeric(tracts[v_col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    R = pd.to_numeric(tracts["R_i"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    frames = []
    meta_rows = []
    for S in scenarios:
        alpha, attained = solve_alpha(V, R, float(S))
        K = saturation_fraction(R, alpha)
        part = tracts[["tract_id", "county_id", "state_id", "state_name", "R_i", v_col]].copy()
        part["scenario"] = float(S)
        part["scenario_label"] = f"S{int(round(S * 100))}"
        part["alpha_S"] = alpha
        part["K_i_S"] = K
        part["EV_2050"] = K * pd.to_numeric(part[v_col], errors="coerce").fillna(0.0)
        frames.append(part)
        meta_rows.append(
            {
                "scenario": float(S),
                "scenario_label": f"S{int(round(S * 100))}",
                "alpha_S": alpha,
                "target_share": float(S),
                "achieved_share": achieved_national_share(V, R, alpha),
                "attained": attained,
                "V_total": float(np.sum(V)),
            }
        )
    return pd.concat(frames, ignore_index=True), pd.DataFrame(meta_rows)
