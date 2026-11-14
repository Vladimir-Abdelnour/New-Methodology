"""Historical downscaling: STATE residual, capacity constraint, AFDC exceptions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.adoption.historical import allocate_year, waterfill_capacity


def _tracts():
    return pd.DataFrame(
        {
            "tract_id": ["50001960100", "50001960200", "50001960300"],
            "county_id": ["50001", "50001", "50001"],
            "state_id": ["50", "50", "50"],
            "state_name": ["Vermont"] * 3,
            "primary_zip": ["05602", "05602", "05999"],
            "V_i": [100.0, 300.0, 200.0],
            "R_i": [0.2, 0.8, 0.5],
        }
    )


def test_state_residual_does_not_double_count():
    tracts = _tracts()
    zip_ev = pd.DataFrame({"zip5": ["05602"], "EV_parent": [40.0]})
    state_ev = pd.DataFrame({"state_id": ["50"], "EV_parent": [100.0]})
    allocated, recon = allocate_year(
        tracts,
        2024,
        zip_ev,
        pd.DataFrame(columns=["county_id", "EV_parent"]),
        state_ev,
        ["ZIP", "COUNTY", "STATE"],
        1e-6,
        apply_capacity=False,
    )
    zip_part = allocated[allocated["parent_type"] == "ZIP"]
    state_part = allocated[allocated["parent_type"] == "STATE"]
    assert abs(zip_part["EV_i_y"].sum() - 40.0) < 1e-9
    assert abs(state_part["EV_i_y"].sum() - 60.0) < 1e-9
    assert abs(allocated["EV_i_y"].sum() - 100.0) < 1e-9
    leftover = allocated[allocated["tract_id"] == "50001960300"].iloc[0]
    assert leftover["parent_type"] == "STATE"
    assert abs(float(leftover["EV_parent"]) - 60.0) < 1e-9


def test_capacity_constraint_enforces_unit_interval():
    tracts = pd.DataFrame(
        {
            "tract_id": ["a", "b"],
            "county_id": ["50001", "50001"],
            "state_id": ["50", "50"],
            "state_name": ["Vermont", "Vermont"],
            "primary_zip": ["05602", "05602"],
            "V_i": [10.0, 10.0],
            "R_i": [0.9, 0.1],
        }
    )
    zip_ev = pd.DataFrame({"zip5": ["05602"], "EV_parent": [50.0]})
    allocated, recon = allocate_year(
        tracts,
        2023,
        zip_ev,
        pd.DataFrame(columns=["county_id", "EV_parent"]),
        pd.DataFrame(columns=["state_id", "EV_parent"]),
        ["ZIP", "COUNTY", "STATE"],
        1e-6,
        apply_capacity=True,
    )
    assert (allocated["EV_i_y"] <= allocated["V_i"] + 1e-9).all()
    pen = allocated["EV_i_y"] / allocated["V_i"]
    assert (pen <= 1.0 + 1e-9).all()
    assert allocated["capacity_applied"].any()
    # Parent EV exceeds sum V, so leftover is recorded rather than placed.
    assert allocated["unallocated_ev"].iloc[0] > 0
    assert (recon["status"] == "source_exception_parent_exceeds_fleet").any()


def test_waterfill_identity_when_already_feasible():
    ev = np.array([2.0, 3.0])
    V = np.array([10.0, 10.0])
    W = np.array([1.0, 1.0])
    out, una, applied = waterfill_capacity(ev, V, W)
    np.testing.assert_allclose(out, ev)
    assert una == 0.0
    assert applied is False
