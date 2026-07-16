#!/usr/bin/env python3
"""
===============================================================================
Script 2 of 4 (new): Voronoi Generation (per service territory / utility)
===============================================================================
Goal
----
Create ONE GeoJSON file of Voronoi polygons per utility (service territory),
using the substation point GeoJSONs produced by `00_substation_divider.py`:

  outputs/GeoJSON/<STATE><territory_id>.geojson

Each output Voronoi GeoJSON will be written as:

  outputs/voronoi_polygons/<STATE><territory_id>_voronoi.geojson

and will contain polygons clipped to the service territory boundary and a
required `Voronoi_ID` field (used later by `03_generate_intersections.py`).

Inputs
------
- Substation points per territory:
  outputs/GeoJSON/*.geojson  (skips Lonely.geojson and *_voronoi.geojson)
- Service territory polygons:
  inputs/retail_service_territories.geojson

Notes
-----
- CRS: This pipeline uses EPSG:3857 for centroids and points; Voronoi outputs are
  also written in EPSG:3857 to support spatial joins without reprojection.
- Dependencies: geopandas + shapely. Voronoi uses shapely.ops.voronoi_diagram.
===============================================================================
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import gc
import time
from typing import Optional, Tuple, List, Dict

import pandas as pd
import geopandas as gpd

try:
    from shapely.geometry import MultiPoint
    from shapely.ops import voronoi_diagram
except Exception:  # pragma: no cover
    MultiPoint = None
    voronoi_diagram = None


TARGET_CRS = "EPSG:3857"

# Point files created by script 00 are named like "AL17534.geojson"
TERRITORY_NAME_RE = re.compile(r"^(?P<state>[A-Z]{2})(?P<territory_id>\d+)$")


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_territories(territories_path: str) -> gpd.GeoDataFrame:
    territories = gpd.read_file(territories_path)
    required = {"ID", "STATE", "geometry"}
    missing = required - set(territories.columns)
    if missing:
        raise ValueError(f"Territories file missing required columns: {sorted(missing)}")

    territories = territories.rename(columns={"ID": "territory_id", "STATE": "territory_state"})
    territories["territory_id"] = territories["territory_id"].astype(str)
    territories["territory_state"] = territories["territory_state"].astype(str)

    if territories.crs is None:
        logging.warning("Territories CRS is missing; assuming %s", TARGET_CRS)
        territories = territories.set_crs(TARGET_CRS)
    elif str(territories.crs) != TARGET_CRS:
        territories = territories.to_crs(TARGET_CRS)

    return territories


def parse_territory_name_from_file(file_path: str) -> Optional[Tuple[str, str, str]]:
    """
    Returns (territory_name, state_abbr, territory_id) if the filename matches
    <STATE><digits>.geojson, else None.
    """
    base = os.path.basename(file_path)
    if not base.lower().endswith(".geojson"):
        return None
    name = base[:-8]  # strip ".geojson"

    if name == "Lonely" or name.endswith("_voronoi"):
        return None

    m = TERRITORY_NAME_RE.match(name)
    if not m:
        return None

    state_abbr = m.group("state")
    territory_id = m.group("territory_id")
    territory_name = f"{state_abbr}{territory_id}"
    return territory_name, state_abbr, territory_id


def safe_sjoin(left: gpd.GeoDataFrame, right: gpd.GeoDataFrame, how: str, predicate: str) -> gpd.GeoDataFrame:
    """
    GeoPandas API compatibility: predicate= (new) vs op= (old).
    """
    try:
        return gpd.sjoin(left, right, how=how, predicate=predicate)
    except TypeError:  # pragma: no cover
        return gpd.sjoin(left, right, how=how, op=predicate)


def resolve_boundary_polygon(
    territories_gdf: gpd.GeoDataFrame,
    territory_state: str,
    territory_id: str,
) -> Optional[object]:
    sel = territories_gdf[
        (territories_gdf["territory_state"] == territory_state) & (territories_gdf["territory_id"] == str(territory_id))
    ]
    if sel.empty:
        return None
    # union in case of multi-part territories
    try:
        return sel.geometry.union_all()
    except AttributeError:
        # Fallback for older GeoPandas versions
        return sel.geometry.unary_union


def choose_point_id_column(points_gdf: gpd.GeoDataFrame) -> str:
    for col in ["ID", "OBJECTID", "ObjID", "Unique_ID", "GlobalID"]:
        if col in points_gdf.columns:
            return col
    return "__rowid__"


def generate_voronoi_polygons_for_points(
    points_gdf: gpd.GeoDataFrame,
    boundary_polygon,
    envelope_buffer_m: float = 20000.0,
) -> gpd.GeoDataFrame:
    """
    Returns a GeoDataFrame with one polygon geometry per input point, aligned by
    `pt_key` (string id) in the returned frame.
    """
    if voronoi_diagram is None or MultiPoint is None:
        raise RuntimeError(
            "Shapely Voronoi support not available. Install/upgrade shapely "
            "so `shapely.ops.voronoi_diagram` is available."
        )

    # Prepare points
    pts = points_gdf.copy()
    pts = pts[~pts.geometry.isna()].copy()
    pts = pts[pts.geometry.geom_type == "Point"].copy()
    if pts.empty:
        return gpd.GeoDataFrame({"pt_key": [], "geometry": []}, crs=TARGET_CRS)

    id_col = choose_point_id_column(pts)
    if id_col == "__rowid__":
        pts["pt_key"] = pts.index.astype(str)
    else:
        pts["pt_key"] = pts[id_col].astype(str)

    # Deduplicate identical point coordinates to avoid Voronoi instability
    pts["__x"] = pts.geometry.x
    pts["__y"] = pts.geometry.y
    pts = pts.drop_duplicates(subset=["__x", "__y"]).drop(columns=["__x", "__y"])

    if len(pts) == 1:
        out = gpd.GeoDataFrame({"pt_key": [pts.iloc[0]["pt_key"]], "geometry": [boundary_polygon]}, crs=TARGET_CRS)
        return out

    # Build a generous envelope so all regions are finite
    env = boundary_polygon.envelope.buffer(envelope_buffer_m)
    mp = MultiPoint(list(pts.geometry))

    diagram = voronoi_diagram(mp, envelope=env, edges=False)
    if diagram.is_empty:
        return gpd.GeoDataFrame({"pt_key": [], "geometry": []}, crs=TARGET_CRS)

    # Extract polygons from diagram (GeometryCollection)
    polys: List[object]
    if hasattr(diagram, "geoms"):
        polys = [g for g in diagram.geoms if not g.is_empty]
    else:  # pragma: no cover
        polys = [diagram]

    # Clip to boundary
    clipped: List[object] = []
    for poly in polys:
        try:
            inter = poly.intersection(boundary_polygon)
        except Exception:
            continue
        if inter.is_empty:
            continue
        clipped.append(inter)

    if not clipped:
        return gpd.GeoDataFrame({"pt_key": [], "geometry": []}, crs=TARGET_CRS)

    polys_gdf = gpd.GeoDataFrame({"poly_idx": range(len(clipped)), "geometry": clipped}, crs=TARGET_CRS)

    # Assign each point to the polygon that contains it
    pts_for_join = pts[["pt_key", "geometry"]].copy()
    joined = safe_sjoin(pts_for_join, polys_gdf, how="left", predicate="within")

    # Fallback for points on edges (within may fail): try intersects
    if joined["poly_idx"].isna().any():
        missing = joined[joined["poly_idx"].isna()][["pt_key", "geometry"]].copy()
        if not missing.empty:
            joined2 = safe_sjoin(missing, polys_gdf, how="left", predicate="intersects")
            joined = joined.dropna(subset=["poly_idx"]).copy()
            joined = pd.concat([joined, joined2.dropna(subset=["poly_idx"])], ignore_index=True)

    # As last resort: nearest polygon by distance
    if joined["poly_idx"].isna().any():
        still_missing = joined[joined["poly_idx"].isna()][["pt_key", "geometry"]].copy()
        if not still_missing.empty:
            poly_geoms = polys_gdf.set_index("poly_idx").geometry
            fixed_rows = []
            for _, r in still_missing.iterrows():
                pt = r["geometry"]
                nearest_idx = min(poly_geoms.index, key=lambda i: pt.distance(poly_geoms.loc[i]))
                fixed_rows.append({"pt_key": r["pt_key"], "poly_idx": nearest_idx})
            joined = joined.drop(columns=["index_right"], errors="ignore")
            joined.loc[joined["poly_idx"].isna(), "poly_idx"] = pd.Series(
                {row["pt_key"]: row["poly_idx"] for row in fixed_rows}
            ).reindex(joined.loc[joined["poly_idx"].isna(), "pt_key"]).values

    # Build final per-point polygons
    joined = joined.dropna(subset=["poly_idx"]).copy()
    joined["poly_idx"] = joined["poly_idx"].astype(int)
    poly_map = polys_gdf.set_index("poly_idx").geometry
    out = gpd.GeoDataFrame(
        {"pt_key": joined["pt_key"].astype(str).values, "geometry": [poly_map.loc[i] for i in joined["poly_idx"].values]},
        crs=TARGET_CRS,
    )
    return out


def build_voronoi_gdf(
    points_gdf: gpd.GeoDataFrame,
    territory_name: str,
    territory_state: str,
    territory_id: str,
    boundary_polygon,
) -> gpd.GeoDataFrame:
    # Create per-point polygons
    poly_per_point = generate_voronoi_polygons_for_points(points_gdf, boundary_polygon)
    if poly_per_point.empty:
        return poly_per_point

    # Use pt_key to build stable Voronoi_ID
    poly_per_point["territory_name"] = territory_name
    poly_per_point["territory_state"] = territory_state
    poly_per_point["territory_id"] = str(territory_id)
    poly_per_point["STATE"] = territory_state
    poly_per_point["SERVICE"] = str(territory_id)
    poly_per_point["Voronoi_ID"] = poly_per_point["territory_id"].astype(str) + "-" + poly_per_point["pt_key"].astype(str)

    # Order columns
    cols = ["Voronoi_ID", "pt_key", "territory_id", "territory_state", "territory_name", "STATE", "SERVICE", "geometry"]
    poly_per_point = poly_per_point[cols].copy()
    return poly_per_point


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Voronoi polygons per service territory utility.")
    parser.add_argument("--state", type=str, help="Run for a single state abbreviation (e.g. 'CA').")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing *_voronoi.geojson files.")
    parser.add_argument("--limit", type=int, default=0, help="Only process first N territories (0 = no limit).")
    args = parser.parse_args()

    setup_logging()
    overall_start = time.time()
    logging.info("--- Script 2: Voronoi Generation ---")

    points_dir = os.path.join("outputs", "GeoJSON")
    output_dir = os.path.join("outputs", "voronoi_polygons")
    territories_path = os.path.join("inputs", "retail_service_territories.geojson")
    summary_file = os.path.join("outputs", "voronoi_generation_summary.txt")

    if not os.path.isdir(points_dir):
        raise FileNotFoundError(f"Points folder not found: {points_dir}")
    if not os.path.exists(territories_path):
        raise FileNotFoundError(f"Territories file not found: {territories_path}")

    # Create output directory for Voronoi polygons
    os.makedirs(output_dir, exist_ok=True)
    logging.info("Output directory: %s", output_dir)

    # Clear previous summary file
    if os.path.exists(summary_file):
        os.remove(summary_file)

    section_start = time.time()
    logging.info("Loading territory boundaries...")
    territories_gdf = load_territories(territories_path)
    logging.info("Loaded %d territory boundaries in %.2f seconds", len(territories_gdf), time.time() - section_start)

    # Collect territory point files
    point_files: List[str] = []
    for fname in os.listdir(points_dir):
        if not fname.lower().endswith(".geojson"):
            continue
        if fname == "Lonely.geojson" or fname.endswith("_voronoi.geojson"):
            continue
        full = os.path.join(points_dir, fname)
        parsed = parse_territory_name_from_file(full)
        if parsed is None:
            continue
        territory_name, state_abbr, _ = parsed
        if args.state and state_abbr != args.state.upper():
            continue
        point_files.append(full)

    point_files.sort()
    if args.limit and args.limit > 0:
        point_files = point_files[: args.limit]

    logging.info("Found %d territory point file(s) to process.", len(point_files))
    if not point_files:
        logging.warning("No territory point files found. Nothing to do.")
        return

    processed = 0
    skipped = 0
    failed = 0
    total_polygons = 0
    territory_stats = []

    section_start = time.time()
    logging.info("Starting Voronoi polygon generation for %d territory file(s)...", len(point_files))

    for file_path in point_files:
        parsed = parse_territory_name_from_file(file_path)
        if parsed is None:
            continue
        territory_name, state_abbr, territory_id = parsed

        out_path = os.path.join(output_dir, f"{territory_name}_voronoi.geojson")
        if os.path.exists(out_path) and not args.overwrite:
            logging.info("Skipping %s (already exists). Use --overwrite to regenerate.", os.path.basename(out_path))
            skipped += 1
            continue

        territory_start = time.time()
        logging.info("Processing territory %s from %s", territory_name, os.path.basename(file_path))

        try:
            pts = gpd.read_file(file_path)
            num_points = len(pts)
            logging.info("  Loaded %d substation point(s)", num_points)
        except Exception as e:
            logging.error("Failed to read points file %s: %s", file_path, e)
            failed += 1
            continue

        # Ensure CRS
        if pts.crs is None:
            logging.warning("Points CRS missing for %s; assuming %s", territory_name, TARGET_CRS)
            pts = pts.set_crs(TARGET_CRS)
        elif str(pts.crs) != TARGET_CRS:
            pts = pts.to_crs(TARGET_CRS)

        # Determine territory_id/state from file columns if present (more robust than filename)
        if "territory_id" in pts.columns and "territory_state" in pts.columns and not pts.empty:
            try:
                territory_id = str(pts["territory_id"].iloc[0])
                state_abbr = str(pts["territory_state"].iloc[0])
                territory_name = f"{state_abbr}{territory_id}"
                out_path = os.path.join(output_dir, f"{territory_name}_voronoi.geojson")
            except Exception:
                pass

        boundary = resolve_boundary_polygon(territories_gdf, state_abbr, territory_id)
        if boundary is None:
            logging.warning(
                "No boundary polygon found for %s (state=%s, territory_id=%s). "
                "Falling back to buffered convex hull of points.",
                territory_name,
                state_abbr,
                territory_id,
            )
            try:
                # Use union_all() for newer GeoPandas, fallback to unary_union for older versions
                try:
                    pts_union = pts.geometry.union_all()
                except AttributeError:
                    pts_union = pts.geometry.unary_union
                boundary = pts_union.convex_hull.buffer(50000.0)
            except Exception as e:
                logging.error("Failed to build fallback boundary for %s: %s", territory_name, e)
                failed += 1
                continue

        try:
            vor_gdf = build_voronoi_gdf(pts, territory_name, state_abbr, territory_id, boundary)
        except Exception as e:
            logging.error("Voronoi generation failed for %s: %s", territory_name, e)
            failed += 1
            continue

        if vor_gdf.empty:
            logging.warning("No Voronoi polygons produced for %s (empty).", territory_name)
            failed += 1
            continue

        # Sanity checks
        if "Voronoi_ID" not in vor_gdf.columns:
            logging.error("Internal error: Voronoi_ID missing for %s. Skipping write.", territory_name)
            continue
        if not all(t in ("Polygon", "MultiPolygon") for t in vor_gdf.geometry.geom_type.unique()):
            logging.warning(
                "Unexpected geometry types for %s: %s", territory_name, sorted(vor_gdf.geometry.geom_type.unique())
            )

        try:
            vor_gdf.to_file(out_path, driver="GeoJSON")
            num_polygons = len(vor_gdf)
            total_polygons += num_polygons
            territory_elapsed = time.time() - territory_start
            logging.info("  Created %d polygon(s) in %.2f seconds", num_polygons, territory_elapsed)
            logging.info("Wrote Voronoi GeoJSON: %s", os.path.basename(out_path))
            processed += 1
            territory_stats.append({
                "territory": territory_name,
                "state": state_abbr,
                "polygons": num_polygons,
                "time": territory_elapsed
            })
        except Exception as e:
            logging.error("Failed to write Voronoi GeoJSON %s: %s", out_path, e)
            failed += 1
        finally:
            del pts, vor_gdf
            gc.collect()

    section_elapsed = time.time() - section_start
    overall_elapsed = time.time() - overall_start
    logging.info("--- Voronoi polygon generation complete in %.2f seconds ---", section_elapsed)
    logging.info("Summary: processed=%d skipped=%d failed=%d total_polygons=%d", processed, skipped, failed, total_polygons)

    # Write summary file
    with open(summary_file, "w") as f:
        f.write("Voronoi Polygon Generation Summary\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Overall processing time: {overall_elapsed:.2f} seconds\n")
        f.write(f"Polygon generation time: {section_elapsed:.2f} seconds\n\n")
        f.write(f"Territories processed: {processed}\n")
        f.write(f"Territories skipped: {skipped}\n")
        f.write(f"Territories failed: {failed}\n")
        f.write(f"Total Voronoi polygons created: {total_polygons}\n")
        f.write(f"Average polygons per territory: {total_polygons / processed if processed > 0 else 0:.1f}\n\n")
        f.write(f"Output directory: {output_dir}\n\n")
        f.write("Territory Details:\n")
        f.write("-" * 60 + "\n")
        f.write(f"{'Territory':<15} {'State':<6} {'Polygons':<10} {'Time (s)':<10}\n")
        f.write("-" * 60 + "\n")
        for stat in sorted(territory_stats, key=lambda x: x["territory"]):
            f.write(f"{stat['territory']:<15} {stat['state']:<6} {stat['polygons']:<10} {stat['time']:<10.2f}\n")

    logging.info("Summary written to: %s", summary_file)


if __name__ == "__main__":
    main()

