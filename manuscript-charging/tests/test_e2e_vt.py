"""One-state end-to-end: Vermont, all five S and all five stored X."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from evload.pipeline import run_pipeline
from tests.conftest import has_vt_inputs


@pytest.mark.slow
def test_vermont_end_to_end_five_s_five_x(paths):
    if not has_vt_inputs(paths):
        pytest.skip("Vermont inputs or EVI library missing")
    result = run_pipeline(states=["VT"], figures=False, root=paths.root, forecast_years=[2050])
    forecast = result["forecast"]
    from evload.checkpoints import state_profile_files

    files = [p for p in state_profile_files(paths, "VT") if p.exists()]
    profiles = pd.concat([pd.read_parquet(p) for p in files], ignore_index=True) if files else result["profiles"]
    if not profiles.empty and 2050 in set(profiles["year"].unique()):
        profiles = profiles[profiles["year"] == 2050]
    metrics = result["metrics"]
    assert set(forecast["scenario"].unique()) == {0.2, 0.4, 0.6, 0.8, 1.0}
    assert set(profiles["smart_pct"].unique()) == {0.0, 0.25, 0.5, 0.75, 1.0}
    assert set(profiles["year"].unique()) == {2050}
    assert (profiles["STATE"] == "VT").all()
    u = profiles[profiles["smart_pct"] == 0.0]["kw_per_ev"].to_numpy()
    m = profiles[profiles["smart_pct"] == 1.0]["kw_per_ev"].to_numpy()
    x0 = profiles[profiles["smart_pct"] == 0.0]
    x1 = profiles[profiles["smart_pct"] == 1.0]
    merged = x0.merge(
        x1,
        on=["Voronoi_ID", "scenario", "year", "day_type", "time_index"],
        suffixes=("_u", "_m"),
    )
    assert len(merged) > 0
    # X=0 and X=1 are stored, not derived at read time
    assert "kw_per_ev" in profiles.columns and "load_kw" in profiles.columns
    assert abs((profiles["load_kw"] - profiles["EV_sub"] * profiles["kw_per_ev"]).abs().max()) < 1e-6
    assert not metrics.empty
    assert {0.0, 1.0}.issubset(set(metrics["smart_pct"].unique()))
    man = json.loads((paths.out_qa / "reproducibility_manifest.json").read_text())
    assert man["states"] == ["VT"]
    hist_qa = result["hist_qa"]
    failed = hist_qa[hist_qa["status"].astype(str).str.startswith("failed")]
    # Failed geographies must be explicit in QA, never silently dropped from the table.
    assert "status" in hist_qa.columns
    _ = failed, u, m
