"""Summer peak-demand window (local time) used for peak-period deferral.

The unconstrained annual EV peak ΔP is still max over all 96 intervals.
Peak-period deferral uses only the hours in `peak_window` from methodology.yaml.
"""

from __future__ import annotations

import numpy as np

from evload.paths import Paths, load_methodology

N_INTERVALS = 96


def peak_window_hours(paths: Paths | None = None) -> tuple[float, float]:
    cfg = load_methodology(paths)
    window = cfg["peak_window"]
    return float(window["start_hour"]), float(window["end_hour"])


def peak_window_slice(
    start_hour: float,
    end_hour: float,
    *,
    n_intervals: int = N_INTERVALS,
) -> slice:
    """Half-open local-time window as 15-minute indices, e.g. 12–20 → [48, 80)."""
    dt = 24.0 / float(n_intervals)
    start = int(round(start_hour / dt))
    end = int(round(end_hour / dt))
    start = min(max(start, 0), n_intervals)
    end = min(max(end, start), n_intervals)
    return slice(start, end)


def window_peak_kw(load_kw: np.ndarray, window: slice) -> float:
    """Maximum kW inside the peak-demand window for one 96-interval day."""
    v = np.asarray(load_kw, dtype=float)
    if v.size != N_INTERVALS:
        raise ValueError(f"expected {N_INTERVALS} intervals, got {v.size}")
    part = v[window]
    if part.size == 0:
        return float("nan")
    return float(np.nanmax(part))
