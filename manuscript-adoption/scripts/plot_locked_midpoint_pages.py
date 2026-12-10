#!/usr/bin/env python3
"""Draw a check set of S60 logistic curves, one slow, typical, fast, and high-history tract per state."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.adoption.logistic import logistic_f  # noqa: E402
from evload.paths import Paths, load_methodology  # noqa: E402

MUST_INCLUDE = (
    "36061002100",
    "36119006900",
    "36119013104",
    "08014031403",
    "36061000900",
)


def select_tracts(params: pd.DataFrame, hist: pd.DataFrame) -> pd.DataFrame:
    latest = hist.sort_values("year").groupby("tract_id", as_index=False).tail(1)
    latest = latest[["tract_id", "year", "penetration", "parent_type"]].rename(
        columns={"year": "hist_year", "penetration": "hist_pen", "parent_type": "parent_type"}
    )
    peak = hist.groupby("tract_id", as_index=False)["penetration"].max().rename(columns={"penetration": "hist_peak"})
    frame = params.merge(latest, on="tract_id", how="left").merge(peak, on="tract_id", how="left")
    chosen: list[str] = []
    for tract_id in MUST_INCLUDE:
        if tract_id in set(frame["tract_id"]) and tract_id not in chosen:
            chosen.append(tract_id)
    for _, group in frame.groupby("state_name", sort=True):
        ordered = group.sort_values(["gamma_i_S", "tract_id"])
        picks = [ordered.iloc[0], ordered.iloc[len(ordered) // 2], ordered.iloc[-1]]
        high = group.sort_values(["hist_pen", "tract_id"], ascending=[False, True]).iloc[0]
        picks.append(high)
        for row in picks:
            tract_id = str(row["tract_id"])
            if tract_id not in chosen:
                chosen.append(tract_id)
    out = frame.set_index("tract_id").loc[chosen].reset_index()
    out["panel"] = np.arange(len(out))
    return out


def main() -> None:
    paths = Paths(ROOT)
    y_half = float(load_methodology(paths)["logistic"]["y_half"])
    forecast = pd.read_parquet(
        ROOT / "analysis" / "archive" / "2026-11-21-fixed-midpoint-a5c3417" / "outputs" / "adoption" / "tract_adoption_forecast.parquet",
        columns=["tract_id", "state_name", "scenario", "R_i", "K_i_S", "gamma_i_S"],
    )
    params = forecast[np.isclose(forecast["scenario"].astype(float), 0.60)].drop_duplicates("tract_id")
    hist = pd.read_parquet(
        paths.out_adoption / "historical_tract_adoption.parquet",
        columns=["tract_id", "year", "penetration", "parent_type"],
    )
    selected = select_tracts(params, hist)
    hist = hist[hist["tract_id"].isin(selected["tract_id"])]
    out_dir = paths.analysis / "curves" / "trials" / "published_midpoint_locked"
    out_dir.mkdir(parents=True, exist_ok=True)
    selected.to_csv(out_dir / "tracts.csv", index=False)
    years = np.linspace(2010.0, 2050.0, 401)
    per_page = 12
    pages = int(np.ceil(len(selected) / per_page))
    for page in range(pages):
        chunk = selected.iloc[page * per_page : (page + 1) * per_page]
        fig, axes = plt.subplots(3, 4, figsize=(14, 9), sharex=True)
        for ax in axes.ravel():
            ax.set_visible(False)
        for ax, row in zip(axes.ravel(), chunk.itertuples(index=False)):
            ax.set_visible(True)
            series = hist[hist["tract_id"] == row.tract_id].sort_values("year")
            curve = np.asarray(logistic_f(years, float(row.K_i_S), float(row.gamma_i_S), y_half), dtype=float)
            ax.plot(years, 100.0 * curve, color="#8a8a8a", lw=1.4, zorder=2)
            ax.plot(series["year"], 100.0 * series["penetration"], color="#1f4e79", marker="o", ms=2.5, lw=1.2, zorder=3)
            ax.axvline(2024.5, color="#cccccc", lw=0.6, ls="--")
            ax.set_xlim(2010, 2050)
            ax.set_ylim(0, 100)
            pen_txt = f"{100 * row.hist_pen:.0f}%" if pd.notna(row.hist_pen) else "no hist"
            parent = row.parent_type if pd.notna(row.parent_type) else "no parent"
            ax.set_title(
                f"{row.state_name} {row.tract_id}\n"
                f"γ={row.gamma_i_S:.2f}  K={row.K_i_S:.2f}  {parent}  {pen_txt}",
                fontsize=7,
                loc="left",
            )
            ax.tick_params(labelsize=7)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(True, color="#eeeeee", lw=0.4)
        fig.tight_layout()
        fig.savefig(out_dir / f"page_{page + 1:02d}.png", dpi=120)
        plt.close(fig)
    print(f"{len(selected)} tracts, {pages} pages, {out_dir}")


if __name__ == "__main__":
    main()
