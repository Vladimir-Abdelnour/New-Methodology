"""Example substation weekday profiles: adoption scenario S × managed-charging X.

Fleet demand in kW (not kW/EV), so higher adoption raises the curves within each panel.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from evload.figures.style import (
    SCENARIO_COLOR,
    SCENARIOS,
    SMART_X,
    apply_style,
    save_figure,
    scenario_series_name,
)
from evload.paths import Paths

DEFAULT_VORONOI_ID = "14354-203303"
DEFAULT_YEAR = 2030
DEFAULT_STATE_FILE = "CA.parquet"
# Widescreen slide (PowerPoint 16:9) in inches.
SLIDE_FIGSIZE = (13.333, 7.5)


def charging_x_percent_label(x: float) -> str:
    """Panel title as a percent, e.g. $X = 25\\%$, not $X = 0.25$."""
    pct = int(round(float(x) * 100))
    if pct == 0:
        return r"$X = 0\%$ (unmanaged)"
    return rf"$X = {pct}\%$"


def load_substation_weekday(
    paths: Paths,
    *,
    voronoi_id: str,
    year: int,
    state_file: str = DEFAULT_STATE_FILE,
) -> pd.DataFrame:
    rows = []
    for s in SCENARIOS:
        path = paths.out_substation_profiles / scenario_series_name(s) / state_file
        if not path.exists():
            raise FileNotFoundError(path)
        part = pd.read_parquet(
            path,
            filters=[
                ("Voronoi_ID", "=", voronoi_id),
                ("year", "=", int(year)),
                ("day_type", "=", "weekday"),
            ],
        )
        if part.empty:
            raise ValueError(f"No rows for {voronoi_id} in {path}")
        part = part.assign(scenario=float(s))
        rows.append(part)
    out = pd.concat(rows, ignore_index=True)
    keys = ["Voronoi_ID", "scenario", "year", "smart_pct", "day_type", "time_index"]
    return (
        out.groupby(keys, as_index=False)
        .agg(load_kw=("load_kw", "sum"), EV_sub=("EV_sub", "sum"))
    )


def plot_adoption_by_charging(
    df: pd.DataFrame,
    *,
    voronoi_id: str,
    year: int,
    out_stem: Path,
    plt,
    normalize_y: bool = False,
) -> tuple[dict[str, Path], pd.DataFrame]:
    t_hr = np.arange(96) * 0.25
    xs = list(SMART_X)
    s_ref = 1.0

    fig, axes = plt.subplots(2, 3, figsize=SLIDE_FIGSIZE)
    axes_flat = axes.ravel()
    plotted_rows: list[pd.DataFrame] = []
    for i, x in enumerate(xs):
        ax = axes_flat[i]
        if normalize_y:
            ref = df[
                np.isclose(df["scenario"].astype(float), s_ref)
                & np.isclose(df["smart_pct"].astype(float), float(x))
            ].sort_values("time_index")
            denom = float(ref["load_kw"].max()) if len(ref) else np.nan
            if not np.isfinite(denom) or denom <= 0:
                denom = 1.0
        else:
            denom = 1.0
        for s in SCENARIOS:
            g = df[
                np.isclose(df["scenario"].astype(float), float(s))
                & np.isclose(df["smart_pct"].astype(float), float(x))
            ].sort_values("time_index")
            y = g["load_kw"].to_numpy(dtype=float) / denom
            ax.plot(
                t_hr,
                y,
                color=SCENARIO_COLOR[float(s)],
                lw=1.8,
                label=scenario_series_name(s),
            )
            plotted_rows.append(
                g.assign(
                    load_kw_plot=y,
                    normalize_ref_peak_mw=denom / 1e3 if normalize_y else np.nan,
                )
            )
        ax.set_title(charging_x_percent_label(x), fontsize=13, pad=6)
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        y_top = 1.05 if normalize_y else float(df["load_kw"].max()) * 1.06
        ax.set_ylim(0, y_top)
        ax.grid(True, color="#e6e6e6", lw=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=10)
        if i % 3 == 0:
            if normalize_y:
                ax.set_ylabel(
                    "Load relative to $S = 1.00$ peak\n(same $X$, dimensionless)",
                    fontsize=11,
                )
            else:
                ax.set_ylabel("Substation EV charging load (kW)", fontsize=11)
        if i >= 3:
            ax.set_xlabel("Time of day", fontsize=11)

    leg_ax = axes_flat[5]
    leg_ax.set_axis_off()
    handles = [
        plt.Line2D([0], [0], color=SCENARIO_COLOR[float(s)], lw=2.4, label=scenario_series_name(s))
        for s in SCENARIOS
    ]
    leg_ax.legend(
        handles=handles,
        title="Adoption scenario, $S$",
        frameon=False,
        loc="center",
        fontsize=12,
        title_fontsize=12,
        handlelength=2.4,
        labelspacing=0.6,
    )

    fig.suptitle(
        f"Substation {voronoi_id} · {year} weekday",
        fontsize=16,
        y=0.97,
    )
    fig.subplots_adjust(left=0.07, right=0.99, top=0.88, bottom=0.09, hspace=0.32, wspace=0.18)

    paths_out = save_figure(
        fig,
        out_stem,
        plt,
        pdf_dir=out_stem.parent.parent / "pdf",
        svg_dir=out_stem.parent.parent / "svg",
        bbox_inches=None,
    )
    plotted = pd.concat(plotted_rows, ignore_index=True) if plotted_rows else df
    return paths_out, plotted


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voronoi-id", default=DEFAULT_VORONOI_ID)
    p.add_argument("--year", type=int, default=DEFAULT_YEAR)
    p.add_argument("--state-file", default=DEFAULT_STATE_FILE)
    p.add_argument(
        "--normalize-y",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Divide each panel by the S = 1.00 peak in that panel (default: on).",
    )
    p.add_argument(
        "--absolute-kw",
        action="store_true",
        help="Alias for --no-normalize-y (shared kW y-axis).",
    )
    args = p.parse_args()
    normalize_y = args.normalize_y and not args.absolute_kw

    paths = Paths(ROOT)
    apply_style()
    import matplotlib.pyplot as plt

    df = load_substation_weekday(
        paths,
        voronoi_id=args.voronoi_id,
        year=args.year,
        state_file=args.state_file,
    )
    safe = args.voronoi_id.replace("/", "-")
    suffix = "_adoption_by_charging_normalized" if normalize_y else "_adoption_by_charging_kw"
    stem = paths.out_figures_images / f"substation_{safe}_weekday_{args.year}{suffix}"
    out, slim = plot_adoption_by_charging(
        df,
        voronoi_id=args.voronoi_id,
        year=args.year,
        out_stem=stem,
        plt=plt,
        normalize_y=normalize_y,
    )

    side = paths.out_figures_data / f"{stem.name}.parquet"
    slim["hour"] = slim["time_index"] * 0.25
    slim.to_parquet(side, index=False)
    print(out["png"])
    print(side)


if __name__ == "__main__":
    main()
