"""Peak-demand window indices and peak-period deferral."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.analysis.manuscript.peak_window import deferral_peak_window
from evload.metrics.peak_window import peak_window_slice, window_peak_kw


def test_peak_window_slice_1200_to_2000():
    s = peak_window_slice(12.0, 20.0)
    assert s.start == 48
    assert s.stop == 80
    assert s.stop - s.start == 32


def test_window_peak_ignores_morning_rebound():
    load = np.zeros(96)
    load[28] = 5.0  # 07:00 managed rebound
    load[72] = 2.0  # 18:00 inside 12–20
    window = peak_window_slice(12.0, 20.0)
    assert window_peak_kw(load, window) == 2.0
    assert float(np.max(load)) == 5.0


def test_peak_window_deferral_positive_when_annual_peak_rises():
    rows = []
    for x, annual, window in ((0.0, 2.0, 2.0), (1.0, 5.0, 0.4)):
        rows.append(
            {
                "Voronoi_ID": "A",
                "year": 2050,
                "smart_pct": x,
                "peak_mw": annual,
                "peak_window_mw": window,
            }
        )
    d = deferral_peak_window(pd.DataFrame(rows), delayed_x=1.0).iloc[0]
    assert d["reduction_window_mw"] == 1.6
    assert d["pct_change_window"] < 0
    assert d["pct_change_annual"] > 0


def test_yaml_peak_window_is_noon_to_eight():
    from evload.metrics.peak_window import peak_window_hours
    from evload.paths import Paths

    start, end = peak_window_hours(Paths())
    assert start == 12.0
    assert end == 20.0
    s = peak_window_slice(start, end)
    assert s.start == 48
    assert s.stop == 80
