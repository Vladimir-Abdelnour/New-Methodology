"""Delay accounting for the all-X threshold revision."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.analysis.manuscript.journal_revision import crossing_and_delay


def _peaks() -> pd.DataFrame:
    rows = []
    series = {
        ("A", 0.0): {2025: 0.4, 2030: 1.2, 2035: 3.0, 2040: 6.0, 2045: 8.0, 2050: 10.0},
        ("A", 0.5): {2025: 0.2, 2030: 0.8, 2035: 1.1, 2040: 2.0, 2045: 4.0, 2050: 6.0},
        ("B", 0.0): {2025: 0.1, 2030: 0.2, 2035: 0.3, 2040: 0.4, 2045: 0.5, 2050: 0.6},
        ("B", 0.5): {2025: 0.1, 2030: 0.2, 2035: 0.3, 2040: 0.4, 2045: 0.5, 2050: 0.6},
        ("C", 0.0): {2025: 0.2, 2030: 0.3, 2035: 0.4, 2040: 0.5, 2045: 0.8, 2050: 1.1},
        ("C", 0.5): {2025: 0.1, 2030: 0.2, 2035: 0.2, 2040: 0.3, 2045: 0.4, 2050: 0.5},
        ("D", 0.0): {2025: 6.0, 2030: 7.0, 2035: 8.0, 2040: 9.0, 2045: 10.0, 2050: 11.0},
        ("D", 0.5): {2025: 0.2, 2030: 0.4, 2035: 0.6, 2040: 0.8, 2045: 0.85, 2050: 0.9},
    }
    for (vid, x), by_year in series.items():
        for year, mw in by_year.items():
            rows.append({"Voronoi_ID": vid, "year": year, "smart_pct": x, "peak_mw": mw})
    return pd.DataFrame(rows)


def test_delay_uses_first_crossing_and_does_not_impute_never():
    micro, summary = crossing_and_delay(_peaks(), thresholds=(1.0,), managed=(0.5,))
    a = micro[micro["Voronoi_ID"] == "A"].iloc[0]
    assert a["year_unmanaged"] == 2030
    assert a["year_managed"] == 2035
    assert a["delay_years"] == 5
    assert bool(a["delayed_ge_5"])

    b = micro[micro["Voronoi_ID"] == "B"].iloc[0]
    assert bool(b["never_either"])
    assert not bool(b["delayed_ge_5"])
    assert np.isnan(b["delay_years"])

    c = micro[micro["Voronoi_ID"] == "C"].iloc[0]
    assert c["year_unmanaged"] == 2050
    assert bool(c["avoided_by_2050"])
    assert not bool(c["delayed_ge_5"])
    assert np.isnan(c["delay_years"])
    assert c["delay_lower_bound_years"] == 0

    d = micro[micro["Voronoi_ID"] == "D"].iloc[0]
    assert bool(d["avoided_by_2050"])
    assert bool(d["delayed_ge_5"])
    assert bool(d["delayed_ge_10"])
    assert np.isnan(d["delay_years"])

    row = summary.iloc[0]
    assert row["n_modeled"] == 4
    assert row["n_never_either"] == 1
    assert row["n_delayed_ge_5"] == 2
    assert row["share_delayed_ge_5"] == 0.5
    assert row["median_delay_common_years"] == 5
