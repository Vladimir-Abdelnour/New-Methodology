# Geospatial Assignment — QA and optional exports

## 04_compare_voronoi_counts.py

Compares Voronoi polygon counts derived from output GeoJSON folders against expectations (e.g. generation summaries / territory inventories). Use after `02_generate_voronoi.py` to catch missing or empty territory files.

```bash
cd "Geospatial Assignment"
python 04_compare_voronoi_counts.py
```

Typical outputs are text summaries under `outputs/` (e.g. `voronoi_count_comparison.txt`, generation summaries).

## 05_generate_per_tract_adoption_geojson.py

Present in this folder for symmetry with Merging’s tract-adoption export. Prefer the maintained implementation in Merging:

- [../04_merging/exports_and_diagnostics.md](../04_merging/exports_and_diagnostics.md) → `05_generate_per_tract_adoption_geojson.py`

If this Geospatial copy is empty or stale, run the Merging script instead.
