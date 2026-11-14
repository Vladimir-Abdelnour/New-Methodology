"""Reference EVI-Pro Lite min_delay vs max_delay profile chart."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evload.charging.library import load_profile_library
from evload.figures.style import CHARGING_COLOR, DPI_PNG, FIG_H_CHART, FIG_W, apply_style
from evload.metrics.peak_window import peak_window_hours
from evload.paths import Paths

REFERENCE = {
    "mean_dvmt": 35,
    "temp_c": 20,
    "pev_type": "BEV250",
    "class_dist": "Sedan",
}


def _series(library: pd.DataFrame, day_type: str, strategy: str) -> tuple[np.ndarray, np.ndarray]:
    g = library[
        (library["day_type"] == day_type)
        & (library["mean_dvmt"] == REFERENCE["mean_dvmt"])
        & (library["temp_c"] == REFERENCE["temp_c"])
        & (library["pev_type"] == REFERENCE["pev_type"])
        & (library["class_dist"] == REFERENCE["class_dist"])
        & (library["strategy"] == strategy)
    ].sort_values("time_index")
    if len(g) != 96:
        raise ValueError(f"missing 96-step profile for {day_type} {strategy}")
    t_hr = g["time_index"].to_numpy(dtype=float) * 0.25
    return t_hr, g["kw_per_ev"].to_numpy(dtype=float)


def reference_min_max_table(paths: Paths | None = None) -> pd.DataFrame:
    paths = paths or Paths()
    library = load_profile_library(paths)
    rows: list[pd.DataFrame] = []
    for day in ("weekday", "weekend"):
        for strategy, delay in (("unmanaged", "min_delay"), ("managed", "max_delay")):
            t_hr, kw = _series(library, day, strategy)
            rows.append(
                pd.DataFrame(
                    {
                        "day_type": day,
                        "strategy": strategy,
                        "delay_mode": delay,
                        "hour": t_hr,
                        "kw_per_ev": kw,
                    }
                )
            )
    return pd.concat(rows, ignore_index=True)


def plot_min_max_delay_reference(
    paths: Paths | None = None,
    *,
    fig_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Write weekday/weekend min_delay vs max_delay PNG and plotted-values parquet."""
    apply_style()
    paths = paths or Paths()
    fig_dir = fig_dir or (paths.analysis_tariffs / "figures")
    table_dir = paths.analysis_tariffs / "tables"
    fig_dir.mkdir(parents=True, exist_ok=True)
    table_dir.mkdir(parents=True, exist_ok=True)

    plotted = reference_min_max_table(paths)
    start_h, end_h = peak_window_hours(paths)

    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_CHART), sharey=True)
    for ax, day in zip(axes, ("weekday", "weekend")):
        ax.axvspan(start_h, end_h, color="#f4ead0", zorder=0)
        for strategy, delay, color in (
            ("unmanaged", "min_delay", CHARGING_COLOR[0.0]),
            ("managed", "max_delay", CHARGING_COLOR[1.0]),
        ):
            g = plotted[(plotted["day_type"] == day) & (plotted["strategy"] == strategy)].sort_values("hour")
            ax.plot(g["hour"], g["kw_per_ev"], color=color, lw=2.2, label=delay)
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        ax.set_xlabel("Hour of day")
        ax.set_title(day.capitalize())
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#e6e6e6", lw=0.5)

    axes[0].set_ylabel("Per-vehicle charging load (kW/EV)")
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle(
        "EVI-Pro Lite reference mix — "
        f"{REFERENCE['mean_dvmt']} mi/day, {REFERENCE['temp_c']} °C, "
        f"{REFERENCE['pev_type']}, {REFERENCE['class_dist']}",
        fontsize=10,
        y=1.02,
    )
    fig.tight_layout()

    png = fig_dir / "charging_profiles_min_vs_max_delay.png"
    fig.savefig(png, dpi=DPI_PNG, bbox_inches="tight")
    plt.close(fig)

    parquet = table_dir / "reference_min_max_delay_profiles.parquet"
    plotted.to_parquet(parquet, index=False)
    return png, parquet
