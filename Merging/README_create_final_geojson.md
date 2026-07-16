# Create Final GeoJSON (Priority Substations Workflow)

This document describes the **refactored** `04_create_final_geojson.py` script.

## Purpose

Generate **map-ready GeoJSONs** for substation Voronoi polygons by merging:

- **Voronoi geometries** (spatial polygons)
- **Core impact outputs** produced by `priority_substations_analysis.py`

Each output GeoJSON includes **both**:

- `delta_E_annual_kwh` (annual energy throughput increase, kWh)
- `delta_P_peak_kw` (peak power increase, kW)

## Inputs

### 1) Voronoi geometry (GeoJSON)

**Directory:**

`inputs/GeoJSON (distance based)/`

**Files:**

`*.geojson` (one per utility/service territory)

**Required field:**

- `Voronoi_ID` (string key used for merging)

See `inputs/README.md` for full details on geometry attributes.

### 2) Core impact results (CSV)

**Directory:**

`outputs/priority_substations/core_impact_by_scenario/`

**Per scenario:**

`S60/`, `S80/`, `S100/`

**Per charging profile (wide format):**

`regular.csv`, `smart_25.csv`, `smart_50.csv`, `smart_80.csv`, `smart_95.csv`

**Required columns:**

- `Voronoi_ID`
- `peak_kw_{year}` (e.g., `peak_kw_2030`)
- `annual_kwh_{year}` (e.g., `annual_kwh_2030`)

Optional (preserved into output if present in CSV):

- `SERVICE`
- `SERVICE_NAME`

## Outputs

**Base output directory:**

`outputs/priority_substations/geojson_by_scenario/`

**Structure (required):**

```
outputs/priority_substations/geojson_by_scenario/
└── S{scenario}/
    └── {charging_profile}/
        └── core_impact_{scenario}_{charging_profile}_{year}.geojson
```

**Example output path:**

`outputs/priority_substations/geojson_by_scenario/S60/regular/core_impact_S60_regular_2030.geojson`

## What each GeoJSON contains

For each Voronoi polygon feature:

- all geometry + base properties from the original Voronoi GeoJSON inputs
- plus the joined impact columns for the requested `(scenario, charging_profile, year)`:
  - `delta_P_peak_kw`
  - `delta_E_annual_kwh`
  - `scenario`
  - `charging_profile`
  - `year`
  - (optional) `SERVICE`, `SERVICE_NAME` if present in the profile CSV

Polygons that do not match a row in the core impact CSV will get:

- `delta_P_peak_kw = 0.0`
- `delta_E_annual_kwh = 0.0`

## Usage

Run from the project root (same folder as `04_create_final_geojson.py`).

### Run everything (all scenarios, all profiles, all available years)

```bash
python 04_create_final_geojson.py
```

### Run one scenario/profile for one year

```bash
python 04_create_final_geojson.py --scenario S60 --profile regular --year 2030
```

### Run multiple scenarios/profiles

Comma-separated lists are supported:

```bash
python 04_create_final_geojson.py --scenario S60,S100 --profile regular,smart_50
```

### Overwrite existing outputs

```bash
python 04_create_final_geojson.py --scenario S60 --profile regular --year 2030 --overwrite
```

## Notes on performance

- The script loads **all Voronoi geometry files** into memory once, then writes many per-year outputs.
- Output GeoJSONs can be large (national coverage).
- If you only need a subset, use `--scenario`, `--profile`, and `--year` filters.

## Related docs

- `README_priority_substations_analysis.md` (explains how core impact CSVs are produced)
- `inputs/README.md` (explains Voronoi GeoJSON inputs)

