#!/usr/bin/env python3
"""Draw Manuscript 1 figures for the EAP-rate forecast.

The manuscript output is the EAP rate with a free midpoint, written to
data/outputs/. The free-rate search stays in analysis/curves/free_rate/.
Figure 4 and figure 18 do not use the rate or the midpoint. They are drawn
into data/outputs/figures/ with the EAP-rate figures.
"""

from __future__ import annotations

import gc
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.adoption.logistic import logistic_f  # noqa: E402
from evload.analysis.annual import write_annual_tracts  # noqa: E402
from evload.analysis.manuscript.adoption_results import write_result_tables  # noqa: E402
from evload.figures.adoption_results import write_adoption_result_figures  # noqa: E402
from evload.figures.geo import GeoBundle  # noqa: E402
from evload.figures.publication import (  # noqa: E402
    fig01_adoption_rate,
    fig02_adoption_counts,
    fig04_socioeconomic,
    fig11_national_trajectories,
    fig12_eapi_scatter,
    fig17_realized_vs_scenario,
    fig18_saturation_share,
)
from evload.figures.style import maybe_mpl  # noqa: E402
from evload.paths import Paths, load_methodology  # noqa: E402

ADOPTION = ROOT / "data" / "outputs" / "adoption"
FIGURES = ROOT / "data" / "outputs" / "figures"
COMPARISON = ROOT / "analysis" / "curves"
SEARCH_PATH = COMPARISON / "tract_search.parquet"
LOCKED_ADOPTION = (
    ROOT / "analysis" / "archive" / "2026-11-21-fixed-midpoint-a5c3417" / "outputs" / "adoption"
)
SCENARIOS = (0.20, 0.40, 0.60, 0.80, 1.00)
N_TRACTS = 85395
SEARCHES = (
    ("eap_rate", "EAP rate, midpoint free", "gamma_eap", "half_eap", "rmse_eap", "f2024_eap"),
    ("free_rate", "Rate and midpoint free", "gamma_joint", "half_joint", "rmse_joint", "f2024_joint"),
)


def load_search_module():
    path = ROOT / "scripts" / "run_curve_search.py"
    spec = importlib.util.spec_from_file_location("run_curve_search", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def as_tract_id(values: pd.Series) -> pd.Series:
    return values.astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(11)


def scenario_key(values: pd.Series) -> pd.Series:
    return (values.astype(float) * 100).round().astype(int)


def n_rows(path: Path) -> int:
    return int(pq.ParquetFile(path).metadata.num_rows)


def link(src: Path, dest: Path) -> None:
    src = src.resolve()
    if dest.is_symlink():
        if dest.resolve() == src:
            return
        dest.unlink()
    elif dest.exists():
        raise SystemExit(f"Refusing to replace {dest}")
    dest.symlink_to(src)


def link_cache(figure_dir: Path) -> None:
    cache = figure_dir / "_cache"
    prod = FIGURES / "_cache"
    if figure_dir.resolve() == FIGURES.resolve() or not prod.exists() or cache.exists():
        return
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.symlink_to(prod, target_is_directory=True)


def point_outputs(paths: Paths, adoption: Path, figure_dir: Path) -> None:
    paths.out_adoption = adoption
    paths.out_figures = figure_dir
    paths.out_figures_images = figure_dir / "images"
    paths.out_figures_pdf = figure_dir / "pdf"
    paths.out_figures_svg = figure_dir / "svg"
    paths.out_figures_data = figure_dir / "data"
    link_cache(figure_dir)


def confirm_stored(search: pd.DataFrame, expected: dict[str, tuple[float, float, float, float]]) -> None:
    n_tracts = int(search["tract_id"].nunique())
    scenarios = np.sort(search["scenario"].astype(float).unique())
    per_scenario = search.groupby(scenario_key(search["scenario"]))["tract_id"].nunique()
    if n_tracts != N_TRACTS or scenarios.size != len(SCENARIOS) or not np.allclose(scenarios, SCENARIOS):
        raise SystemExit(
            f"Search parquet is incomplete ({n_tracts} tracts, scenarios {scenarios.tolist()}). National fit was not rerun."
        )
    if int(per_scenario.min()) != N_TRACTS or len(per_scenario) != len(SCENARIOS):
        raise SystemExit("Search parquet is missing a tract in at least one scenario. National fit was not rerun.")
    s60 = search[np.isclose(search["scenario"], 0.60)].copy()
    s60["tract_id"] = as_tract_id(s60["tract_id"])
    bad = []
    for tract_id, (gamma_eap, half_eap, gamma_joint, half_joint) in expected.items():
        row = s60[s60["tract_id"] == tract_id]
        if row.empty:
            bad.append(tract_id)
            continue
        found = row.iloc[0]
        gaps = (
            abs(float(found["gamma_eap"]) - gamma_eap),
            abs(float(found["half_eap"]) - half_eap),
            abs(float(found["gamma_joint"]) - gamma_joint),
            abs(float(found["half_joint"]) - half_joint),
        )
        if gaps[0] > 0.01 or gaps[1] > 0.5 or gaps[2] > 0.01 or gaps[3] > 0.5:
            bad.append(f"{tract_id} gaps={tuple(round(g, 4) for g in gaps)}")
    if bad:
        raise SystemExit("Stored page-1 tracts do not match section 8: " + "; ".join(bad))
    print("Stored page-1 tracts match section 8 on all 12 tracts.", flush=True)


def confirm_live(module, paths: Paths, gamma_min: float, gamma_max: float) -> None:
    forecast, history = module.load_inputs(paths)
    module.check_page1(forecast, history, gamma_min, gamma_max)


def search_dir(name: str) -> Path:
    if name == "eap_rate":
        return ADOPTION
    if name == "free_rate":
        return COMPARISON / "free_rate"
    raise SystemExit(f"Unknown search {name}")


def figure_dir(name: str) -> Path:
    if name == "eap_rate":
        return FIGURES
    if name == "free_rate":
        return COMPARISON / "free_rate" / "figures"
    raise SystemExit(f"Unknown search {name}")


def build_forecast(name: str, gamma_col: str, half_col: str, rmse_col: str, f2024_col: str, search: pd.DataFrame) -> Path:
    dest = search_dir(name) / "tract_adoption_forecast.parquet"
    fitted = search[search["status"].isin(["ok", "solver_fail_recovered"])].copy()
    expected_rows = int(len(fitted) * 6)
    if dest.exists() and n_rows(dest) == expected_rows and "y_half" in pq.read_schema(dest).names:
        print(f"{name}: reusing {dest} ({expected_rows:,} rows)", flush=True)
        check_forecast_page1(dest, search, gamma_col, half_col, f2024_col)
        return dest

    print(f"{name}: building forecast from the stored search", flush=True)
    forecast = pd.read_parquet(LOCKED_ADOPTION / "tract_adoption_forecast.parquet")
    forecast["tract_id"] = forecast["tract_id"].astype(str)
    if forecast["tract_id"].str.len().min() == 11:
        forecast["tract_id"] = as_tract_id(forecast["tract_id"])
    keys = fitted[["tract_id", "scenario", gamma_col, half_col, rmse_col, "status"]].copy()
    keys["tract_id"] = as_tract_id(keys["tract_id"])
    forecast["scenario_key"] = scenario_key(forecast["scenario"])
    keys["scenario_key"] = scenario_key(keys["scenario"])
    keys = keys.drop(columns=["scenario"])
    out = forecast.merge(keys, on=["tract_id", "scenario_key"], how="inner", validate="many_to_one")
    if len(out) != expected_rows:
        raise SystemExit(f"{name}: expected {expected_rows:,} forecast rows, joined {len(out):,}")
    year = out["year"].to_numpy(dtype=float)
    k_value = out["K_i_S"].to_numpy(dtype=float)
    gamma = out[gamma_col].to_numpy(dtype=float)
    half = out[half_col].to_numpy(dtype=float)
    penetration = np.asarray(logistic_f(year, k_value, gamma, half), dtype=float)
    f2050 = np.asarray(logistic_f(np.full(len(out), 2050.0), k_value, gamma, half), dtype=float)
    out["penetration"] = penetration
    out["EV_count"] = out["V_i_y"].to_numpy(dtype=float) * penetration
    out["gamma_i_S"] = gamma
    out["y_half"] = half
    out["rmse"] = out[rmse_col].to_numpy(dtype=float)
    out["fit_status"] = out["status"]
    out["saturation_gap_2050"] = k_value - f2050
    keep = [c for c in forecast.columns if c not in {"scenario_key", "y_half"}] + ["y_half"]
    out = out[keep]
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest, index=False)
    print(f"{name}: wrote {dest}", flush=True)
    check_forecast_page1(dest, search, gamma_col, half_col, f2024_col)
    del forecast, out
    gc.collect()
    return dest


def check_forecast_page1(path: Path, search: pd.DataFrame, gamma_col: str, half_col: str, f2024_col: str) -> None:
    module = load_search_module()
    frame = pd.read_parquet(path, columns=["tract_id", "scenario", "year", "K_i_S", "gamma_i_S", "y_half", "penetration"])
    frame["tract_id"] = as_tract_id(frame["tract_id"])
    stored = search[np.isclose(search["scenario"], 0.60)].copy()
    stored["tract_id"] = as_tract_id(stored["tract_id"])
    for tract_id in module.PAGE1_EXPECTED:
        got = frame[(frame["tract_id"] == tract_id) & np.isclose(frame["scenario"], 0.60) & (frame["year"] == 2050)]
        ref = stored[stored["tract_id"] == tract_id]
        if got.empty or ref.empty:
            raise SystemExit(f"Forecast is missing page-1 tract {tract_id}")
        row = got.iloc[0]
        source = ref.iloc[0]
        f2024 = float(logistic_f(2024.0, float(row["K_i_S"]), float(row["gamma_i_S"]), float(row["y_half"])))
        if abs(float(row["gamma_i_S"]) - float(source[gamma_col])) > 1e-8:
            raise SystemExit(f"{tract_id} gamma was not copied into the forecast")
        if abs(float(row["y_half"]) - float(source[half_col])) > 1e-8:
            raise SystemExit(f"{tract_id} midpoint was not copied into the forecast")
        if abs(f2024 - float(source[f2024_col])) > 1e-6:
            raise SystemExit(f"{tract_id} f(2024) {f2024:.6f} disagrees with the search table")
        if abs(float(row["penetration"]) - float(logistic_f(2050.0, float(row["K_i_S"]), float(row["gamma_i_S"]), float(row["y_half"])))) > 1e-8:
            raise SystemExit(f"{tract_id} 2050 penetration was not evaluated from gamma and the midpoint")
    print(f"Forecast page-1 curves match the search table ({path.name}).", flush=True)


def prepare_inputs(name: str) -> Path:
    folder = search_dir(name)
    folder.mkdir(parents=True, exist_ok=True)
    if folder.resolve() == ADOPTION.resolve():
        return folder
    link(ADOPTION / "historical_tract_adoption.parquet", folder / "historical_tract_adoption.parquet")
    link(ADOPTION / "tract_features.parquet", folder / "tract_features.parquet")
    return folder


def ensure_annual(paths: Paths, stage: Path, forecast_path: Path) -> None:
    dest = stage / "tract_adoption_annual.parquet"
    expected = n_rows(forecast_path) // 6 * 26
    if dest.exists() and n_rows(dest) == expected:
        print(f"Reusing annual file {dest} ({expected:,} rows)", flush=True)
        return
    print(f"Writing annual tract file ({expected:,} rows)", flush=True)
    write_annual_tracts(paths, dest)
    if n_rows(dest) != expected:
        raise SystemExit(f"Annual file has {n_rows(dest):,} rows, expected {expected:,}")


def result_tables(name: str) -> Path:
    if name == "eap_rate":
        return ROOT / "analysis" / "tables"
    return search_dir(name) / "results"


def write_tables(paths: Paths, name: str) -> Path:
    tables = result_tables(name)
    print(f"Writing result tables in {tables}", flush=True)
    _written, problems = write_result_tables(paths, tables)
    fatal = [item for item in problems if "conservation" not in item and "ordered" not in item]
    for item in problems:
        print(f"  result check: {item}", flush=True)
    if fatal:
        raise SystemExit("Result checks failed: " + "; ".join(fatal))
    return tables


def draw_search(paths: Paths, tables: Path, label: str) -> None:
    plt = maybe_mpl()
    geo = GeoBundle(paths)
    print(f"Drawing {label}: figures 1, 2, 11, 12, 17", flush=True)
    fig01_adoption_rate(paths, geo, plt)
    fig02_adoption_counts(paths, geo, plt)
    fig11_national_trajectories(paths, plt)
    fig12_eapi_scatter(paths, plt)
    fig17_realized_vs_scenario(paths, plt)
    print(f"Drawing {label}: figures 50–55", flush=True)
    write_adoption_result_figures(paths, tables, search_label=label)
    gc.collect()


def draw_independent() -> None:
    paths = Paths(ROOT)
    point_outputs(paths, ADOPTION, FIGURES)
    plt = maybe_mpl()
    geo = GeoBundle(paths)
    print("Drawing figure 4 and figure 18 once", flush=True)
    fig04_socioeconomic(paths, geo, plt)
    fig18_saturation_share(paths, plt)


def list_figures(root: Path) -> list[Path]:
    found = []
    for folder in ("images", "pdf", "svg"):
        path = root / folder
        if path.exists():
            found.extend(sorted(path.glob("figure_*")))
    return found


def redraw_one(name: str) -> None:
    match = [item for item in SEARCHES if item[0] == name]
    if len(match) != 1:
        raise SystemExit(f"Unknown figure set {name}")
    _folder, label, *_rest = match[0]
    folder = search_dir(name)
    tables = result_tables(name)
    forecast = folder / "tract_adoption_forecast.parquet"
    annual = folder / "tract_adoption_annual.parquet"
    if not forecast.exists() or not annual.exists() or not tables.exists():
        raise SystemExit(f"Missing forecast or result tables for {name}")
    paths = Paths(ROOT)
    paths.figure_dpi = 600
    point_outputs(paths, folder, figure_dir(name))
    print(f"Redrawing {name} at 600 dpi", flush=True)
    draw_search(paths, tables, label)


def main() -> None:
    module = load_search_module()
    methodology = load_methodology(Paths(ROOT))
    gamma_min = float(methodology["logistic"]["gamma_min"])
    gamma_max = float(methodology["logistic"]["gamma_max"])
    print("Checking the twelve page-1 tracts against a fresh fit.", flush=True)
    confirm_live(module, Paths(ROOT), gamma_min, gamma_max)
    search = pd.read_parquet(SEARCH_PATH)
    search["tract_id"] = as_tract_id(search["tract_id"])
    confirm_stored(search, module.PAGE1_EXPECTED)
    print("National fit reused. No refit.", flush=True)
    for name, label, gamma_col, half_col, rmse_col, f2024_col in SEARCHES:
        forecast_path = build_forecast(name, gamma_col, half_col, rmse_col, f2024_col, search)
        folder = prepare_inputs(name)
        paths = Paths(ROOT)
        point_outputs(paths, folder, figure_dir(name))
        ensure_annual(paths, folder, forecast_path)
        tables = write_tables(paths, name)
        draw_search(paths, tables, label)
    draw_independent()
    print("EAP-rate forecast is the manuscript output in data/outputs/.", flush=True)
    print("\ndata/outputs/figures", flush=True)
    for path in list_figures(FIGURES):
        print(path.relative_to(ROOT), flush=True)
    print("\nanalysis/curves/free_rate/figures", flush=True)
    for path in list_figures(figure_dir("free_rate")):
        print(path.relative_to(ROOT), flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        redraw_one(sys.argv[1])
    else:
        main()
