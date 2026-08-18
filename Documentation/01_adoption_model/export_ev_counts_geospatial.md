# export_ev_counts_geospatial.py

Join adoption-trajectory EV counts to **census tract polygons** (TIGER/Line) and export Shapefile + GeoJSON layers by year and scenario.

## Purpose

For selected milestone years (default 2025, 2030, 2035, 2040, 2045, 2050):

1. Load tract boundaries from `tiger_cache/tl_2023_{STATEFP}_tract/`.
2. Join `EV_{year}` columns from `outputs/adoption_trajectories/adoption_trajectories_S*.csv`.
3. Write geospatial packages under `outputs/ev_counts_geospatial/`.

Scenarios run in parallel with a RAM cap (`MAX_RAM_GB`, default 18).

## Usage

```bash
cd "Adoption Model"
python export_ev_counts_geospatial.py
python export_ev_counts_geospatial.py --year 2030
python export_ev_counts_geospatial.py --year 2025 --year 2050
```

**Requires:** `pandas`, `geopandas` (and shapely).

## Inputs

| Path | Role |
|------|------|
| `outputs/adoption_trajectories/adoption_trajectories_S{20..100}.csv` | EV counts by tract × year |
| `tiger_cache/tl_2023_*_tract/` | Per-state TIGER tract shapefiles |

## Outputs

| Path | Role |
|------|------|
| `outputs/ev_counts_geospatial/` | Per-year folders with scenario layers (SHP + GeoJSON) |

Full run (5 scenarios × 6 years × 2 formats) can take several minutes (~68k tracts per layer).

## Related

- Trajectory generation: [plotting.md](plotting.md)
- Merging’s tract adoption export (different I/O layout): [../04_merging/exports_and_diagnostics.md](../04_merging/exports_and_diagnostics.md)
