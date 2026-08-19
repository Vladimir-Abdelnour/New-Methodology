"""Part 6 — load and verify the EVI-Pro Lite basis library."""

from __future__ import annotations

import pandas as pd

from evload.paths import Paths, load_assumptions

REQUIRED_DVMT = {25, 35, 45}
REQUIRED_TEMP = {-20, -10, 0, 10, 20, 30, 40}
REQUIRED_TYPES = {"PHEV20", "PHEV50", "BEV100", "BEV250"}
REQUIRED_CLASS = {"Sedan", "SUV"}
REQUIRED_STRAT = {"unmanaged", "managed"}
REQUIRED_DAYS = {"weekday", "weekend"}
N_INTERVALS = 96
N_PROFILES = 336


def load_profile_library(paths: Paths | None = None) -> pd.DataFrame:
    paths = paths or Paths()
    return pd.read_parquet(paths.library_dir / "profiles.parquet")


def verify_library(library: pd.DataFrame, assumptions: dict | None = None) -> dict:
    assumptions = assumptions or load_assumptions()
    issues: list[str] = []
    n_id = library["profile_id"].nunique()
    if n_id != N_PROFILES:
        issues.append(f"expected {N_PROFILES} profile_id, got {n_id}")
    for col, required in [
        ("mean_dvmt", REQUIRED_DVMT),
        ("temp_c", REQUIRED_TEMP),
        ("pev_type", REQUIRED_TYPES),
        ("class_dist", REQUIRED_CLASS),
        ("strategy", REQUIRED_STRAT),
        ("day_type", REQUIRED_DAYS),
    ]:
        got = set(library[col].unique())
        if got != set(required):
            issues.append(f"{col}: {got} != {required}")
    counts = library.groupby(["profile_id", "day_type"])["time_index"].nunique()
    if not (counts == N_INTERVALS).all():
        issues.append("not every profile/day has 96 intervals")
    if library["time_index"].min() != 0 or library["time_index"].max() != 95:
        issues.append("time_index must span 0..95")
    if "kw_per_ev" not in library.columns:
        issues.append("missing kw_per_ev")
    for key, expected in [
        ("home_access_dist", assumptions.get("home_access_dist", "HA75")),
        ("home_power_dist", assumptions.get("home_power_dist", "MostL2")),
        ("work_power_dist", assumptions.get("work_power_dist", "MostL2")),
        ("pref_dist", assumptions.get("pref_dist", "Home80")),
    ]:
        if key in library.columns and set(library[key].unique()) - {expected, None}:
            extra = set(library[key].unique()) - {expected}
            if extra:
                issues.append(f"{key} unexpected values {extra}")
    unmanaged = library[library["strategy"] == "unmanaged"]
    if not unmanaged.empty and set(unmanaged["res_charging"].unique()) - {"min_delay"}:
        issues.append("unmanaged res_charging should be min_delay")
    managed = library[library["strategy"] == "managed"]
    if not managed.empty and set(managed["res_charging"].unique()) - {"max_delay"}:
        issues.append("managed res_charging should be max_delay")
    return {"ok": not issues, "issues": issues, "n_profile_id": int(n_id)}
