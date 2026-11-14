"""Write Level 3A alignment tables, figures, and a short findings note."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.extensions.tariffs.alignment import (
    STRONG_ALIGNMENT,
    TABLES,
    compute_alignment,
    national_x_reference,
    summarize,
)
from evload.extensions.tariffs.archetypes import ARCHETYPE_LABELS, ARCHETYPE_ORDER
from evload.paths import Paths

_tariffs = Paths().analysis_tariffs
FIG_DIR = _tariffs / "figures"
FINDINGS = _tariffs / "findings"
DPI = 300


def _save(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _histogram(frame: pd.DataFrame) -> None:
    signal = frame[frame["alignment_class"].isin(["strongly_positive", "positive", "non_positive"])]
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    ax.hist(signal["alignment_a"], bins=np.linspace(-1, 1, 21), color="#4C72B0", edgecolor="white")
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.axvline(STRONG_ALIGNMENT, color="#C44E52", linewidth=1.0, linestyle="--", label=f"Strong alignment ({STRONG_ALIGNMENT:.2f})")
    ax.set_xlabel(r"Alignment $A_u$ (peak-window mean relative price − outside mean)")
    ax.set_ylabel("Utilities")
    ax.set_title(f"Tariff alignment with 12:00–20:00 (hourly signal only, n={len(signal)})", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, "tariff_alignment_histogram")


def _by_archetype(frame: pd.DataFrame) -> None:
    signal = frame[frame["alignment_class"].isin(["strongly_positive", "positive", "non_positive"])].copy()
    keys = [key for key in ARCHETYPE_ORDER if key in set(signal["tariff_archetype"])]
    data = [signal.loc[signal["tariff_archetype"].eq(key), "alignment_a"].to_numpy() for key in keys]
    labels = [f"{ARCHETYPE_LABELS[key]}\n(n={len(values)})" for key, values in zip(keys, data)]
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    ax.boxplot(data, orientation="horizontal", tick_labels=labels, widths=0.55)
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.axvline(STRONG_ALIGNMENT, color="#C44E52", linewidth=1.0, linestyle="--")
    ax.set_xlabel(r"$A_u$")
    ax.set_title("Peak-window tariff alignment by archetype", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, "tariff_alignment_by_archetype")


def _x_reference(national: pd.DataFrame) -> None:
    if national.empty:
        return
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    x = national["smart_pct"].to_numpy()
    ax.plot(x, national["window_pct_vs_unmanaged"], marker="o", color="#C44E52", label="Peak window 12:00–20:00")
    ax.plot(x, national["annual_pct_vs_unmanaged"], marker="o", color="#4C72B0", label="Annual EV peak")
    ax.axhline(0, color="#333333", linewidth=0.6)
    ax.set_xticks(x)
    ax.set_xlabel("X  (share on max_delay; not set by A_u)")
    ax.set_ylabel("2050 national sum vs X = 0 (%)")
    ax.set_title("Existing EVI-Pro response at S = 1.00 (min_delay / max_delay blend)", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, "tariff_alignment_existing_x_response")


def _findings(summary: dict, national: pd.DataFrame) -> None:
    FINDINGS.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Level 3A — tariff alignment and existing X scenarios",
        "",
        "The summer peak window (12:00–20:00 local time) is defined in `config/methodology.yaml` from the grid analysis. It is not taken from any tariff.",
        "",
        "For each utility with a plotted hourly price vector, the normalized signal $p$ is the within-utility relative price (0 = that day's minimum, 1 = that day's maximum). Alignment is",
        "",
        r"$$A_u = \overline{p}_{u,12:00-20:00} - \overline{p}_{u,\mathrm{outside}}.$$",
        "",
        "Hours 12 through 19 are inside the window; the other sixteen hours are outside. $A_u > 0$ means the tariff is more expensive in the same hours the grid analysis treats as consequential. $A_u \\ge 0.25$ is reported as **strongly positive** (a material gap on the 0–1 scale). That cutoff is not a participation rate.",
        "",
        "## What $A_u$ is for",
        "",
        "A positive $A_u$ is evidence that a charging-time price signal exists and points the same direction as delayed charging. It does **not** set $X$.",
        "",
        "$X \\in \\{0, 0.25, 0.50, 0.75, 1.00\\}$ remains the share of customers whose residential and workplace charging follows EVI-Pro `max_delay` rather than `min_delay`. The pipeline still uses",
        "",
        r"$$\mathrm{load}(X) = (1-X)\,\mathrm{min\_delay} + X\,\mathrm{max\_delay}.$$",
        "",
        "Chain used here:",
        "",
        "1. Published utility tariff (Level 2 hourly profile).",
        "2. Peak-period alignment $A_u$.",
        "3. Evidence that a charging-time signal exists when $A_u$ is positive.",
        "4. $X$ as a sensitivity on how many customers respond.",
        "5. Existing national peak-window results at $S = 1.00$ (already computed; not refit from $A_u$).",
        "",
        "## Alignment results",
        "",
        f"- Utilities: **{summary['n_utilities']}**",
        f"- With an hourly profile: **{summary['n_with_profile']}**",
        f"- With a within-day signal: **{summary['n_with_hourly_signal']}**",
        f"- Median $A_u$ among the signal set: **{summary['median_a_hourly_signal']}**",
        f"- Share of the signal set with $A_u > 0$: **{summary['share_positive_among_signal']}**",
        f"- Share of the signal set with $A_u \\ge {STRONG_ALIGNMENT}$: **{summary['share_strongly_positive_among_signal']}**",
        f"- Share of 2050 $S=1.00$ allocation polygons on a utility with $A_u > 0$: **{summary['share_substations_positive_a']}** ({summary['n_substations_2050_s100']:,} polygons in the allocation; the peak-window profile set is 37,010)",
        f"- Share of those polygons on a utility with $A_u \\ge {STRONG_ALIGNMENT}$: **{summary['share_substations_strongly_positive_a']}**",
        "",
        "Class counts: " + ", ".join(f"{key}={value}" for key, value in summary["alignment_class_counts"].items()) + ".",
        "",
        "## Existing X results (unchanged)",
        "",
        "National non-coincident sums in 2050 at $S = 1.00$, from `analysis/tables/peak_window_national_response_S100.parquet`.",
        "",
    ]
    if not national.empty:
        lines.append("| X | Annual peak vs X=0 | Peak-window vs X=0 |")
        lines.append("| ---: | ---: | ---: |")
        for _, row in national.iterrows():
            lines.append(
                f"| {row['smart_pct']:.2f} | {row['annual_pct_vs_unmanaged']:+.1f}% | {row['window_pct_vs_unmanaged']:+.1f}% |"
            )
        lines.append("")
        lines.append(
            "Peak-window load falls as more customers move from `min_delay` to `max_delay`. "
            "The annual EV peak falls through $X = 0.50$ and then rebounds at $X = 1.00$ because delayed charging creates a morning coincidence peak. "
            "That rebound is why $X$ stays a sensitivity rather than a tariff-optimal setpoint."
        )
    lines.append("")
    (FINDINGS / "level3a_alignment.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    utilities = pd.read_parquet(TABLES / "consolidated_utility_tariffs.parquet")
    frame = compute_alignment(utilities)
    summary = summarize(frame)
    national = national_x_reference()
    TABLES.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(TABLES / "tariff_alignment.parquet", index=False)
    frame.to_csv(TABLES / "tariff_alignment.csv", index=False)
    if not national.empty:
        national.to_csv(TABLES / "tariff_alignment_x_reference_2050.csv", index=False)
    (TABLES / "tariff_alignment_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    _histogram(frame)
    _by_archetype(frame)
    _x_reference(national)
    _findings(summary, national)
    print(json.dumps({k: summary[k] for k in summary if k != "alignment_by_archetype_hourly_signal"}, indent=2))


if __name__ == "__main__":
    main()
