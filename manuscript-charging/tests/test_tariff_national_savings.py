"""Identities for nationwide consumer-savings aggregation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.extensions.tariffs.national_savings import (
    aggregate_savings,
    manuscript_table_2050_s100,
    summer_weekdays,
    utility_savings_table,
)
from evload.extensions.tariffs.winter_prices import month_weekdays, season_weekdays


def test_summer_weekdays_june_september_inclusive() -> None:
    assert summer_weekdays(2050) == 88
    assert summer_weekdays(2030) == 86
    assert summer_weekdays(2040) == 86
    assert season_weekdays(2050, (12, 1, 2, 3)) == (
        month_weekdays(2050, 12)
        + month_weekdays(2050, 1)
        + month_weekdays(2050, 2)
        + month_weekdays(2050, 3)
    )
    assert month_weekdays(2050, 1) == 21


def test_chi_zero_and_missing_tariffs() -> None:
    costs = pd.DataFrame(
        {
            "eia_id": [1, 2, 3],
            "utility_name": ["A", "B", "C"],
            "study_state": ["XX", "XX", "XX"],
            "scenario": [1.0, 1.0, 1.0],
            "tariff_archetype": ["tou", "tou", "flat"],
            "tariff_archetype_label": ["TOU", "TOU", "Flat"],
            "price_basis": ["usd", "usd", "no_hourly_schedule"],
            "incentive": ["favors_max_delay", "does_not_favor_max_delay", "not_priced"],
            "priced": [True, True, False],
            "time_varying": [True, True, False],
            "price_spread_usd": [0.10, 0.04, np.nan],
            "cost_min_delay_usd": [1.00, 0.50, np.nan],
            "cost_max_delay_usd": [0.80, 0.60, np.nan],
            "delta_c_usd": [-0.20, 0.10, np.nan],
            "savings_per_ev_usd": [0.20, -0.10, np.nan],
        }
    )
    ev = pd.DataFrame(
        {
            "year": [2050, 2050, 2050],
            "scenario": [1.0, 1.0, 1.0],
            "eia_id": [1, 2, 3],
            "n_ev": [100.0, 50.0, 25.0],
        }
    )
    national = pd.DataFrame(
        {
            "year": [2050],
            "scenario": [1.0],
            "n_ev_national": [175.0],
            "n_substations": [3],
        }
    )
    long = utility_savings_table(costs, ev, fractions=[0.0, 0.5, 1.0])
    chi0 = long[np.isclose(long["chi"], 0.0)]
    assert chi0.loc[chi0["priced"], "savings_weekday_usd"].fillna(0).eq(0).all()
    unpriced = long[~long["priced"]]
    assert unpriced["savings_weekday_usd"].isna().all()

    chi1 = long[np.isclose(long["chi"], 1.0) & long["priced"]]
    # A: 100 * 0.20 = 20; B (against): 50 * (-0.10) = -5; C omitted.
    assert np.isclose(chi1["savings_weekday_usd"].sum(), 15.0)

    summary = aggregate_savings(long, national)
    row1 = summary[np.isclose(summary["chi"], 1.0)].iloc[0]
    assert np.isclose(row1["modeled_savings_weekday_usd"], 15.0)
    assert np.isclose(row1["n_ev_priced"], 150.0)
    assert np.isclose(row1["n_ev_unpriced"], 25.0)
    mean = 15.0 / 150.0
    assert np.isclose(row1["ev_weighted_mean_savings_per_ev_usd"], mean)
    assert np.isclose(row1["nationwide_savings_weekday_usd"], 15.0 + 25.0 * mean)
    row0 = summary[np.isclose(summary["chi"], 0.0)].iloc[0]
    assert np.isclose(row0["modeled_savings_weekday_usd"], 0.0)
    assert np.isclose(row0["nationwide_savings_weekday_usd"], 0.0)
    annual_cols = [col for col in summary.columns if "annual" in col or "365" in col or "261" in col]
    assert annual_cols == []


def test_manuscript_table_is_summer_weekday_only() -> None:
    summary = pd.DataFrame(
        {
            "year": [2050, 2050],
            "scenario": [1.0, 1.0],
            "chi": [0.0, 1.0],
            "n_priced": [185, 185],
            "n_ev_priced": [100.0, 100.0],
            "n_ev_national": [110.0, 110.0],
            "priced_ev_share": [100 / 110, 100 / 110],
            "modeled_savings_weekday_usd": [0.0, 1.5e6],
            "nationwide_savings_weekday_usd": [0.0, 1.65e6],
        }
    )
    table = manuscript_table_2050_s100(summary)
    assert list(table.columns) == [
        "managed_fraction",
        "modeled_million_usd_per_summer_weekday",
        "nationwide_million_usd_per_summer_weekday",
        "n_priced_utilities",
        "n_ev_priced_million",
        "n_ev_national_million",
        "priced_ev_share",
    ]
    assert not any("annual" in col or "billion" in col for col in table.columns)
    assert np.isclose(table.loc[table["managed_fraction"] == 1.0, "modeled_million_usd_per_summer_weekday"].iloc[0], 1.5)
    assert np.isclose(
        table.loc[table["managed_fraction"] == 1.0, "nationwide_million_usd_per_summer_weekday"].iloc[0], 1.65
    )
