"""Closed-form milestone year and national ordering."""

import numpy as np
import pandas as pd

from evload.adoption.logistic import logistic_f
from evload.analysis.annual import annual_from_parameters
from evload.analysis.manuscript.adoption_results import milestone_year, national_trajectory_table


def test_milestone_year_matches_logistic_inverse():
    y_half = 2037.5
    k = np.array([0.8, 0.2, 0.5])
    gamma = np.array([0.3, 0.3, 0.0])
    year = milestone_year(k, gamma, 0.25, y_half)
    expected = y_half - np.log(0.8 / 0.25 - 1.0) / 0.3
    assert np.isclose(year[0], expected)
    assert np.isnan(year[1])
    assert np.isnan(year[2])


def test_milestone_year_accepts_one_midpoint_per_tract():
    k = np.array([0.8, 0.8])
    gamma = np.array([0.3, 0.3])
    halves = np.array([2030.0, 2040.0])
    year = milestone_year(k, gamma, 0.25, halves)
    expected = halves - np.log(0.8 / 0.25 - 1.0) / 0.3
    assert np.allclose(year, expected)


def test_annual_uses_row_midpoint_when_present():
    params = pd.DataFrame(
        {
            "tract_id": ["00000000001", "00000000002"],
            "county_id": ["00000", "00000"],
            "state_id": ["00", "00"],
            "state_name": ["X", "X"],
            "scenario": [0.6, 0.6],
            "scenario_label": ["S60", "S60"],
            "R_i": [0.5, 0.5],
            "K_i_S": [0.8, 0.8],
            "alpha_S": [1.0, 1.0],
            "gamma_i_S": [0.3, 0.3],
            "y_half": [2030.0, 2040.0],
        }
    )
    features = pd.DataFrame(
        {
            "tract_id": ["00000000001", "00000000002"],
            "V_2024": [100.0, 100.0],
            "vehicle_stock": [100.0, 100.0],
        }
    )
    methodology = {
        "logistic": {"y_half": 2037.5},
        "fleet": {"earliest_observed_year": 2010, "base_year": 2024, "target_year": 2050},
    }
    out = annual_from_parameters(params, features, methodology, years=[2050])
    got = out.sort_values("tract_id")["penetration"].to_numpy(dtype=float)
    expected = logistic_f(2050.0, 0.8, 0.3, np.array([2030.0, 2040.0]))
    locked = logistic_f(2050.0, 0.8, 0.3, 2037.5)
    assert np.allclose(got, expected)
    assert not np.allclose(got, locked)


def test_national_ordering_flag():
    rows = []
    for scenario, ev in ((0.2, 10.0), (0.4, 9.0)):
        rows.append(
            {
                "scenario": scenario,
                "scenario_label": "S",
                "year": 2050,
                "EV_count": ev,
                "vehicle_stock": 100.0,
            }
        )
    out = national_trajectory_table(pd.DataFrame(rows))
    assert bool(out["realized_ordered"].iloc[0]) is False
