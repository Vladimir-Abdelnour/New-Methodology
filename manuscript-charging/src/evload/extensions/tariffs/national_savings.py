"""Aggregate summer-weekday EV charging-cost savings from existing delay-cost tables.

Per-EV costs come from the published local-delay-cost inner product (2050 weekday
county mix at each adoption S). EV counts come from the national substation
energy table joined to Voronoi SERVICE identifiers. Missing tariffs are omitted,
not treated as zero-price schedules.

    savings_per_ev_u = C_u,min_delay - C_u,max_delay = -ΔC_u
    modeled_savings = χ * sum_{u in priced} N_{u,y,S} * savings_per_ev_u

Nationwide totals apply the EV-weighted mean among priced utilities to the
uncovered modeled fleet. That step is an assumption, not a tariff for every
U.S. utility. Winter and weekend prices are not used here, so every total is
one summer weekday — not an annual figure.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from evload.extensions.tariffs.delay_cost import (
    MATERIAL_SPREAD_USD,
    TABLES,
)
from evload.extensions.utility_type.compute import load_national_service_map
from evload.paths import Paths, load_methodology

SAVINGS_YEARS = (2030, 2040, 2050)
UNCOVERED_SENSITIVITY = (0.0, 0.5, 1.5)
PRIMARY_YEAR = 2050
PRIMARY_SCENARIO = 1.0


def summer_weekdays(year: int) -> int:
    """Count Monday–Friday dates from 1 June through 30 September."""
    day = date(int(year), 6, 1)
    end = date(int(year), 9, 30)
    count = 0
    while day <= end:
        if day.weekday() < 5:
            count += 1
        day += timedelta(days=1)
    return count


def smart_fractions() -> list[float]:
    return [float(value) for value in load_methodology()["smart_participation"]]


def adoption_scenarios() -> list[float]:
    return [float(value) for value in load_methodology()["scenarios"]]


def load_delay_costs(paths: Paths | None = None) -> pd.DataFrame:
    tariffs = (paths or Paths()).analysis_tariffs / "tables"
    scenario_path = tariffs / "tariff_cost_by_adoption_scenario.parquet"
    if scenario_path.exists():
        frame = pd.read_parquet(scenario_path)
    else:
        frame = pd.read_parquet(TABLES / "local_delay_cost.parquet")
        if "scenario" not in frame.columns:
            frame = frame.copy()
            frame["scenario"] = PRIMARY_SCENARIO
    frame = frame.copy()
    frame["eia_id"] = pd.to_numeric(frame["eia_id"], errors="coerce")
    frame["scenario"] = frame["scenario"].astype(float)
    frame = frame[frame["eia_id"].notna()]
    frame["eia_id"] = frame["eia_id"].astype(int)
    frame["priced"] = frame["incentive"].ne("not_priced")
    frame["time_varying"] = frame["priced"] & (frame["price_spread_usd"] >= MATERIAL_SPREAD_USD)
    sav = pd.to_numeric(frame["cost_min_delay_usd"], errors="coerce") - pd.to_numeric(
        frame["cost_max_delay_usd"], errors="coerce"
    )
    frame["savings_per_ev_usd"] = sav
    return frame


def load_ev_by_utility(
    paths: Paths | None = None,
    years: tuple[int, ...] = SAVINGS_YEARS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Utility and national EV counts from unique Voronoi polygons (no STATE double-count)."""
    p = paths or Paths()
    energy_path = p.analysis_tables / "substation_energy_metrics.parquet"
    if not energy_path.exists():
        raise FileNotFoundError(
            f"national EV table missing: {energy_path}. "
            "Run scripts/make_journal_revision.py (or restore analysis/tables/substation_energy_metrics.parquet)."
        )
    energy = pd.read_parquet(
        energy_path,
        columns=["Voronoi_ID", "scenario", "year", "smart_pct", "EV_count"],
    )
    energy = energy[np.isclose(energy["smart_pct"].astype(float), 0.0) & energy["year"].isin(years)]
    service = load_national_service_map(p)
    service = service.drop_duplicates("Voronoi_ID")
    service["eia_id"] = pd.to_numeric(service["SERVICE"], errors="coerce")
    merged = energy.merge(service[["Voronoi_ID", "eia_id"]], on="Voronoi_ID", how="left")
    if merged["eia_id"].isna().any():
        raise ValueError("some Voronoi polygons have no SERVICE identifier")
    merged["eia_id"] = merged["eia_id"].astype(int)
    merged["scenario"] = merged["scenario"].astype(float)
    utility = (
        merged.groupby(["year", "scenario", "eia_id"], as_index=False)["EV_count"]
        .sum()
        .rename(columns={"EV_count": "n_ev"})
    )
    national = merged.groupby(["year", "scenario"], as_index=False).agg(
        n_ev_national=("EV_count", "sum"),
        n_substations=("Voronoi_ID", "nunique"),
    )
    utility_sum = utility.groupby(["year", "scenario"], as_index=False)["n_ev"].sum()
    check = national.merge(utility_sum, on=["year", "scenario"], how="left")
    gap = (check["n_ev_national"] - check["n_ev"]).abs()
    if (gap > 1e-3).any():
        raise ValueError("utility EV totals do not match the national Voronoi sum")
    return utility, national


def utility_savings_table(
    costs: pd.DataFrame,
    ev_by_utility: pd.DataFrame,
    fractions: list[float] | None = None,
) -> pd.DataFrame:
    """One row per year × S × χ × study utility."""
    if fractions is None:
        fractions = smart_fractions()
    years = sorted(int(y) for y in ev_by_utility["year"].dropna().unique())
    scenarios = sorted(float(s) for s in costs["scenario"].dropna().unique())
    utilities = costs.drop_duplicates("eia_id")[["eia_id", "utility_name", "study_state"]].copy()
    index = pd.MultiIndex.from_product(
        [years, scenarios, utilities["eia_id"].tolist()],
        names=["year", "scenario", "eia_id"],
    ).to_frame(index=False)
    index = index.merge(utilities, on="eia_id", how="left")
    cost_cols = [
        "eia_id",
        "scenario",
        "tariff_archetype",
        "tariff_archetype_label",
        "price_basis",
        "incentive",
        "priced",
        "time_varying",
        "price_spread_usd",
        "cost_min_delay_usd",
        "cost_max_delay_usd",
        "delta_c_usd",
        "savings_per_ev_usd",
    ]
    base = index.merge(costs[cost_cols], on=["eia_id", "scenario"], how="left")
    base = base.merge(ev_by_utility, on=["year", "scenario", "eia_id"], how="left")
    base["n_ev"] = base["n_ev"].fillna(0.0)
    base["priced"] = base["priced"].fillna(False).astype(bool)
    base["time_varying"] = base["time_varying"].fillna(False).astype(bool)
    rows = []
    for chi in fractions:
        chunk = base.copy()
        chunk["chi"] = float(chi)
        chunk["savings_weekday_usd"] = np.where(
            chunk["priced"] & chunk["savings_per_ev_usd"].notna(),
            chunk["n_ev"] * float(chi) * chunk["savings_per_ev_usd"],
            np.nan,
        )
        rows.append(chunk)
    out = pd.concat(rows, ignore_index=True)
    out["n_summer_weekdays"] = [summer_weekdays(int(y)) for y in out["year"]]
    out["savings_summer_usd"] = out["savings_weekday_usd"] * out["n_summer_weekdays"]
    return out.sort_values(["year", "scenario", "chi", "eia_id"]).reset_index(drop=True)


def _weighted_mean(values: pd.Series, weights: pd.Series) -> float | None:
    w = pd.to_numeric(weights, errors="coerce")
    v = pd.to_numeric(values, errors="coerce")
    ok = v.notna() & w.notna() & (w > 0)
    if not bool(ok.any()):
        return None
    return float(np.average(v[ok], weights=w[ok]))


def aggregate_savings(utility_long: pd.DataFrame, national: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (year, scenario, chi), group in utility_long.groupby(["year", "scenario", "chi"], sort=True):
        priced = group[group["priced"]]
        varying = priced[priced["time_varying"]]
        nat = national.loc[
            (national["year"] == year) & np.isclose(national["scenario"].astype(float), float(scenario))
        ]
        n_ev_national = float(nat["n_ev_national"].iloc[0]) if len(nat) else float("nan")
        n_ev_priced = float(priced["n_ev"].sum())
        n_ev_unpriced = n_ev_national - n_ev_priced
        mean_sav = _weighted_mean(priced["savings_per_ev_usd"], priced["n_ev"])
        modeled_weekday = float(priced["savings_weekday_usd"].sum())
        n_days = summer_weekdays(int(year))
        uncovered_weekday_full = 0.0 if mean_sav is None else float(chi) * n_ev_unpriced * mean_sav
        median_dc = None if varying.empty else float(varying["delta_c_usd"].median())
        row = {
            "year": int(year),
            "scenario": float(scenario),
            "chi": float(chi),
            "n_summer_weekdays": n_days,
            "n_utilities_study": int(group["eia_id"].nunique()),
            "n_priced": int(priced["eia_id"].nunique()),
            "n_time_varying": int(varying["eia_id"].nunique()),
            "n_substations": None if nat.empty else int(nat["n_substations"].iloc[0]),
            "n_ev_national": n_ev_national,
            "n_ev_priced": n_ev_priced,
            "n_ev_unpriced": n_ev_unpriced,
            "priced_ev_share": None if n_ev_national <= 0 else n_ev_priced / n_ev_national,
            "ev_weighted_mean_savings_per_ev_usd": mean_sav,
            "median_delta_c_time_varying_usd": median_dc,
            "modeled_savings_weekday_usd": modeled_weekday,
            "modeled_savings_summer_usd": modeled_weekday * n_days,
            "nationwide_savings_weekday_usd": modeled_weekday + uncovered_weekday_full,
            "nationwide_savings_summer_usd": (modeled_weekday + uncovered_weekday_full) * n_days,
        }
        for factor in UNCOVERED_SENSITIVITY:
            extra = 0.0 if mean_sav is None else float(chi) * n_ev_unpriced * mean_sav * float(factor)
            label = f"{int(factor * 100):03d}" if factor != 0.5 else "050"
            if factor == 0.0:
                label = "000"
            elif factor == 0.5:
                label = "050"
            elif factor == 1.5:
                label = "150"
            row[f"nationwide_sens_{label}_weekday_usd"] = modeled_weekday + extra
            row[f"nationwide_sens_{label}_summer_usd"] = (modeled_weekday + extra) * n_days
        rows.append(row)
    return pd.DataFrame(rows)


def manuscript_table_2050_s100(summary: pd.DataFrame) -> pd.DataFrame:
    slice_ = summary[
        (summary["year"] == PRIMARY_YEAR) & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
    ].sort_values("chi")
    rows = []
    for _, row in slice_.iterrows():
        rows.append(
            {
                "managed_fraction": float(row["chi"]),
                "modeled_million_usd_per_summer_weekday": round(
                    float(row["modeled_savings_weekday_usd"]) / 1e6, 2
                ),
                "nationwide_million_usd_per_summer_weekday": round(
                    float(row["nationwide_savings_weekday_usd"]) / 1e6, 2
                ),
                "n_priced_utilities": int(row["n_priced"]),
                "n_ev_priced_million": round(float(row["n_ev_priced"]) / 1e6, 2),
                "n_ev_national_million": round(float(row["n_ev_national"]) / 1e6, 2),
                "priced_ev_share": round(float(row["priced_ev_share"]), 4),
            }
        )
    return pd.DataFrame(rows)


def scenario_comparison_table(summary: pd.DataFrame, chi: float = 1.0) -> pd.DataFrame:
    """Nationwide summer-weekday savings ($M) at one χ, by year and S."""
    slice_ = summary[np.isclose(summary["chi"].astype(float), float(chi))].copy()
    slice_["nationwide_million_usd"] = (slice_["nationwide_savings_weekday_usd"] / 1e6).round(2)
    wide = slice_.pivot_table(
        index="year",
        columns="scenario",
        values="nationwide_million_usd",
        aggfunc="first",
    ).sort_index()
    wide = wide.reset_index()
    wide.columns = [
        "year" if col == "year" else f"nationwide_million_usd_S{int(round(float(col) * 100)):03d}"
        for col in wide.columns
    ]
    return wide


def validate(
    costs: pd.DataFrame,
    utility_long: pd.DataFrame,
    summary: pd.DataFrame,
    national: pd.DataFrame,
) -> dict:
    """Reconcile counts, χ=0, missing tariffs, and the published S=1.00 ΔC median."""
    issues: list[str] = []
    s100_costs = costs[np.isclose(costs["scenario"].astype(float), PRIMARY_SCENARIO)]
    n_study = int(s100_costs["eia_id"].nunique())
    n_priced = int(s100_costs["priced"].sum())
    n_varying = int(s100_costs["time_varying"].sum())
    varying = s100_costs[s100_costs["time_varying"]]
    median_dc = None if varying.empty else round(float(varying["delta_c_usd"].median()), 4)
    if n_study != 215:
        issues.append(f"study utilities {n_study} != 215")
    if n_priced != 185:
        issues.append(f"priced utilities {n_priced} != 185")
    if n_varying != 95:
        issues.append(f"time-varying utilities {n_varying} != 95")
    if median_dc != -0.1677:
        issues.append(f"median ΔC time-varying {median_dc} != -0.1677")

    chi0 = summary[np.isclose(summary["chi"].astype(float), 0.0)]
    if not np.allclose(chi0["modeled_savings_weekday_usd"].to_numpy(dtype=float), 0.0, atol=1e-8):
        issues.append("χ=0 modeled savings are not zero")
    if not np.allclose(chi0["nationwide_savings_weekday_usd"].to_numpy(dtype=float), 0.0, atol=1e-8):
        issues.append("χ=0 nationwide savings are not zero")

    unpriced = utility_long[~utility_long["priced"]]
    if unpriced["savings_weekday_usd"].notna().any():
        issues.append("unpriced utilities were assigned a dollar savings (missing tariff treated as a price)")

    primary = utility_long[
        (utility_long["year"] == PRIMARY_YEAR)
        & np.isclose(utility_long["scenario"].astype(float), PRIMARY_SCENARIO)
        & np.isclose(utility_long["chi"].astype(float), 1.0)
        & utility_long["priced"]
    ]
    against = primary[primary["incentive"] == "does_not_favor_max_delay"]
    against_sum = float(against["savings_weekday_usd"].sum()) if len(against) else 0.0
    if against_sum > 0:
        issues.append("utilities that price against max_delay added to aggregate savings")

    nat_n = int(national.loc[national["year"] == PRIMARY_YEAR, "n_substations"].iloc[0])
    if nat_n != 37130:
        issues.append(f"national substations {nat_n} != 37130")

    means = (
        summary[(summary["year"] == PRIMARY_YEAR) & np.isclose(summary["chi"].astype(float), 1.0)]
        .sort_values("scenario")["ev_weighted_mean_savings_per_ev_usd"]
        .to_numpy(dtype=float)
    )
    s_varies = bool(np.nanmax(means) - np.nanmin(means) > 1e-6) if len(means) > 1 else False

    primary_sum = summary[
        (summary["year"] == PRIMARY_YEAR)
        & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
        & np.isclose(summary["chi"].astype(float), 1.0)
    ].iloc[0]
    naive_median = 0.1677 * float(primary_sum["n_ev_national"])
    used_median_shortcut = abs(float(primary_sum["modeled_savings_weekday_usd"]) - naive_median) < 1e5
    if used_median_shortcut:
        issues.append("modeled total is indistinguishable from median×national fleet")

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "n_utilities_study": n_study,
        "n_priced": n_priced,
        "n_time_varying": n_varying,
        "median_delta_c_time_varying": median_dc,
        "n_against_max_delay": int(len(against)),
        "against_max_delay_weekday_usd": round(against_sum, 2),
        "n_substations": nat_n,
        "weighted_mean_varies_across_S": s_varies,
        "priced_ev_share_2050_s100": round(float(primary_sum["priced_ev_share"]), 4),
        "ev_weighted_mean_savings_per_ev_2050_s100": round(
            float(primary_sum["ev_weighted_mean_savings_per_ev_usd"]), 6
        ),
        "modeled_weekday_million_usd_2050_s100_chi1": round(
            float(primary_sum["modeled_savings_weekday_usd"]) / 1e6, 3
        ),
        "naive_median_times_national_million_usd": round(naive_median / 1e6, 3),
    }
