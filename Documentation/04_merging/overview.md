# Merging — Overview

Allocate tract charging loads onto **Voronoi / substation** polygons, rank substations (CUPI), and export map-ready products.

## Pipeline order

```mermaid
flowchart TD
  A[tract_to_voronoi_profiles.py] --> B[priority_substations_analysis.py]
  B --> C[generate_extended_summary.py]
  B --> D[04_create_final_geojson.py]
  D --> E[05_convert_to_shp.py]
  D --> F[06_convert_to_gdb.py]
  G[05_generate_per_tract_adoption_geojson.py] -.-> H[Independent: tract adoption maps]
```

| Script | Doc |
|--------|-----|
| `tract_to_voronoi_profiles.py` | [tract_to_voronoi_profiles.md](tract_to_voronoi_profiles.md) |
| `priority_substations_analysis.py` | [priority_substations_analysis.md](priority_substations_analysis.md) |
| `generate_extended_summary.py` | [generate_extended_summary.md](generate_extended_summary.md) |
| `04_create_final_geojson.py` | [create_final_geojson.md](create_final_geojson.md) |
| SHP / GDB / tract adoption / QA utilities | [exports_and_diagnostics.md](exports_and_diagnostics.md) |

## Upstream dependencies

- **Charging Profiles** → `inputs/tract_charging_profiles/ev_load_S*_*.csv`
- **Geospatial Assignment** → `inputs/mappings/{STATE}_mapping.csv` and Voronoi GeoJSONs under `inputs/GeoJSON…`
- **Adoption Model** (optional maps) → `inputs/adoption_trajectories/`

See [inputs.md](inputs.md).

## Typical run

```bash
cd Merging
python tract_to_voronoi_profiles.py --processes 4
python priority_substations_analysis.py
python generate_extended_summary.py
python 04_create_final_geojson.py --overwrite
python 05_convert_to_shp.py
# optional (requires ArcPy):
python 06_convert_to_gdb.py
```

Terms: [glossary.md](../glossary.md).
