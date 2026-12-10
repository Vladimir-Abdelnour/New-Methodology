#!/usr/bin/env python3
"""S60 curves for the two searches, on the same panels.

Orange holds the EAP rate and moves only the midpoint.
Green moves the rate and the midpoint.
Both curves run from 2010 through 2050. The midpoint stays inside 2025–2045.
"""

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

TRACTS = ROOT / "analysis" / "curves" / "trials" / "published_midpoint_locked" / "tracts.csv"
SEARCH = ROOT / "analysis" / "curves" / "tract_search.parquet"
HISTORY = ROOT / "data" / "outputs" / "adoption" / "historical_tract_adoption.parquet"
OUT_DIR = ROOT / "analysis" / "curves" / "checks"


def tract_id(values: pd.Series) -> pd.Series:
    return values.astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(11)


def draw_chunk(chunk: pd.DataFrame, search: pd.DataFrame, hist: pd.DataFrame, years: np.ndarray, suptitle: str, dest: Path) -> None:
    fig, axes = plt.subplots(3, 4, figsize=(14.5, 9.6), sharex=True)
    for ax in axes.ravel():
        ax.set_visible(False)
    for ax, row in zip(axes.ravel(), chunk.itertuples(index=False)):
        ax.set_visible(True)
        fit = search.loc[row.tract_id]
        k_value = float(fit["K"])
        eap = np.asarray(logistic_f(years, k_value, float(fit["gamma_eap"]), float(fit["half_eap"])), dtype=float)
        free = np.asarray(logistic_f(years, k_value, float(fit["gamma_joint"]), float(fit["half_joint"])), dtype=float)
        series = hist[hist["tract_id"] == row.tract_id].sort_values("year")
        ax.axvspan(2025, 2045, color="#f4f1ea", zorder=0)
        ax.plot(years, 100.0 * eap, color="#c47b2b", lw=2.0, zorder=2, label="EAP rate, midpoint free")
        ax.plot(years, 100.0 * free, color="#2a6f4e", lw=2.0, zorder=3, label="Rate and midpoint free")
        ax.plot(series["year"], 100.0 * series["penetration"], color="#1f4e79", marker="o", ms=2.6, lw=0, zorder=4, label="History")
        ax.scatter([2050], [100.0 * k_value], s=16, color="#222222", zorder=5, label="2050 ceiling")
        ax.set_xlim(2010, 2050)
        ax.set_ylim(0, 100)
        ax.set_title(
            f"{row.state_name} {row.tract_id}\n"
            f"EAP rate {fit['gamma_eap']:.2f}, midpoint {fit['half_eap']:.0f}\n"
            f"Free rate {fit['gamma_joint']:.2f}, midpoint {fit['half_joint']:.0f}",
            fontsize=7.5,
            loc="left",
        )
        ax.tick_params(labelsize=7)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#eeeeee", lw=0.4)
    handles, labels = axes.ravel()[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.005))
    fig.suptitle(suptitle, fontsize=11, y=0.995)
    fig.tight_layout(rect=(0, 0.035, 1, 0.97))
    fig.savefig(dest, dpi=130)
    plt.close(fig)


def load_search_and_history(tract_ids: set[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    search = pd.read_parquet(SEARCH)
    search["tract_id"] = tract_id(search["tract_id"])
    search = search[np.isclose(search["scenario"].astype(float), 0.60)].set_index("tract_id")
    hist = pd.read_parquet(HISTORY, columns=["tract_id", "year", "penetration"])
    hist["tract_id"] = tract_id(hist["tract_id"])
    hist = hist[hist["tract_id"].isin(tract_ids)]
    return search, hist


def main() -> None:
    if not TRACTS.exists():
        raise SystemExit(f"Missing tract list: {TRACTS}")
    selected = pd.read_csv(TRACTS, dtype={"tract_id": str})
    selected["tract_id"] = tract_id(selected["tract_id"])
    years = np.linspace(2010.0, 2050.0, 401)
    search, hist = load_search_and_history(set(selected["tract_id"]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    per_page = 12
    pages = int(np.ceil(len(selected) / per_page))
    banner = "S60. Both curves run from 2010 to 2050. The shaded band is the midpoint window, 2025–2045."
    for page in range(pages):
        chunk = selected.iloc[page * per_page : (page + 1) * per_page]
        draw_chunk(chunk, search, hist, years, banner, OUT_DIR / f"page_{page + 1:02d}.png")
    selected.to_csv(OUT_DIR / "tracts.csv", index=False)
    print(f"{len(selected)} tracts, {pages} pages, {OUT_DIR}")


def edge_pages() -> None:
    """Twelve tracts for each way the two curves can be extreme."""
    search = pd.read_parquet(SEARCH)
    search["tract_id"] = tract_id(search["tract_id"])
    fitted = search[np.isclose(search["scenario"].astype(float), 0.60) & (search["status"] == "ok")].copy()
    features = pd.read_parquet(
        ROOT / "data" / "outputs" / "adoption" / "tract_features.parquet",
        columns=["tract_id", "state_name"],
    )
    features["tract_id"] = tract_id(features["tract_id"])
    fitted = fitted.merge(features.drop_duplicates("tract_id"), on="tract_id", how="left")
    hist = pd.read_parquet(HISTORY, columns=["tract_id", "year", "penetration"])
    hist["tract_id"] = tract_id(hist["tract_id"])
    latest = hist.sort_values("year").groupby("tract_id", as_index=False).tail(1)
    latest = latest.rename(columns={"penetration": "hist_2024", "year": "hist_year"})
    fitted = fitted.merge(latest, on="tract_id", how="left")
    wide = hist.pivot(index="tract_id", columns="year", values="penetration")
    jump = wide.diff(axis=1).abs().max(axis=1).rename("hist_jump")
    fitted = fitted.merge(jump, left_on="tract_id", right_index=True, how="left")
    fitted["eap_ahead_2030"] = fitted["f2030_eap"] - fitted["f2030_joint"]
    fitted["free_ahead_2030"] = fitted["f2030_joint"] - fitted["f2030_eap"]
    fitted["ceiling_shortfall"] = fitted["K"] - fitted["f2050_joint"]
    fitted["earliest_half"] = fitted[["half_eap", "half_joint"]].min(axis=1)
    fitted["latest_half"] = fitted[["half_eap", "half_joint"]].max(axis=1)

    groups = [
        ("edge_largest_gap_in_2040", "Largest gap between the curves in 2040", "gap_2040", False),
        ("edge_history_prefers_free_rate", "History lowers the error most when the rate is free", "rmse_drop", False),
        ("edge_free_rate_misses_ceiling", "Free-rate curve furthest below its 2050 ceiling", "ceiling_shortfall", False),
        ("edge_eap_rate_ahead_in_2030", "EAP-rate curve furthest ahead in 2030", "eap_ahead_2030", False),
        ("edge_free_rate_ahead_in_2030", "Free-rate curve furthest ahead in 2030", "free_ahead_2030", False),
        ("edge_slowest_free_rate", "Slowest free rates", "gamma_joint", True),
        ("edge_fastest_free_rate", "Fastest free rates", "gamma_joint", False),
        ("edge_highest_2024_history", "Highest historical penetration in 2024", "hist_2024", False),
        ("edge_earliest_midpoint", "Earliest midpoints, against 2025", "earliest_half", True),
        ("edge_latest_midpoint", "Latest midpoints, against 2045", "latest_half", False),
        ("edge_largest_historical_jump", "Largest year-to-year jump in the history", "hist_jump", False),
        ("edge_worst_historical_fit", "Largest historical error for either curve", "rmse_eap", False),
    ]
    years = np.linspace(2010.0, 2050.0, 401)
    edge_dir = OUT_DIR / "edges"
    edge_dir.mkdir(parents=True, exist_ok=True)
    listed = []
    for stem, title, column, ascending in groups:
        chosen = fitted.sort_values([column, "tract_id"], ascending=[ascending, True]).head(12)
        chosen = chosen.copy()
        chosen["edge"] = stem
        listed.append(chosen)
        ids = set(chosen["tract_id"])
        search_idx, series = load_search_and_history(ids)
        draw_chunk(
            chosen,
            search_idx,
            series,
            years,
            f"S60 edge. {title}.",
            edge_dir / f"{stem}.png",
        )
        print(f"{stem}: {', '.join(chosen['tract_id'].tolist())}", flush=True)
    pd.concat(listed, ignore_index=True).to_csv(edge_dir / "tracts.csv", index=False)
    print(edge_dir)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "edges":
        edge_pages()
    else:
        main()
