"""Adoption QA identities: EAPI, historical allocation, scenarios, and logistic setup."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from evload.adoption.eapi import compute_eapi, compute_income_index
from evload.adoption.historical import allocate_year
from evload.adoption.logistic import fit_gamma, gamma0, logistic_f
from evload.adoption.scenarios import calibrate_scenarios, solve_alpha
from evload.ids import standardize_block_geoid, standardize_county_id, standardize_tract_id
from evload.qa.manifest import write_reproducibility_manifest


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
    years = np.arange(2011, 2025, dtype=float)
    slow, _, _ = fit_gamma(years, np.full(years.shape, 0.9), 1.0, 0.5, 2037.5, 0.18, 0.60)
    fast, _, _ = fit_gamma(years, np.zeros_like(years), 1.0, 0.4, 2037.5, 0.18, 0.60)
    assert 0.18 - 1e-8 <= slow <= 0.60 + 1e-8
    assert 0.18 - 1e-8 <= fast <= 0.60 + 1e-8
    assert abs(slow - 0.18) < 1e-6
    assert fast > 0.55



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
