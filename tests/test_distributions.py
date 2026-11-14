"""Unit tests for Results-revision distribution and deferral tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.analysis.manuscript.distributions import (
    delay_table,
    deferral_x50,
    empirical_cdf,
    first_crossing_year,
    polygon_peaks,
    year_cdf_table,
)
from evload.figures.style import charging_x_label


def _toy_metrics() -> pd.DataFrame:
    rows = []
    # Polygon A is split across two states; peaks must be summed before stats.
    for state, share in (("VT", 0.4), ("NH", 0.6)):
        for year, scale in ((2025, 1.0), (2030, 2.0), (2035, 4.0)):
            rows.append(
                {
                    "Voronoi_ID": "A",
                    "STATE": state,
                    "year": year,
                    "scenario": 1.0,
                    "smart_pct": 0.0,
                    "peak_kw": 1000.0 * scale * share,
                    "EV_count": 10.0 * share,
                }
            )
            rows.append(
                {
                    "Voronoi_ID": "A",
                    "STATE": state,
                    "year": year,
                    "scenario": 1.0,
                    "smart_pct": 0.5,
                    "peak_kw": 700.0 * scale * share,
                    "EV_count": 10.0 * share,
                }
            )
    # Polygon B never exceeds 1 MW under X = 0.50.
    for year, mw in ((2025, 0.4), (2030, 1.2), (2035, 2.0)):
        rows.append(
            {
                "Voronoi_ID": "B",
                "STATE": "VT",
                "year": year,
                "scenario": 1.0,
                "smart_pct": 0.0,
                "peak_kw": mw * 1000.0,
                "EV_count": 5.0,
            }
        )
        rows.append(
            {
                "Voronoi_ID": "B",
                "STATE": "VT",
                "year": year,
                "scenario": 1.0,
                "smart_pct": 0.5,
                "peak_kw": 0.5 * mw * 1000.0,
                "EV_count": 5.0,
            }
        )
    return pd.DataFrame(rows)


def test_polygon_peaks_sums_state_slices():
    peaks = polygon_peaks(_toy_metrics())
    a_2025 = peaks[(peaks["Voronoi_ID"] == "A") & (peaks["year"] == 2025) & np.isclose(peaks["smart_pct"], 0.0)]
    assert len(a_2025) == 1
    assert float(a_2025["peak_mw"].iloc[0]) == 1.0
    assert peaks["Voronoi_ID"].nunique() == 2


def test_empirical_cdf_is_share_at_or_below():
    cdf = empirical_cdf(np.array([1.0, 2.0, 3.0, 4.0]), np.array([1.0, 2.5, 4.0]))
    np.testing.assert_allclose(cdf, [0.25, 0.50, 1.0])


def test_year_cdf_defaults_to_unmanaged_and_preserves_exceedance():
    peaks = polygon_peaks(_toy_metrics())
    table = year_cdf_table(peaks)
    assert table["smart_pct"].unique().tolist() == [0.0]
    np.testing.assert_allclose(table["cdf"] + table["exceedance"], 1.0)


def test_deferral_x50_is_unmanaged_minus_x50():
    peaks = polygon_peaks(_toy_metrics())
    d = deferral_x50(peaks)
    a = d[(d["Voronoi_ID"] == "A") & (d["year"] == 2025)].iloc[0]
    assert float(a["unmanaged_mw"]) == 1.0
    assert float(a["x50_mw"]) == 0.7
    np.testing.assert_allclose(float(a["reduction_mw"]), 0.3)


def test_first_crossing_and_avoided_delay():
    peaks = polygon_peaks(_toy_metrics())
    first = first_crossing_year(peaks, 0.0, 1.0)
    a = first.loc[first["Voronoi_ID"] == "A", "first_year"].iloc[0]
    b = first.loc[first["Voronoi_ID"] == "B", "first_year"].iloc[0]
    assert a == 2030
    assert b == 2030
    delay = delay_table(peaks, thresholds=(1.0,))
    b_row = delay[delay["Voronoi_ID"] == "B"].iloc[0]
    assert bool(b_row["avoided"])
    assert float(b_row["delay_years"]) == 30.0
    a_row = delay[delay["Voronoi_ID"] == "A"].iloc[0]
    assert not bool(a_row["avoided"])
    assert float(a_row["delay_years"]) == 0.0


def test_charging_x_label_avoids_regular_smart_names():
    assert charging_x_label(0.0) == r"$X = 0$ (unmanaged)"
    assert charging_x_label(0.5) == r"$X = 0.50$"
    assert "Regular" not in charging_x_label(0.0)
    assert "Smart" not in charging_x_label(0.5)
