# Inputs Directory

This directory contains all input data files required for the substation loading analysis and merging process.

## Folder Structure

```
inputs/
├── mappings/                          # State-specific mapping files
│   └── {STATE_CODE}_mapping.csv      # One file per US state (50 files)
├── tract_charging_profiles/          # EV charging load profiles
│   └── ev_load_S{scenario}_{type}.csv # Charging profiles by scenario and type
├── adoption_trajectories/            # EV adoption trajectory data
│   └── adoption_trajectories_S{scenario}.csv # Adoption trajectories by scenario
├── GeoJSON (distance based)/         # Individual Voronoi polygon geometries
│   └── {STATE_CODE}{SERVICE}_voronoi.geojson # One file per utility/service territory
├── Retail_Service_Territories.geojson # Utility service territory metadata (single file)
└── tract_boundaries.geojson          # Census tract boundary geometries (single file)
```

---

## 1. Mappings Directory

### Location
`inputs/mappings/`

### File Naming Convention
`{STATE_CODE}_mapping.csv`

Where `{STATE_CODE}` is the two-letter US state abbreviation (e.g., `CA`, `TX`, `NY`).

**Example files:**
- `CA_mapping.csv` - California mapping
- `TX_mapping.csv` - Texas mapping
- `NY_mapping.csv` - New York mapping

### File Format
CSV files with the following columns:

| Column Name | Description | Data Type |
|------------|-------------|-----------|
| `GEOID` | Census tract identifier (15-digit FIPS code) | String |
| `Voronoi_ID` | Voronoi diagram identifier linking tract to substation | String |
| `STATE` | Two-letter state abbreviation | String |
| `SERVICE` | Substation service identifier | String |

### Purpose
These files provide the spatial mapping between:
- **Census tracts** (GEOID) → **Substations** (SERVICE)
- The mapping is facilitated through Voronoi diagram IDs, which represent the spatial partitioning of service territories

### Usage
Used to associate census tract-level EV charging data with the appropriate substation service areas for load aggregation and analysis.

---

## 2. Tract Charging Profiles Directory

### Location
`inputs/tract_charging_profiles/`

### File Naming Convention
`ev_load_S{scenario}_{charging_type}.csv`

Where:
- `{scenario}` = `60`, `80`, or `100` (represents EV adoption scenario percentage)
- `{charging_type}` = `regular`, `smart_25`, `smart_50`, `smart_80`, or `smart_95` (represents charging behavior type)

**Example files:**
- `ev_load_S100_regular.csv` - 100% adoption, regular charging
- `ev_load_S80_smart_50.csv` - 80% adoption, 50% smart charging
- `ev_load_S60_smart_95.csv` - 60% adoption, 95% smart charging

### File Format
CSV files with the following columns:

| Column Name | Description | Data Type |
|------------|-------------|-----------|
| `scenario` | EV adoption scenario identifier (S60, S80, S100) | String |
| `charging_profile` | Charging behavior type (regular, smart_25, smart_50, smart_80, smart_95) | String |
| `tract_id` | Census tract identifier (11-digit FIPS code) | String |
| `county_id` | County identifier (5-digit FIPS code) | String |
| `state_id` | State numeric identifier | Integer |
| `state_name` | Full state name | String |
| `year` | Analysis year | Integer |
| `ev_count` | Number of electric vehicles in the tract | Float |
| `annual_energy_kwh` | Annual energy consumption in kilowatt-hours | Float |
| `peak_kw` | Peak power demand in kilowatts | Float |

### Purpose
These files contain electric vehicle (EV) charging load profiles at the census tract level for different:
- **Adoption scenarios**: S60 (60%), S80 (80%), S100 (100%)
- **Charging behaviors**:
  - `regular`: Standard/uncontrolled charging
  - `smart_25`: 25% of vehicles use smart charging
  - `smart_50`: 50% of vehicles use smart charging
  - `smart_80`: 80% of vehicles use smart charging
  - `smart_95`: 95% of vehicles use smart charging

### Usage
Used to calculate substation-level EV load by aggregating tract-level data based on the mappings provided in the `mappings/` directory.

---

## 3. Adoption Trajectories Directory

### Location
`inputs/adoption_trajectories/`

### File Naming Convention
`adoption_trajectories_S{scenario}.csv`

Where `{scenario}` = `20`, `40`, `60`, `80`, or `100` (represents EV adoption scenario percentage).

**Example files:**
- `adoption_trajectories_S100.csv` - 100% adoption scenario
- `adoption_trajectories_S80.csv` - 80% adoption scenario
- `adoption_trajectories_S60.csv` - 60% adoption scenario
- `adoption_trajectories_S40.csv` - 40% adoption scenario
- `adoption_trajectories_S20.csv` - 20% adoption scenario

### File Format
CSV files with the following columns:

| Column Name | Description | Data Type |
|------------|-------------|-----------|
| `tract_id` | Census tract identifier (11-digit FIPS code) | String |
| `county_id` | County identifier (5-digit FIPS code) | String |
| `state_id` | State numeric identifier | Integer |
| `state_name` | Full state name | String |
| `PF_new` | Propensity factor (new) | Float |
| `K_i` | Adoption curve parameter | Float |
| `R_fit` | Fitted adoption rate parameter | Float |
| `R_guess` | Initial guess for adoption rate | Float |
| `V_i` | Vehicle fleet size parameter | Float |
| `rmse` | Root mean square error of fit | Float |
| `fit_status` | Status of the fitting process (e.g., "solver_fail_recovered") | String |
| `fleet_total_2050` | Total vehicle fleet size projected for 2050 | Float |
| `A_2025_pct` | EV adoption percentage in 2025 | Float |
| `A_2030_pct` | EV adoption percentage in 2030 | Float |
| `A_2035_pct` | EV adoption percentage in 2035 | Float |
| `A_2040_pct` | EV adoption percentage in 2040 | Float |
| `A_2045_pct` | EV adoption percentage in 2045 | Float |
| `A_2050_pct` | EV adoption percentage in 2050 | Float |

### Purpose
These files contain electric vehicle (EV) adoption trajectory data at the census tract level for different adoption scenarios:
- **S20**: 20% adoption scenario
- **S40**: 40% adoption scenario
- **S60**: 60% adoption scenario
- **S80**: 80% adoption scenario
- **S100**: 100% adoption scenario

The files include:
- Fitted adoption curve parameters for each tract
- Projected adoption percentages at 5-year intervals (2025-2050)
- Fleet size projections
- Model fitting statistics and status

### Usage
Used to understand and project EV adoption rates over time at the census tract level, which informs the charging load profiles and substation loading analysis.

---

## 4. GeoJSON (distance based) Directory

### Location
`inputs/GeoJSON (distance based)/`

### File Naming Convention
`{STATE_CODE}{SERVICE}_voronoi.geojson`

Where:
- `{STATE_CODE}` = Two-letter US state abbreviation (e.g., `WY`, `CA`, `TX`)
- `{SERVICE}` = Substation service identifier (numeric utility ID)

**Example files:**
- `WY19156_voronoi.geojson` - Wyoming, utility/service territory 19156
- `CA14328_voronoi.geojson` - California, utility/service territory 14328
- `TX55937_voronoi.geojson` - Texas, utility/service territory 55937

### File Format
GeoJSON FeatureCollection files with the following structure:

**Coordinate Reference System:** EPSG:3857 (Web Mercator)

**Feature Properties (key fields):**
- `Voronoi_ID` - Unique identifier linking polygon to substation (format: "{SERVICE}-{ID}") (String)
- `Utility_ID` - Utility/service territory identifier (matches SERVICE in mapping files) (String)
- `State_Abbr` - Two-letter state abbreviation (String)
- `territory_name` - Full territory identifier (format: "{STATE_CODE}{SERVICE}") (String)
- `NAME_left` - Substation name (String)
- `LATITUDE` - Substation latitude (Float)
- `LONGITUDE` - Substation longitude (Float)
- `MAX_VOLT` - Maximum voltage (Float)
- `MIN_VOLT` - Minimum voltage (Float)
- `TYPE_left` - Substation type (e.g., "SUBSTATION", "TAP") (String)
- Additional utility metadata fields (territory info, utility name, etc.)

**Geometry:**
- Type: `Polygon` or `MultiPolygon`
- Coordinates: Array of coordinate pairs in Web Mercator projection

### Purpose
These files contain the spatial geometries for Voronoi polygons that represent the service areas for individual utility/service territories. Each file contains all Voronoi polygons associated with a specific utility service territory.

### Usage
Used in the final GeoJSON generation process to:
1. Provide spatial geometries for visualizing EV load data on maps
2. Match aggregated load data (from CSV files) to Voronoi polygon geometries
3. Create consolidated national-level GeoJSON output files with both geometries and load metrics

**Note:** The directory contains approximately 215+ individual GeoJSON files, one per utility/service territory across all US states.

---

## 5. Retail Service Territories File

### Location
`inputs/Retail_Service_Territories.geojson`

### File Format
Single GeoJSON FeatureCollection file containing utility service territory boundaries and metadata.

**Coordinate Reference System:** Typically EPSG:4326 (WGS84) or EPSG:3857 (Web Mercator)

### Purpose
This file contains comprehensive utility service territory boundary data with metadata about:
- Utility companies and their service areas
- Territory identifiers and names
- Utility operational information
- Service territory boundaries

### Usage
- **Optional input** for priority substations analysis
- Provides utility-level metadata for cross-referencing with substation-level analyses
- Used for utility-normalized metrics and territory-level aggregations

**Note:** This is a large file (typically 10+ MB) containing service territory boundaries for all US utilities. It is optional and primarily used for utility-level analysis and metadata enrichment.

---

## 6. Tract Boundaries File

### Location
`inputs/tract_boundaries.geojson`

### File Format
Single GeoJSON FeatureCollection file containing census tract boundary geometries and metadata.

**Coordinate Reference System:** Typically EPSG:4326 (WGS84) or EPSG:3857 (Web Mercator)

### Purpose
This file contains the spatial boundaries for all census tracts used in the analysis, including:
- Census tract geometries (polygon boundaries)
- Tract identifiers (GEOID/FIPS codes)
- Geographic metadata for tract-level spatial operations

### Usage
- Provides census tract boundary geometries for spatial analysis and visualization
- Used for spatial joins and geographic operations involving census tracts
- Enables mapping and visualization of tract-level data on geographic boundaries

**Note:** This file contains boundary geometries for all census tracts across the United States and may be large in size depending on the level of detail in the polygon geometries.

---

## Data Flow

1. **Tract-level EV data** from `tract_charging_profiles/` is matched to substations using **mapping files** from `mappings/`
2. The mapping uses `GEOID` (from charging profiles) or `tract_id` to link with `GEOID` in mapping files
3. Aggregated load is calculated per substation (`SERVICE` field) for analysis

---

## Notes

- **CSV files** (mappings and tract charging profiles) use comma delimiters
- **Mapping files** cover all 50 US states
- **Charging profile files** contain data for all states combined (one file per scenario/charging type combination)
- **File sizes** may be large due to:
  - Census tract-level granularity (charging profiles)
  - High-resolution polygon geometries (GeoJSON files)
  - Comprehensive service territory coverage (Retail_Service_Territories.geojson)
- **GeoJSON files** use standard GeoJSON format and can be visualized in GIS software or web mapping applications


