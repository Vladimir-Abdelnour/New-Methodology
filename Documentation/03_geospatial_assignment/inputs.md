# Inputs Directory Documentation

This directory contains the input files required for the geospatial assignment pipeline. This document describes each file, its purpose, and the columns/fields it contains.

## Files Overview

| File Name | Type | Size | Description |
|-----------|------|------|-------------|
| `centroids.geojson` | GeoJSON | ~5 GB | Census block centroids for all US states |
| `cleaned_substations_parallel.geojson` | GeoJSON | Large | Substation point locations across the US |
| `Retail_Service_Territories.geojson` | GeoJSON | Large | Electric utility service territory polygons |

---

## File Details

### 1. `centroids.geojson`

**Purpose:** Contains census block centroid points used for spatial assignment of charging profiles to Voronoi polygons.

**Geometry Type:** Point (centroids)

**Coordinate Reference System (CRS):** EPSG:3857 (Web Mercator)

**Key Columns:**

| Column Name | Type | Description | Required |
|-------------|------|-------------|----------|
| `GEOID` | String | Unique 15-digit census block identifier | Yes |
| `STATE` | String | 2-digit state FIPS code (e.g., "01" for Alabama) | Yes |
| `COUNTY` | String | 3-digit county FIPS code | Yes |
| `TRACT` | String | 6-digit census tract code | Yes |
| `geometry` | Point | Point geometry (longitude, latitude) | Yes |

**Additional Notes:**
- This file is processed state-by-state in the pipeline
- The file is split into per-state files stored in `outputs/temp_centroids/<FIPS>.geojson`
- Used by scripts: `01_prepare_centroids.py`, `03_generate_intersections.py`

---

### 2. `cleaned_substations_parallel.geojson`

**Purpose:** Contains electric substation point locations used to generate Voronoi polygons for service territories.

**Geometry Type:** Point

**Coordinate Reference System (CRS):** EPSG:3857 (Web Mercator)

**Key Columns:**

| Column Name | Type | Description | Required |
|-------------|------|-------------|----------|
| `OBJECTID` | Integer | Unique object identifier | No |
| `ID` | String | Substation identifier | No |
| `NAME` | String | Substation name | No |
| `CITY` | String | City where substation is located | No |
| `STATE` | String | State abbreviation (e.g., "AL", "CA") | No |
| `ZIP` | String | ZIP code | No |
| `TYPE` | String | Type of facility (e.g., "SUBSTATION", "TAP") | No |
| `STATUS` | String | Operational status (e.g., "IN SERVICE") | No |
| `COUNTY` | String | County name | No |
| `COUNTYFIPS` | String | County FIPS code | No |
| `COUNTRY` | String | Country code (typically "USA") | No |
| `LATITUDE` | Float | Latitude in decimal degrees | No |
| `LONGITUDE` | Float | Longitude in decimal degrees | No |
| `NAICS_CODE` | String | North American Industry Classification System code | No |
| `NAICS_DESC` | String | NAICS description | No |
| `SOURCE` | String | Data source information | No |
| `SOURCEDATE` | String | Date when source data was collected | No |
| `VAL_METHOD` | String | Validation method | No |
| `VAL_DATE` | String | Validation date | No |
| `LINES` | Float | Number of transmission lines | No |
| `MAX_VOLT` | Float | Maximum voltage (kV) | No |
| `MIN_VOLT` | Float | Minimum voltage (kV) | No |
| `MAX_INFER` | String | Whether max voltage was inferred ("Y" or "N") | No |
| `MIN_INFER` | String | Whether min voltage was inferred ("Y" or "N") | No |
| `GlobalID` | String | Global unique identifier (GUID format) | No |
| `CreationDa` | String | Creation date | No |
| `Creator` | String | Creator information | No |
| `EditDate` | String | Last edit date | No |
| `Editor` | String | Editor information | No |
| `geometry` | Point | Point geometry (coordinates in EPSG:3857) | Yes |

**Additional Notes:**
- Used by script: `00_substation_divider.py`
- Substations are spatially joined with service territories to assign them to utilities
- Missing values may be represented as `-999999.0` for numeric fields

---

### 3. `Retail_Service_Territories.geojson`

**Purpose:** Contains polygon boundaries for electric utility service territories used to clip Voronoi polygons and assign substations to territories.

**Geometry Type:** Polygon/MultiPolygon

**Coordinate Reference System (CRS):** OGC:CRS84 (WGS84) - reprojected to EPSG:3857 in processing

**Required Columns:**

| Column Name | Type | Description | Required |
|-------------|------|-------------|----------|
| `ID` | String | Unique service territory identifier (e.g., "10000", "17534") | **Yes** |
| `STATE` | String | State abbreviation (e.g., "AL", "CA", "KS") | **Yes** |
| `geometry` | Polygon/MultiPolygon | Territory boundary polygon | **Yes** |

**Additional Columns (Optional):**

| Column Name | Type | Description |
|-------------|------|-------------|
| `NAME` | String | Utility/service territory name |
| `ADDRESS` | String | Utility address |
| `CITY` | String | City where utility is located |
| `ZIP` | String | ZIP code |
| `TELEPHONE` | String | Contact telephone number |
| `TYPE` | String | Utility type (e.g., "INVESTOR OWNED", "MUNICIPAL", "COOPERATIVE", "STATE") |
| `COUNTRY` | String | Country code (typically "USA") |
| `NAICS_CODE` | String | North American Industry Classification System code |
| `NAICS_DESC` | String | NAICS description |
| `SOURCE` | String | Data source information |
| `SOURCEDATE` | String | Date when source data was collected |
| `VAL_METHOD` | String | Validation method |
| `VAL_DATE` | String | Validation date |
| `WEBSITE` | String | Utility website URL |
| `REGULATED` | String | Regulatory status (e.g., "REGULATED", "NOT AVAILABLE") |
| `CNTRL_AREA` | String | Control area name |
| `PLAN_AREA` | String | Planning area name |
| `HOLDING_CO` | String | Holding company name |
| `SUMMR_PEAK` | Float | Summer peak demand (MW) |
| `WINTR_PEAK` | Float | Winter peak demand (MW) |
| `SUMMER_CAP` | Float | Summer capacity (MW) |
| `WINTER_CAP` | Float | Winter capacity (MW) |
| `NET_GEN` | Float | Net generation (MWh) |
| `PURCHASED` | Float | Purchased power (MWh) |
| `NET_EX` | Float | Net exports (MWh) |
| `RETAIL_MWH` | Float | Retail sales (MWh) |
| `WSALE_MWH` | Float | Wholesale sales (MWh) |
| `TOTAL_MWH` | Float | Total sales (MWh) |
| `TRANS_MWH` | Float | Transmission (MWh) |
| `CUSTOMERS` | Float | Number of customers |
| `YEAR` | String | Data year |
| `Shape_Length` | Float | Perimeter length of territory |
| `Shape_Area` | Float | Area of territory |

**Additional Notes:**
- Used by scripts: `00_substation_divider.py`, `02_generate_voronoi.py`
- The `ID` and `STATE` columns are critical for matching territories with substations
- Missing values may be represented as `-999999.0` for numeric fields or "NOT AVAILABLE" for text fields
- Territory names are constructed as `{STATE}{ID}` (e.g., "AL17534", "KS10000")

---

## Data Processing Flow

Canonical order (see [overview.md](overview.md)):

1. **Substation Assignment** (`00_substation_divider.py`):
   - Uses `cleaned_substations_parallel.geojson` and `Retail_Service_Territories.geojson`
   - Assigns substations to service territories via spatial join
   - Outputs: Territory-specific substation files in `outputs/GeoJSON/`

2. **Centroid Preparation** (`01_prepare_centroids.py`):
   - Uses `centroids.geojson`
   - Splits into per-state files
   - Outputs: State-specific centroid files in `outputs/temp_centroids/`

3. **Voronoi Generation** (`02_generate_voronoi.py`):
   - Uses territory-specific substation files and `Retail_Service_Territories.geojson`
   - Generates Voronoi polygons for each territory
   - Outputs: Voronoi polygon files in `outputs/voronoi_polygons/`

4. **Intersection Generation** (`03_generate_intersections.py`):
   - Uses state-specific centroids and Voronoi polygons
   - Maps census blocks to Voronoi polygons
   - Outputs: Mapping CSV files in `outputs/mappings/`

---

## File Naming Conventions

- **Centroids:** Split files named as `<FIPS>.geojson` where FIPS is the 2-digit state FIPS code (e.g., `01.geojson` for Alabama)
- **Substations:** Territory files named as `<STATE><ID>.geojson` (e.g., `AL17534.geojson`)
- **Voronoi Polygons:** Named as `<STATE><ID>_voronoi.geojson` (e.g., `AL17534_voronoi.geojson`)

---

## Coordinate Reference Systems

All input files are reprojected to **EPSG:3857** (Web Mercator) during processing for consistent spatial operations. The original CRS of each file may vary:

- `centroids.geojson`: Typically EPSG:3857 or EPSG:4326
- `cleaned_substations_parallel.geojson`: EPSG:3857
- `Retail_Service_Territories.geojson`: OGC:CRS84 (WGS84) - reprojected during processing

---

## Data Quality Notes

- Missing numeric values are often represented as `-999999.0`
- Missing text values may be represented as `"NOT AVAILABLE"` or empty strings
- Some substations may not fall within any service territory (labeled as "Lonely")
- All geometries should be valid; invalid geometries may cause processing errors

---

## Script Dependencies

| Script | Input Files Used |
|--------|------------------|
| `00_substation_divider.py` | `cleaned_substations_parallel.geojson`, `Retail_Service_Territories.geojson` |
| `01_prepare_centroids.py` | `centroids.geojson` |
| `02_generate_voronoi.py` | Territory substation files, `Retail_Service_Territories.geojson` |
| `03_generate_intersections.py` | State centroid files, Voronoi polygon files |

---

## Contact & Support

For questions about input file formats or data issues, refer to the main project README or contact the project maintainer.
