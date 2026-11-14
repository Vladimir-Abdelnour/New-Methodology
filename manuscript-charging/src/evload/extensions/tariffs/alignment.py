"""Level 3A: peak-window tariff alignment versus existing X scenarios.

A_u is the difference between a utility's mean normalized hourly price inside
the independently defined summer system-peak window and the mean outside that
window. A positive A_u means the published tariff is more expensive in the
same hours the grid analysis treats as consequential.

X remains a behavioral sensitivity (share of customers on EVI-Pro max_delay
versus min_delay). A_u is not used to choose X.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.paths import Paths, load_methodology

_paths = Paths()
TABLES = _paths.analysis_tariffs / "tables"
ALLOCATION = _paths.out_geospatial / "substation_ev_allocation.parquet"
NATIONAL_X = _paths.analysis_tables / "peak_window_national_response_S100.parquet"

# On the 0–1 within-utility scale, 0.25 is a material gap between the
# peak-window mean and the off-window mean. It is a reporting cutoff, not a
# participation rate.
STRONG_ALIGNMENT = 0.25


def peak_hours() -> tuple[int, int]:
    window = load_methodology()["peak_window"]
    start = int(window["start_hour"])
    end = int(window["end_hour"])
    return start, end


def alignment_score(relative: np.ndarray, start: int, end: int) -> float:
    inside = relative[start:end]
    outside_idx = [hour for hour in range(24) if hour < start or hour >= end]
    outside = relative[outside_idx]
    return float(inside.mean() - outside.mean())


def alignment_class(score: float | None, has_signal: bool) -> str:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "no_hourly_profile"
    if not has_signal:
        return "no_within_day_signal"
    if score >= STRONG_ALIGNMENT:
        return "strongly_positive"
    if score > 0:
        return "positive"
    return "non_positive"


def substation_counts() -> pd.Series:
    if not ALLOCATION.exists():
        return pd.Series(dtype=int, name="n_substations_2050_s100")
    alloc = pd.read_parquet(ALLOCATION, columns=["SERVICE", "scenario", "year", "Voronoi_ID"])
    alloc = alloc[np.isclose(alloc["scenario"].astype(float), 1.0) & (alloc["year"] == 2050)]
    counts = alloc.groupby(alloc["SERVICE"].astype(int))["Voronoi_ID"].nunique()
    counts.name = "n_substations_2050_s100"
    return counts


def compute_alignment(utilities: pd.DataFrame) -> pd.DataFrame:
    start, end = peak_hours()
    rel_cols = [f"relative_h{hour:02d}" for hour in range(24)]
    rows = []
    for _, row in utilities.iterrows():
        if any(pd.isna(row.get(col)) for col in rel_cols):
            score = None
            has_signal = False
        else:
            relative = row[rel_cols].to_numpy(dtype=float)
            score = alignment_score(relative, start, end)
            spread = float(relative.max() - relative.min())
            has_signal = bool(row.get("has_hourly_price_signal", spread >= 0.01))
        rows.append(
            {
                "eia_id": int(row["eia_id"]),
                "utility_name": row["utility_name"],
                "study_state": row.get("study_state"),
                "tariff_archetype": row.get("tariff_archetype"),
                "tariff_archetype_label": row.get("tariff_archetype_label"),
                "has_hourly_price_signal": has_signal,
                "alignment_a": None if score is None else round(score, 6),
                "alignment_class": alignment_class(score, has_signal),
                "peak_window_start_hour": start,
                "peak_window_end_hour_exclusive": end,
            }
        )
    frame = pd.DataFrame(rows)
    counts = substation_counts()
    if not counts.empty:
        frame = frame.merge(counts, left_on="eia_id", right_index=True, how="left")
        frame["n_substations_2050_s100"] = frame["n_substations_2050_s100"].fillna(0).astype(int)
    return frame


def summarize(frame: pd.DataFrame) -> dict:
    scored = frame[frame["alignment_a"].notna()]
    signal = frame[frame["alignment_class"].isin(["strongly_positive", "positive", "non_positive"])]
    polygons = int(frame["n_substations_2050_s100"].sum()) if "n_substations_2050_s100" in frame else 0
    strong_polygons = (
        int(frame.loc[frame["alignment_class"].eq("strongly_positive"), "n_substations_2050_s100"].sum())
        if polygons
        else 0
    )
    positive_polygons = (
        int(
            frame.loc[
                frame["alignment_class"].isin(["strongly_positive", "positive"]),
                "n_substations_2050_s100",
            ].sum()
        )
        if polygons
        else 0
    )
    by_class = frame["alignment_class"].value_counts().to_dict()
    by_archetype = (
        signal.groupby("tariff_archetype")["alignment_a"]
        .agg(["count", "median", "mean"])
        .round(4)
        .reset_index()
        .to_dict(orient="records")
    )
    return {
        "definition": "A_u = mean(p in [start, end)) - mean(p outside), p = within-utility relative price in [0, 1]",
        "peak_window": f"{peak_hours()[0]:02d}:00–{peak_hours()[1]:02d}:00",
        "strong_alignment_threshold": STRONG_ALIGNMENT,
        "n_utilities": int(len(frame)),
        "n_with_profile": int(len(scored)),
        "n_with_hourly_signal": int(len(signal)),
        "alignment_class_counts": {key: int(value) for key, value in by_class.items()},
        "median_a_hourly_signal": None if signal.empty else round(float(signal["alignment_a"].median()), 4),
        "share_positive_among_signal": None
        if signal.empty
        else round(float((signal["alignment_a"] > 0).mean()), 4),
        "share_strongly_positive_among_signal": None
        if signal.empty
        else round(float((signal["alignment_a"] >= STRONG_ALIGNMENT).mean()), 4),
        "n_substations_2050_s100": polygons,
        "share_substations_positive_a": None if not polygons else round(positive_polygons / polygons, 4),
        "share_substations_strongly_positive_a": None if not polygons else round(strong_polygons / polygons, 4),
        "alignment_by_archetype_hourly_signal": by_archetype,
        "x_is_not_set_by_a": (
            "X in {0, 0.25, 0.50, 0.75, 1.00} is the share of customers on max_delay "
            "versus min_delay. A_u only indicates whether a tariff price signal points "
            "at the same hours."
        ),
    }


def national_x_reference() -> pd.DataFrame:
    if not NATIONAL_X.exists():
        return pd.DataFrame()
    frame = pd.read_parquet(NATIONAL_X)
    frame = frame[frame["year"] == 2050].copy()
    frame["role"] = "Existing EVI-Pro blend: (1-X)*min_delay + X*max_delay. Not chosen from A_u."
    return frame
