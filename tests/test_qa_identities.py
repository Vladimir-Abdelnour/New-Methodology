"""The 17 reviewed-methodology QA identities."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from evload.adoption.eapi import compute_eapi, compute_income_index
from evload.adoption.historical import allocate_year
from evload.adoption.logistic import gamma0, logistic_f
from evload.adoption.scenarios import calibrate_scenarios, solve_alpha
from evload.charging.county_profiles import compute_county_weights
from evload.charging.library import load_profile_library, verify_library
from evload.charging.substation_profiles import build_substation_profiles
from evload.geospatial.allocate import allocate_substation_evs
from evload.ids import standardize_block_geoid, standardize_county_id, standardize_tract_id
from evload.metrics.substation import summarize_profiles
from evload.pipeline import write_reproducibility_manifest
from tests.conftest import has_library


def test_01_eapi_in_unit_interval():
    income = pd.DataFrame(
        {
            "Tract ID": ["50001960100", "50001960200"],
            "Estimate  Households  Total  Less than $10,000": [10.0, 0.0],
            "Estimate  Households  Total  $10,000 to $14,999": [10.0, 0.0],
            "Estimate  Households  Total  $15,000 to $24,999": [10.0, 0.0],
            "Estimate  Households  Total  $25,000 to $34,999": [10.0, 0.0],
            "Estimate  Households  Total  $35,000 to $49,999": [10.0, 0.0],
            "Estimate  Households  Total  $50,000 to $74,999": [10.0, 0.0],
            "Estimate  Households  Total  $75,000 to $99,999": [10.0, 0.0],
            "Estimate  Households  Total  $100,000 to $149,999": [20.0, 40.0],
            "Estimate  Households  Total  $150,000 to $199,999": [5.0, 30.0],
            "Estimate  Households  Total  $200,000 or more": [5.0, 30.0],
        }
    )
    weights = {
        "below_50k": 0.0,
        "from_50_to_75k": 0.0,
        "from_75_to_100k": 0.25,
        "from_100_to_150k": 0.75,
        "from_150k": 1.00,
    }
    idx = compute_income_index(income, weights)
    assert idx["r_inc_raw"].between(0.0, 1.0).all()
    got = float(idx.loc[idx["tract_id"] == "50001960100", "r_inc_raw"].iloc[0])
    assert abs(got - 0.275) < 1e-9

    universe = pd.DataFrame(
        {
            "tract_id": ["50001960100", "50001960200"],
            "county_id": ["50001", "50001"],
            "state_id": ["50", "50"],
            "state_name": ["Vermont", "Vermont"],
            "county_name": ["X", "X"],
        }
    )
    edu = pd.DataFrame({"county_id": ["50001"], "r_edu_raw": [0.4]})
    inc = pd.DataFrame({"state_id": ["50"], "state_name": ["Vermont"], "r_state": [0.5]})
    methodology = {"eapi": {"w_inc": 0.50, "w_edu": 0.25, "w_state": 0.25}}
    out = compute_eapi(universe, idx, edu, inc, methodology)
    assert set(["r_inc", "r_edu", "r_state", "R_i"]).issubset(out.columns)
    assert out["R_i"].between(0.0, 1.0).all()


def test_02_parent_conservation():
    tracts = pd.DataFrame(
        {
            "tract_id": ["50001960100", "50001960200"],
            "county_id": ["50001", "50001"],
            "state_id": ["50", "50"],
            "state_name": ["Vermont", "Vermont"],
            "primary_zip": ["05602", "05602"],
            "V_i": [100.0, 300.0],
            "R_i": [0.2, 0.8],
        }
    )
    zip_ev = pd.DataFrame({"zip5": ["05602"], "EV_parent": [40.0]})
    allocated, recon = allocate_year(
        tracts,
        2020,
        zip_ev,
        pd.DataFrame(columns=["county_id", "EV_parent"]),
        pd.DataFrame(columns=["state_id", "EV_parent"]),
        ["ZIP", "COUNTY", "STATE"],
        1e-6,
    )
    assert abs(allocated["EV_i_y"].sum() - 40.0) < 1e-9
    assert (recon["status"] == "ok").all()
    w = (tracts["V_i"] * tracts["R_i"]).to_numpy()
    expected = 40.0 * w / w.sum()
    np.testing.assert_allclose(allocated["EV_i_y"].to_numpy(), expected, rtol=1e-9)


def test_03_national_scenario_conservation():
    tracts = pd.DataFrame(
        {
            "tract_id": ["a", "b", "c"],
            "county_id": ["1", "1", "2"],
            "state_id": ["50", "50", "50"],
            "state_name": ["Vermont"] * 3,
            "R_i": [0.1, 0.5, 1.0],
            "V_2050": [100.0, 200.0, 700.0],
        }
    )
    cal, meta = calibrate_scenarios(tracts, [0.2, 0.4, 0.6, 0.8, 1.0])
    for _, row in meta.iterrows():
        if row["attained"]:
            assert abs(row["achieved_share"] - row["target_share"]) < 1e-8
        part = cal[cal["scenario"] == row["scenario"]]
        assert abs(part["EV_2050"].sum() / tracts["V_2050"].sum() - row["achieved_share"]) < 1e-8
    alpha, attained = solve_alpha(tracts["V_2050"].to_numpy(), tracts["R_i"].to_numpy(), 0.4)
    assert attained and alpha > 0
    # Missing AFDC stock (territories) must not poison the national root finder.
    V_nan = np.array([100.0, np.nan, 700.0])
    R_nan = np.array([0.1, 0.5, 1.0])
    a2, ok2 = solve_alpha(V_nan, R_nan, 0.4)
    assert ok2 and np.isfinite(a2)


def test_04_gamma_setup():
    r = np.array([0.0, 0.5, 1.0])
    g = gamma0(r, 0.18, 0.60)
    np.testing.assert_allclose(g, [0.18, 0.39, 0.60])
    f = logistic_f(2037.5, 0.8, 0.3, 2037.5)
    assert abs(float(f) - 0.4) < 1e-12


def test_05_06_07_weight_sums():
    assumptions = {"dvmt_bins": [25, 35, 45], "temp_bins": [-20, -10, 0, 10, 20, 30, 40]}
    meta_rows = []
    pid = 0
    for strategy in ("unmanaged", "managed"):
        for klass in ("Sedan", "SUV"):
            meta_rows.append(
                {
                    "profile_id": f"p{pid}",
                    "mean_dvmt": 25,
                    "temp_c": 10,
                    "pev_type": "BEV100",
                    "class_dist": klass,
                    "strategy": strategy,
                }
            )
            pid += 1
    meta = pd.DataFrame(meta_rows)
    dvmt = pd.DataFrame({"county_fips": ["50001"], "w_25": [1.0], "w_35": [0.0], "w_45": [0.0]})
    temp = pd.DataFrame(
        {
            "county_fips": ["50001"],
            "w_m20": [0.0],
            "w_m10": [0.0],
            "w_0": [0.0],
            "w_10": [1.0],
            "w_20": [0.0],
            "w_30": [0.0],
            "w_40": [0.0],
        }
    )
    pev = pd.DataFrame(
        {
            "state": ["VT"],
            "rho_phev20": [0.0],
            "rho_phev50": [0.0],
            "rho_bev100": [1.0],
            "rho_bev250": [0.0],
        }
    )
    klass = pd.Series({"q_suv_bev": 0.53, "q_suv_phev": 0.83})
    w = compute_county_weights(dvmt, temp, pev, klass, meta, assumptions, ["unmanaged", "managed"])
    sums = w.groupby(["county_fips", "strategy"])["weight"].sum()
    assert ((sums - 1.0).abs() < 1e-9).all()
    suv = w[(w["strategy"] == "unmanaged") & (w["profile_id"] == "p1")]["weight"].sum()
    assert abs(suv - 0.53) < 1e-9


def test_08_complete_library(paths):
    if not has_library(paths):
        import pytest

        pytest.skip("EVI basis library not copied into data/inputs/evi_pro_library")
    lib = load_profile_library(paths)
    qa = verify_library(lib)
    assert qa["ok"], qa["issues"]
    assert qa["n_profile_id"] == 336
    n_ck = len(list(paths.library_dir.glob("profiles/*.parquet")))
    assert n_ck == 336


def test_09_10_tract_block_and_substation_conservation():
    forecast = pd.DataFrame(
        {
            "tract_id": ["50001960100", "50001960100"],
            "scenario": [0.2, 0.4],
            "scenario_label": ["S20", "S40"],
            "year": [2050, 2050],
            "EV_count": [10.0, 20.0],
            "state_name": ["Vermont", "Vermont"],
        }
    )
    mapping = pd.DataFrame(
        {
            "GEOID": ["500019601001001", "500019601001002", ""],
            "Voronoi_ID": ["A", "B", "C"],
            "STATE": ["VT", "VT", "VT"],
            "SERVICE": ["u", "u", "u"],
        }
    )
    alloc, qa = allocate_substation_evs(forecast, mapping, 1e-6)
    tract_qa = qa[qa["check"] == "tract_block"]
    assert (tract_qa["status"] == "ok").all()
    sub_qa = qa[qa["check"] == "county_substation"]
    assert (sub_qa["status"] == "ok").all()
    assert set(alloc["Voronoi_ID"]) == {"A", "B"}
    s20 = alloc[(alloc["scenario"] == 0.2)]
    assert abs(s20["EV_sub_c"].sum() - 10.0) < 1e-9
    assert abs(s20.groupby("Voronoi_ID")["EV_sub"].first().sum() - 10.0) < 1e-9


def test_duplicate_geoid_uses_prebuilt_voronoi_tiebreak():
    """docs-pre-rebuild: fix SERVICE to Voronoi prefix, then keep first sorted Voronoi_ID."""
    from evload.geospatial.allocate import resolve_block_assignments

    mapping = pd.DataFrame(
        {
            "GEOID": ["500019601001001", "500019601001001"],
            "Voronoi_ID": ["20-B", "10-A"],
            "STATE": ["VT", "VT"],
            "SERVICE": ["99", "99"],
        }
    )
    blocks = resolve_block_assignments(mapping)
    assert len(blocks) == 1
    assert blocks.iloc[0]["Voronoi_ID"] == "10-A"
    assert blocks.iloc[0]["SERVICE"] == "10"


def test_11_12_13_14_x_series_and_load_identity():
    county_profiles = []
    t = np.arange(96)
    for strategy, scale in (("unmanaged", 1.0), ("managed", 3.0)):
        for day in ("weekday", "weekend"):
            county_profiles.append(
                pd.DataFrame(
                    {
                        "county_fips": ["50001"] * 96,
                        "state": ["VT"] * 96,
                        "strategy": [strategy] * 96,
                        "day_type": [day] * 96,
                        "time_index": t,
                        "kw_per_ev": np.full(96, scale),
                    }
                )
            )
    cp = pd.concat(county_profiles, ignore_index=True)
    county_sub = pd.DataFrame(
        {
            "Voronoi_ID": ["A"],
            "SERVICE": ["u"],
            "STATE": ["VT"],
            "county_id": ["50001"],
            "scenario": [0.2],
            "scenario_label": ["S20"],
            "year": [2050],
            "EV_sub_c": [40.0],
            "EV_sub": [40.0],
        }
    )
    profiles, qa = build_substation_profiles(county_sub, cp, [0.0, 0.25, 0.5, 0.75, 1.0], 0.001)
    assert qa.empty
    xs = sorted(profiles["smart_pct"].unique())
    assert xs == [0.0, 0.25, 0.5, 0.75, 1.0]
    u = profiles[profiles["smart_pct"] == 0.0]["kw_per_ev"].to_numpy()
    m = profiles[profiles["smart_pct"] == 1.0]["kw_per_ev"].to_numpy()
    assert np.allclose(u, 1.0)
    assert np.allclose(m, 3.0)
    x25 = profiles[profiles["smart_pct"] == 0.25]["kw_per_ev"].to_numpy()
    assert np.allclose(x25, 1.5)
    assert np.allclose(profiles["load_kw"], profiles["EV_sub"] * profiles["kw_per_ev"])
    assert set(cp["strategy"]) == {"unmanaged", "managed"}
    from evload.charging.substation_profiles import _county_profile_map

    assert _county_profile_map(pd.DataFrame()) == {}


def test_15_fifteen_minute_energy():
    t = np.arange(96)
    rows = []
    for day in ("weekday", "weekend"):
        rows.append(
            pd.DataFrame(
                {
                    "Voronoi_ID": ["A"] * 96,
                    "SERVICE": ["u"] * 96,
                    "STATE": ["VT"] * 96,
                    "scenario": [0.2] * 96,
                    "scenario_label": ["S20"] * 96,
                    "year": [2050] * 96,
                    "smart_pct": [0.0] * 96,
                    "day_type": [day] * 96,
                    "time_index": t,
                    "kw_per_ev": np.ones(96),
                    "load_kw": np.ones(96),
                    "EV_sub": np.ones(96),
                }
            )
        )
    profiles = pd.concat(rows, ignore_index=True)
    metrics = summarize_profiles(profiles, 261, 104, 0.25)
    expected = 261 * 96 * 1.0 * 0.25 + 104 * 96 * 1.0 * 0.25
    assert abs(float(metrics["annual_kwh"].iloc[0]) - expected) < 1e-8
    assert abs(float(metrics["peak_kw"].iloc[0]) - 1.0) < 1e-12


def test_16_explicit_ids():
    assert standardize_tract_id("50001960100") == "50001960100"
    assert standardize_tract_id(50001960100) == "50001960100"
    assert standardize_county_id("50001") == "50001"
    assert standardize_county_id(1) == "00001"
    assert standardize_block_geoid("500019601001001") == "500019601001001"
    assert len(standardize_tract_id("960100")) == 11


def test_17_reproducibility_manifest(paths, tmp_path):
    dest = tmp_path / "reproducibility_manifest.json"
    write_reproducibility_manifest(paths, extra={"states": ["VT"], "n_tracts": 2}, dest=dest)
    assert dest.exists()
    payload = json.loads(dest.read_text())
    assert "methodology" in payload
    assert payload["states"] == ["VT"]
    assert "timestamp_utc" in payload
    assert payload["methodology"]["logistic"]["y_half"] == 2037.5
    w = payload["eapi_weights_resolved"]
    assert abs(w["w_inc"] - 0.50) < 1e-12
    assert abs(w["w_edu"] - 0.25) < 1e-12
    assert abs(w["w_state"] - 0.25) < 1e-12
    assert "git" in payload
    assert "geographic_coverage" in payload or payload["n_tracts"] == 2
