"""Central publication typography, color, and export settings."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
import matplotlib

matplotlib.use("Agg")
from matplotlib.colors import Normalize

DPI_PNG = 300
PDF_FONTTYPE = 42  # TrueType, editable in Illustrator

FIG_W = 11.0
FIG_H_FIVE_MAP = 8.4
FIG_H_FOUR_MAP = 7.8
FIG_H_THREE_MAP = 4.6
FIG_H_SIX_MAP = 9.6
FIG_H_TEN_MAP = 16.2
FIG_H_TWELVE_MAP = 19.0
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
# Incremental-MW maps (Figure 8S) use equal-count classes on a single-hue red.
CMAP_PEAK_CLASSED = "Reds"
PEAK_CLASSES = 12
CMAP_DEFERRAL = "RdBu_r"

# Adoption scenario S is ordinal, so it gets a sequential, luminance-monotone
# viridis ramp (readable in grayscale). Keeping it off the Okabe-Ito set means a
# reader never has to ask whether a vermillion line means S100 or Smart 100%.
SCENARIO_COLOR = {
    0.20: "#440154",
    0.40: "#3E4989",
    0.60: "#25848E",
    0.80: "#2FB47C",
    1.00: "#7AD151",
}
# Unmanaged / managed / highlight (ASU maroon and gold). Use these when a
# figure is a reference-vs-flexibility comparison rather than the five-X ramp.
REF_GRAY = "#606060"
MANAGED_MAROON = "#8C1D40"
HIGHLIGHT_GOLD = "#FFC627"
SERIES_BLUE = "#00A3E0"

# Okabe–Ito, colorblind-safe. Reserved for charging participation X only:
# Regular = blue, Smart 50% = green, Smart 100% = vermillion.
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
MAP_YEARS = FORECAST_YEARS
COMPARE_YEARS = FORECAST_YEARS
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


def finish_axes(ax, *, grid: str | None = None) -> None:
    """Bold axis labels and ticks, and keep only the left and bottom spines."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(1.25)
    ax.spines["bottom"].set_linewidth(1.25)
    ax.xaxis.label.set_fontweight("bold")
    ax.yaxis.label.set_fontweight("bold")
    ax.title.set_fontweight("bold")
    ax.tick_params(axis="both", width=1.1, labelsize=8)
    for label in (*ax.get_xticklabels(), *ax.get_yticklabels()):
        label.set_fontweight("bold")
    if grid == "y":
        ax.grid(True, axis="y", color="#ececec", lw=0.5, zorder=0)
        ax.set_axisbelow(True)
    elif grid == "both":
        ax.grid(True, color="#ececec", lw=0.5, zorder=0)
        ax.set_axisbelow(True)


def finish_colorbar(cbar, *, label: str) -> None:
    cbar.set_label(label, fontweight="bold", fontsize=9)
    cbar.ax.tick_params(width=0.8, labelsize=8)
    tick_labels = cbar.ax.get_xticklabels() if cbar.orientation == "horizontal" else cbar.ax.get_yticklabels()
    for tick_label in tick_labels:
        tick_label.set_fontweight("bold")


def legend_under(ax, ncol: int) -> None:
    """Place a legend under the axes so it does not cover the data."""
    handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return
    ax.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=min(ncol, len(labels)),
        frameon=False,
        fontsize=8,
        handlelength=1.6,
        columnspacing=1.0,
    )


def scenario_corner_label(s: float) -> str:
    """Paper notation for subplot corners: 'S = 0.20'."""
    return f"S = {float(s):.2f}"


def charging_name(x: float) -> str:
    if abs(float(x)) < 1e-12:
        return "Regular"
    pct = int(round(float(x) * 100))
    return f"Smart {pct}%"


def charging_x_label(x: float) -> str:
    """Results-revision label: participation fraction, not Regular/Smart names."""
    if abs(float(x)) < 1e-12:
        return r"$X = 0$ (unmanaged)"
    return rf"$X = {float(x):.2f}$"


def scenario_series_name(s: float) -> str:
    return SCENARIO_LABELS.get(float(s), f"S{int(round(float(s) * 100))}")


def save_figure(
    fig,
    stem: Path,
    plt,
    *,
    pdf_dir: Path | None = None,
    svg_dir: Path | None = None,
    dpi: int | None = None,
    pad_inches: float | None = None,
    bbox_inches: str | None = "tight",
) -> dict[str, Path]:
    """Write publication PNG (beside stem), PDF and SVG in optional separate dirs."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    name = stem.name
    png = stem.with_suffix(".png")
    pdf = (pdf_dir if pdf_dir is not None else stem.parent) / f"{name}.pdf"
    svg = (svg_dir if svg_dir is not None else stem.parent) / f"{name}.svg"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    svg.parent.mkdir(parents=True, exist_ok=True)
    png_dpi = DPI_PNG if dpi is None else int(dpi)
    save_kw: dict = {"facecolor": "white"}
    if bbox_inches is not None:
        save_kw["bbox_inches"] = bbox_inches
    if pad_inches is not None and bbox_inches is not None:
        save_kw["pad_inches"] = float(pad_inches)
    fig.savefig(png, dpi=png_dpi, **save_kw)
    pdf_kwargs = dict(save_kw)
    if dpi is not None:
        pdf_kwargs["dpi"] = int(dpi)
    fig.savefig(pdf, **pdf_kwargs)
    fig.savefig(svg, **save_kw)
    plt.close(fig)
    return {"png": png, "pdf": pdf, "svg": svg}


def save_plot_data(df, stem: Path, *, data_dir: Path | None = None) -> Path:
    stem = Path(stem)
    out_dir = data_dir if data_dir is not None else stem.parent
    out = out_dir / f"{stem.name}.parquet"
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


class MidLogisticNorm(Normalize):
    """Logistic stretch of log-MW, centered on a typical Regular peak.

    A global log or percentile scale spends almost all of its range on the
    200× urban–rural spread, so a uniform ~16.6% Smart 100% increase is
    invisible. This maps ``v`` through ``sigmoid(k log(v/center))`` so that
    multiplying ``center`` by ``typical_ratio`` moves ``delta`` of the colormap.
    """

    def __init__(self, center: float, k: float, vmin: float, vmax: float, clip: bool = True):
        super().__init__(vmin=vmin, vmax=vmax, clip=clip)
        self.center = float(center)
        self.k = float(k)

    def _z(self, v):
        v = np.asarray(v, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            return 1.0 / (1.0 + np.exp(-self.k * np.log(v / self.center)))

    def __call__(self, value, clip=None):
        if clip is None:
            clip = self.clip
        result, is_scalar = self.process_value(value)
        self.autoscale_None(result)
        v = np.ma.filled(np.ma.array(result, copy=True), np.nan).astype(float)
        out = np.full(np.shape(v), np.nan, dtype=float)
        ok = np.isfinite(v) & (v > 0) & (self.center > 0)
        zmin = float(self._z(self.vmin))
        zmax = float(self._z(self.vmax))
        span = max(zmax - zmin, 1e-12)
        out[ok] = (self._z(v[ok]) - zmin) / span
        if clip:
            out = np.clip(out, 0.0, 1.0)
        masked = np.ma.masked_invalid(out)
        if is_scalar:
            return float(np.asarray(masked).reshape(()))
        return masked

    def inverse(self, u):
        u = np.clip(np.asarray(u, dtype=float), 0.0, 1.0)
        zmin = float(self._z(self.vmin))
        zmax = float(self._z(self.vmax))
        z = np.clip(zmin + u * (zmax - zmin), 1e-9, 1.0 - 1e-9)
        logit = np.log(z / (1.0 - z))
        return self.center * np.exp(logit / self.k)


def ratio_sensitive_peak_norm(
    values_mw: np.ndarray,
    *,
    center: float | None = None,
    typical_ratio: float = 1.166,
    delta: float = 0.22,
) -> MidLogisticNorm:
    """Return a MidLogisticNorm fitted to one year's peak MW values."""
    v = np.asarray(values_mw, dtype=float)
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        return MidLogisticNorm(1.0, 6.0, 0.05, 10.0)
    if center is None:
        center = float(np.median(v))
    center = max(float(center), 1e-9)
    vmin = float(np.quantile(v, 0.02))
    vmax = float(np.quantile(v, 0.98))
    if vmax <= vmin:
        vmax = vmin * 10.0
    k = float(np.log((0.5 + delta) / (0.5 - delta)) / np.log(typical_ratio))
    return MidLogisticNorm(center, k, vmin, vmax)
