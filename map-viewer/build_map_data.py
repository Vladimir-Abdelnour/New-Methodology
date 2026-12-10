#!/usr/bin/env python3
"""Build tract polygons and adoption values for the local map.

Reads Manuscript 1's tract forecast and the Census 2021 cartographic
boundaries (1:500,000). Writes files under map-viewer/data/.

tracts.geojson   one polygon feature per tract, id = row in the value tables
states.geojson   state outlines for the optional boundary layer
values.bin       penetration, EV_count, and light-duty stock
ids.bin          11 ASCII digits per tract
bbox.bin         float32 minLon, minLat, maxLon, maxLat per tract
meta.json        scenarios, years, color scales, state boxes

values.bin
    4s magic EVVL, uint32 version, tract count, scenario count, year count
    float32 penetration[tract, scenario, year]
    float32 EV_count[tract, scenario, year]
    float32 vehicle stock[tract, scenario, year]
"""

from __future__ import annotations

import json
import os
import struct
import time
import urllib.request
import zipfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely import coverage_simplify, get_num_coordinates
from shapely.geometry import MultiPolygon, Polygon

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "manuscript-adoption"
FORECAST = MANUSCRIPT / "data" / "outputs" / "adoption" / "tract_adoption_forecast.parquet"
STATES = MANUSCRIPT / "data" / "outputs" / "figures" / "_cache" / "states_wgs84_cb2021.parquet"
OUT = Path(__file__).resolve().parent / "data"
CACHE = Path(__file__).resolve().parent / ".cache"
CENSUS_ZIP = CACHE / "cb_2021_us_tract_500k.zip"
CENSUS_URL = "https://www2.census.gov/geo/tiger/GENZ2021/shp/cb_2021_us_tract_500k.zip"

# Territories use a different geography vintage or have no light-duty stock.
TERRITORIES = {"60", "66", "69", "72", "78"}

# Display colors from manuscript-adoption/src/evload/figures/style.py.
SCENARIO_COLOR = {
    0.20: "#440154",
    0.40: "#3E4989",
    0.60: "#25848E",
    0.80: "#2FB47C",
    1.00: "#7AD151",
}
NODATA = (230, 230, 230)
VERSION = 1
# Snap published coordinates to ~1 m so shared Census vertices stay shared.
COORD_DECIMALS = 5


def _continuous_lons(lons: np.ndarray) -> np.ndarray:
    """Unwrap a ring that crosses the antimeridian and keep it beside Alaska."""
    out = np.array(lons, dtype=np.float64, copy=True)
    for i in range(1, len(out)):
        delta = out[i] - out[i - 1]
        if delta > 180.0:
            out[i:] -= 360.0
        elif delta < -180.0:
            out[i:] += 360.0
    if float(np.median(out)) > 0.0:
        out -= 360.0
    return out


def _unwrap_polygon(poly: Polygon) -> Polygon:
    exterior = np.asarray(poly.exterior.coords, dtype=np.float64)
    exterior_x = _continuous_lons(exterior[:, 0])
    anchor = float(np.median(exterior_x))
    holes: list[np.ndarray] = []
    for ring in poly.interiors:
        xy = np.asarray(ring.coords, dtype=np.float64)
        xs = _continuous_lons(xy[:, 0])
        median = float(np.median(xs))
        while median - anchor > 180.0:
            xs -= 360.0
            median -= 360.0
        while anchor - median > 180.0:
            xs += 360.0
            median += 360.0
        holes.append(np.column_stack([xs, xy[:, 1]]))
    return Polygon(np.column_stack([exterior_x, exterior[:, 1]]), holes)


def unwrap_geometry(geom):
    if geom is None or geom.is_empty:
        return geom
    if isinstance(geom, Polygon):
        return _unwrap_polygon(geom)
    if isinstance(geom, MultiPolygon):
        parts = [_unwrap_polygon(part) for part in geom.geoms if not part.is_empty]
        if not parts:
            return geom
        if len(parts) == 1:
            return parts[0]
        return MultiPolygon(parts)
    return geom


def needs_unwrap(geom) -> bool:
    minx, _, maxx, _ = geom.bounds
    return maxx > 0.0 or (maxx - minx) > 180.0


def iter_polygons(geom):
    if geom is None or geom.is_empty:
        return
    kind = geom.geom_type
    if kind == "Polygon":
        yield geom
    elif kind == "MultiPolygon":
        yield from geom.geoms
    elif kind == "GeometryCollection":
        for part in geom.geoms:
            yield from iter_polygons(part)


def lut(name: str) -> list[list[int]]:
    cmap = plt.colormaps[name]
    rgba = cmap(np.linspace(0.0, 1.0, 256))
    return (rgba[:, :3] * 255.0).round().astype(int).tolist()


def count_scale(values: np.ndarray) -> dict:
    """Match evload.figures.style.inspect_count_scale, then the sqrt branch the count maps use."""
    finite = values[np.isfinite(values) & (values > 0)]
    if finite.size == 0:
        return {"kind": "sqrt", "vmin": 0.0, "vmax": 1.0, "label": "Number of EVs", "ticks": [0, 1]}
    vmin_lin = float(np.min(finite))
    vmax = float(np.max(finite))
    p50 = float(np.quantile(finite, 0.50))
    p99 = float(np.quantile(finite, 0.99))
    if p50 > 0 and (p99 / p50) >= 8.0:
        vmin = max(1.0, float(np.quantile(finite, 0.01)))
        vmax = max(vmax, vmin * 10.0)
        ticks = [tick for tick in (10, 100, 1000, 10000) if vmin * 0.8 <= tick <= vmax * 1.05]
        return {"kind": "log", "vmin": vmin, "vmax": vmax, "label": "Number of EVs (log scale)", "ticks": ticks}
    vmax = vmax if vmax > vmin_lin else vmax + 1.0
    raw = np.array([0, 2000, 4000, 6000, 8000, 10000, 12000], dtype=float)
    ticks = [float(tick) for tick in raw if tick <= vmax + 1.0]
    return {"kind": "sqrt", "vmin": 0.0, "vmax": vmax, "label": "Number of EVs", "ticks": ticks}


def write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(payload)
    tmp.replace(path)


def geoid(series: pd.Series, width: int) -> pd.Series:
    text = series.astype(str).str.replace(r"\.0$", "", regex=True)
    digits = text.str.replace(r"\D", "", regex=True)
    return digits.str[-width:].str.zfill(width)


def ensure_census_zip() -> Path:
    if CENSUS_ZIP.is_file() and CENSUS_ZIP.stat().st_size > 1_000_000:
        return CENSUS_ZIP
    CENSUS_ZIP.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {CENSUS_URL}", flush=True)
    request = urllib.request.Request(CENSUS_URL, headers={"User-Agent": "ev-adoption-map/1.0"})
    with urllib.request.urlopen(request, timeout=180) as response:
        payload = response.read()
    if len(payload) < 1_000_000:
        raise SystemExit(f"Census download was only {len(payload)} bytes")
    CENSUS_ZIP.write_bytes(payload)
    return CENSUS_ZIP


def read_tract_frame(zip_path: Path) -> gpd.GeoDataFrame:
    try:
        return gpd.read_file(zip_path, columns=["GEOID"])
    except Exception as exc:
        print(f"  direct zip read failed ({exc}); extracting the shapefile", flush=True)
        folder = CACHE / "cb_2021_us_tract_500k"
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as archive:
            archive.extractall(folder)
        shapefile = next(folder.glob("*.shp"))
        try:
            return gpd.read_file(shapefile, columns=["GEOID"])
        except Exception:
            return gpd.read_file(shapefile)


def _coord_text(value: float) -> str:
    text = f"{value:.{COORD_DECIMALS}f}".rstrip("0").rstrip(".")
    if text in {"", "-0", "-0."}:
        return "0"
    return text


def ring_json(coords: np.ndarray) -> str | None:
    xy = np.round(np.asarray(coords, dtype=np.float64)[:, :2], COORD_DECIMALS)
    if len(xy) < 4:
        return None
    keep = np.ones(len(xy), dtype=bool)
    keep[1:] = np.any(xy[1:] != xy[:-1], axis=1)
    xy = xy[keep]
    if len(xy) < 4:
        return None
    if not np.array_equal(xy[0], xy[-1]):
        xy = np.vstack([xy, xy[0]])
    return "[" + ",".join(f"[{_coord_text(x)},{_coord_text(y)}]" for x, y in xy) + "]"


def geometry_json(geom) -> str | None:
    bodies: list[str] = []
    multi = isinstance(geom, MultiPolygon)
    for poly in iter_polygons(geom):
        exterior = ring_json(np.asarray(poly.exterior.coords))
        if exterior is None:
            continue
        rings = [exterior]
        for hole in poly.interiors:
            hole_json = ring_json(np.asarray(hole.coords))
            if hole_json is not None:
                rings.append(hole_json)
        bodies.append("[" + ",".join(rings) + "]")
        multi = multi or len(bodies) > 1
    if not bodies:
        return None
    if len(bodies) == 1 and not multi:
        return '{"type":"Polygon","coordinates":' + bodies[0] + "}"
    return '{"type":"MultiPolygon","coordinates":[' + ",".join(bodies) + "]}"


def write_features(path: Path, features: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    with tmp.open("w", encoding="utf-8") as handle:
        handle.write('{"type":"FeatureCollection","features":[')
        handle.write(",".join(features))
        handle.write("]}")
    tmp.replace(path)


def simplify_coverage(geom: np.ndarray) -> np.ndarray:
    counts = get_num_coordinates(geom)
    total = int(np.sum(counts))
    print(
        f"  {total:,} coordinates, median {float(np.median(counts)):.0f}, "
        f"p90 {float(np.quantile(counts, 0.9)):.0f}",
        flush=True,
    )
    if total <= 2_500_000:
        return geom
    print("  simplifying shared borders at 0.0004 degrees", flush=True)
    try:
        simplified = np.asarray(coverage_simplify(geom, 0.0004, simplify_boundary=True), dtype=object)
    except Exception as exc:
        print(f"  kept the original boundaries ({exc})", flush=True)
        return geom
    if len(simplified) != len(geom):
        print("  kept the original boundaries (simplify changed the tract count)", flush=True)
        return geom
    after = int(np.sum(get_num_coordinates(simplified)))
    print(f"  {after:,} coordinates after the shared-border simplify", flush=True)
    return simplified


def main() -> None:
    started = time.perf_counter()
    if not FORECAST.exists():
        raise SystemExit(f"Missing {FORECAST}")
    if not STATES.exists():
        raise SystemExit(f"Missing {STATES}")

    zip_path = ensure_census_zip()
    print("reading 2021 tract boundaries", flush=True)
    tracts = read_tract_frame(zip_path)
    geoid_column = next((name for name in ("GEOID", "GEOID20", "GEOID10") if name in tracts.columns), None)
    if geoid_column is None:
        raise SystemExit(f"No GEOID column in {list(tracts.columns)}")
    tracts["tract_id"] = geoid(tracts[geoid_column], 11)
    tracts = tracts.loc[~tracts["tract_id"].str[:2].isin(TERRITORIES)].copy()
    before = len(tracts)
    tracts = tracts.drop_duplicates("tract_id", keep="first")
    tracts = tracts.sort_values("tract_id").reset_index(drop=True)
    if len(tracts) != before:
        print(f"  dropped {before - len(tracts):,} duplicate tract ids", flush=True)

    geom = np.array(tracts.geometry.to_numpy(), dtype=object)
    shifted = 0
    for index, geometry in enumerate(geom):
        if geometry is None or geometry.is_empty or not needs_unwrap(geometry):
            continue
        geom[index] = unwrap_geometry(geometry)
        shifted += 1
    print(f"  {len(tracts):,} tracts, {shifted:,} shifted off the antimeridian", flush=True)
    geom = simplify_coverage(geom)

    print("reading state outlines", flush=True)
    states = gpd.read_parquet(STATES)
    states["state_id"] = geoid(states["state_id"], 2)
    state_geom = np.array(states.geometry.to_numpy(), dtype=object)
    for index, geometry in enumerate(state_geom):
        if geometry is not None and not geometry.is_empty and needs_unwrap(geometry):
            state_geom[index] = unwrap_geometry(geometry)

    print("reading forecast", flush=True)
    frame = pd.read_parquet(
        FORECAST,
        columns=["tract_id", "scenario", "year", "penetration", "EV_count", "V_i_y", "state_name"],
    )
    frame["tract_id"] = geoid(frame["tract_id"], 11)
    order = pd.Index(tracts["tract_id"].to_numpy())
    located = order.get_indexer(frame["tract_id"])
    forecast_only = int(frame.loc[located < 0, "tract_id"].nunique())
    frame = frame.loc[located >= 0].copy()
    frame["t"] = located[located >= 0]
    scenarios = [float(value) for value in sorted(frame["scenario"].round(2).unique())]
    years = [int(value) for value in sorted(frame["year"].unique())]
    scenario_lookup = {round(value, 2): index for index, value in enumerate(scenarios)}
    year_lookup = {int(value): index for index, value in enumerate(years)}
    frame["s"] = frame["scenario"].round(2).map(scenario_lookup)
    frame["y"] = frame["year"].astype(int).map(year_lookup)
    frame = frame.dropna(subset=["s", "y"])
    frame["s"] = frame["s"].astype(np.int8)
    frame["y"] = frame["y"].astype(np.int8)
    grouped = frame.groupby(["t", "s", "y"], sort=False, as_index=False)[["penetration", "EV_count", "V_i_y"]].mean()

    n_tract = len(tracts)
    n_scenario = len(scenarios)
    n_year = len(years)
    stride = n_scenario * n_year
    penetration = np.full(n_tract * stride, np.nan, dtype=np.float32)
    ev_count = np.full(n_tract * stride, np.nan, dtype=np.float32)
    stock = np.full(n_tract * stride, np.nan, dtype=np.float32)
    slot = (
        grouped["t"].to_numpy(np.int64) * stride
        + grouped["s"].to_numpy(np.int64) * n_year
        + grouped["y"].to_numpy(np.int64)
    )
    penetration[slot] = grouped["penetration"].to_numpy(np.float32)
    ev_count[slot] = grouped["EV_count"].to_numpy(np.float32)
    stock[slot] = grouped["V_i_y"].to_numpy(np.float32)
    missing = int(np.isnan(penetration).sum())
    print(f"  {n_tract:,} tracts × {n_scenario} scenarios × {n_year} years, {missing:,} empty cells", flush=True)
    finite_pen = penetration[np.isfinite(penetration)]
    if finite_pen.size and (float(finite_pen.min()) < -1e-4 or float(finite_pen.max()) > 1.01):
        raise SystemExit("Penetration left the 0–1 range")
    if np.any(ev_count[np.isfinite(ev_count)] < -1.0):
        raise SystemExit("EV counts include large negatives")

    tract_boxes = np.empty((n_tract, 4), dtype="<f4")
    tract_boxes[:] = np.nan
    for index, geometry in enumerate(geom):
        if geometry is None or geometry.is_empty:
            continue
        tract_boxes[index] = geometry.bounds
    fips = tracts["tract_id"].str[:2].to_numpy()
    conus = ~np.isin(fips, ["02", "15"])
    conus_box = tract_boxes[conus]
    usa_bbox = [
        float(np.nanmin(tract_boxes[:, 0])),
        float(np.nanmin(tract_boxes[:, 1])),
        float(np.nanmax(tract_boxes[:, 2])),
        float(np.nanmax(tract_boxes[:, 3])),
    ]
    conus_bbox = [
        float(np.nanmin(conus_box[:, 0])),
        float(np.nanmin(conus_box[:, 1])),
        float(np.nanmax(conus_box[:, 2])),
        float(np.nanmax(conus_box[:, 3])),
    ]
    if conus_bbox[0] < -140 or conus_bbox[2] > -60:
        print("  warning: lower-48 bounds look wider than the continent", conus_bbox, flush=True)

    state_rows = []
    state_features: list[str] = []
    for index, (state_id, abbr, state_name) in enumerate(
        states[["state_id", "STATE", "state_name"]].itertuples(index=False)
    ):
        body = geometry_json(state_geom[index])
        if body is not None:
            props = json.dumps({"fips": state_id, "abbr": str(abbr), "name": str(state_name)}, separators=(",", ":"))
            state_features.append(f'{{"type":"Feature","properties":{props},"geometry":{body}}}')
        mask = fips == state_id
        if not np.any(mask):
            continue
        chosen = tract_boxes[mask]
        state_rows.append(
            {
                "fips": state_id,
                "abbr": str(abbr),
                "name": str(state_name),
                "bbox": [
                    float(np.nanmin(chosen[:, 0])),
                    float(np.nanmin(chosen[:, 1])),
                    float(np.nanmax(chosen[:, 2])),
                    float(np.nanmax(chosen[:, 3])),
                ],
            }
        )
    state_rows.sort(key=lambda row: row["name"])
    scale = count_scale(ev_count)
    default_scenario = next((i for i, value in enumerate(scenarios) if abs(value - 0.60) < 1e-6), 0)
    default_year = next((i for i, value in enumerate(years) if value == 2050), len(years) - 1)
    meta = {
        "version": 2,
        "tract_count": n_tract,
        "scenarios": scenarios,
        "scenario_labels": [f"S{int(round(value * 100))}" for value in scenarios],
        "scenario_colors": [SCENARIO_COLOR.get(round(value, 2), "#606060") for value in scenarios],
        "years": years,
        "default_scenario": default_scenario,
        "default_year": default_year,
        "penetration_label": "Percent of light-duty vehicles",
        "penetration_lut": lut("YlOrRd"),
        "count_lut": lut("YlGnBu"),
        "count_scale": scale,
        "nodata": list(NODATA),
        "conus_bbox": conus_bbox,
        "usa_bbox": usa_bbox,
        "states": state_rows,
        "boundary": "Census cartographic boundaries, 2021, 1:500,000",
        "forecast_tracts_without_polygon": forecast_only,
    }

    print("writing tract polygons", flush=True)
    tract_features: list[str] = []
    skipped = 0
    for index, geometry in enumerate(geom):
        try:
            body = geometry_json(geometry)
        except Exception as exc:
            print(f"  skip tract {tracts['tract_id'].iloc[index]}: {exc}", flush=True)
            body = None
        if body is None:
            skipped += 1
            continue
        tract_features.append(f'{{"type":"Feature","id":{index},"properties":{{}},"geometry":{body}}}')
    if skipped:
        print(f"  {skipped:,} tracts had no drawable polygon", flush=True)
    write_features(OUT / "tracts.geojson", tract_features)
    write_features(OUT / "states.geojson", state_features)

    values_header = struct.pack("<4sIIII", b"EVVL", VERSION, n_tract, n_scenario, n_year)
    values = b"".join(
        [
            values_header,
            np.ascontiguousarray(penetration, dtype="<f4").tobytes(),
            np.ascontiguousarray(ev_count, dtype="<f4").tobytes(),
            np.ascontiguousarray(stock, dtype="<f4").tobytes(),
        ]
    )
    ids = "".join(tracts["tract_id"].tolist()).encode("ascii")
    if len(ids) != n_tract * 11:
        raise SystemExit("Tract ids are not 11 ASCII digits")

    write_bytes(OUT / "values.bin", values)
    write_bytes(OUT / "ids.bin", ids)
    write_bytes(OUT / "bbox.bin", np.ascontiguousarray(tract_boxes, dtype="<f4").tobytes())
    write_bytes(OUT / "meta.json", json.dumps(meta).encode("utf-8"))
    stale_mesh = OUT / "geometry.bin"
    if stale_mesh.exists():
        stale_mesh.unlink()

    sample_id = "17043845808"
    if sample_id in order:
        sample_index = int(order.get_loc(sample_id))
        cell = sample_index * stride + scenario_lookup[0.2] * n_year + year_lookup[2025]
        print(
            f"  check {sample_id} S20 2025 penetration {float(penetration[cell]):.4f}, "
            f"EVs {float(ev_count[cell]):.1f}",
            flush=True,
        )
    s60 = scenario_lookup.get(0.6)
    y2050 = year_lookup.get(2050)
    if s60 is not None and y2050 is not None:
        total_ev = 0.0
        total_stock = 0.0
        for tract_index in range(n_tract):
            cell = tract_index * stride + s60 * n_year + y2050
            ev_value = float(ev_count[cell])
            stock_value = float(stock[cell])
            if np.isfinite(ev_value):
                total_ev += ev_value
            if np.isfinite(stock_value):
                total_stock += stock_value
        share = total_ev / total_stock if total_stock else float("nan")
        print(f"  mapped S60 2050: {total_ev / 1e6:.2f} million EVs, {share * 100:.1f}% of stock", flush=True)

    elapsed = time.perf_counter() - started
    tract_mb = (OUT / "tracts.geojson").stat().st_size / 1e6
    state_mb = (OUT / "states.geojson").stat().st_size / 1e6
    print(
        f"wrote {OUT} in {elapsed:.1f}s "
        f"(tracts {tract_mb:.1f} MB, states {state_mb:.1f} MB, values {len(values) / 1e6:.1f} MB)",
        flush=True,
    )


if __name__ == "__main__":
    main()
