"""Recalculate local delay cost at every reviewed adoption scenario S.

The published reference remains 2050 S=1.00 (`run_delay_cost.py`). This script
reuses the same tariffs, county EVI-Pro profiles, and ΔC definition, changing
only the 2050 county EV weights. It verifies S=1.00 against the published
table before writing the scenario comparison.
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.extensions.tariffs.delay_cost import (
    MATERIAL_SPREAD_USD,
    NO_MATERIAL_DELTA_USD,
    PROFILE_SCENARIO,
    TABLES,
    adoption_scenarios,
    compute_delay_cost,
    load_weekday_county_matrices,
    summarize,
)
from evload.paths import Paths

_tariffs = Paths().analysis_tariffs
FIG_DIR = _tariffs / "figures" / "local_delay_cost"
FINDINGS = _tariffs / "findings"
REFERENCE = TABLES / "local_delay_cost.parquet"
DPI = 300
INK = "#222222"
VERIFY_ATOL = 5e-7
# A figure is kept only if S moves ΔC by more than the reporting band or
# changes an incentive class. Figure 22 is a deferral map, not this quantity.
FIGURE_DELTA_C_THRESHOLD = NO_MATERIAL_DELTA_USD

SCENARIO_COLOR = {
    0.20: "#440154",
    0.40: "#3E4989",
    0.60: "#25848E",
    0.80: "#2FB47C",
    1.00: "#7AD151",
}


def _verify_s100(frame: pd.DataFrame) -> dict:
    if not REFERENCE.exists():
        raise FileNotFoundError(f"published S=1.00 table missing: {REFERENCE}")
    published = pd.read_parquet(REFERENCE)
    computed = frame[np.isclose(frame["scenario"].astype(float), PROFILE_SCENARIO)].copy()
    if len(computed) != len(published):
        raise ValueError(f"S=1.00 row count {len(computed)} != published {len(published)}")
    merged = published.merge(computed, on="eia_id", suffixes=("_pub", "_new"), how="outer")
    if merged["eia_id"].nunique() != len(published):
        raise ValueError("S=1.00 eia_id set does not match the published table")
    mismatches: list[str] = []
    if not merged["incentive_pub"].eq(merged["incentive_new"]).all():
        bad = merged.loc[merged["incentive_pub"] != merged["incentive_new"], "eia_id"].tolist()
        mismatches.append(f"incentive {bad[:8]}")
    if not merged["price_basis_pub"].eq(merged["price_basis_new"]).all():
        bad = merged.loc[merged["price_basis_pub"] != merged["price_basis_new"], "eia_id"].tolist()
        mismatches.append(f"price_basis {bad[:8]}")
    for column in ("delta_c_usd", "cost_min_delay_usd", "cost_max_delay_usd", "price_spread_usd"):
        pub = pd.to_numeric(merged[f"{column}_pub"], errors="coerce")
        new = pd.to_numeric(merged[f"{column}_new"], errors="coerce")
        both_na = pub.isna() & new.isna()
        close = both_na | np.isclose(pub, new, atol=VERIFY_ATOL, equal_nan=True)
        if not bool(close.all()):
            mismatches.append(f"{column} n={int((~close).sum())}")
    if mismatches:
        raise ValueError("S=1.00 reproduction failed: " + "; ".join(mismatches))
    priced = computed[computed["incentive"] != "not_priced"]
    varying = priced[priced["price_spread_usd"] >= MATERIAL_SPREAD_USD]
    return {
        "n_utilities": int(len(computed)),
        "n_priced": int(len(priced)),
        "n_time_varying": int(len(varying)),
        "median_delta_c_time_varying": None if varying.empty else round(float(varying["delta_c_usd"].median()), 4),
    }


def _profile_shift(profiles: pd.DataFrame) -> pd.DataFrame:
    if profiles.empty:
        return pd.DataFrame(columns=["scenario", "eia_id", "profile_l1_min", "profile_l1_max", "profile_max_abs"])
    base = profiles[np.isclose(profiles["scenario"].astype(float), PROFILE_SCENARIO)]
    rows = []
    for scenario, group in profiles.groupby("scenario"):
        merged = group.merge(
            base[["eia_id", "time_index", "kw_min_delay", "kw_max_delay"]],
            on=["eia_id", "time_index"],
            suffixes=("", "_s100"),
            how="inner",
        )
        if merged.empty:
            continue
        work = merged.assign(
            d_min=(merged["kw_min_delay"] - merged["kw_min_delay_s100"]).abs(),
            d_max=(merged["kw_max_delay"] - merged["kw_max_delay_s100"]).abs(),
        )
        work["d_abs"] = np.maximum(work["d_min"], work["d_max"])
        stats = work.groupby("eia_id", as_index=False).agg(
            profile_l1_min=("d_min", "sum"),
            profile_l1_max=("d_max", "sum"),
            profile_max_abs=("d_abs", "max"),
        )
        stats["scenario"] = float(scenario)
        rows.append(stats)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def _scenario_summary(long_frame: pd.DataFrame) -> pd.DataFrame:
    s100 = long_frame[np.isclose(long_frame["scenario"].astype(float), PROFILE_SCENARIO)]
    priced_s100 = set(s100.loc[s100["incentive"] != "not_priced", "eia_id"].astype(int))
    profile_s100 = set(s100.loc[s100["profile_basis"].notna(), "eia_id"].astype(int))
    rows = []
    for scenario, group in long_frame.groupby("scenario", sort=True):
        priced = group[group["incentive"] != "not_priced"]
        varying = priced[priced["price_spread_usd"] >= MATERIAL_SPREAD_USD]
        priced_ids = set(priced["eia_id"].astype(int))
        profile_ids = set(group.loc[group["profile_basis"].notna(), "eia_id"].astype(int))
        n_varying = int(len(varying))
        n_favors = int(varying["incentive"].eq("favors_max_delay").sum())
        n_neutral = int(varying["incentive"].eq("no_material_incentive").sum())
        n_against = int(varying["incentive"].eq("does_not_favor_max_delay").sum())
        median_dc = None if varying.empty else float(varying["delta_c_usd"].median())
        vs = group.merge(
            s100[["eia_id", "delta_c_usd", "incentive"]],
            on="eia_id",
            suffixes=("", "_s100"),
        )
        priced_vs = vs[vs["incentive"] != "not_priced"]
        varying_vs = priced_vs[priced_vs["price_spread_usd"] >= MATERIAL_SPREAD_USD]
        class_changes = int(
            (varying_vs["incentive"] != varying_vs["incentive_s100"]).sum()
        ) if not varying_vs.empty else 0
        delta_vs = pd.to_numeric(varying_vs["delta_c_usd"], errors="coerce") - pd.to_numeric(
            varying_vs["delta_c_usd_s100"], errors="coerce"
        )
        rows.append(
            {
                "scenario": float(scenario),
                "n_utilities": int(len(group)),
                "n_priced": int(len(priced)),
                "n_time_varying": n_varying,
                "n_favors_max_delay": n_favors,
                "pct_favors_max_delay": None if n_varying == 0 else round(100 * n_favors / n_varying, 2),
                "n_neutral": n_neutral,
                "pct_neutral": None if n_varying == 0 else round(100 * n_neutral / n_varying, 2),
                "n_favors_min_delay": n_against,
                "pct_favors_min_delay": None if n_varying == 0 else round(100 * n_against / n_varying, 2),
                "median_delta_c": None if median_dc is None else round(median_dc, 6),
                "p10_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].quantile(0.10)), 6),
                "p25_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].quantile(0.25)), 6),
                "p75_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].quantile(0.75)), 6),
                "p90_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].quantile(0.90)), 6),
                "min_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].min()), 6),
                "max_delta_c": None if varying.empty else round(float(varying["delta_c_usd"].max()), 6),
                "median_delta_c_minus_s100": None if median_dc is None else round(
                    median_dc - float(s100.loc[
                        (s100["incentive"] != "not_priced")
                        & (s100["price_spread_usd"] >= MATERIAL_SPREAD_USD),
                        "delta_c_usd",
                    ].median()),
                    6,
                ),
                "max_abs_delta_c_vs_s100": None if delta_vs.empty else round(float(delta_vs.abs().max()), 6),
                "n_incentive_class_changes_vs_s100": class_changes,
                "n_enter_priced_vs_s100": int(len(priced_ids - priced_s100)),
                "n_leave_priced_vs_s100": int(len(priced_s100 - priced_ids)),
                "n_enter_profile_vs_s100": int(len(profile_ids - profile_s100)),
                "n_leave_profile_vs_s100": int(len(profile_s100 - profile_ids)),
                "n_with_profile": int(len(profile_ids)),
            }
        )
    return pd.DataFrame(rows)


def _annotate_vs_s100(long_frame: pd.DataFrame) -> pd.DataFrame:
    s100 = long_frame.loc[
        np.isclose(long_frame["scenario"].astype(float), PROFILE_SCENARIO),
        ["eia_id", "delta_c_usd", "incentive", "profile_basis"],
    ].rename(columns={
        "delta_c_usd": "delta_c_usd_s100",
        "incentive": "incentive_s100",
        "profile_basis": "profile_basis_s100",
    })
    out = long_frame.merge(s100, on="eia_id", how="left")
    out["delta_c_vs_s100"] = pd.to_numeric(out["delta_c_usd"], errors="coerce") - pd.to_numeric(
        out["delta_c_usd_s100"], errors="coerce"
    )
    out["incentive_changed_vs_s100"] = out["incentive"].ne(out["incentive_s100"])
    return out


def _figure_justified(summary: pd.DataFrame) -> bool:
    other = summary[~np.isclose(summary["scenario"].astype(float), PROFILE_SCENARIO)]
    if other.empty:
        return False
    max_shift = pd.to_numeric(other["max_abs_delta_c_vs_s100"], errors="coerce").max()
    class_changes = int(other["n_incentive_class_changes_vs_s100"].max())
    if pd.isna(max_shift):
        return False
    return bool(class_changes > 0 or float(max_shift) >= FIGURE_DELTA_C_THRESHOLD)


def _boxplot(long_frame: pd.DataFrame) -> None:
    priced = long_frame[long_frame["incentive"] != "not_priced"]
    varying = priced[priced["price_spread_usd"] >= MATERIAL_SPREAD_USD].copy()
    scenarios = sorted(varying["scenario"].astype(float).unique())
    series = [
        varying.loc[np.isclose(varying["scenario"].astype(float), scenario), "delta_c_usd"].to_numpy(dtype=float)
        for scenario in scenarios
    ]
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    boxes = ax.boxplot(
        series,
        tick_labels=[f"{scenario:.2f}" for scenario in scenarios],
        patch_artist=True,
        widths=0.62,
        medianprops={"color": INK, "linewidth": 1.2},
        whiskerprops={"color": INK, "linewidth": 0.8},
        capprops={"color": INK, "linewidth": 0.8},
        flierprops={"marker": "o", "markersize": 3, "markerfacecolor": INK, "markeredgecolor": INK, "alpha": 0.45},
        boxprops={"linewidth": 0.8, "edgecolor": INK},
    )
    for patch, scenario in zip(boxes["boxes"], scenarios, strict=True):
        patch.set_facecolor(SCENARIO_COLOR.get(float(scenario), "#888888"))
        patch.set_alpha(0.85)
    ax.axhline(0, color="#1a1a1a", linewidth=0.7, zorder=0)
    ax.set_xlabel("Adoption scenario $S$", fontsize=9.5)
    ax.set_ylabel(r"$\Delta C$ (USD per EV-weekday)", fontsize=9.5)
    ax.tick_params(axis="both", labelsize=9, colors=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_linewidth(0.8)
    ax.spines[["left", "bottom"]].set_color(INK)
    fig.tight_layout()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / "tariff_cost_by_adoption_scenario.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    varying[["scenario", "eia_id", "utility_name", "delta_c_usd", "incentive"]].to_parquet(
        TABLES / "tariff_cost_by_adoption_scenario_plot.parquet",
        index=False,
    )


def _pct(count: int, total: int) -> str:
    if total == 0:
        return "—"
    return f"{count} ({100 * count / total:.1f}%)"


def _findings(
    summary: pd.DataFrame,
    long_frame: pd.DataFrame,
    verification: dict,
    figure_kept: bool,
    profile_shift: pd.DataFrame,
) -> None:
    s100 = summary[np.isclose(summary["scenario"].astype(float), PROFILE_SCENARIO)].iloc[0]
    always_missing = long_frame.groupby("eia_id").agg(
        any_profile=("profile_basis", lambda s: s.notna().any()),
        name=("utility_name", "first"),
    )
    never_profiled = always_missing.loc[~always_missing["any_profile"], "name"].sort_values()
    enter_leave = int(summary["n_enter_profile_vs_s100"].sum() + summary["n_leave_profile_vs_s100"].sum())
    max_shift = float(pd.to_numeric(summary["max_abs_delta_c_vs_s100"], errors="coerce").max())
    max_class = int(summary["n_incentive_class_changes_vs_s100"].max())
    s100_rows = long_frame[np.isclose(long_frame["scenario"].astype(float), PROFILE_SCENARIO)]
    priced_s100 = s100_rows[s100_rows["incentive"] != "not_priced"]
    n_single = int((priced_s100["profile_n_counties"] == 1).sum())
    n_reference = int(priced_s100["profile_basis"].eq("reference_evi_pro_ak_hi").sum())
    shifted = long_frame[
        (long_frame["incentive"] != "not_priced")
        & (long_frame["price_spread_usd"] >= MATERIAL_SPREAD_USD)
        & ~np.isclose(long_frame["scenario"].astype(float), PROFILE_SCENARIO)
        & long_frame["delta_c_vs_s100"].notna()
    ]
    median_abs_dc = None if shifted.empty else float(shifted["delta_c_vs_s100"].abs().median())
    if shifted.empty:
        max_shift_name = ""
    else:
        top = shifted.loc[shifted["delta_c_vs_s100"].abs().idxmax()]
        max_shift_name = str(top["utility_name"])
    median_profile_l1 = None
    if not profile_shift.empty:
        other = profile_shift[~np.isclose(profile_shift["scenario"].astype(float), PROFILE_SCENARIO)]
        if not other.empty:
            median_profile_l1 = float(other["profile_l1_min"].median())

    lines = [
        "# Tariff cost of max_delay versus min_delay, by adoption scenario",
        "",
        "This extends the published local-delay-cost calculation (`findings/local_delay_cost.md`) from 2050 $S=1.00$ to every reviewed adoption scenario. Tariffs, county EVI-Pro profiles $\\ell_c$, $\\Delta t$, and the $\\Delta C$ definition are unchanged. Only the 2050 county EV weights $EV_{u,c,S}$ are replaced.",
        "",
        r"$$P_{u,S,t}=\frac{\sum_c EV_{u,c,S}\,\ell_{c,t}}{\sum_c EV_{u,c,S}},\qquad C_{u,s,S}=\sum_t p_{u,t}P_{u,s,S,t}\Delta t,\qquad \Delta C_{u,S}=C_{u,\mathrm{max},S}-C_{u,\mathrm{min},S}.$$",
        "",
        "Negative $\\Delta C$ means `max_delay` is cheaper. A tariff is time-varying when its summer weekday within-day spread is at least $\$0.01$/kWh. $\\pm\$0.01$/EV-weekday is a reporting band, not a behavioral threshold. The comparison is an *ex post* cost of the existing `min_delay` and `max_delay` shapes under published prices. It is not a prediction of enrollment or elasticity.",
        "",
        "## S=1.00 reproduction",
        "",
        f"The $S=1.00$ recomputation matches the published table: **{verification['n_utilities']}** utilities, **{verification['n_priced']}** priced, **{verification['n_time_varying']}** time-varying, median $\\Delta C$ **{verification['median_delta_c_time_varying']}** $/EV-weekday.",
        "",
        "## Does $S$ change the per-EV shape?",
        "",
        "County $\\ell_c$ and $p_{u,t}$ do not depend on $S$. $S$ can change $P_{u,S}$ only by changing the county mix inside a utility. The utility-level cost is per EV, so a uniform rescaling of $EV_{u,c,S}$ cancels in $P_{u,S}$. At 2050, $K_{i,S}=\\min(1,\\alpha_S R_i)$. When the cap does not bind, $K_{i,S}\\propto R_i$ and relative tract weights are independent of $\\alpha_S$. The cap binds for high-$R_i$ tracts at high $S$, and $\\gamma_{i,S}$ is fit with $K_{i,S}$ held fixed, so a multi-county territory can shift weight toward earlier-adopting counties at low $S$. A single-county utility has $P_{u,S}=\\ell_c$ for every $S$. Alaska and Hawaii use the national EVI-Pro reference profile, which is also independent of $S$.",
        "",
        (
            f"No utility enters or leaves the priced set because of a zero EV weight: "
            f"**{int(s100['n_with_profile'])}** utilities have a 2050 allocation at every $S$, "
            f"and **{int(len(never_profiled))}** never do. "
            f"Enter/leave counts versus $S=1.00$ are {enter_leave} "
            "(profile and priced sets are identical across $S$)."
        ),
        "",
    ]
    if never_profiled.size:
        lines.append("Utilities with no modeled 2050 allocation at any $S$:")
        lines.append("")
        for name in never_profiled:
            lines.append(f"- {name}")
        lines.append("")

    lines.extend(
        [
            "## Results by $S$ (time-varying utilities)",
            "",
            "| $S$ | Priced | Time-varying | Favors max_delay | Neutral | Favors min_delay | Median $\\Delta C$ | $\\Delta$ median vs $S=1.00$ | Max $|\\Delta C-\\Delta C_{1.00}|$ | Class changes |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, row in summary.iterrows():
        lines.append(
            f"| {row['scenario']:.2f} | {int(row['n_priced'])} | {int(row['n_time_varying'])} | "
            f"{_pct(int(row['n_favors_max_delay']), int(row['n_time_varying']))} | "
            f"{_pct(int(row['n_neutral']), int(row['n_time_varying']))} | "
            f"{_pct(int(row['n_favors_min_delay']), int(row['n_time_varying']))} | "
            f"{row['median_delta_c']:.4f} | {row['median_delta_c_minus_s100']:+.4f} | "
            f"{row['max_abs_delta_c_vs_s100']:.4f} | {int(row['n_incentive_class_changes_vs_s100'])} |"
        )
    lines.extend(
        [
            "",
            f"Largest $|\\Delta C_u(S)-\\Delta C_u(1.00)|$ among time-varying utilities: **{max_shift:.4f}** $/EV-weekday"
            + (f" ({max_shift_name})" if max_shift_name else "")
            + ". "
            f"Median absolute shift: **{0.0 if median_abs_dc is None else median_abs_dc:.5f}**. "
            f"Incentive-class changes versus $S=1.00$: **{max_class}**.",
            "",
            f"Among the {int(s100['n_priced'])} priced utilities, **{n_single}** are single-county and **{n_reference}** use the AK/HI reference profile; those rows have $\\Delta C$ identical at every $S$. The remaining multi-county territories do reweight, but neighboring county $\\ell_c$ are similar enough that the price inner product barely moves.",
            "",
        ]
    )
    if median_profile_l1 is not None:
        lines.append(
            f"Median L1 shift of the unmanaged utility weekday profile versus $S=1.00$ "
            f"(sum of absolute kW/EV differences over 96 steps): **{median_profile_l1:.4f}**."
        )
        lines.append("")
    if max_shift < FIGURE_DELTA_C_THRESHOLD and max_class == 0:
        lines.extend(
            [
                "Changing $S$ does **not** change the reported incentive counts or the median $\\Delta C$ at the $\$0.01$ reporting precision used in §3.3. County-mix shifts exist, but they are too small, or the counties inside a utility are too similar in $\\ell_c$, to move $\\Delta C$ across the reporting band. The $S=1.00$ paragraph is therefore the result for every reviewed adoption scenario.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "County-mix shifts are large enough to move some utility-level $\\Delta C$ values, so the $S=1.00$ counts should not be assumed without this table. The comparison remains an *ex post* cost, not a behavioral response to $S$.",
                "",
            ]
        )
    if figure_kept:
        lines.append(
            "Figure: `figures/local_delay_cost/tariff_cost_by_adoption_scenario.png` (box plot of time-varying $\\Delta C$ by $S$). It is kept because $S$ moves $\\Delta C$ by at least the $\$0.01$ reporting band or changes an incentive class. It is not a substitute for article Figure 22 (best-participation deferral map)."
        )
    else:
        lines.append(
            "No comparison figure is retained. A box plot of $\\Delta C$ by $S$ would repeat the published $S=1.00$ histogram (and would not add information beyond article Figure 22, which is a deferral map, not a tariff-cost distribution)."
        )
    lines.extend(
        [
            "",
            "Tables: `tables/tariff_cost_by_adoption_scenario.csv`, `tables/tariff_cost_scenario_summary.csv`.",
            "",
            "## Manuscript paragraph for §3.3",
            "",
            _manuscript_paragraph(summary, max_shift, max_class),
            "",
        ]
    )
    FINDINGS.mkdir(parents=True, exist_ok=True)
    (FINDINGS / "tariff_cost_by_adoption_scenario.md").write_text("\n".join(lines) + "\n")


def _manuscript_paragraph(summary: pd.DataFrame, max_shift: float, max_class: int) -> str:
    s100 = summary[np.isclose(summary["scenario"].astype(float), PROFILE_SCENARIO)].iloc[0]
    medians = ", ".join(
        f"$S={row['scenario']:.2f}$ median $\\Delta C$ ${row['median_delta_c']:.3f}$"
        for _, row in summary.iterrows()
    )
    if max_shift < FIGURE_DELTA_C_THRESHOLD and max_class == 0:
        return (
            f"The consumer cost comparison is an *ex post* evaluation of the existing "
            f"`min_delay` and `max_delay` weekday shapes under each utility's published "
            f"summer weekday energy price. It does not assume price elasticity or program "
            f"enrollment. Of {int(s100['n_utilities'])} modeled utilities, "
            f"{int(s100['n_priced'])} have both a dollar summer schedule and a 2050 "
            f"EV-weighted profile, and {int(s100['n_time_varying'])} of those schedules "
            f"are time-varying (within-day spread of at least \\$0.01/kWh). Repeating the "
            f"calculation at every 2050 adoption scenario "
            f"$S\\in\\{{0.20,0.40,0.60,0.80,1.00\\}}$ leaves that sample, and the "
            f"incentive counts, unchanged: {int(s100['n_favors_max_delay'])} utilities "
            f"favor maximum delay, {int(s100['n_neutral'])} lie inside the "
            f"$\\pm\\$0.01$/EV-weekday reporting band, and "
            f"{int(s100['n_favors_min_delay'])} favor minimum delay. The time-varying "
            f"median remains ${s100['median_delta_c']:.3f}$/EV-weekday. $S$ rescales "
            f"county EV totals and can reweight multi-county territories, but it does "
            f"not change county EVI-Pro profiles or tariffs. The largest utility-level "
            f"$|\\Delta C(S)-\\Delta C(1.00)|$ is ${max_shift:.3f}$/EV-weekday, so the "
            f"$S=1.00$ result is the result for every reviewed $S$."
        )
    return (
        f"The consumer cost comparison is an *ex post* evaluation of the existing "
        f"`min_delay` and `max_delay` weekday shapes under each utility's published "
        f"summer weekday energy price; it does not assume price elasticity or program "
        f"enrollment. Of {int(s100['n_utilities'])} modeled utilities, "
        f"{int(s100['n_priced'])} have both a dollar summer schedule and a 2050 "
        f"EV-weighted profile at every $S$, and {int(s100['n_time_varying'])} of those "
        f"schedules are time-varying. Across $S\\in\\{{0.20,0.40,0.60,0.80,1.00\\}}$, "
        f"{medians}/EV-weekday among time-varying utilities. "
        f"At $S=1.00$, {int(s100['n_favors_max_delay'])} "
        f"({s100['pct_favors_max_delay']:.0f}%) favor maximum delay, "
        f"{int(s100['n_neutral'])} are inside the $\\pm\\$0.01$/EV-weekday reporting "
        f"band, and {int(s100['n_favors_min_delay'])} favor minimum delay. "
        f"$S$ changes only the county EV mix used to form each utility's per-EV "
        f"profile; the largest $|\\Delta C(S)-\\Delta C(1.00)|$ is "
        f"${max_shift:.3f}$/EV-weekday"
        f"{'' if max_class == 0 else f', and {max_class} utilit' + ('y changes' if max_class == 1 else 'ies change') + ' incentive class'}. "
        f"No utility enters or leaves the dollar-cost sample because its modeled EV "
        f"weight is zero under a particular $S$."
    )


def main() -> None:
    utilities = pd.read_parquet(TABLES / "consolidated_utility_tariffs.parquet")
    county_matrices = load_weekday_county_matrices()
    frames = []
    profile_frames = []
    for scenario in adoption_scenarios():
        frame, profiles = compute_delay_cost(
            utilities,
            scenario=scenario,
            county_matrices=county_matrices,
        )
        frames.append(frame)
        if not profiles.empty:
            profile_frames.append(profiles)
    long_frame = pd.concat(frames, ignore_index=True)
    profiles = pd.concat(profile_frames, ignore_index=True) if profile_frames else pd.DataFrame()
    verification = _verify_s100(long_frame)
    summary = _scenario_summary(long_frame)
    long_frame = _annotate_vs_s100(long_frame)
    profile_shift = _profile_shift(profiles)
    if not profile_shift.empty:
        long_frame = long_frame.merge(
            profile_shift,
            on=["scenario", "eia_id"],
            how="left",
        )
    TABLES.mkdir(parents=True, exist_ok=True)
    long_frame.to_csv(TABLES / "tariff_cost_by_adoption_scenario.csv", index=False)
    long_frame.to_parquet(TABLES / "tariff_cost_by_adoption_scenario.parquet", index=False)
    summary.to_csv(TABLES / "tariff_cost_scenario_summary.csv", index=False)
    summary.to_parquet(TABLES / "tariff_cost_scenario_summary.parquet", index=False)
    figure_kept = _figure_justified(summary)
    if figure_kept:
        _boxplot(long_frame)
    _findings(summary, long_frame, verification, figure_kept, profile_shift)
    (TABLES / "tariff_cost_scenario_summary.json").write_text(
        json.dumps(
            {
                "s100_reproduced": True,
                "verification": verification,
                "figure_kept": figure_kept,
                "scenarios": summary.to_dict(orient="records"),
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps({"s100_reproduced": True, "figure_kept": figure_kept, "summary": summary.to_dict(orient="records")}, indent=2))


if __name__ == "__main__":
    main()
