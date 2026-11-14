"""Publication figure helpers — labels, scales, tract sampling."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.figures.publication import select_representative_tracts
from evload.figures.style import charging_name, inspect_count_scale, inspect_peak_scale, ratio_sensitive_peak_norm, scenario_corner_label


def test_scenario_corner_uses_s_not_n():
    assert scenario_corner_label(0.2) == "S = 0.20"
    assert scenario_corner_label(1.0) == "S = 1.00"
    assert "N" not in scenario_corner_label(0.6)


def test_charging_names():
    assert charging_name(0.0) == "Regular"
    assert charging_name(0.25) == "Smart 25%"
    assert charging_name(1.0) == "Smart 100%"


def test_count_scale_log_when_skewed():
    kind, vmin, vmax = inspect_count_scale(np.array([1.0, 2.0, 3.0, 1000.0]))
    assert kind == "log"
    assert vmax >= 1000.0
    assert vmin > 0


def test_count_scale_linear_when_compact():
    kind, vmin, vmax = inspect_count_scale(np.array([100.0, 120.0, 150.0, 180.0]))
    assert kind == "linear"
    assert vmin == 0.0


def test_peak_scale_positive():
    kind, vmin, vmax = inspect_peak_scale(np.array([0.2, 2.0, 10.0, 80.0, 400.0]))
    assert kind == "log"
    assert vmin > 0
    assert vmax > vmin


def test_ratio_sensitive_norm_moves_typical_smart_factor():
    rng = np.random.default_rng(0)
    regular = np.exp(rng.normal(0.8, 1.1, size=5000))
    ratio = 1.166
    norm = ratio_sensitive_peak_norm(np.r_[regular, regular * ratio], center=float(np.median(regular)), typical_ratio=ratio, delta=0.22)
    med = float(np.median(regular))
    jump = float(norm(med * ratio) - norm(med))
    assert 0.12 < jump < 0.35
    assert 0.0 <= float(norm(norm.vmin)) <= 0.05
    assert 0.95 <= float(norm(norm.vmax)) <= 1.0


def test_representative_tracts_cover_strata():
    rng = np.random.default_rng(0)
    n = 60
    tract_id = [f"{st}00100000{i:02d}"[-11:] for i, st in enumerate(["06", "48", "36", "17", "12", "08", "50", "02", "25", "39"] * 6)]
    tract_id = [f"{i:011d}" for i in range(n)]
    state_ids = (["06"] * 8 + ["48"] * 8 + ["36"] * 6 + ["17"] * 6 + ["12"] * 6 + ["08"] * 6 + ["50"] * 5 + ["02"] * 5 + ["25"] * 5 + ["39"] * 5)
    features = pd.DataFrame({"tract_id": tract_id, "state_id": state_ids})
    forecast = pd.DataFrame(
        {
            "tract_id": tract_id,
            "state_id": state_ids,
            "state_name": "X",
            "R_i": np.linspace(0.1, 0.9, n),
            "K_i_S": np.linspace(0.2, 0.95, n),
            "gamma_i_S": np.linspace(0.2, 0.55, n),
            "gamma_0": 0.3,
        }
    )
    historic = pd.DataFrame(
        {
            "tract_id": np.repeat(tract_id, 1),
            "year": 2024,
            "penetration": np.linspace(0.001, 0.05, n),
            "EV_i_y": 10.0,
        }
    )
    coords = pd.DataFrame(
        {
            "tract_id": tract_id,
            "lat": rng.uniform(25, 48, n),
            "lon": rng.uniform(-120, -70, n),
            "aland_m2": np.where(np.arange(n) % 3 == 0, 2e5, 4e7),
            "State": "X",
            "County": "Y",
            "NAME": "T",
        }
    )
    # Make CA tracts high density urban
    coords.loc[features["state_id"] == "06", "aland_m2"] = 1e5
    coords.loc[features["state_id"] == "48", "aland_m2"] = 8e7
    pop = pd.DataFrame({"tract_id": tract_id, "population": np.where(features["state_id"].eq("06"), 5000, 200)})
    selected = select_representative_tracts(features, forecast, historic, coords, pop, n=9)
    assert 1 <= len(selected) <= 9
    assert selected["tract_id"].nunique() == len(selected)
    assert selected["region"].nunique() >= 2


def test_figure_catalog_covers_requested_set():
    from evload.figures.publication import FIGURE_CATALOG

    ids = [row["figure"] for row in FIGURE_CATALOG]
    required = [str(i) for i in range(1, 10)] + ["10A", "10B"] + [str(i) for i in range(11, 16)]
    for rid in required:
        assert rid in ids
    for extra in ("8S", "10C", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31"):
        assert extra in ids
    for row in FIGURE_CATALOG:
        assert row["geographic_resolution"]
        assert row["units"]
        assert "N =" not in row["scenario"]
