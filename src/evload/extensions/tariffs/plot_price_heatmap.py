"""Level 2 tariff figures: archetype mix and conditional hourly heatmaps.

Finding 1 — how common temporal pricing is (archetype counts, n=215).
Finding 2 — among utilities with an hourly price signal, whether expensive
hours align with the 12:00–20:00 system-peak window (normalized heatmap).

Does not modify charging profiles or pipeline outputs.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

from evload.extensions.tariffs.archetypes import ARCHETYPE_LABELS, ARCHETYPE_ORDER
from evload.paths import Paths

_tariffs = Paths().analysis_tariffs
TABLE_DIR = _tariffs / "tables"
FIG_DIR = _tariffs / "figures"
SYSTEM_PEAK = (12, 20)
CMAP = LinearSegmentedColormap.from_list("relative_price", ["#F7FBFF", "#6BAED6", "#08306B"])
PEAK_WINDOW_COLOR = "#D55E00"
DPI = 300


def _rel_cols() -> list[str]:
    return [f"relative_h{hour:02d}" for hour in range(24)]


def _draw_heatmap(matrix: pd.DataFrame, rel_cols: list[str], stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    grid = matrix[rel_cols].to_numpy(dtype=float)
    n_rows = len(matrix)
    height = max(4.5, min(18.0, 0.04 * n_rows + 1.8))
    fig, ax = plt.subplots(figsize=(6.8, height))
    im = ax.imshow(
        grid,
        aspect="auto",
        cmap=CMAP,
        vmin=0.0,
        vmax=1.0,
        interpolation="nearest",
        origin="upper",
    )
    lo, hi = SYSTEM_PEAK
    ax.add_patch(
        Rectangle(
            (lo - 0.5, -0.5),
            hi - lo,
            n_rows,
            fill=False,
            edgecolor=PEAK_WINDOW_COLOR,
            linewidth=1.6,
            zorder=4,
        )
    )
    ax.annotate(
        f"System peak window ({lo:02d}:00–{hi:02d}:00)",
        xy=((lo + hi) / 2 - 0.5, -0.5),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=PEAK_WINDOW_COLOR,
        annotation_clip=False,
    )
    hour_ticks = list(range(0, 25, 4))
    ax.set_xlim(-0.5, 23.5)
    ax.set_ylim(n_rows - 0.5, -0.5)
    ax.set_xticks([h - 0.5 for h in hour_ticks])
    ax.set_xticklabels([f"{h:02d}:00" for h in hour_ticks], fontsize=8.5)
    ax.set_xlabel("Hour of day (local time)", fontsize=9.5)
    if n_rows <= 40:
        ax.set_yticks(range(n_rows))
        ax.set_yticklabels(matrix["utility_name"].tolist(), fontsize=6)
        ax.set_ylabel("Utility", fontsize=9.5)
    else:
        ticks = [0, *range(19, n_rows, 20)]
        ax.set_yticks(ticks)
        ax.set_yticklabels([str(t + 1) for t in ticks], fontsize=8.5)
        ax.set_ylabel("Utility rank (ordered by hour of maximum price)", fontsize=9.5)
    ax.tick_params(direction="out", length=3, width=0.8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03, ticks=[0.0, 0.25, 0.5, 0.75, 1.0])
    cbar.set_label("Relative price (0 = daily minimum, 1 = daily maximum)", fontsize=9.5)
    cbar.ax.tick_params(labelsize=8.5, length=3, width=0.8)
    cbar.outline.set_visible(False)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _mean_profile(matrix: pd.DataFrame, rel_cols: list[str], stem: str, title: str) -> None:
    mean_rel = matrix[rel_cols].mean(axis=0).to_numpy(dtype=float)
    fig, ax = plt.subplots(figsize=(7.4, 1.35))
    grid = mean_rel.reshape(1, 24)
    im = ax.imshow(
        grid,
        aspect="auto",
        cmap=CMAP,
        vmin=0.0,
        vmax=1.0,
        interpolation="nearest",
        origin="upper",
    )
    lo, hi = SYSTEM_PEAK
    rect = Rectangle((lo - 0.5, -0.5), hi - lo, 1, fill=False, edgecolor=PEAK_WINDOW_COLOR, linewidth=1.4)
    ax.add_patch(rect)
    ax.set_yticks([0])
    ax.set_yticklabels([f"Mean (n={len(matrix)})"])
    ax.set_xticks([0, 4, 8, 12, 16, 20, 23])
    ax.set_xticklabels(["00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "23:00"])
    ax.set_xlabel("Hour of day")
    ax.set_title(title, fontsize=9, pad=8)
    ax.set_xlim(-0.5, 23.5)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    cbar = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.12, pad=0.35)
    cbar.set_label("Mean relative price (0 = min, 1 = max within each utility)")
    cbar.outline.set_visible(False)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.78, bottom=0.42)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _draw_archetype_bars(counts: dict[str, int]) -> None:
    keys = [key for key in ARCHETYPE_ORDER if counts.get(key, 0)]
    labels = [ARCHETYPE_LABELS[key] for key in keys]
    values = [counts[key] for key in keys]
    fig, ax = plt.subplots(figsize=(7.4, 0.45 * len(keys) + 1.2))
    y_pos = np.arange(len(keys))
    ax.barh(y_pos, values, color="#4C72B0", height=0.65)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("Number of study utilities (n=215)")
    ax.set_title("Residential tariff archetypes (Level 2 inventory)", fontsize=10, pad=10)
    for index, value in enumerate(values):
        ax.text(value + 0.6, index, str(value), va="center", fontsize=8)
    ax.set_xlim(0, max(values) * 1.12 + 1)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    stem = "tariff_archetype_distribution"
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _peak_in_system_window(row: pd.Series, rel_cols: list[str]) -> bool:
    values = row[rel_cols].to_numpy(dtype=float)
    peak_hour = int(np.argmax(values))
    lo, hi = SYSTEM_PEAK
    return lo <= peak_hour < hi


def _draw_temporal_summary(consolidated: pd.DataFrame) -> None:
    """Coarse split: flat vs temporal-tariff vs unresolved (n=215)."""
    flat = int((consolidated["tariff_archetype"] == "flat").sum())
    unresolved = int((consolidated["tariff_archetype"] == "unresolved").sum())
    temporal = int(consolidated["temporal_tariff_archetype"].sum())
    managed = int((consolidated["tariff_archetype"] == "managed_charging_no_ev_tariff").sum())
    labels = [
        "Temporal tariff\n(whole-home, EV, demand/CPP)",
        "Flat / non-time-varying",
        "Managed program\n(no EV tariff)",
        "Unresolved",
    ]
    values = [temporal, flat, managed, unresolved]
    colors = ["#C44E52", "#4C72B0", "#8172B2", "#CCB974"]
    fig, ax = plt.subplots(figsize=(7.4, 3.2))
    x = np.arange(len(labels))
    bars = ax.bar(x, values, color=colors, width=0.62)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("Utilities (n=215)")
    ax.set_title("Temporal pricing vs flat rates (study utilities)", fontsize=10, pad=10)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1.5, str(value), ha="center", fontsize=9)
    ax.set_ylim(0, max(values) * 1.15 + 5)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_temporal_vs_flat_summary")


def _draw_peak_hour_histogram(signal: pd.DataFrame, rel_cols: list[str]) -> None:
    peak_hours = signal.apply(lambda row: int(np.argmax(row[rel_cols].to_numpy(dtype=float))), axis=1)
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    bins = np.arange(-0.5, 24.5, 1)
    ax.hist(peak_hours, bins=bins, color="#4C72B0", edgecolor="white", linewidth=0.6)
    lo, hi = SYSTEM_PEAK
    ax.axvspan(lo - 0.5, hi - 0.5, color="#C44E52", alpha=0.18, label="System peak 12:00–20:00")
    in_window = int(((peak_hours >= lo) & (peak_hours < hi)).sum())
    ax.set_xlabel("Hour of maximum relative price (local clock)")
    ax.set_ylabel("Utilities")
    ax.set_title(
        f"Peak-price hour among utilities with hourly signal (n={len(signal)}; "
        f"{in_window} peaks inside system window)",
        fontsize=10,
        pad=10,
    )
    ax.set_xticks([0, 4, 8, 12, 16, 20, 23])
    ax.set_xticklabels(["00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "23:00"])
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_peak_hour_histogram")


def _draw_overlap_bars(signal: pd.DataFrame) -> None:
    overlap = signal["temporal_overlap_class"].fillna("unknown").replace("", "unknown")
    order = ["full", "partial", "none", "unknown"]
    labels = {
        "full": "All 12:00–20:00 hours\nat max price",
        "partial": "Partial overlap\nwith 12:00–20:00",
        "none": "No overlap",
        "unknown": "Not from USURDB\nschedule",
    }
    counts = overlap.value_counts().reindex(order, fill_value=0)
    fig, ax = plt.subplots(figsize=(7.4, 3.2))
    x = np.arange(len(order))
    ax.bar(x, counts.values, color=["#C44E52", "#DD8452", "#55A868", "#BBBBBB"], width=0.62)
    ax.set_xticks(x)
    ax.set_xticklabels([labels[key] for key in order], fontsize=8)
    ax.set_ylabel("Utilities")
    ax.set_title(
        f"USURDB summer TOU overlap with system peak (hourly-signal set, n={len(signal)})",
        fontsize=10,
        pad=10,
    )
    for index, value in enumerate(counts.values):
        if value:
            ax.text(index, value + 0.8, str(int(value)), ha="center", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_system_peak_overlap_bars")


def _draw_peak_alignment_by_archetype(signal: pd.DataFrame, rel_cols: list[str]) -> None:
    frame = signal.copy()
    frame["peak_in_window"] = frame.apply(lambda row: _peak_in_system_window(row, rel_cols), axis=1)
    keys = [key for key in ARCHETYPE_ORDER if key in frame["tariff_archetype"].values]
    labels = [ARCHETYPE_LABELS[key] for key in keys]
    aligned_pct: list[float] = []
    counts: list[int] = []
    for key in keys:
        subset = frame[frame["tariff_archetype"] == key]
        n = len(subset)
        counts.append(n)
        aligned_pct.append(100.0 * subset["peak_in_window"].mean() if n else 0.0)
    fig, ax = plt.subplots(figsize=(7.4, 0.42 * len(keys) + 1.4))
    y = np.arange(len(keys))
    ax.barh(y, aligned_pct, color="#4C72B0", height=0.55)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Share with peak relative price hour in 12:00–20:00 (%)")
    ax.set_title("Peak-hour alignment by archetype (hourly-signal utilities only)", fontsize=10, pad=10)
    for index, (pct, n) in enumerate(zip(aligned_pct, counts)):
        ax.text(pct + 1.2, index, f"{pct:.0f}% (n={n})", va="center", fontsize=8)
    ax.set_xlim(0, 105)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_peak_alignment_by_archetype")


def _draw_signal_archetype_bars(signal: pd.DataFrame) -> None:
    counts = signal["tariff_archetype"].value_counts()
    keys = [key for key in ARCHETYPE_ORDER if counts.get(key, 0)]
    labels = [ARCHETYPE_LABELS[key] for key in keys]
    values = [int(counts[key]) for key in keys]
    fig, ax = plt.subplots(figsize=(7.4, 0.45 * len(keys) + 1.2))
    y = np.arange(len(keys))
    ax.barh(y, values, color="#55A868", height=0.62)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel(f"Utilities with hourly price signal (n={len(signal)})")
    ax.set_title("Archetypes among utilities plotted on the hourly heatmap", fontsize=10, pad=10)
    for index, value in enumerate(values):
        ax.text(value + 0.5, index, str(value), va="center", fontsize=8)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_hourly_signal_archetype_bars")


def _draw_evidence_basis(consolidated: pd.DataFrame) -> None:
    """What each adopted TOU status actually rests on."""
    labels = {
        "primary_source_fact_check": "Primary-source fact check",
        "primary_source_research": "Primary-source research",
        "database_record_present": "USURDB record present",
        "database_absence_corroborated": "USURDB absence,\ncorroborated",
        "database_absence_only": "USURDB absence only\n(no TOU found)",
        "screening_only": "Screening workbook only",
        "unresolved": "Unresolved",
    }
    counts = consolidated["evidence_basis"].value_counts()
    keys = [key for key in labels if counts.get(key, 0)]
    values = [int(counts[key]) for key in keys]
    colors = {
        "primary_source_fact_check": "#2A6F4E",
        "primary_source_research": "#55A868",
        "database_record_present": "#4C72B0",
        "database_absence_corroborated": "#DD8452",
        "database_absence_only": "#C44E52",
        "screening_only": "#CCB974",
        "unresolved": "#999999",
    }
    fig, ax = plt.subplots(figsize=(7.4, 0.5 * len(keys) + 1.3))
    y = np.arange(len(keys))
    ax.barh(y, values, color=[colors[key] for key in keys], height=0.62)
    ax.set_yticks(y)
    ax.set_yticklabels([labels[key] for key in keys], fontsize=8)
    ax.set_xlabel(f"Utilities (n={len(consolidated)})")
    ax.set_title("Evidence behind each adopted TOU classification", fontsize=10, pad=10)
    for index, value in enumerate(values):
        ax.text(value + 0.8, index, str(value), va="center", fontsize=8)
    ax.set_xlim(0, max(values) * 1.12 + 2)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_fig(fig, "tariff_evidence_basis")


def _save_fig(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    consolidated = pd.read_parquet(TABLE_DIR / "consolidated_utility_tariffs.parquet")
    rel_cols = _rel_cols()
    if "tariff_archetype" not in consolidated.columns:
        raise SystemExit("Run consolidate_level2.py first (assigns tariff_archetypes).")

    archetype_counts = consolidated["tariff_archetype"].value_counts().to_dict()
    _draw_archetype_bars(archetype_counts)
    _draw_temporal_summary(consolidated)
    _draw_evidence_basis(consolidated)

    with_profile = consolidated.dropna(subset=["relative_h00"]).copy()
    signal = with_profile[with_profile["has_hourly_price_signal"]].copy()
    signal = signal.sort_values(["peak_hour", "utility_name"]).reset_index(drop=True)

    plotted = signal[
        [
            "eia_id",
            "utility_name",
            "tariff_archetype",
            "tariff_archetype_label",
            "adopted_tou",
            "adopted_layer",
            "profile_source",
            "profile_spread",
            "has_hourly_price_signal",
            "temporal_tariff_archetype",
            "peak_hour",
            "temporal_overlap_class",
            *rel_cols,
        ]
    ]
    plotted.to_parquet(TABLE_DIR / "consolidated_hourly_relative_price.parquet", index=False)

    temporal_signal = signal[signal["temporal_tariff_archetype"]].copy().reset_index(drop=True)

    _draw_heatmap(signal, rel_cols, "tariff_hourly_price_signal_heatmap")
    _mean_profile(
        signal,
        rel_cols,
        "tariff_mean_relative_price_by_hour",
        "Mean relative price by hour (utilities with hourly signal only)",
    )

    if not temporal_signal.empty:
        _draw_heatmap(temporal_signal, rel_cols, "tariff_temporal_hourly_signal_heatmap")
        _mean_profile(
            temporal_signal,
            rel_cols,
            "tariff_mean_relative_price_temporal_only",
            "Mean relative price (temporal-tariff archetypes with hourly signal)",
        )

    _draw_peak_hour_histogram(signal, rel_cols)
    _draw_overlap_bars(signal)
    _draw_peak_alignment_by_archetype(signal, rel_cols)
    _draw_signal_archetype_bars(signal)

    peak_aligned = int(signal.apply(lambda row: _peak_in_system_window(row, rel_cols), axis=1).sum())
    overlap_full = int(signal["temporal_overlap_class"].eq("full").sum())
    overlap_partial = int(signal["temporal_overlap_class"].eq("partial").sum())
    contained = int(signal["temporal_high_price_contained_in_12_20"].fillna(False).sum())

    meta = {
        "finding_1": "Archetype counts describe how common temporal pricing forms are across all 215 utilities.",
        "finding_2": "Heatmaps include only utilities whose plotted profile has a within-day price signal (≥ $0.01/kWh spread).",
        "n_study_utilities": int(len(consolidated)),
        "archetype_counts": {key: int(archetype_counts.get(key, 0)) for key in ARCHETYPE_ORDER},
        "n_with_hourly_price_signal": int(len(signal)),
        "n_temporal_archetype_with_signal": int(len(temporal_signal)),
        "n_peak_hour_in_system_window_12_20": peak_aligned,
        "n_usurdb_overlap_full_among_signal": overlap_full,
        "n_usurdb_overlap_partial_among_signal": overlap_partial,
        "n_usurdb_high_price_contained_in_12_20_among_signal": contained,
        "profile_source_counts_among_signal": signal["profile_source"].value_counts(dropna=False).to_dict(),
        "archetype_counts_among_signal": signal["tariff_archetype"].value_counts().to_dict(),
        "qa": {
            "evidence_basis_counts": consolidated["evidence_basis"].value_counts().to_dict(),
            "n_source_conflicts_resolved_by_ranking": int(consolidated["source_conflict"].sum()),
            "n_yes_needing_confirmation": int(consolidated["needs_confirmation"].sum()),
            "n_spot_checked_against_primary_source": int(consolidated["spot_checked"].sum()),
            "n_study_state_corrected": int(consolidated["study_state_corrected"].sum()),
            "n_profile_window_mismatch": int(consolidated["profile_window_mismatch"].sum()),
            "profile_window_mismatch_utilities": consolidated.loc[
                consolidated["profile_window_mismatch"], "utility_name"
            ].tolist(),
            "n_entity_caveats": int(consolidated["entity_caveat"].notna().sum()),
            "n_non_retail": int((~consolidated["is_retail_utility"]).sum()),
        },
        "normalization": "Row-normalized summer weekday energy price (USURDB) or 0/0.5/1 research window when verified and disagreeing with USURDB",
        "hourly_signal_rule": "max(relative_h) - min(relative_h) >= 0.01 on the consolidated plotted profile",
        "system_peak_window": "12:00-20:00 outlined on heatmaps",
        "figures": [
            "tariff_archetype_distribution",
            "tariff_temporal_vs_flat_summary",
            "tariff_hourly_price_signal_heatmap",
            "tariff_temporal_hourly_signal_heatmap",
            "tariff_mean_relative_price_by_hour",
            "tariff_mean_relative_price_temporal_only",
            "tariff_peak_hour_histogram",
            "tariff_system_peak_overlap_bars",
            "tariff_peak_alignment_by_archetype",
            "tariff_hourly_signal_archetype_bars",
        ],
        "deprecated_figures": [
            "tariff_relative_price_heatmap_all_utilities (forced all matched utilities into normalization)",
            "tariff_relative_price_heatmap_tou_utilities (TOU label without requiring hourly signal)",
        ],
    }
    summary_path = TABLE_DIR / "tariff_archetype_summary.json"
    if summary_path.exists():
        meta["archetype_summary_file"] = str(summary_path.name)
    (FIG_DIR / "heatmap_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: v for k, v in meta.items() if k != "deprecated_figures"}, indent=2))


if __name__ == "__main__":
    main()
