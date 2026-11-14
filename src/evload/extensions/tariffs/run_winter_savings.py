"""Optional weekday-year savings experiment (monthly USURDB TOU). Not the §3.3 table."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from evload.extensions.tariffs.delay_cost import PROFILE_SCENARIO, TABLES
from evload.extensions.tariffs.national_savings import (
    PRIMARY_YEAR,
    UNCOVERED_SENSITIVITY,
    load_ev_by_utility,
    smart_fractions,
)
from evload.extensions.tariffs.winter_prices import (
    compute_winter_delay_cost,
    month_weekdays,
)
from evload.paths import Paths

FINDINGS = Paths().analysis_tariffs / "findings"
# Not the Section 3.3 table. Summer-weekday totals live in
# consumer_savings_2050_S100_table (from run_national_savings.py).
WEEKDAY_YEAR_TABLE = "consumer_savings_weekday_year_2050_S100_table"


def _weighted_mean(values: pd.Series, weights: pd.Series) -> float | None:
    v = pd.to_numeric(values, errors="coerce")
    w = pd.to_numeric(weights, errors="coerce")
    ok = v.notna() & w.notna() & (w > 0)
    if not bool(ok.any()):
        return None
    return float(np.average(v[ok], weights=w[ok]))


def _scale(modeled: float, n_priced: float, n_national: float, mean_per_ev: float | None, chi: float, factor: float) -> float:
    uncovered = max(n_national - n_priced, 0.0)
    extra = 0.0 if mean_per_ev is None else chi * uncovered * mean_per_ev * factor
    return modeled + extra


def _season_sum(frame: pd.DataFrame, months0: tuple[int, ...], year: int) -> pd.Series:
    total = pd.Series(0.0, index=frame.index)
    for month in months0:
        total = total + frame[f"savings_per_ev_m{month:02d}"].astype(float) * month_weekdays(year, month + 1)
    return total


def main() -> None:
    paths = Paths()
    utilities = pd.read_parquet(TABLES / "consolidated_utility_tariffs.parquet")
    summer = pd.read_parquet(TABLES / "local_delay_cost.parquet")
    if "scenario" not in summer.columns:
        summer = summer.copy()
        summer["scenario"] = PROFILE_SCENARIO
    summer = summer[np.isclose(summer["scenario"].astype(float), PROFILE_SCENARIO)]
    monthly = compute_winter_delay_cost(utilities, summer, scenario=PROFILE_SCENARIO, paths=paths)

    ev_by_utility, national = load_ev_by_utility(years=(PRIMARY_YEAR,))
    ev = ev_by_utility[
        (ev_by_utility["year"] == PRIMARY_YEAR)
        & np.isclose(ev_by_utility["scenario"].astype(float), PROFILE_SCENARIO)
    ][["eia_id", "n_ev"]]
    nat = float(
        national.loc[
            (national["year"] == PRIMARY_YEAR)
            & np.isclose(national["scenario"].astype(float), PROFILE_SCENARIO),
            "n_ev_national",
        ].iloc[0]
    )

    summer_priced = summer[summer["incentive"] != "not_priced"]
    monthly = monthly.merge(ev, on="eia_id", how="left")
    monthly["n_ev"] = monthly["n_ev"].fillna(0.0)
    full = monthly[monthly["summer_priced"] & (monthly["n_months_priced"] == 12)].copy()

    n_year_days = sum(month_weekdays(PRIMARY_YEAR, month + 1) for month in range(12))
    full["weekday_year_per_ev_usd"] = _season_sum(full, tuple(range(12)), PRIMARY_YEAR)

    n_ev_full = float(full["n_ev"].sum())
    mean_year = _weighted_mean(full["weekday_year_per_ev_usd"], full["n_ev"])

    rows = []
    for chi in smart_fractions():
        modeled = float((full["n_ev"] * chi * full["weekday_year_per_ev_usd"]).sum())
        nation = _scale(modeled, n_ev_full, nat, mean_year, chi, 1.0)
        row = {
            "managed_fraction": float(chi),
            "priced_billion_usd": round(modeled / 1e9, 3),
            "nationwide_billion_usd": round(nation / 1e9, 3),
        }
        for factor, label in zip(UNCOVERED_SENSITIVITY, ("000", "050", "150")):
            row[f"nationwide_sens_{label}_billion_usd"] = round(
                _scale(modeled, n_ev_full, nat, mean_year, chi, factor) / 1e9, 3
            )
        rows.append(row)
    table = pd.DataFrame(rows)

    chi1 = table[np.isclose(table["managed_fraction"], 1.0)].iloc[0]
    headline = float(chi1["nationwide_billion_usd"])

    TABLES.mkdir(parents=True, exist_ok=True)
    monthly.to_parquet(TABLES / "winter_delay_cost.parquet", index=False)
    monthly.to_csv(TABLES / "winter_delay_cost.csv", index=False)
    table.to_csv(TABLES / f"{WEEKDAY_YEAR_TABLE}.csv", index=False)
    table.to_parquet(TABLES / f"{WEEKDAY_YEAR_TABLE}.parquet", index=False)

    paragraph = (
        f"At full managed-charging participation ($\\chi=1$) in 2050 under the $S=1.00$ adoption scenario, "
        f"weekday consumer charging-cost savings total about **${headline:.1f} billion per year** nationwide "
        f"(${chi1['priced_billion_usd']:.1f} billion on the 185 priced utilities). "
        f"Each calendar month uses that utility's USURDB residential weekday energy schedule on the same "
        f"2050 unmanaged and managed charging profiles; weekends are omitted. "
        f"The nationwide total applies the EV-weighted mean savings of the priced fleet to modeled EVs "
        f"outside those utilities (~{100 * (1 - n_ev_full / nat):.0f}% of vehicles)—an illustrative "
        f"extrapolation, not a forecast of enrollment or behavior."
    )

    lines = [
        "# Nationwide consumer charging-cost savings (2050, $S=1.00$)",
        "",
        "## Headline",
        "",
        f"**${headline:.1f} billion per year** (weekdays only, $\\chi=1$, nationwide).",
        "",
        "## Table",
        "",
        "Weekday-year savings = sum over 12 months of (weekdays in month × savings per EV-weekday that month), "
        "times modeled EV count × $\\chi$. Priced column sums only utilities with tariffs; nationwide adds "
        "the priced EV-weighted mean to the uncovered modeled fleet.",
        "",
        "| Managed fraction | Priced utilities ($B/year) | Nationwide ($B/year) |",
        "|---:|---:|---:|",
    ]
    for _, row in table.iterrows():
        pct = int(round(row["managed_fraction"] * 100))
        lines.append(
            f"| {pct}% | {row['priced_billion_usd']:.2f} | {row['nationwide_billion_usd']:.2f} |"
        )
    lines.extend(
        [
            "",
            f"- Priced utilities: **{len(full)}**; EVs in sum: **{n_ev_full/1e6:.1f} M** of **{nat/1e6:.1f} M** national",
            f"- Weekdays in 2050: **{n_year_days}** (not 365; weekends excluded)",
            "",
            "## Paragraph (manuscript / advisor)",
            "",
            paragraph,
            "",
            "This weekday-year experiment is **not** the §3.3 number. "
            "Summer-weekday totals: `consumer_savings_2050_S100_table.csv` "
            "(from `run_tariffs_national_savings.py`).",
            "",
        ]
    )
    FINDINGS.mkdir(parents=True, exist_ok=True)
    (FINDINGS / "consumer_savings_weekday_year.md").write_text("\n".join(lines) + "\n")
    (TABLES / "consumer_savings_weekday_year_summary.json").write_text(
        json.dumps(
            {
                "metric": "weekday_year_usd",
                "year": PRIMARY_YEAR,
                "scenario": PROFILE_SCENARIO,
                "headline_nationwide_billion_usd_chi1": headline,
                "headline_priced_billion_usd_chi1": float(chi1["priced_billion_usd"]),
                "n_utilities": int(len(full)),
                "n_ev_priced": n_ev_full,
                "n_ev_national": nat,
                "n_weekdays_2050": n_year_days,
                "table": table.to_dict(orient="records"),
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps({"headline_billion_usd": headline, "table": table.to_dict(orient="records")}, indent=2))


if __name__ == "__main__":
    main()
