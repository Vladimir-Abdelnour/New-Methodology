"""Central publication typography, color, and export settings."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

DPI_PNG = 300
PDF_FONTTYPE = 42  # TrueType, editable in Illustrator

FIG_W = 11.0
FIG_H_FIVE_MAP = 8.4
FIG_H_FOUR_MAP = 7.8
FIG_H_THREE_MAP = 4.6
FIG_H_TEN_MAP = 16.2
FIG_H_CHART = 5.2
FIG_H_SCURVE = 8.8
FIG_H_PROFILES = 9.2
FIG_H_BARS = 7.4

# Sequential palettes — never rainbow/jet.
CMAP_ADOPTION_RATE = "YlOrRd"
CMAP_ADOPTION_COUNT = "YlGnBu"
CMAP_INCOME = "YlGn"
CMAP_EDUCATION = "Purples"
CMAP_INCENTIVE = "Oranges"
CMAP_PEAK = "YlOrRd"
CMAP_DEFERRAL = "PuBu"

# Okabe–Ito, colorblind-safe.
SCENARIO_COLOR = {
    0.20: "#E69F00",
    0.40: "#56B4E9",
    0.60: "#009E73",
    0.80: "#0072B2",
    1.00: "#D55E00",
}
CHARGING_COLOR = {
    0.0: "#0072B2",
    0.25: "#56B4E9",
    0.50: "#009E73",
    0.75: "#E69F00",
    1.0: "#D55E00",
}
TRACT_CURVE_COLORS = [
    "#0072B2",
    "#D55E00",
    "#009E73",
    "#CC79A7",
    "#E69F00",
    "#56B4E9",
    "#000000",
    "#F0E442",
    "#882255",
]

STATE_OUTLINE = "#4a4a4a"
LAND_NODATA = "#e6e6e6"
OCEAN = "#ffffff"
INSET_SPINE = "#8a8a8a"

SCENARIOS = (0.20, 0.40, 0.60, 0.80, 1.00)
SCENARIO_LABELS = {0.20: "S20", 0.40: "S40", 0.60: "S60", 0.80: "S80", 1.00: "S100"}
SMART_X = (0.0, 0.25, 0.50, 0.75, 1.00)
FORECAST_YEARS = (2025, 2030, 2035, 2040, 2045, 2050)
MAP_YEARS = (2025, 2030, 2040, 2050)
COMPARE_YEARS = (2025, 2030, 2035, 2040, 2050)
HIGH_ADOPTION = 1.00

MAIN_ADOPTION_SCENARIOS = (0.60, 1.00)


def apply_style() -> None:
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": PDF_FONTTYPE,
            "ps.fonttype": PDF_FONTTYPE,
            "axes.linewidth": 0.8,
            "axes.unicode_minus": False,
        }
    )


def maybe_mpl():
    apply_style()
    import matplotlib.pyplot as plt

    return plt


def scenario_corner_label(s: float) -> str:
    """Paper notation for subplot corners: 'S = 0.20'."""
    return f"S = {float(s):.2f}"


def charging_name(x: float) -> str:
    if abs(float(x)) < 1e-12:
        return "Regular"
    pct = int(round(float(x) * 100))
    return f"Smart {pct}%"


def scenario_series_name(s: float) -> str:
    return SCENARIO_LABELS.get(float(s), f"S{int(round(float(s) * 100))}")


def save_figure(fig, stem: Path, plt) -> dict[str, Path]:
    """Write publication PNG and PDF. Returns output paths."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    png = stem.with_suffix(".png")
    pdf = stem.with_suffix(".pdf")
    fig.savefig(png, dpi=DPI_PNG, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return {"png": png, "pdf": pdf}


def save_plot_data(df, stem: Path) -> Path:
    out = Path(stem).with_suffix(".parquet")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    return out


def inspect_count_scale(values: np.ndarray) -> tuple[str, float, float]:
    """Return ('linear'|'log', vmin, vmax) for a shared EV-count color scale."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        return "linear", 0.0, 1.0
    vmin_lin, vmax = float(np.nanmin(v)), float(np.nanmax(v))
    p50, p99 = float(np.quantile(v, 0.50)), float(np.quantile(v, 0.99))
    if p50 > 0 and (p99 / p50) >= 8.0:
        vmin = max(1.0, float(np.quantile(v, 0.01)))
        return "log", vmin, max(vmax, vmin * 10.0)
    return "linear", 0.0, vmax if vmax > vmin_lin else vmax + 1.0


def inspect_peak_scale(values_mw: np.ndarray) -> tuple[str, float, float]:
    v = np.asarray(values_mw, dtype=float)
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        return "log", 0.05, 10.0
    p99 = float(np.quantile(v, 0.99))
    vmin = max(0.05, float(np.quantile(v, 0.05)))
    vmax = max(p99, vmin * 10.0)
    return "log", vmin, vmax
