"""Write nationwide summer-weekday consumer-savings tables and Section 3.3 paragraph."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.extensions.tariffs.delay_cost import TABLES
from evload.extensions.tariffs.national_savings import (
    PRIMARY_SCENARIO,
    PRIMARY_YEAR,
    aggregate_savings,
    load_delay_costs,
    load_ev_by_utility,
    manuscript_table_2050_s100,
    scenario_comparison_table,
    utility_savings_table,
    validate,
)
from evload.figures.style import CHARGING_COLOR
from evload.paths import Paths

FINDINGS = Paths().analysis_tariffs / "findings"
FIG_DIR = Paths().analysis_tariffs / "figures" / "local_delay_cost"
DPI = 300
INK = "#222222"


def _save_table(frame: pd.DataFrame, stem: str) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    frame.to_csv(TABLES / f"{stem}.csv", index=False)
    frame.to_parquet(TABLES / f"{stem}.parquet", index=False)


def _plot_2050_s100(summary: pd.DataFrame) -> None:
    slice_ = summary[
        (summary["year"] == PRIMARY_YEAR) & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
    ].sort_values("chi")
    chi = slice_["chi"].to_numpy(dtype=float)
    modeled = slice_["modeled_savings_weekday_usd"].to_numpy(dtype=float) / 1e6
    nation = slice_["nationwide_savings_weekday_usd"].to_numpy(dtype=float) / 1e6
    x = np.arange(len(chi))
    width = 0.36
    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    ax.bar(
        x - width / 2,
        modeled,
        width,
        color=CHARGING_COLOR[0.0],
        label="185 priced utilities",
        edgecolor="white",
        linewidth=0.4,
    )
    ax.bar(
        x + width / 2,
        nation,
        width,
        color=CHARGING_COLOR[1.0],
        label="Nationwide (priced mean on uncovered fleet)",
        edgecolor="white",
        linewidth=0.4,
    )
    ax.set_xticks(x)
    ax.set_xticklabels([f"{int(round(value * 100))}%" for value in chi])
    ax.set_xlabel("Managed-charging fraction $\\chi$")
    ax.set_ylabel("Savings (million USD per summer weekday)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=INK, labelsize=8)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / "consumer_savings_2050_S100.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    plot = slice_[
        [
            "chi",
            "modeled_savings_weekday_usd",
            "nationwide_savings_weekday_usd",
        ]
    ].copy()
    plot.to_parquet(TABLES / "consumer_savings_2050_S100_plot.parquet", index=False)


def _paragraph(primary: pd.Series, chi50: pd.Series, checks: dict) -> str:
    mean_sav = float(primary["ev_weighted_mean_savings_per_ev_usd"])
    share = float(primary["priced_ev_share"])
    modeled_m = float(primary["modeled_savings_weekday_usd"]) / 1e6
    nation_m = float(primary["nationwide_savings_weekday_usd"]) / 1e6
    chi50_m = float(chi50["modeled_savings_weekday_usd"]) / 1e6
    against_k = abs(float(checks["against_max_delay_weekday_usd"])) / 1e3
    return (
        f"Under the $S=1.00$ adoption scenario in 2050, an *ex post* comparison of each "
        f"utility's published summer weekday energy price on its unmanaged (`min_delay`) and "
        f"managed (`max_delay`) weekday profiles implies an EV-weighted mean saving of "
        f"${mean_sav:.3f} per EV-weekday among the {int(primary['n_priced'])} utilities with a "
        f"dollar schedule. Those utilities account for {float(primary['n_ev_priced'])/1e6:.1f} million "
        f"of {float(primary['n_ev_national'])/1e6:.1f} million modeled U.S. EVs "
        f"({100*share:.1f}%). At full managed-charging participation ($\\chi=1$), the priced fleet "
        f"saves ${modeled_m:.1f} million on a representative summer weekday; applying that "
        f"priced-utility mean to the remaining {100*(1-share):.1f}% of the modeled fleet is an "
        f"assumption, not a tariff for every U.S. utility, and raises the nationwide total to "
        f"${nation_m:.1f} million per summer weekday. Three utilities (Versant Power, Middle "
        f"Tennessee EMC, and Oklahoma Electric Cooperative) make `max_delay` more expensive and "
        f"reduce the $\\chi=1$ priced total by ${against_k:.0f} thousand; flat schedules contribute "
        f"near zero. Savings scale linearly with $\\chi$, so $\\chi=0.50$ delivers "
        f"${chi50_m:.1f} million modeled per weekday and $\\chi=0$ delivers none. Winter and "
        f"weekend prices are not in the delay-cost inventory, so these figures are not annual savings."
    )


def _findings(
    summary: pd.DataFrame,
    ms_table: pd.DataFrame,
    comparison: pd.DataFrame,
    checks: dict,
    paragraph: str,
) -> None:
    primary = summary[
        (summary["year"] == PRIMARY_YEAR)
        & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
        & np.isclose(summary["chi"].astype(float), 1.0)
    ].iloc[0]
    share = float(primary["priced_ev_share"])
    mean_sav = float(primary["ev_weighted_mean_savings_per_ev_usd"])

    lines = [
        "# Nationwide consumer savings from managed EV charging",
        "",
        "Per-EV costs are the existing summer weekday inner product "
        r"$C_{u,\min}-C_{u,\max}=-\Delta C_{u}$ on each utility's published USURDB schedule "
        "and its own 2050 weekday charging profiles (`findings/local_delay_cost.md`). "
        "Utility EV counts come from the national substation allocation "
        "(`analysis/tables/substation_energy_metrics.parquet`). Missing tariffs are omitted, "
        "not priced at zero. Three utilities whose tariffs make `max_delay` more expensive "
        "enter the sum as negative savings.",
        "",
        r"$$\mathrm{modeled}(\chi)=\chi\sum_{u\in\mathcal{P}} N_{u,y,S}\,(C_{u,\min}-C_{u,\max}).$$",
        "",
        "Nationwide totals apply the EV-weighted mean among the 185 priced utilities to the "
        "remaining modeled fleet. That step is an extrapolation, not a tariff for every U.S. "
        "utility. Totals are **one summer weekday**. Winter and weekend prices are not used.",
        "",
        "## 2050, $S=1.00$ (million USD per summer weekday)",
        "",
        "| Managed fraction | Modeled, 185 utilities | Nationwide |",
        "|---:|---:|---:|",
    ]
    for _, row in ms_table.iterrows():
        pct = int(round(float(row["managed_fraction"]) * 100))
        lines.append(
            f"| {pct}% | {row['modeled_million_usd_per_summer_weekday']:.2f} | "
            f"{row['nationwide_million_usd_per_summer_weekday']:.2f} |"
        )
    lines.extend(
        [
            "",
            f"- Priced EVs: **{float(primary['n_ev_priced'])/1e6:.1f} M** of "
            f"**{float(primary['n_ev_national'])/1e6:.1f} M** national ({100*share:.1f}%)",
            f"- EV-weighted mean: **${mean_sav:.3f} / EV-weekday**",
            "- Utilities pricing against `max_delay`: Versant Power, Middle Tennessee EMC, "
            f"Oklahoma Electric Cooperative "
            f"(−${abs(float(checks['against_max_delay_weekday_usd'])):,.0f} on the $\\chi=1$ weekday total)",
            "",
            "## Other years and adoption scenarios ($\\chi=1$, nationwide, $M per summer weekday)",
            "",
            "| Year | $S=20\\%$ | $S=40\\%$ | $S=60\\%$ | $S=80\\%$ | $S=100\\%$ |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, row in comparison.iterrows():
        lines.append(
            "| {year:.0f} | {s20:.2f} | {s40:.2f} | {s60:.2f} | {s80:.2f} | {s100:.2f} |".format(
                year=row["year"],
                s20=row["nationwide_million_usd_S020"],
                s40=row["nationwide_million_usd_S040"],
                s60=row["nationwide_million_usd_S060"],
                s80=row["nationwide_million_usd_S080"],
                s100=row["nationwide_million_usd_S100"],
            )
        )
    lines.extend(
        [
            "",
            "Totals scale mainly with the EV population. The EV-weighted mean per vehicle "
            "shifts only slightly with $S$ because county mix inside a utility changes; "
            "incentive classes do not. See `tables/consumer_savings_by_scenario.csv`.",
            "",
            "## Paragraph for §3.3",
            "",
            paragraph,
            "",
            "Tables: `consumer_savings_2050_S100_table.csv`, "
            "`consumer_savings_by_scenario.csv`, `consumer_savings_by_utility.csv`. "
            "Figure: `figures/local_delay_cost/consumer_savings_2050_S100.png`.",
            "",
            "## Validation",
            "",
            f"- Study / priced / time-varying utilities: {checks['n_utilities_study']} / "
            f"{checks['n_priced']} / {checks['n_time_varying']}",
            f"- Median $\\Delta C$ on the 95 time-varying utilities: "
            f"{checks['median_delta_c_time_varying']} $/EV-weekday",
            f"- $\\chi=0$ savings are zero; unpriced rows have null dollar savings",
            f"- Unique Voronoi substations: {checks['n_substations']:,}",
            f"- Checks passed: {checks['ok']}" + ("" if checks["ok"] else f" ({checks['issues']})"),
            "",
        ]
    )
    FINDINGS.mkdir(parents=True, exist_ok=True)
    (FINDINGS / "consumer_savings_national.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    costs = load_delay_costs()
    ev_by_utility, national = load_ev_by_utility()
    utility_long = utility_savings_table(costs, ev_by_utility)
    summary = aggregate_savings(utility_long, national)
    ms_table = manuscript_table_2050_s100(summary)
    comparison = scenario_comparison_table(summary, chi=1.0)
    checks = validate(costs, utility_long, summary, national)
    if not checks["ok"]:
        raise ValueError("national savings validation failed: " + "; ".join(checks["issues"]))

    keep_utility = [
        "year",
        "scenario",
        "chi",
        "eia_id",
        "utility_name",
        "study_state",
        "n_ev",
        "priced",
        "time_varying",
        "incentive",
        "cost_min_delay_usd",
        "cost_max_delay_usd",
        "delta_c_usd",
        "savings_per_ev_usd",
        "savings_weekday_usd",
    ]
    _save_table(utility_long[keep_utility], "consumer_savings_by_utility")
    _save_table(summary, "consumer_savings_by_scenario")
    _save_table(ms_table, "consumer_savings_2050_S100_table")
    _save_table(comparison, "consumer_savings_by_year_scenario")
    _plot_2050_s100(summary)
    primary = summary[
        (summary["year"] == PRIMARY_YEAR)
        & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
        & np.isclose(summary["chi"].astype(float), 1.0)
    ].iloc[0]
    chi50 = summary[
        (summary["year"] == PRIMARY_YEAR)
        & np.isclose(summary["scenario"].astype(float), PRIMARY_SCENARIO)
        & np.isclose(summary["chi"].astype(float), 0.50)
    ].iloc[0]
    paragraph = _paragraph(primary, chi50, checks)
    _findings(summary, ms_table, comparison, checks, paragraph)
    (TABLES / "consumer_savings_national_summary.json").write_text(
        json.dumps(
            {
                "metric": "usd_per_summer_weekday",
                "year": PRIMARY_YEAR,
                "scenario": PRIMARY_SCENARIO,
                "validation": checks,
                "table": ms_table.to_dict(orient="records"),
                "paragraph": paragraph,
            },
            indent=2,
            default=float,
        )
        + "\n"
    )
    print(json.dumps({"validation": checks, "paragraph": paragraph}, indent=2, default=str))


if __name__ == "__main__":
    main()
