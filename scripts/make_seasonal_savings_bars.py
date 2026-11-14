"""Grouped bars of 2050 national summer and winter charging savings.

Reads the audited seasonal table. The x-axis label is unhyphenated.
Writes only under data/outputs/figures/no hyphen/.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.figures.style import apply_style, save_figure, save_plot_data

SOURCE = ROOT / "chatgpt analysis" / "tariff_audit" / "annual_and_seasonal_scenarios.csv"
DEST = ROOT / "data" / "outputs" / "figures" / "no hyphen"
SUMMER = "#BD743B"
WINTER = "#315C87"


def seasonal_totals() -> pd.DataFrame:
    frame = pd.read_csv(SOURCE)
    use = frame[
        frame["method"].eq("primary_corrected_equal_energy")
        & frame["sample"].eq("all_185")
        & frame["year"].eq(2050)
        & frame["adoption_scenario_pct"].eq(100)
        & frame["period"].isin(["summer_JJA", "winter_DJF"])
    ].copy()
    use["billion"] = use["extrapolated_national_period_savings_usd"] / 1e9
    return use.sort_values(["period", "managed_charging_pct"])


def main() -> None:
    apply_style()
    totals = seasonal_totals()
    xs = [0, 25, 50, 75, 100]
    summer = [
        float(totals.loc[(totals["period"].eq("summer_JJA")) & (totals["managed_charging_pct"].eq(x)), "billion"].iloc[0])
        for x in xs
    ]
    winter = [
        float(totals.loc[(totals["period"].eq("winter_DJF")) & (totals["managed_charging_pct"].eq(x)), "billion"].iloc[0])
        for x in xs
    ]
    x = np.arange(len(xs))
    width = 0.36

    fig, ax = plt.subplots(figsize=(8.4, 4.15))
    summer_bars = ax.bar(x - width / 2, summer, width, color=SUMMER, label="Summer (JJA)", zorder=3)
    winter_bars = ax.bar(x + width / 2, winter, width, color=WINTER, label="Winter (DJF)", zorder=3)
    for bars in (summer_bars, winter_bars):
        for bar in bars:
            height = bar.get_height()
            if height <= 0:
                continue
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                height + 0.12,
                f"{height:.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color="#222222",
            )
    ax.set_xticks(x)
    ax.set_xticklabels([f"{v}%" for v in xs])
    ax.set_xlim(-0.6, len(xs) - 0.4)
    ax.set_ylim(0, 8.7)
    ax.set_yticks(range(0, 9))
    ax.set_xlabel("Managed charging participation")
    ax.set_ylabel("Seasonal national savings potential ($ billion)")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.6, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_axisbelow(True)
    fig.tight_layout()

    images = DEST / "images"
    images.mkdir(parents=True, exist_ok=True)
    stem = images / "seasonal_national_savings_jja_djf"
    save_figure(fig, stem, plt, pdf_dir=DEST / "pdf", svg_dir=DEST / "svg")
    plotted = pd.DataFrame(
        {
            "managed_charging_pct": xs + xs,
            "season": ["summer_JJA"] * len(xs) + ["winter_DJF"] * len(xs),
            "billion": summer + winter,
        }
    )
    save_plot_data(plotted, stem, data_dir=DEST / "data")
    print(DEST / "pdf" / "seasonal_national_savings_jja_djf.pdf")


if __name__ == "__main__":
    main()
