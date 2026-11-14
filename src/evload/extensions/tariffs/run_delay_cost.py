"""Write local-profile delay-cost tables and PNG figures.

Outputs live under figures/local_delay_cost/ and use the local_delay_cost_
prefix. PNGs only, so they stay separate from the alignment and inventory
figures.
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.extensions.tariffs.archetypes import ARCHETYPE_LABELS, ARCHETYPE_ORDER
from evload.extensions.tariffs.delay_cost import (
    MATERIAL_SPREAD_USD,
    NO_MATERIAL_DELTA_USD,
    TABLES,
    compute_delay_cost,
    summarize,
)
from evload.paths import Paths

_tariffs = Paths().analysis_tariffs
FIG_DIR = _tariffs / "figures" / "local_delay_cost"
FINDINGS = _tariffs / "findings"
DPI = 300

FAVORS = "#0F6E6E"
DOES_NOT = "#B85C38"
NO_MATERIAL = "#C8C2B4"
INK = "#222222"

INCENTIVE_LABELS = {
    "favors_max_delay": "Favors max_delay",
    "no_material_incentive": "No material incentive",
    "does_not_favor_max_delay": "Does not favor max_delay",
}


def _save(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _style(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=INK, labelsize=8)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)


def _histogram(frame: pd.DataFrame) -> None:
    priced = frame[frame["delta_c_usd"].notna()].copy()
    varying = priced[priced["price_spread_usd"] >= MATERIAL_SPREAD_USD]
    values = varying["delta_c_usd"].to_numpy(dtype=float)
    lo = min(-0.2, np.floor(values.min() * 20) / 20)
    hi = max(0.2, np.ceil(values.max() * 20) / 20 + 0.05)
    edges = np.arange(lo, hi + 1e-9, 0.05)
    series = [
        varying.loc[varying["incentive"].eq(key), "delta_c_usd"].to_numpy(dtype=float)
        for key in ("favors_max_delay", "no_material_incentive", "does_not_favor_max_delay")
    ]
    # ASU palette: maroon / gray / gold.
    colors = ("#8C1D40", "#606060", "#FFC627")
    labels = (
        "Delayed charging cheaper",
        "No material difference",
        "Delayed charging costlier",
    )
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.hist(
        series,
        bins=edges,
        stacked=True,
        color=colors,
        edgecolor="white",
        linewidth=0.35,
        label=labels,
    )
    ax.axvline(0, color="#1a1a1a", linewidth=0.75, zorder=4)
    ax.set_xlim(edges[0], edges[-1])
    ax.set_xlabel(r"Daily charging cost difference, $\Delta C$ (USD per EV)", fontsize=9.5)
    ax.set_ylabel("Number of utilities", fontsize=9.5)
    ax.tick_params(axis="both", labelsize=9, direction="out", length=3.5, width=0.8, colors=INK)
    ax.legend(
        frameon=False,
        fontsize=8,
        loc="lower left",
        bbox_to_anchor=(0.0, 1.01),
        ncol=3,
        handlelength=1.0,
        handletextpad=0.4,
        columnspacing=1.2,
        borderaxespad=0.0,
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_linewidth(0.8)
    ax.spines[["left", "bottom"]].set_color(INK)
    fig.tight_layout()
    _save(fig, "local_delay_cost_histogram")


def _outcomes(frame: pd.DataFrame) -> None:
    priced = frame[frame["incentive"] != "not_priced"].copy()
    keys = [key for key in ARCHETYPE_ORDER if key in set(priced["tariff_archetype"])]
    favors, quiet, against, labels = [], [], [], []
    for key in keys:
        group = priced[priced["tariff_archetype"] == key]
        favors.append(int(group["incentive"].eq("favors_max_delay").sum()))
        quiet.append(int(group["incentive"].eq("no_material_incentive").sum()))
        against.append(int(group["incentive"].eq("does_not_favor_max_delay").sum()))
        labels.append(f"{ARCHETYPE_LABELS[key]}  (n={len(group)})")
    y = np.arange(len(keys))
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.barh(y, favors, color=FAVORS, label=INCENTIVE_LABELS["favors_max_delay"])
    ax.barh(y, quiet, left=favors, color=NO_MATERIAL, label=INCENTIVE_LABELS["no_material_incentive"])
    left = np.array(favors) + np.array(quiet)
    ax.barh(y, against, left=left, color=DOES_NOT, label=INCENTIVE_LABELS["does_not_favor_max_delay"])
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Utilities")
    ax.set_title("Local summer-tariff incentive for max_delay, by archetype", fontsize=10, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.invert_yaxis()
    _style(ax)
    fig.tight_layout()
    _save(fig, "local_delay_cost_outcomes")


def _local_profiles(frame: pd.DataFrame, profiles: pd.DataFrame) -> None:
    priced_ids = set(frame.loc[frame["incentive"].ne("not_priced"), "eia_id"].astype(int))
    use = profiles[profiles["eia_id"].isin(priced_ids)]
    if use.empty:
        return
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    for column, color, label in (
        ("kw_min_delay", DOES_NOT, "min_delay"),
        ("kw_max_delay", FAVORS, "max_delay"),
    ):
        wide = use.pivot(index="hour", columns="eia_id", values=column)
        ax.fill_between(
            wide.index,
            wide.quantile(0.1, axis=1),
            wide.quantile(0.9, axis=1),
            color=color,
            alpha=0.18,
            linewidth=0,
        )
        ax.plot(wide.index, wide.median(axis=1), color=color, lw=1.8, label=f"{label} median")
    n_utilities = use["eia_id"].nunique()
    ax.set_xlim(0, 24)
    ax.set_xticks([0, 6, 12, 18, 24])
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Charging load (kW/EV)")
    ax.set_title(
        f"Utility-weighted weekday profiles in the cost (n={n_utilities})",
        fontsize=10,
        color=INK,
        loc="left",
    )
    ax.text(
        0.0,
        -0.22,
        "Each utility is weighted by its 2050 S = 1.00 allocated EVs. Band is the 10th–90th percentile.",
        transform=ax.transAxes,
        fontsize=8,
        color="#444444",
        va="top",
    )
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    fig.subplots_adjust(bottom=0.22)
    _save(fig, "local_delay_cost_profiles")


def _findings(summary: dict) -> None:
    FINDINGS.mkdir(parents=True, exist_ok=True)
    counts = summary["incentive_counts"]
    varying = summary["within_day_spread_incentive_counts"]
    lines = [
        "# Local summer-tariff cost of max_delay versus min_delay",
        "",
        "Each utility is priced on its own summer weekday energy schedule, in $/kWh, and on its own modeled weekday charging profile.",
        "",
        r"$P_{u,s,t}$ is the EV-weighted average of the existing county EVI-Pro profiles in that utility's 2050 $S=1.00$ allocation. Unmanaged counties are `min_delay`. Managed counties are `max_delay`. With $\Delta t$ from `config/methodology.yaml`,",
        "",
        r"$$C_{u,s}=\sum_t p_{u,t} P_{u,s,t}\Delta t, \qquad \Delta C_u = C_{u,\mathrm{max}}-C_{u,\mathrm{min}}.$$",
        "",
        f"$\\Delta C_u < -{NO_MATERIAL_DELTA_USD:.2f}$ $/EV-weekday means the local tariff makes local `max_delay` cheaper. "
        f"$\\Delta C_u > {NO_MATERIAL_DELTA_USD:.2f}$ means it does not. "
        f"The ${NO_MATERIAL_DELTA_USD:.2f}$ band is the reporting cutoff for no material incentive. "
        f"Schedules whose within-day spread is under ${MATERIAL_SPREAD_USD:.2f}/kWh — the Level 2 flat-rate rule — "
        f"all fall inside it (largest $|\\Delta C_u|$ on those schedules: ${float(summary['flat_max_abs_delta_c_usd']):.4f}$).",
        "",
        f"Median daily energy on the priced utilities is {summary['median_kwh_min_delay']} kWh for `min_delay` and {summary['median_kwh_max_delay']} kWh for `max_delay`. "
        f"The largest absolute gap between those two daily energies is {summary['max_abs_kwh_gap']} kWh. "
        f"The smallest share of a priced utility's allocated EVs that had a county profile is {summary['min_profile_ev_coverage']}.",
        "",
        "## Results",
        "",
        f"- Utilities: **{summary['n_utilities']}**",
        f"- Priced on a summer weekday $/kWh schedule: **{summary['n_priced_usd']}**",
        f"- Favors `max_delay`: **{counts['favors_max_delay']}**",
        f"- No material incentive: **{counts['no_material_incentive']}** (includes **{summary['flat_schedule_count']}** schedules with spread under ${MATERIAL_SPREAD_USD:.2f}/kWh)",
        f"- Does not favor `max_delay`: **{counts['does_not_favor_max_delay']}**",
        f"- Among the **{summary['within_day_spread_count']}** schedules with a within-day spread of at least ${MATERIAL_SPREAD_USD:.2f}/kWh: "
        f"**{varying['favors_max_delay']}** favor `max_delay`, "
        f"**{varying['no_material_incentive']}** are inside the band, and "
        f"**{varying['does_not_favor_max_delay']}** price against `max_delay`. "
        f"Median $\\Delta C_u$ in that set: **{summary['median_delta_c_within_day_spread']}** $/EV-weekday.",
        f"- Share of 2050 $S=1.00$ allocation polygons on a priced utility: **{summary['share_substations_priced']}**",
        f"- Of those polygons, share on a utility that favors `max_delay`: **{summary['share_priced_substations_favoring_max_delay']}**",
        "",
        "Utilities where `max_delay` is more expensive:",
        "",
        "| Utility | Archetype | High-price hours | Spread ($/kWh) | ΔC ($/EV-weekday) |",
        "|---|---|---|---:|---:|",
    ]
    if summary["does_not_favor_max_delay"]:
        for row in summary["does_not_favor_max_delay"]:
            lines.append(
                f"| {row['utility_name']} | {row['tariff_archetype']} | {row['high_price_hours']} | "
                f"{row['price_spread_usd']:.3f} | {row['delta_c_usd']:+.3f} |"
            )
    else:
        lines.append("| — | — | — | — | — |")
    lines.extend(
        [
            "",
            "## Schedules left unpriced",
            "",
            f"**{summary['n_not_priced']}** utilities are omitted from the dollar result "
            f"({summary['not_priced_reasons'].get('adopted_profile_without_dollar_schedule', 0)} with a researched window but no USURDB summer $/kWh schedule; "
            f"{summary['not_priced_reasons'].get('no_hourly_schedule', 0)} with no hourly schedule or USURDB match; "
            f"{summary['not_priced_reasons'].get('no_utility_weighted_profile', 0)} with a tariff schedule but no 2050 S=1.00 allocation in the model). "
            "Dollar schedules may use a USURDB proxy (Gulf → FPL, Duke Progress → Duke Carolinas) or the USURDB temporal rate when the plotted research window disagrees. "
            "Alaska and Hawaii use the national EVI-Pro reference profile because county blends are not built for those states.",
            "",
            f"**{summary['timing_sketch_count']}** of those rows keep an adopted hourly shape (often a researched peak and off-peak window) that no dollar schedule reproduces. "
            f"The same inner product on that index is negative for **{summary['timing_sketch_negative']}** of them. "
            "That index is a timing sketch, so those values are omitted from the dollar figures.",
            "",
        ]
    )
    if summary["timing_sketch_against_max_delay"]:
        lines.append("Windows whose timing sketch prices against `max_delay`:")
        lines.append("")
        for row in summary["timing_sketch_against_max_delay"]:
            hours = row["high_price_hours"] or row["research_peak_hours"] or "hours not recorded"
            lines.append(
                f"- {row['utility_name']}: high-price hours {hours} "
                f"(index inner product {row['timing_sketch_delta']:+.3f}, not dollars)."
            )
        lines.append("")
    lines.append(
        "Figures (PNG only): `figures/local_delay_cost/local_delay_cost_histogram`, "
        "`local_delay_cost_outcomes`, `local_delay_cost_profiles`. "
        "Utility results: `tables/local_delay_cost.csv`."
    )
    lines.append("")
    (FINDINGS / "local_delay_cost.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    utilities = pd.read_parquet(TABLES / "consolidated_utility_tariffs.parquet")
    frame, profiles = compute_delay_cost(utilities)
    summary = summarize(frame)
    TABLES.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(TABLES / "local_delay_cost.parquet", index=False)
    frame.to_csv(TABLES / "local_delay_cost.csv", index=False)
    profiles.to_parquet(TABLES / "local_delay_cost_profiles.parquet", index=False)
    (TABLES / "local_delay_cost_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    _histogram(frame)
    _outcomes(frame)
    _local_profiles(frame, profiles)
    _findings(summary)
    public = {key: summary[key] for key in summary if key not in {"by_archetype", "does_not_favor_max_delay"}}
    print(json.dumps(public, indent=2))


if __name__ == "__main__":
    main()
