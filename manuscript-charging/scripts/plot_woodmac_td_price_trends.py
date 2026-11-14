#!/usr/bin/env python3
"""Reproduce Wood Mackenzie T&D equipment price index charts (dual panel).

Series values are visually digitized from the reference figure (Jan 2020 = 100),
at roughly quarterly anchors — not raw Wood Mackenzie data. Both panels share
the same y-axis limits (80–200).
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

REPO = Path(__file__).resolve().parents[1]
OUT_DIR = REPO / "analysis" / "figures"

# Colors matched to the reference chart (line + legend swatches).
COLORS = {
    "Distribution Transformer": "#4D203E",
    "Power Transformer": "#EE4D4D",
    "Generation Step Up Transformer": "#2E9A9B",
    "Circuit Breaker": "#F29F3A",
    "HV Switchgear": "#2A623D",
    "MV Switchgear": "#8B2942",
}

# (year as decimal, index Jan 2020 = 100) — tuned to reference PNG tick marks
ANCHORS: dict[str, list[tuple[float, float]]] = {
    "Distribution Transformer": [
        (2020.0, 100),
        (2021.0, 100),
        (2021.75, 101),
        (2022.0, 105),
        (2022.5, 120),
        (2023.0, 172),
        (2023.5, 178),
        (2024.0, 180),
        (2024.35, 179),
    ],
    "Power Transformer": [
        (2020.0, 100),
        (2020.75, 112),
        (2021.0, 118),
        (2021.5, 110),
        (2022.0, 108),
        (2022.5, 115),
        (2023.0, 168),
        (2023.75, 185),
        (2024.0, 190),
        (2024.35, 190),
    ],
    "Generation Step Up Transformer": [
        (2020.0, 100),
        (2022.0, 100),
        (2022.75, 102),
        (2023.0, 118),
        (2023.5, 128),
        (2024.0, 140),
        (2024.35, 142),
    ],
    "Circuit Breaker": [
        (2020.0, 100),
        (2022.0, 100),
        (2022.75, 101),
        (2023.0, 114),
        (2023.5, 125),
        (2024.0, 134),
        (2024.35, 136),
    ],
    "HV Switchgear": [
        (2020.0, 100),
        (2021.0, 103),
        (2022.0, 107),
        (2023.0, 116),
        (2024.0, 128),
        (2024.35, 132),
    ],
    "MV Switchgear": [
        (2020.0, 100),
        (2021.0, 104),
        (2022.0, 110),
        (2023.0, 122),
        (2024.0, 136),
        (2024.35, 142),
    ],
}

LEFT_SERIES = [
    "Distribution Transformer",
    "Power Transformer",
    "Generation Step Up Transformer",
]
RIGHT_SERIES = ["Circuit Breaker", "HV Switchgear", "MV Switchgear"]

Y_MIN, Y_MAX = 80, 200
Y_TICKS = np.arange(Y_MIN, Y_MAX + 1, 20)
X_MIN, X_MAX = 2020.0, 2024.35
X_TICKS = [2020, 2021, 2022, 2023, 2024]

TITLE = "Transformer (left) and T&D equipment (right) price trends"
Y_LABEL = "Indexed (Jan 2020 = 100)"
SOURCE = "Source: Wood Mackenzie"

TEXT_COLOR = "#4A5568"
SPINE_COLOR = "#606880"


def _interp_series(anchors: list[tuple[float, float]], x: np.ndarray) -> np.ndarray:
    years = np.array([a[0] for a in anchors], dtype=float)
    values = np.array([a[1] for a in anchors], dtype=float)
    return PchipInterpolator(years, values)(x)


def _style_axis(ax: plt.Axes) -> None:
    ax.set_xlim(X_MIN, X_MAX)
    ax.set_ylim(Y_MIN, Y_MAX)
    ax.set_yticks(Y_TICKS)
    ax.set_xticks(X_TICKS)
    ax.set_ylabel(Y_LABEL, color=TEXT_COLOR, fontsize=9)
    ax.tick_params(axis="both", colors=TEXT_COLOR, labelsize=8, length=3, width=0.8)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(SPINE_COLOR)
        ax.spines[side].set_linewidth(0.9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(False)


def _plot_panel(ax: plt.Axes, names: list[str], x: np.ndarray) -> None:
    for name in names:
        y = _interp_series(ANCHORS[name], x)
        ax.plot(
            x,
            y,
            color=COLORS[name],
            linewidth=2.0,
            label=name,
            solid_capstyle="round",
        )
    ax.legend(
        loc="upper left",
        frameon=False,
        fontsize=7.5,
        labelcolor=TEXT_COLOR,
        handlelength=2.2,
        borderaxespad=0.4,
    )
    _style_axis(ax)


def build_figure() -> plt.Figure:
    x = np.linspace(X_MIN, X_MAX, 200)

    fig, (ax_left, ax_right) = plt.subplots(
        1,
        2,
        figsize=(10.2, 3.35),
        dpi=150,
        facecolor="white",
        gridspec_kw={"wspace": 0.28},
    )

    _plot_panel(ax_left, LEFT_SERIES, x)
    _plot_panel(ax_right, RIGHT_SERIES, x)

    fig.suptitle(
        TITLE,
        fontsize=11,
        fontweight="normal",
        color=TEXT_COLOR,
        y=0.98,
        fontfamily="sans-serif",
    )
    fig.text(
        0.02,
        0.02,
        SOURCE,
        fontsize=7,
        color="#888888",
        ha="left",
        va="bottom",
        fontfamily="sans-serif",
    )
    fig.subplots_adjust(left=0.07, right=0.98, top=0.88, bottom=0.14)
    return fig


def _print_checkpoint_table() -> None:
    years = (2020.0, 2021.0, 2022.0, 2023.0, 2024.0, 2024.35)
    print("Index checkpoints (Jan 2020 = 100):")
    for name in LEFT_SERIES + RIGHT_SERIES:
        f = PchipInterpolator(
            [a[0] for a in ANCHORS[name]],
            [a[1] for a in ANCHORS[name]],
        )
        vals = ", ".join(f"{y:.0f}:{f(y):.0f}" for y in years)
        print(f"  {name}: {vals}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig = build_figure()
    png = OUT_DIR / "woodmac_td_price_trends_shared_y.png"
    pdf = OUT_DIR / "woodmac_td_price_trends_shared_y.pdf"
    fig.savefig(png, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Wrote {png}")
    print(f"Wrote {pdf}")
    _print_checkpoint_table()


if __name__ == "__main__":
    import sys

    if "--check" in sys.argv:
        _print_checkpoint_table()
        raise SystemExit(0)
    main()
