"""Manuscript-facing writeups for the utility-ownership comparison."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

PRIMARY = ("investor_owned", "cooperative", "municipal")
LABEL = {
    "investor_owned": "investor-owned",
    "cooperative": "cooperative",
    "municipal": "municipal",
}


def _s1x0(metrics: pd.DataFrame, year: int) -> pd.DataFrame:
    return metrics[
        (metrics["year"] == int(year))
        & np.isclose(metrics["scenario"], 1.0)
        & np.isclose(metrics["smart_pct"], 0.0)
        & metrics["ownership_class"].isin(PRIMARY)
    ].set_index("ownership_class")


def _fmt(row: pd.Series, col: str, fmt: str) -> str:
    return f"{float(row[col]):{fmt}}"


def write_findings(
    path: Path,
    *,
    crosswalk: pd.DataFrame,
    metrics: pd.DataFrame,
    managed: pd.DataFrame,
    delay: pd.DataFrame,
    figure_c_skipped: bool,
    sim: dict,
    n_unmatched_substations: int,
) -> None:
    m2050 = _s1x0(metrics, 2050)
    m2040 = _s1x0(metrics, 2040)
    m2030 = _s1x0(metrics, 2030)
    n_net = 37130

    def trio(frame: pd.DataFrame, col: str, fmt: str) -> str:
        return "; ".join(f"{LABEL[o]} {_fmt(frame.loc[o], col, fmt)}" for o in PRIMARY if o in frame.index)

    rebound = managed[
        (managed["year"] == 2050)
        & (managed["scenario"] == 1.0)
        & np.isclose(managed["smart_pct"], 1.0)
        & managed["ownership_class"].isin(PRIMARY)
    ].set_index("ownership_class")
    x50 = managed[
        (managed["year"] == 2050)
        & (managed["scenario"] == 1.0)
        & np.isclose(managed["smart_pct"], 0.50)
        & managed["ownership_class"].isin(PRIMARY)
    ].set_index("ownership_class")

    lines = [
        "# Utility-type comparison findings",
        "",
        "Quantitative comparison from national Voronoi substation outputs (`substation_metrics.parquet`) "
        "with ownership from EIA Form 861 Frame (2024 data year; 2023 Frame fallback for IDs absent in 2024), "
        "joined to Appendix B utilities via `eia_id` (= `SERVICE`). No new adoption or charging simulations.",
        "",
        "## Coverage and classification",
        "",
        f"- Appendix B utilities in the crosswalk: **{len(crosswalk):,}** unique EIA IDs (no duplicate identifiers).",
        f"- Modeled in the Voronoi network: **{int(crosswalk['in_modeled_network'].sum()):,}** utilities; "
        f"**{int(crosswalk['n_substations'].sum()):,}** substations (national total 37,130).",
        f"- Appendix B utilities with **zero** modeled substations: **{int((~crosswalk['in_modeled_network']).sum()):,}**.",
        f"- EIA name mismatches (ID matched, normalized name differs): "
        f"**{int((crosswalk['eia_match_status'] == 'eia_id_name_mismatch').sum()):,}** "
        "(AES Indiana / Indianapolis Power & Light; CORE Electric Cooperative / Intermountain Rural).",
        f"- Other EIA ownership (federal, state, political subdivision): "
        f"**{int(crosswalk['ownership_class'].eq('other').sum()):,}** utilities, retained separately.",
        f"- Unmatched to EIA Frame 2024/2023: **{int(crosswalk['ownership_class'].eq('unmatched').sum()):,}** "
        f"utilities (**{n_unmatched_substations:,}** substations).",
        "",
        "## Representation (modeled network)",
        "",
        f"- Investor-owned: **{int(m2050.loc['investor_owned', 'n_utilities'])}** utilities, "
        f"**{int(m2050.loc['investor_owned', 'n_substations']):,}** substations "
        f"({float(m2050.loc['investor_owned', 'pct_substations_of_modeled']):.1f}% of {n_net:,}).",
        f"- Cooperative: **{int(m2050.loc['cooperative', 'n_utilities'])}** utilities, "
        f"**{int(m2050.loc['cooperative', 'n_substations']):,}** substations "
        f"({float(m2050.loc['cooperative', 'pct_substations_of_modeled']):.1f}%).",
        f"- Municipal: **{int(m2050.loc['municipal', 'n_utilities'])}** utilities, "
        f"**{int(m2050.loc['municipal', 'n_substations']):,}** substations "
        f"({float(m2050.loc['municipal', 'pct_substations_of_modeled']):.1f}%).",
        "",
        "## Peak additions at \(S = 1.00\), \(X = 0\)",
        "",
        f"- **2030 median / P90 / P99 [MW]:** IOU {_fmt(m2030.loc['investor_owned'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2030.loc['investor_owned'], 'peak_mw_p90', '.2f')} / {_fmt(m2030.loc['investor_owned'], 'peak_mw_p99', '.2f')}; "
        f"cooperative {_fmt(m2030.loc['cooperative'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2030.loc['cooperative'], 'peak_mw_p90', '.2f')} / {_fmt(m2030.loc['cooperative'], 'peak_mw_p99', '.2f')}; "
        f"municipal {_fmt(m2030.loc['municipal'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2030.loc['municipal'], 'peak_mw_p90', '.2f')} / {_fmt(m2030.loc['municipal'], 'peak_mw_p99', '.2f')}.",
        f"- **2040 median / P90 / P99 [MW]:** IOU {_fmt(m2040.loc['investor_owned'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2040.loc['investor_owned'], 'peak_mw_p90', '.2f')} / {_fmt(m2040.loc['investor_owned'], 'peak_mw_p99', '.2f')}; "
        f"cooperative {_fmt(m2040.loc['cooperative'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2040.loc['cooperative'], 'peak_mw_p90', '.2f')} / {_fmt(m2040.loc['cooperative'], 'peak_mw_p99', '.2f')}; "
        f"municipal {_fmt(m2040.loc['municipal'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2040.loc['municipal'], 'peak_mw_p90', '.2f')} / {_fmt(m2040.loc['municipal'], 'peak_mw_p99', '.2f')}.",
        f"- **2050 median / P90 / P99 [MW]:** IOU {_fmt(m2050.loc['investor_owned'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2050.loc['investor_owned'], 'peak_mw_p90', '.2f')} / {_fmt(m2050.loc['investor_owned'], 'peak_mw_p99', '.2f')}; "
        f"cooperative {_fmt(m2050.loc['cooperative'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2050.loc['cooperative'], 'peak_mw_p90', '.2f')} / {_fmt(m2050.loc['cooperative'], 'peak_mw_p99', '.2f')}; "
        f"municipal {_fmt(m2050.loc['municipal'], 'peak_mw_median', '.2f')} / "
        f"{_fmt(m2050.loc['municipal'], 'peak_mw_p90', '.2f')} / {_fmt(m2050.loc['municipal'], 'peak_mw_p99', '.2f')}.",
        f"- **2050 share exceeding 1 / 2.5 / 5 / 10 / 25 MW [% of class]:** "
        f"IOU {_fmt(m2050.loc['investor_owned'], 'pct_substations_above_1_mw', '.1f')} / "
        f"{_fmt(m2050.loc['investor_owned'], 'pct_substations_above_2.5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['investor_owned'], 'pct_substations_above_5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['investor_owned'], 'pct_substations_above_10_mw', '.1f')} / "
        f"{_fmt(m2050.loc['investor_owned'], 'pct_substations_above_25_mw', '.1f')}; "
        f"cooperative {_fmt(m2050.loc['cooperative'], 'pct_substations_above_1_mw', '.1f')} / "
        f"{_fmt(m2050.loc['cooperative'], 'pct_substations_above_2.5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['cooperative'], 'pct_substations_above_5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['cooperative'], 'pct_substations_above_10_mw', '.1f')} / "
        f"{_fmt(m2050.loc['cooperative'], 'pct_substations_above_25_mw', '.1f')}; "
        f"municipal {_fmt(m2050.loc['municipal'], 'pct_substations_above_1_mw', '.1f')} / "
        f"{_fmt(m2050.loc['municipal'], 'pct_substations_above_2.5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['municipal'], 'pct_substations_above_5_mw', '.1f')} / "
        f"{_fmt(m2050.loc['municipal'], 'pct_substations_above_10_mw', '.1f')} / "
        f"{_fmt(m2050.loc['municipal'], 'pct_substations_above_25_mw', '.1f')}.",
        "",
        "## Energy throughput and EV allocation (2050, \(S = 1.00\), \(X = 0\))",
        "",
        f"- **Aggregate GWh/year:** IOU {_fmt(m2050.loc['investor_owned'], 'energy_gwh_total', ',.0f')}; "
        f"cooperative {_fmt(m2050.loc['cooperative'], 'energy_gwh_total', ',.0f')}; "
        f"municipal {_fmt(m2050.loc['municipal'], 'energy_gwh_total', ',.0f')}.",
        f"- **Median / P90 GWh/year per substation:** {trio(m2050, 'energy_gwh_median', '.1f')} (median); "
        f"{trio(m2050, 'energy_gwh_p90', '.1f')} (P90).",
        f"- **Median EVs per substation:** {trio(m2050, 'ev_count_median', ',.0f')}.",
        f"- **Median peak kW per EV:** {trio(m2050, 'median_peak_kw_per_ev', '.3f')} "
        "(essentially identical; peak differences track EV counts, not a different per-vehicle load).",
        "",
        "## Managed charging",
        "",
        "- Median peak change vs \(X = 0\) at \(X = 0.50\) (2050): "
        + "; ".join(
            f"{LABEL[o]} {_fmt(x50.loc[o], 'median_pct_change_vs_x0', '+.1f')}%"
            for o in PRIMARY
            if o in x50.index
        )
        + ".",
        "- Median rebound at \(X = 1.00\) (2050): "
        + "; ".join(
            f"{LABEL[o]} {_fmt(rebound.loc[o], 'median_pct_change_vs_x0', '+.1f')}%"
            for o in PRIMARY
            if o in rebound.index
        )
        + ".",
        (
            f"- Normalized response is **not** materially different across ownership types "
            f"(max spread in median percent change at any \(X\): **{sim['max_median_spread_pp']:.2f}** percentage points). "
            "Figure C omitted."
            if figure_c_skipped
            else f"- Managed-charging response differs (max median spread **{sim['max_median_spread_pp']:.1f}** pp); see Figure C."
        ),
    ]
    if not delay.empty:
        d5 = delay[delay["threshold_mw"] == 5.0]
        parts = [
            f"{LABEL.get(r['ownership_class'], r['ownership_class'])} {r['share_delayed_ge_5_years']:.1f}%"
            for _, r in d5.iterrows()
            if r["ownership_class"] in PRIMARY
        ]
        if parts:
            lines.append(
                "- Share of unmanaged 5 MW crossers delayed ≥5 years at \(X = 0.50\): " + "; ".join(parts) + "."
            )

    lines += [
        "",
        "## Answers to the Section 3.4 questions",
        "",
        "**1. Which category has larger absolute peak additions, and does that reflect substation size or EV allocation?** "
        "Municipal substations have the largest additions (2050 median 13.1 MW vs 3.1 MW IOU and 2.4 MW cooperative). "
        "Median peak kW per EV is ~0.89–0.90 in all three classes. Median EVs per municipal substation are about "
        f"{float(m2050.loc['municipal', 'ev_count_median']) / float(m2050.loc['investor_owned', 'ev_count_median']):.1f}× "
        "the IOU median and "
        f"{float(m2050.loc['municipal', 'ev_count_median']) / float(m2050.loc['cooperative', 'ev_count_median']):.1f}× "
        "the cooperative median. The peak gap therefore tracks the model's EV allocation to denser municipal territories, "
        "not a different charging intensity.",
        "",
        "**2. Which category has the largest share crossing incremental peak-addition thresholds?** "
        "Municipal, at every threshold. In 2050, 75.2% of municipal substations exceed 5 MW and 28.2% exceed 25 MW, "
        "versus 37.3% and 5.9% (IOU) and 26.0% and 1.0% (cooperative). Denominator: substations in that ownership class.",
        "",
        "**3. Do managed-charging benefits differ by ownership?** "
        "No. Median percent peak change versus \(X = 0\) differs by less than 0.4 percentage points at every \(X\). "
        "The \(X = 1.00\) rebound is +16.6% to +16.8% in all three classes. Absolute MW reductions are larger where "
        "unmanaged peaks are larger, but the normalized profile response is the same library mix.",
        "",
        "**4. Are there meaningful energy-throughput differences?** "
        "Per substation, yes: municipal median 55.3 GWh/year versus 13.0 (IOU) and 9.9 (cooperative) in 2050. "
        "Nationally, IOUs still dominate aggregate energy because they serve 84.1% of modeled substations "
        f"({_fmt(m2050.loc['investor_owned'], 'energy_gwh_total', ',.0f')} GWh/year).",
        "",
        "**5. What is useful for planning, and what should not be generalized?** "
        "Useful: municipal territories in this sample concentrate more EVs per Voronoi polygon, so a larger *share* "
        "of their substations sit above descriptive MW addition thresholds; IOUs still contain most high-MW substations "
        "in count terms. Not to generalize: ownership is not a causal driver; ratings and base load are unavailable, "
        "so threshold exceedance is not overload; municipal \(n = 829\) and cooperative \(n = 2,862\) are much smaller "
        "than the IOU sample; 2,207 substations are `other` or `unmatched` and are excluded from Figures A–B.",
        "",
        "## Figure recommendation",
        "",
        "- **Include Figure A** (peak distributions by year) and **Figure B** (2050 threshold exceedance).",
        "- **Omit Figure C.** The three ownership classes share the same normalized \(X\) response.",
        "",
        "## Exclusions and denominators",
        "",
        "- Threshold shares use substations **in each ownership class**, not the full 37,130, unless a national share is stated.",
        "- Incremental MW thresholds describe modeled EV peak **additions**, not rated loading or overload.",
        "- Seven Appendix B utilities have `n_substations = 0` in the current national run.",
        "- `other` and `unmatched` are retained in the crosswalk and metrics but excluded from Figures A–B.",
        "",
    ]
    path.write_text("\n".join(lines))


def write_section_draft(path: Path, metrics: pd.DataFrame, sim: dict) -> None:
    m2050 = _s1x0(metrics, 2050)
    text = f"""# Manuscript-ready draft — Section 3.4

*About 250 words. Ownership is a classification, not a cause. Thresholds are incremental EV peak additions, not overloads. For review only; the Word manuscript was not edited.*

## 3.4 Differences by Utility Type

Appendix B utilities were classified with EIA Form 861 ownership (2024 Frame; 2023 fallback where needed) and joined to the modeled network on EIA utility ID. Of 215 utilities, 208 appear among the 37,130 Voronoi substations. Investor-owned utilities account for {int(m2050.loc['investor_owned', 'n_utilities'])} utilities and {int(m2050.loc['investor_owned', 'n_substations']):,} substations ({float(m2050.loc['investor_owned', 'pct_substations_of_modeled']):.1f}% of the network); cooperatives {int(m2050.loc['cooperative', 'n_utilities'])} and {int(m2050.loc['cooperative', 'n_substations']):,} ({float(m2050.loc['cooperative', 'pct_substations_of_modeled']):.1f}%); municipal utilities {int(m2050.loc['municipal', 'n_utilities'])} and {int(m2050.loc['municipal', 'n_substations']):,} ({float(m2050.loc['municipal', 'pct_substations_of_modeled']):.1f}%). Other and unmatched identifiers are excluded from the class-wise figures.

Under \(S = 1.00\) and \(X = 0\), municipal substations have larger peak additions than investor-owned or cooperative substations in 2030, 2040, and 2050 (Figure A). In 2050 the median addition is {_fmt(m2050.loc['municipal'], 'peak_mw_median', '.1f')} MW (P90 {_fmt(m2050.loc['municipal'], 'peak_mw_p90', '.1f')} MW) for municipal substations, versus {_fmt(m2050.loc['investor_owned'], 'peak_mw_median', '.1f')} MW (P90 {_fmt(m2050.loc['investor_owned'], 'peak_mw_p90', '.1f')} MW) and {_fmt(m2050.loc['cooperative'], 'peak_mw_median', '.1f')} MW (P90 {_fmt(m2050.loc['cooperative'], 'peak_mw_p90', '.1f')} MW). Median annual energy follows the same order ({_fmt(m2050.loc['municipal'], 'energy_gwh_median', '.1f')}, {_fmt(m2050.loc['investor_owned'], 'energy_gwh_median', '.1f')}, and {_fmt(m2050.loc['cooperative'], 'energy_gwh_median', '.1f')} GWh/year). Median peak kW per EV is ~0.89–0.90 in all three classes, so the gap tracks more EVs per municipal polygon rather than a different charging intensity.

The share of substations exceeding 1, 2.5, 5, 10, and 25 MW of incremental EV peak is highest for municipal utilities (Figure B). In 2050, {_fmt(m2050.loc['municipal'], 'pct_substations_above_5_mw', '.0f')}% of municipal substations exceed 5 MW and {_fmt(m2050.loc['municipal'], 'pct_substations_above_25_mw', '.0f')}% exceed 25 MW, compared with {_fmt(m2050.loc['investor_owned'], 'pct_substations_above_5_mw', '.0f')}% and {_fmt(m2050.loc['investor_owned'], 'pct_substations_above_25_mw', '.0f')}% (investor-owned) and {_fmt(m2050.loc['cooperative'], 'pct_substations_above_5_mw', '.0f')}% and {_fmt(m2050.loc['cooperative'], 'pct_substations_above_25_mw', '.0f')}% (cooperative). These are not overload rates.

Managed charging changes the peak by the same percentage in all three classes (about −17%, −28%, −7%, and +17% at \(X = 0.25\), 0.50, 0.75, and 1.00; maximum spread {sim['max_median_spread_pp']:.2f} percentage points). Absolute MW reductions are larger where unmanaged peaks are larger.

### Figure captions

**Figure A.** Distribution of annual peak EV load addition (MW) by utility ownership, \(S = 1.00\), \(X = 0\). Violin bodies show positive values on a logarithmic axis; bar, line, and point mark the interquartile range, median, and maximum. Sample sizes are investor-owned \(n = {int(m2050.loc['investor_owned', 'n_substations']):,}\), cooperative \(n = {int(m2050.loc['cooperative', 'n_substations']):,}\), and municipal \(n = {int(m2050.loc['municipal', 'n_substations']):,}\).

**Figure B.** Share of substations in each ownership class exceeding incremental EV peak-addition thresholds of 1, 2.5, 5, 10, and 25 MW in 2050 (\(S = 1.00\), \(X = 0\)). Denominator is the substations in that class. Thresholds are descriptive additions, not capacity ratings.
"""
    path.write_text(text)


def write_discussion(path: Path, metrics: pd.DataFrame) -> None:
    m2050 = _s1x0(metrics, 2050)
    text = f"""# Discussion paragraph (utility ownership)

The most important result for Section 3.4 is compositional rather than behavioral. Municipal substations in the modeled sample receive more EVs per Voronoi polygon (2050 median {float(m2050.loc['municipal', 'ev_count_median']):,.0f} versus {float(m2050.loc['investor_owned', 'ev_count_median']):,.0f} on investor-owned and {float(m2050.loc['cooperative', 'ev_count_median']):,.0f} on cooperative substations), so they show larger peak additions and a higher *share* of substations above the 5–25 MW descriptive thresholds. Peak kW per EV and the percent change in peak under managed charging are the same across classes, as expected from a shared charging-profile library. Investor-owned utilities still account for most of the national addition in aggregate ({float(m2050.loc['investor_owned', 'pct_substations_of_modeled']):.0f}% of substations). These contrasts are useful for describing where large incremental EV peaks concentrate in the current mapping; they should not be read as an effect of ownership, as evidence of overload, or as a property of all municipal or cooperative systems beyond this 215-utility Appendix B sample.
"""
    path.write_text(text)
