"""Read pipeline outputs for figures. No computational logic."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from evload.paths import Paths
from evload.progress import log


def read_parquet(path: Path, columns=None, filters=None) -> pd.DataFrame:
    table = pq.read_table(path, columns=columns, filters=filters)
    return table.to_pandas()


def _require(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"Missing pipeline output: {path}")
    return path


def tract_features(paths: Paths) -> pd.DataFrame:
    return read_parquet(_require(paths.out_adoption / "tract_features.parquet"))


def forecast_column_names(paths: Paths) -> list[str]:
    return list(pq.read_schema(_require(paths.out_adoption / "tract_adoption_forecast.parquet")).names)


def forecast(
    paths: Paths,
    *,
    year: int | None = None,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    filters = [("year", "=", int(year))] if year is not None else None
    return read_parquet(
        _require(paths.out_adoption / "tract_adoption_forecast.parquet"),
        columns=columns,
        filters=filters,
    )


def historical(paths: Paths, columns: list[str] | None = None) -> pd.DataFrame:
    return read_parquet(
        _require(paths.out_adoption / "historical_tract_adoption.parquet"),
        columns=columns,
    )


def metrics(
    paths: Paths,
    *,
    year: int | list[int] | None = None,
    scenario: float | None = None,
    smart_pct: float | list[float] | None = None,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    filters = []
    if year is not None:
        if isinstance(year, (list, tuple)):
            filters.append(("year", "in", [int(y) for y in year]))
        else:
            filters.append(("year", "=", int(year)))
    if scenario is not None:
        filters.append(("scenario", "=", float(scenario)))
    if smart_pct is not None:
        if isinstance(smart_pct, (list, tuple)):
            filters.append(("smart_pct", "in", [float(x) for x in smart_pct]))
        else:
            filters.append(("smart_pct", "=", float(smart_pct)))
    cols = columns or [
        "Voronoi_ID",
        "SERVICE",
        "STATE",
        "scenario",
        "scenario_label",
        "year",
        "smart_pct",
        "peak_kw",
        "annual_kwh",
        "EV_count",
    ]
    return read_parquet(
        _require(paths.out_metrics / "substation_metrics.parquet"),
        columns=cols,
        filters=filters or None,
    )


def deferral(
    paths: Paths,
    *,
    year: int | None = None,
    scenario: float | None = None,
) -> pd.DataFrame:
    filters = []
    if year is not None:
        filters.append(("year", "=", int(year)))
    if scenario is not None:
        filters.append(("scenario", "=", float(scenario)))
    return read_parquet(
        _require(paths.out_metrics / "substation_deferral.parquet"),
        columns=[
            "Voronoi_ID",
            "SERVICE",
            "STATE",
            "scenario",
            "year",
            "peak_regular",
            "peak_smart100",
            "peak_deferral_kw",
            "peak_deferral_pct",
            "EV_count",
        ],
        filters=filters or None,
    )


def aggregate(paths: Paths, level: str | None = None) -> pd.DataFrame:
    df = read_parquet(_require(paths.out_metrics / "aggregate_metrics.parquet"))
    if level is not None:
        df = df[df["level"] == level]
    return df


def incentive_scores(paths: Paths) -> pd.DataFrame:
    df = pd.read_excel(paths.adoption_inputs / "ev_incentive_scores.xlsx")
    df["state_name"] = df["State"].astype(str).str.strip()
    df["Score"] = pd.to_numeric(df["Score"], errors="coerce")
    return df[["state_name", "Score"]]


def evi_library(paths: Paths) -> pd.DataFrame:
    return pd.read_parquet(paths.library_dir / "profiles.parquet")


def tract_coords(paths: Paths) -> pd.DataFrame:
    from evload.ids import standardize_tract_id

    c = pd.read_csv(paths.adoption_inputs / "coordinate_census_tract.csv")
    c["tract_id"] = c["Tract ID"].map(standardize_tract_id)
    return c.rename(columns={"ALAND": "aland_m2", "Lat": "lat", "Long": "lon"})


def tract_population(paths: Paths) -> pd.DataFrame:
    from evload.ids import standardize_tract_id

    p = pd.read_csv(
        paths.adoption_inputs / "population_census_tract.csv",
        dtype={"Tract ID": str},
        usecols=lambda c: c in {"Tract ID", "Population in Tract"},
    )
    p["tract_id"] = p["Tract ID"].map(standardize_tract_id)
    p["population"] = pd.to_numeric(p["Population in Tract"], errors="coerce")
    return p[["tract_id", "population"]]


def national_adoption_rate(forecast_df: pd.DataFrame) -> pd.DataFrame:
    keys = ["scenario", "scenario_label"]
    if "year" in forecast_df.columns:
        keys.append("year")
    g = forecast_df.groupby(keys, as_index=False).agg(
        EV_count=("EV_count", "sum"),
        V=("V_i_y", "sum"),
    )
    g["adoption_pct"] = np.where(g["V"] > 0, 100.0 * g["EV_count"] / g["V"], np.nan)
    return g


def national_historic_rate(historic_df: pd.DataFrame) -> pd.DataFrame:
    g = historic_df.groupby("year", as_index=False).agg(EV_count=("EV_i_y", "sum"), V=("V_i", "sum"))
    g["adoption_pct"] = np.where(g["V"] > 0, 100.0 * g["EV_count"] / g["V"], np.nan)
    return g


def log_match_rate(label: str, n_values: int, n_joined: int) -> None:
    pct = 100.0 * n_joined / n_values if n_values else 0.0
    log(f"  {label}: joined {n_joined:,} / {n_values:,} ({pct:.1f}%)")
