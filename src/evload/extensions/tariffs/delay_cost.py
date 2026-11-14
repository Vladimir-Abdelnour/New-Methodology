"""Price each utility's summer weekday tariff on its own modeled charging profile.

For utility u and strategy s in {min_delay, max_delay}:

    C_u,s = sum_t p_u,t * P_u,s,t * Δt
    ΔC_u = C_u,max_delay - C_u,min_delay

p_u,t is that utility's summer weekday energy price in $/kWh. P_u,s,t is the
weekday EVI-Pro profile already produced for the counties in that utility,
weighted by the 2050 allocated EVs at a chosen adoption scenario S (default
S=1.00). Unmanaged counties are min_delay; managed counties are max_delay.
A negative ΔC_u means max_delay is cheaper under that local tariff and local
profile. S changes only the county EV weights; tariffs and county ℓ_c do not.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.charging.library import load_profile_library
from evload.extensions.tariffs.alignment import ALLOCATION, substation_counts
from evload.extensions.tariffs.consolidate_level2 import relative_from_prices
from evload.extensions.tariffs.overrides import USURDB_PRICE_EIA_ALIAS
from evload.ids import STATE_FIPS_TO_ABBR
from evload.paths import Paths, load_assumptions, load_methodology

TABLES = Paths().analysis_tariffs / "tables"
RATES_PATH = TABLES / "residential_rates.parquet"
HEATMAP_PATH = TABLES / "utility_hourly_price_heatmap.parquet"

# Same allocation case as the other tariff substation counts.
PROFILE_YEAR = 2050
PROFILE_SCENARIO = 1.0

# Level 2 calls a weekday schedule time-of-use only past this $/kWh spread.
MATERIAL_SPREAD_USD = 0.01
# Above the largest |ΔC| on schedules inside that spread when daily energy matches.
NO_MATERIAL_DELTA_USD = 0.01
RELATIVE_MATCH_TOL = 1e-3

PRICE_COLS = [f"price_h{hour:02d}" for hour in range(24)]
RATE_PRICE_COLS = [f"p_h{hour:02d}" for hour in range(24)]
REL_COLS = [f"relative_h{hour:02d}" for hour in range(24)]

PLOT_ONLY_PRICE_SOURCES = frozenset(
    {"primary_source_window", "verified_research_window", "research_window"}
)
STATES_WITHOUT_COUNTY_PROFILES = frozenset({"AK", "HI"})

REFERENCE_DVMT = 35
REFERENCE_TEMP_C = 20
REFERENCE_PEV = "BEV250"
REFERENCE_CLASS = "Sedan"


def adoption_scenarios() -> list[float]:
    return [float(value) for value in load_methodology()["scenarios"]]


def _state_abbr(county_fips: str) -> str | None:
    return STATE_FIPS_TO_ABBR.get(str(county_fips).zfill(5)[:2])


def _reference_weekday_profiles(paths: Paths) -> tuple[np.ndarray, np.ndarray]:
    assumptions = load_assumptions()
    library = load_profile_library(paths)
    min_delay = _library_weekday_series(library, assumptions, "unmanaged", "min_delay")
    max_delay = _library_weekday_series(library, assumptions, "managed", "max_delay")
    return min_delay, max_delay


def _library_weekday_series(
    library: pd.DataFrame,
    assumptions: dict,
    strategy: str,
    residential_charging: str,
) -> np.ndarray:
    subset = library[
        (library["day_type"] == "weekday")
        & (library["mean_dvmt"] == REFERENCE_DVMT)
        & (library["temp_c"] == REFERENCE_TEMP_C)
        & (library["pev_type"] == REFERENCE_PEV)
        & (library["class_dist"] == REFERENCE_CLASS)
        & (library["strategy"] == strategy)
        & (library["res_charging"] == residential_charging)
        & (library["home_access_dist"] == assumptions["home_access_dist"])
        & (library["home_power_dist"] == assumptions["home_power_dist"])
        & (library["work_power_dist"] == assumptions["work_power_dist"])
        & (library["pref_dist"] == assumptions["pref_dist"])
    ].sort_values("time_index")
    return subset["kw_per_ev"].to_numpy(dtype=float)


def utility_weekday_profiles(
    paths: Paths | None = None,
    *,
    scenario: float = PROFILE_SCENARIO,
    county_matrices: tuple[pd.DataFrame, pd.DataFrame] | None = None,
) -> tuple[dict[int, dict[str, object]], float]:
    """EV-weighted weekday kW/EV for each utility at 2050 for one adoption S.

    County profiles are the model's ℓ_c^σ. Weighting them by allocated EV_sub,c
    is the same utility profile as aggregating the substation blends. Default
    S = 1.00 matches the published local-delay-cost reference.
    """
    delta_t_h = float(load_methodology()["energy"]["delta_t_h"])
    n_steps = int(round(24 / delta_t_h))
    if county_matrices is None:
        unmanaged, managed = _weekday_county_matrices(paths or Paths(), n_steps)
    else:
        unmanaged, managed = county_matrices
    weights = _allocation_weights(scenario)
    index = {fips: i for i, fips in enumerate(unmanaged.index)}
    u_mat = unmanaged.to_numpy(dtype=float)
    m_mat = managed.to_numpy(dtype=float)
    ref_min, ref_max = _reference_weekday_profiles(paths or Paths())
    profiles: dict[int, dict[str, object]] = {}
    for eia_id, group in weights.groupby("eia_id"):
        total = float(group["EV_sub_c"].sum())
        if not np.isfinite(total) or total <= 0:
            continue
        slots: list[int] = []
        ev_values: list[float] = []
        county_states = {_state_abbr(fips) for fips in group["county_fips"]}
        for fips, value in zip(group["county_fips"], group["EV_sub_c"], strict=True):
            slot = index.get(fips)
            if slot is None or value <= 0:
                continue
            slots.append(slot)
            ev_values.append(float(value))
        if not ev_values:
            if county_states and county_states <= STATES_WITHOUT_COUNTY_PROFILES:
                profiles[int(eia_id)] = {
                    "min_delay": ref_min,
                    "max_delay": ref_max,
                    "ev_coverage": 1.0,
                    "n_counties": 0,
                    "profile_basis": "reference_evi_pro_ak_hi",
                }
            continue
        ev = np.asarray(ev_values, dtype=float)
        covered = float(ev.sum())
        profiles[int(eia_id)] = {
            "min_delay": ev @ u_mat[slots] / covered,
            "max_delay": ev @ m_mat[slots] / covered,
            "ev_coverage": covered / total,
            "n_counties": len(slots),
            "profile_basis": "county_weighted",
        }
    return profiles, delta_t_h


def load_weekday_county_matrices(
    paths: Paths | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weekday county ℓ_c matrices for unmanaged and managed strategies."""
    delta_t_h = float(load_methodology()["energy"]["delta_t_h"])
    n_steps = int(round(24 / delta_t_h))
    return _weekday_county_matrices(paths or Paths(), n_steps)


def _weekday_county_matrices(paths: Paths, n_steps: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    frames = []
    for path in sorted(paths.out_county_profiles.glob("*.parquet")):
        frame = pd.read_parquet(
            path,
            columns=["county_fips", "strategy", "day_type", "time_index", "kw_per_ev"],
        )
        frame = frame[frame["day_type"] == "weekday"]
        frames.append(frame)
    if not frames:
        raise FileNotFoundError(f"no county profiles in {paths.out_county_profiles}")
    county = pd.concat(frames, ignore_index=True)
    county["county_fips"] = county["county_fips"].astype(str).str.zfill(5)
    unmanaged = _profile_matrix(county, "unmanaged", n_steps)
    managed = _profile_matrix(county, "managed", n_steps)
    shared = unmanaged.index.intersection(managed.index)
    if len(shared) == 0:
        raise ValueError("weekday county profiles have no county in both strategies")
    return unmanaged.loc[shared], managed.loc[shared]


def _profile_matrix(county: pd.DataFrame, strategy: str, n_steps: int) -> pd.DataFrame:
    subset = county[county["strategy"] == strategy]
    wide = subset.pivot(index="county_fips", columns="time_index", values="kw_per_ev").sort_index(axis=1)
    if [int(column) for column in wide.columns] != list(range(n_steps)) or bool(wide.isna().any().any()):
        raise ValueError(f"{strategy} weekday profiles are not a complete {n_steps}-step day")
    return wide


def _allocation_weights(scenario: float = PROFILE_SCENARIO) -> pd.DataFrame:
    alloc = pd.read_parquet(ALLOCATION, columns=["SERVICE", "county_id", "scenario", "year", "EV_sub_c"])
    alloc = alloc[np.isclose(alloc["scenario"].astype(float), float(scenario)) & (alloc["year"] == PROFILE_YEAR)]
    alloc = alloc.copy()
    alloc["eia_id"] = pd.to_numeric(alloc["SERVICE"], errors="coerce")
    alloc["county_fips"] = alloc["county_id"].astype(str).str.zfill(5)
    alloc = alloc[alloc["eia_id"].notna() & (alloc["EV_sub_c"] > 0)]
    return alloc.groupby(["eia_id", "county_fips"], as_index=False)["EV_sub_c"].sum()


def daily_cost(prices_24: np.ndarray, power: np.ndarray, delta_t_h: float) -> float:
    """Sum p_t * P_t * Δt with the hourly price held inside each hour."""
    steps_per_hour = int(round(1.0 / delta_t_h))
    if steps_per_hour * 24 != len(power):
        raise ValueError("price vector and power profile do not cover the same day")
    expanded = np.repeat(prices_24, steps_per_hour)
    return float(np.sum(expanded * power * delta_t_h))


def incentive_of(delta_c: float) -> str:
    if delta_c < -NO_MATERIAL_DELTA_USD:
        return "favors_max_delay"
    if delta_c > NO_MATERIAL_DELTA_USD:
        return "does_not_favor_max_delay"
    return "no_material_incentive"


def hour_span_label(hours: list[int]) -> str:
    if not hours:
        return ""
    ordered = sorted(set(hours))
    spans: list[tuple[int, int]] = []
    start = previous = ordered[0]
    for hour in ordered[1:]:
        if hour == previous + 1:
            previous = hour
            continue
        spans.append((start, previous + 1))
        start = previous = hour
    spans.append((start, previous + 1))
    parts = []
    for start_hour, end_hour in spans:
        end_label = "24:00" if end_hour >= 24 else f"{end_hour:02d}:00"
        parts.append(f"{start_hour:02d}:00–{end_label}")
    return "; ".join(parts)


def _high_price_hours(prices: np.ndarray) -> str:
    high = float(np.max(prices))
    hours = [hour for hour, price in enumerate(prices) if abs(price - high) <= 1e-4]
    return hour_span_label(hours)


def _price_eia_ids(eia_id: int) -> list[int]:
    ids = [eia_id]
    alias = USURDB_PRICE_EIA_ALIAS.get(eia_id)
    if alias is not None and alias not in ids:
        ids.append(int(alias))
    return ids


def _heatmap_prices(heatmap: pd.DataFrame, eia_id: int, plotted: np.ndarray) -> np.ndarray | None:
    hit = heatmap[heatmap["eia_id"] == eia_id]
    if hit.empty:
        return None
    prices = hit.iloc[0][PRICE_COLS].to_numpy(dtype=float)
    if not np.isfinite(prices).all() or not np.isfinite(plotted).all():
        return None
    if np.max(np.abs(relative_from_prices(prices) - plotted)) > RELATIVE_MATCH_TOL:
        return None
    return prices


def _heatmap_prices_loose(heatmap: pd.DataFrame, eia_id: int) -> np.ndarray | None:
    hit = heatmap[heatmap["eia_id"] == eia_id]
    if hit.empty:
        return None
    prices = hit.iloc[0][PRICE_COLS].to_numpy(dtype=float)
    if not np.isfinite(prices).all():
        return None
    if float(np.max(prices) - np.min(prices)) < MATERIAL_SPREAD_USD:
        return None
    return prices


def _best_tou_rate_prices(
    rates: pd.DataFrame,
    eia_id: int,
    plotted: np.ndarray | None,
    representative_plan: object,
    *,
    require_shape_match: bool,
) -> tuple[np.ndarray, str] | None:
    subset = rates[(rates["eia_id"] == eia_id) & (rates["offering_status"] == "active")]
    subset = subset[subset["structure"] == "tou"]
    candidates: list[tuple[np.ndarray, str, float, bool]] = []
    plotted_ok = plotted is not None and np.isfinite(plotted).all()
    for _, rate in subset.iterrows():
        prices = rate[RATE_PRICE_COLS].to_numpy(dtype=float)
        if not np.isfinite(prices).all():
            continue
        spread = float(np.max(prices) - np.min(prices))
        if spread < MATERIAL_SPREAD_USD:
            continue
        if require_shape_match:
            if not plotted_ok:
                continue
            if np.max(np.abs(relative_from_prices(prices) - plotted)) > RELATIVE_MATCH_TOL:
                continue
        candidates.append((prices, str(rate["rate_name"]), spread, bool(rate["is_default"])))
    if not candidates:
        return None
    plan = "" if pd.isna(representative_plan) else str(representative_plan)
    named = [item for item in candidates if item[1] == plan]
    pool = named or candidates
    defaults = [item for item in pool if item[3]]
    pool = defaults or pool
    prices, rate_name, _, _ = max(pool, key=lambda item: (item[2], item[1]))
    return prices, rate_name


def resolve_summer_prices(
    eia_id: int,
    plotted: np.ndarray,
    profile_source: str,
    rates: pd.DataFrame,
    heatmap: pd.DataFrame,
    representative_plan: object,
) -> tuple[np.ndarray | None, str, str]:
    plotted_ok = np.isfinite(plotted).all()
    loose = profile_source in PLOT_ONLY_PRICE_SOURCES or not plotted_ok
    for lookup_id in _price_eia_ids(eia_id):
        proxy = lookup_id != eia_id
        if plotted_ok:
            prices = _heatmap_prices(heatmap, lookup_id, plotted)
            if prices is not None:
                basis = "usurdb_summer_weekday_usd_proxy" if proxy else "usurdb_summer_weekday_usd"
                return prices, "", basis
            matched = _matching_rate_prices(rates, lookup_id, plotted, representative_plan)
            if matched is not None:
                basis = "matching_residential_schedule_usd_proxy" if proxy else "matching_residential_schedule_usd"
                return matched[0], matched[1], basis
        if loose or proxy:
            prices = _heatmap_prices_loose(heatmap, lookup_id)
            if prices is not None:
                if profile_source in PLOT_ONLY_PRICE_SOURCES:
                    basis = "usurdb_summer_weekday_usd_research_window"
                elif proxy:
                    basis = "usurdb_summer_weekday_usd_proxy"
                else:
                    basis = "usurdb_summer_weekday_usd"
                return prices, "", basis
            tou = _best_tou_rate_prices(
                rates,
                lookup_id,
                plotted if plotted_ok else None,
                representative_plan,
                require_shape_match=False,
            )
            if tou is not None:
                basis = "usurdb_tou_rate_proxy" if proxy else "usurdb_tou_rate"
                return tou[0], tou[1], basis
    if plotted_ok and profile_source:
        return None, "", "adopted_profile_without_dollar_schedule"
    return None, "", "no_hourly_schedule"


def _matching_rate_prices(
    rates: pd.DataFrame,
    eia_id: int,
    plotted: np.ndarray,
    representative_plan: object,
) -> tuple[np.ndarray, str] | None:
    if not np.isfinite(plotted).all():
        return None
    subset = rates[(rates["eia_id"] == eia_id) & (rates["offering_status"] == "active")]
    matches: list[tuple[np.ndarray, str, float, bool]] = []
    for _, rate in subset.iterrows():
        prices = rate[RATE_PRICE_COLS].to_numpy(dtype=float)
        if not np.isfinite(prices).all():
            continue
        if np.max(np.abs(relative_from_prices(prices) - plotted)) > RELATIVE_MATCH_TOL:
            continue
        matches.append(
            (
                prices,
                str(rate["rate_name"]),
                float(np.max(prices) - np.min(prices)),
                bool(rate["is_default"]),
            )
        )
    if not matches:
        return None
    plan = "" if pd.isna(representative_plan) else str(representative_plan)
    named = [item for item in matches if item[1] == plan]
    pool = named or matches
    defaults = [item for item in pool if item[3]]
    pool = defaults or pool
    prices, rate_name, _, _ = max(pool, key=lambda item: (item[2], item[1]))
    return prices, rate_name


def compute_delay_cost(
    utilities: pd.DataFrame,
    paths: Paths | None = None,
    *,
    scenario: float = PROFILE_SCENARIO,
    county_matrices: tuple[pd.DataFrame, pd.DataFrame] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    profiles, delta_t_h = utility_weekday_profiles(
        paths,
        scenario=scenario,
        county_matrices=county_matrices,
    )
    heatmap = pd.read_parquet(HEATMAP_PATH)
    rates = pd.read_parquet(RATES_PATH)
    rows: list[dict] = []
    profile_rows: list[pd.DataFrame] = []
    for _, utility in utilities.iterrows():
        plotted = utility[REL_COLS].to_numpy(dtype=float)
        source = str(utility.get("profile_source") or "")
        eia_id = int(utility["eia_id"])
        prices, rate_name, basis = resolve_summer_prices(
            eia_id,
            plotted,
            source,
            rates,
            heatmap,
            utility.get("representative_plan"),
        )
        local = profiles.get(eia_id)
        min_delay = None if local is None else local["min_delay"]
        max_delay = None if local is None else local["max_delay"]
        if prices is not None and local is None:
            basis = "no_utility_weighted_profile"
        peak_hours = utility.get("research_peak_hours")
        row = {
            "scenario": float(scenario),
            "eia_id": int(utility["eia_id"]),
            "utility_name": utility["utility_name"],
            "study_state": utility.get("study_state"),
            "tariff_archetype": utility.get("tariff_archetype"),
            "tariff_archetype_label": utility.get("tariff_archetype_label"),
            "profile_source": source,
            "price_basis": basis,
            "priced_rate_name": rate_name or None,
            "research_peak_hours": "" if pd.isna(peak_hours) else str(peak_hours),
            "profile_ev_coverage": None if local is None else round(float(local["ev_coverage"]), 6),
            "profile_n_counties": None if local is None else int(local["n_counties"]),
            "profile_basis": None if local is None else str(local.get("profile_basis", "county_weighted")),
        }
        if prices is None or local is None:
            sketch = None
            sketch_hours = ""
            if basis == "adopted_profile_without_dollar_schedule" and local is not None:
                sketch = daily_cost(plotted, max_delay, delta_t_h) - daily_cost(plotted, min_delay, delta_t_h)
                sketch_hours = _high_price_hours(plotted)
            row.update(
                {
                    "price_spread_usd": None,
                    "high_price_hours": sketch_hours,
                    "price_peak_hour": None,
                    "kwh_min_delay": None if min_delay is None else round(float(min_delay.sum() * delta_t_h), 6),
                    "kwh_max_delay": None if max_delay is None else round(float(max_delay.sum() * delta_t_h), 6),
                    "cost_min_delay_usd": None,
                    "cost_max_delay_usd": None,
                    "delta_c_usd": None,
                    "incentive": "not_priced",
                    "timing_sketch_delta": None if sketch is None else round(sketch, 6),
                }
            )
        else:
            cost_min = daily_cost(prices, min_delay, delta_t_h)
            cost_max = daily_cost(prices, max_delay, delta_t_h)
            delta_c = round(cost_max - cost_min, 6)
            row.update(
                {
                    "price_spread_usd": round(float(np.max(prices) - np.min(prices)), 6),
                    "high_price_hours": _high_price_hours(prices),
                    "price_peak_hour": int(np.argmax(prices)),
                    "kwh_min_delay": round(float(min_delay.sum() * delta_t_h), 6),
                    "kwh_max_delay": round(float(max_delay.sum() * delta_t_h), 6),
                    "cost_min_delay_usd": round(cost_min, 6),
                    "cost_max_delay_usd": round(cost_max, 6),
                    "delta_c_usd": delta_c,
                    "incentive": incentive_of(delta_c),
                    "timing_sketch_delta": None,
                }
            )
        if local is not None:
            profile_rows.append(
                pd.DataFrame(
                    {
                        "scenario": float(scenario),
                        "eia_id": int(utility["eia_id"]),
                        "time_index": np.arange(len(min_delay), dtype=int),
                        "hour": np.arange(len(min_delay)) * delta_t_h,
                        "kw_min_delay": min_delay,
                        "kw_max_delay": max_delay,
                    }
                )
            )
        rows.append(row)
    frame = pd.DataFrame(rows)
    counts = substation_counts()
    if not counts.empty:
        frame = frame.merge(counts, left_on="eia_id", right_index=True, how="left")
        frame["n_substations_2050_s100"] = frame["n_substations_2050_s100"].fillna(0).astype(int)
    else:
        frame["n_substations_2050_s100"] = 0
    profile_frame = pd.concat(profile_rows, ignore_index=True) if profile_rows else pd.DataFrame()
    return frame, profile_frame


def _share(mask: pd.Series, weights: pd.Series) -> float | None:
    total = float(weights.sum())
    if total <= 0:
        return None
    return round(float(weights[mask].sum()) / total, 4)


def summarize(frame: pd.DataFrame, scenario: float | None = None) -> dict:
    priced = frame[frame["incentive"] != "not_priced"].copy()
    if priced.empty:
        raise ValueError("no utility had both a summer weekday price and a local charging profile")
    flat = priced[priced["price_spread_usd"] < MATERIAL_SPREAD_USD]
    if len(flat) and (flat["delta_c_usd"].abs() > NO_MATERIAL_DELTA_USD).any():
        worst = float(flat["delta_c_usd"].abs().max())
        raise ValueError(f"a flat schedule produced |ΔC| = {worst}, above the no-incentive band")
    varying = priced[priced["price_spread_usd"] >= MATERIAL_SPREAD_USD]
    weights = priced["n_substations_2050_s100"]
    kwh_gap = (priced["kwh_max_delay"] - priced["kwh_min_delay"]).abs()

    def counts(subset: pd.DataFrame) -> dict:
        return {key: int((subset["incentive"] == key).sum()) for key in (
            "favors_max_delay",
            "no_material_incentive",
            "does_not_favor_max_delay",
        )}

    against = priced[priced["incentive"] == "does_not_favor_max_delay"].sort_values("delta_c_usd", ascending=False)
    sketch = frame[frame["timing_sketch_delta"].notna()].copy()
    sketch_against = sketch[sketch["timing_sketch_delta"] > 0].sort_values("timing_sketch_delta", ascending=False)
    if scenario is None:
        if "scenario" in frame.columns and frame["scenario"].notna().any():
            scenario = float(frame["scenario"].iloc[0])
        else:
            scenario = PROFILE_SCENARIO
    scenario = float(scenario)
    label = f"{scenario:.2f}"
    return {
        "definition": (
            "ΔC_u = C_u,max_delay - C_u,min_delay, with C_u,s = sum_t p_u,t P_u,s,t Δt. "
            f"P_u,s is the 2050 S={label} EV-weighted weekday county profile."
        ),
        "delta_t_h": float(load_methodology()["energy"]["delta_t_h"]),
        "profile": (
            "utility-weighted weekday county profiles, unmanaged=min_delay and "
            f"managed=max_delay, 2050 S={label}"
        ),
        "profile_year": PROFILE_YEAR,
        "profile_scenario": scenario,
        "median_kwh_min_delay": round(float(priced["kwh_min_delay"].median()), 4),
        "median_kwh_max_delay": round(float(priced["kwh_max_delay"].median()), 4),
        "max_abs_kwh_gap": round(float(kwh_gap.max()), 4),
        "min_profile_ev_coverage": round(float(priced["profile_ev_coverage"].min()), 4),
        "material_price_spread_usd_per_kwh": MATERIAL_SPREAD_USD,
        "no_material_delta_usd_per_ev_weekday": NO_MATERIAL_DELTA_USD,
        "n_utilities": int(len(frame)),
        "n_priced_usd": int(len(priced)),
        "n_not_priced": int((frame["incentive"] == "not_priced").sum()),
        "not_priced_reasons": {
            key: int(value)
            for key, value in frame.loc[frame["incentive"].eq("not_priced"), "price_basis"].value_counts().items()
        },
        "incentive_counts": counts(priced),
        "flat_schedule_count": int(len(flat)),
        "flat_max_abs_delta_c_usd": round(float(flat["delta_c_usd"].abs().max()), 6) if len(flat) else None,
        "within_day_spread_count": int(len(varying)),
        "within_day_spread_incentive_counts": counts(varying),
        "median_delta_c_within_day_spread": None if varying.empty else round(float(varying["delta_c_usd"].median()), 4),
        "does_not_favor_max_delay": [
            {
                "utility_name": row["utility_name"],
                "tariff_archetype": row["tariff_archetype"],
                "delta_c_usd": round(float(row["delta_c_usd"]), 4),
                "price_spread_usd": round(float(row["price_spread_usd"]), 4),
                "high_price_hours": row["high_price_hours"],
            }
            for _, row in against.iterrows()
        ],
        "timing_sketch_count": int(len(sketch)),
        "timing_sketch_negative": int((sketch["timing_sketch_delta"] < 0).sum()) if len(sketch) else 0,
        "timing_sketch_against_max_delay": [
            {
                "utility_name": row["utility_name"],
                "high_price_hours": row["high_price_hours"],
                "research_peak_hours": row["research_peak_hours"],
                "timing_sketch_delta": round(float(row["timing_sketch_delta"]), 4),
            }
            for _, row in sketch_against.iterrows()
        ],
        "share_substations_priced": _share(frame["incentive"].ne("not_priced"), frame["n_substations_2050_s100"]),
        "share_priced_substations_favoring_max_delay": _share(priced["incentive"].eq("favors_max_delay"), weights),
        "share_priced_substations_no_material_incentive": _share(priced["incentive"].eq("no_material_incentive"), weights),
        "share_priced_substations_not_favoring_max_delay": _share(
            priced["incentive"].eq("does_not_favor_max_delay"),
            weights,
        ),
        "by_archetype": _by_archetype(priced),
    }


def _by_archetype(priced: pd.DataFrame) -> list[dict]:
    rows = []
    for archetype, group in priced.groupby("tariff_archetype", dropna=False):
        rows.append(
            {
                "tariff_archetype": None if pd.isna(archetype) else str(archetype),
                "tariff_archetype_label": None if group["tariff_archetype_label"].isna().all() else str(group["tariff_archetype_label"].iloc[0]),
                "n": int(len(group)),
                "n_favors_max_delay": int(group["incentive"].eq("favors_max_delay").sum()),
                "n_no_material_incentive": int(group["incentive"].eq("no_material_incentive").sum()),
                "n_does_not_favor_max_delay": int(group["incentive"].eq("does_not_favor_max_delay").sum()),
                "median_delta_c_usd": round(float(group["delta_c_usd"].median()), 4),
            }
        )
    return rows
