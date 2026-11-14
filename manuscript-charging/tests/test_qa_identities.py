"""Charging QA identities: profile weights, allocation, X series, and energy."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from evload.charging.county_profiles import compute_county_weights
from evload.charging.library import load_profile_library, verify_library
from evload.charging.substation_profiles import build_substation_profiles
from evload.geospatial.allocate import allocate_substation_evs
from evload.ids import standardize_block_geoid, standardize_county_id, standardize_tract_id
from evload.metrics.substation import summarize_profiles
from evload.qa.manifest import write_reproducibility_manifest
from tests.conftest import has_library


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
