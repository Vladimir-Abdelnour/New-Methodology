"""Winter (and monthly) weekday $/kWh from the same USURDB rates used in summer.

The published delay-cost table stores only the widest-spread summer month.
USURDB `energyWeekdaySched` is monthly. This module reopens the local snapshot,
matches each summer-priced utility to that rate, and prices the same weekday
`min_delay` / `max_delay` profiles on the winter month (Dec–Mar, preferring
January). Monthly vectors support a weekday-year total that uses winter TOU
instead of repeating summer.

Charging shapes stay the existing 2050 weekday county blends. Weekend prices
are recorded when USURDB has them but are not required for the weekday-year sum.
"""

from __future__ import annotations

import gzip
import json
from calendar import monthrange
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from evload.extensions.tariffs.collect_level2 import (
    RAW_PATH,
    SUMMER_MONTHS,
    eia_id,
    is_current,
    period_tier_prices,
    pick_summer_prices,
    weekday_prices,
)
from evload.extensions.tariffs.delay_cost import (
    HEATMAP_PATH,
    PROFILE_SCENARIO,
    RATES_PATH,
    REL_COLS,
    TABLES,
    daily_cost,
    incentive_of,
    resolve_summer_prices,
)
from evload.extensions.tariffs.overrides import USURDB_PRICE_EIA_ALIAS
from evload.paths import Paths, load_methodology

PROFILE_PATH = TABLES / "local_delay_cost_profiles.parquet"

WINTER_MONTHS = (11, 0, 1, 2)  # December–March (0-based)
WINTER_PREFER = 0  # January
SHOULDER_MONTHS = (3, 4, 9, 10)
PRICE_MATCH_TOL = 1e-3


def pick_season_prices(
    record: dict,
    period_prices: list[float | None],
    months: tuple[int, ...],
    prefer_month: int,
) -> tuple[int | None, list[float] | None]:
    profiles: dict[int, list[float]] = {}
    for month in months:
        prices = weekday_prices(record, month, period_prices)
        if prices:
            profiles[month] = prices
    if not profiles:
        return None, None

    def sort_key(month: int) -> tuple[float, int]:
        prices = profiles[month]
        prefer = 1 if month == prefer_month else 0
        return (max(prices) - min(prices), prefer)

    month = max(profiles, key=sort_key)
    return month, profiles[month]


def month_weekdays(year: int, month: int) -> int:
    """Monday–Friday count in a calendar month (1-based month)."""
    _, n_days = monthrange(int(year), int(month))
    return sum(date(int(year), int(month), day).weekday() < 5 for day in range(1, n_days + 1))


def season_weekdays(year: int, months_1based: tuple[int, ...]) -> int:
    return sum(month_weekdays(year, month) for month in months_1based)


def _load_usurdb(path: Path | None = None) -> list[dict]:
    raw = path or RAW_PATH
    if not raw.exists():
        raise FileNotFoundError(f"USURDB snapshot missing: {raw}")
    with gzip.open(raw, "rt") as handle:
        payload = json.load(handle)
    if not isinstance(payload, list):
        raise ValueError("USURDB snapshot is not a list of rates")
    return payload


def _index_residential_rates(records: list[dict], eia_ids: set[int]) -> dict[int, list[dict]]:
    by_eia: dict[int, list[dict]] = {identifier: [] for identifier in eia_ids}
    for record in records:
        identifier = eia_id(record)
        if identifier not in by_eia:
            continue
        if record.get("sector") != "Residential":
            continue
        if not is_current(record):
            continue
        by_eia[identifier].append(record)
    return by_eia


def _rate_month_matrix(record: dict) -> dict[int, np.ndarray]:
    period_prices, _, _ = period_tier_prices(record)
    out: dict[int, np.ndarray] = {}
    for month in range(12):
        prices = weekday_prices(record, month, period_prices)
        if prices is not None:
            out[month] = np.asarray(prices, dtype=float)
    return out


def _matches_summer(record: dict, target: np.ndarray) -> bool:
    period_prices, _, _ = period_tier_prices(record)
    _, summer = pick_summer_prices(record, period_prices)
    if summer is None:
        return False
    vec = np.asarray(summer, dtype=float)
    if not np.isfinite(vec).all() or not np.isfinite(target).all():
        return False
    return bool(np.max(np.abs(vec - target)) <= PRICE_MATCH_TOL)


def _lookup_ids(eia: int) -> list[int]:
    ids = [int(eia)]
    alias = USURDB_PRICE_EIA_ALIAS.get(int(eia))
    if alias is not None and int(alias) not in ids:
        ids.append(int(alias))
    return ids


def _non_summer_signature(record: dict) -> tuple:
    monthly = _rate_month_matrix(record)
    return tuple(
        tuple(np.round(monthly[month], 4)) if month in monthly else None
        for month in range(12)
        if month not in SUMMER_MONTHS
    )


def _choose_record(
    eia: int,
    target_summer: np.ndarray | None,
    rate_name: object,
    by_eia: dict[int, list[dict]],
) -> tuple[dict | None, str, int, int]:
    """USURDB record whose summer weekday vector equals the published summer prices.

    Every month then comes from that one tariff. Returns the record, match basis,
    number of summer-matching records, and how many distinct non-summer schedules
    those records carry (>1 means the winter side is ambiguous).
    """
    candidates: list[dict] = []
    for lookup_id in _lookup_ids(eia):
        candidates.extend(by_eia.get(lookup_id, []))
    if not candidates:
        return None, "no_usurdb_residential", 0, 0
    if target_summer is None or not np.isfinite(target_summer).all():
        return None, "no_published_summer_prices", 0, 0
    matched = [record for record in candidates if _matches_summer(record, target_summer)]
    if not matched:
        return None, "no_record_matching_summer_prices", 0, 0
    n_distinct = len({_non_summer_signature(record) for record in matched})
    name = "" if rate_name is None or pd.isna(rate_name) else str(rate_name)

    def rank(record: dict) -> tuple:
        return (
            1 if name and str(record.get("rateName") or "") == name else 0,
            1 if record.get("is_default") else 0,
            str(record.get("effectiveDate") or ""),
            str(record.get("_id") or ""),
        )

    chosen = max(matched, key=rank)
    basis = "usurdb_same_rate_as_summer"
    if n_distinct > 1:
        basis = "usurdb_same_rate_as_summer_ambiguous_winter"
    return chosen, basis, len(matched), n_distinct


def extract_winter_prices(
    utilities: pd.DataFrame,
    summer_costs: pd.DataFrame,
    *,
    usurdb_path: Path | None = None,
) -> pd.DataFrame:
    """One row per study utility: winter weekday prices and match metadata."""
    heatmap = pd.read_parquet(HEATMAP_PATH)
    rates = pd.read_parquet(RATES_PATH)
    priced = set(summer_costs.loc[summer_costs["incentive"] != "not_priced", "eia_id"].astype(int))
    eia_ids = set(utilities["eia_id"].astype(int))
    for eia in list(eia_ids):
        eia_ids.update(_lookup_ids(int(eia)))
    records = _load_usurdb(usurdb_path)
    by_eia = _index_residential_rates(records, eia_ids)

    rows = []
    for _, utility in utilities.iterrows():
        eia = int(utility["eia_id"])
        target = None
        rate_name = None
        if eia in priced:
            target, rate_name, _ = resolve_summer_prices(
                eia,
                utility[REL_COLS].to_numpy(dtype=float),
                str(utility.get("profile_source") or ""),
                rates,
                heatmap,
                utility.get("representative_plan"),
            )
        record, match_basis, n_matches, n_distinct = _choose_record(eia, target, rate_name, by_eia)
        row = {
            "eia_id": eia,
            "utility_name": utility.get("utility_name"),
            "winter_match_basis": match_basis,
            "winter_rate_name": None if record is None else str(record.get("rateName") or ""),
            "winter_rate_id": None if record is None else str(record.get("_id") or ""),
            "n_summer_matching_records": n_matches,
            "n_distinct_nonsummer_schedules": n_distinct,
            "winter_month": None,
            "winter_spread_usd": None,
        }
        if record is None:
            rows.append(row)
            continue
        period_prices, _, _ = period_tier_prices(record)
        winter_month, winter = pick_season_prices(record, period_prices, WINTER_MONTHS, WINTER_PREFER)
        monthly = _rate_month_matrix(record)
        if winter is None and monthly:
            winter_month = min(monthly)
            winter = monthly[winter_month].tolist()
        if winter is not None:
            winter_arr = np.asarray(winter, dtype=float)
            row["winter_month"] = {11: "December", 0: "January", 1: "February", 2: "March"}.get(
                winter_month, str(winter_month)
            )
            row["winter_spread_usd"] = round(float(np.max(winter_arr) - np.min(winter_arr)), 6)
            for hour, price in enumerate(winter_arr):
                row[f"winter_h{hour:02d}"] = round(float(price), 6)
        for month, prices in monthly.items():
            for hour, price in enumerate(prices):
                row[f"m{month:02d}_h{hour:02d}"] = round(float(price), 6)
        rows.append(row)
    return pd.DataFrame(rows)


def _stored_profiles() -> tuple[dict[int, dict[str, np.ndarray]], float]:
    """National weekday kW/EV profiles already used in the published summer ΔC."""
    if not PROFILE_PATH.exists():
        raise FileNotFoundError(
            f"stored utility profiles missing: {PROFILE_PATH}. "
            "Run scripts/run_tariffs_delay_cost.py on the national allocation first."
        )
    frame = pd.read_parquet(PROFILE_PATH)
    delta_t_h = float(load_methodology()["energy"]["delta_t_h"])
    profiles: dict[int, dict[str, np.ndarray]] = {}
    for eia_id, group in frame.groupby("eia_id"):
        ordered = group.sort_values("time_index")
        profiles[int(eia_id)] = {
            "min_delay": ordered["kw_min_delay"].to_numpy(dtype=float),
            "max_delay": ordered["kw_max_delay"].to_numpy(dtype=float),
        }
    return profiles, delta_t_h


def compute_winter_delay_cost(
    utilities: pd.DataFrame,
    summer_costs: pd.DataFrame,
    *,
    scenario: float = PROFILE_SCENARIO,
    paths: Paths | None = None,
) -> pd.DataFrame:
    """ΔC on winter weekday prices; same 2050 weekday charging profiles as summer."""
    del paths
    winter_prices = extract_winter_prices(utilities, summer_costs)
    profiles, delta_t_h = _stored_profiles()
    winter_cols = [f"winter_h{hour:02d}" for hour in range(24)]
    rows = []
    for _, row in winter_prices.iterrows():
        eia = int(row["eia_id"])
        local = profiles.get(eia)
        summer = summer_costs[summer_costs["eia_id"] == eia]
        summer_priced = not summer.empty and summer.iloc[0]["incentive"] != "not_priced"
        prices = row[winter_cols].to_numpy(dtype=float) if all(col in row.index for col in winter_cols) else None
        if prices is not None and (not np.isfinite(prices).all() or pd.isna(row.get("winter_spread_usd"))):
            prices = None
        out = {
            "scenario": float(scenario),
            "eia_id": eia,
            "utility_name": row.get("utility_name"),
            "winter_match_basis": row.get("winter_match_basis"),
            "winter_rate_name": row.get("winter_rate_name"),
            "winter_rate_id": row.get("winter_rate_id"),
            "n_summer_matching_records": row.get("n_summer_matching_records"),
            "n_distinct_nonsummer_schedules": row.get("n_distinct_nonsummer_schedules"),
            "winter_month": row.get("winter_month"),
            "winter_spread_usd": None if pd.isna(row.get("winter_spread_usd")) else float(row["winter_spread_usd"]),
            "summer_priced": bool(summer_priced),
        }
        if prices is None or local is None:
            out.update(
                {
                    "cost_min_delay_winter_usd": None,
                    "cost_max_delay_winter_usd": None,
                    "delta_c_winter_usd": None,
                    "savings_per_ev_winter_usd": None,
                    "incentive_winter": "not_priced",
                }
            )
        else:
            cost_min = daily_cost(prices, local["min_delay"], delta_t_h)
            cost_max = daily_cost(prices, local["max_delay"], delta_t_h)
            delta_c = round(cost_max - cost_min, 6)
            out.update(
                {
                    "cost_min_delay_winter_usd": round(cost_min, 6),
                    "cost_max_delay_winter_usd": round(cost_max, 6),
                    "delta_c_winter_usd": delta_c,
                    "savings_per_ev_winter_usd": round(-delta_c, 6),
                    "incentive_winter": incentive_of(delta_c),
                }
            )
        # Monthly weekday savings when the 12-month matrix exists.
        monthly_savings = {}
        if local is not None:
            for month in range(12):
                cols = [f"m{month:02d}_h{hour:02d}" for hour in range(24)]
                if not all(col in row.index for col in cols):
                    continue
                month_prices = row[cols].to_numpy(dtype=float)
                if not np.isfinite(month_prices).all():
                    continue
                sav = daily_cost(month_prices, local["min_delay"], delta_t_h) - daily_cost(
                    month_prices, local["max_delay"], delta_t_h
                )
                monthly_savings[month] = sav
                out[f"savings_per_ev_m{month:02d}"] = round(float(sav), 6)
        out["n_months_priced"] = len(monthly_savings)
        rows.append(out)
    return pd.DataFrame(rows)


def weekday_year_savings_per_ev(winter_costs: pd.DataFrame, year: int) -> pd.Series:
    """Sum of (month weekdays × monthly $/EV) for a calendar year."""
    totals = []
    for _, row in winter_costs.iterrows():
        total = 0.0
        months = 0
        for month in range(12):
            col = f"savings_per_ev_m{month:02d}"
            if col not in row.index or pd.isna(row[col]):
                continue
            total += float(row[col]) * month_weekdays(year, month + 1)
            months += 1
        totals.append(total if months else np.nan)
    return pd.Series(totals, index=winter_costs.index, dtype=float)
