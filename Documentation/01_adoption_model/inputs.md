# Input Data Files Metadata

This document describes the purpose, structure, and columns of all input data files used in the EV Adoption Model project.

## Folder Structure

```
inputs/
├── EV_counts_state.xlsx
├── ev_incentive_scores.xlsx
├── all_geocodes.xlsx
├── population_census_tract.csv
├── household_income_census_tract.csv
├── education_level_count.csv
├── coordinate_census_tract.csv
├── ZIP_tract_spatial_join.csv
├── EV_counts_county/
│   ├── ca/          (California: 2010-2020)
│   ├── fl/          (Florida: 2018-2021)
│   ├── mt/          (Montana: 2017-2023)
│   ├── tn/          (Tennessee: 2019-2024)
│   └── va/          (Virginia: 2005-2024, missing 2008, 2010)
└── EV_counts_ZIP_code/
    ├── abnormal_zip_codes.xlsx
    ├── Colorado/           (2010-2024)
    ├── Connecticut/        (2014-2024)
    ├── Maine/              (2011-2024, missing 2013)
    ├── Minnesota/          (2008-2024, missing 2010)
    ├── New Jersey/         (2011-2024)
    ├── New Mexico/         (2010-2024)
    ├── New York/           (2011-2024)
    ├── North Carolina/     (2005-2024)
    ├── Oregon/             (2002-2024)
    ├── Vermont/            (2017-2024)
    ├── Washington/         (2010-2024)
    └── Wisconsin/          (2016-2024)
```

---

## Root Level Files

### 1. EV_counts_state.xlsx

**Purpose:** Contains aggregated electric vehicle (EV) counts by state, including various fuel types.

**Format:** Excel file (.xlsx)

**Shape:** 52 rows × 13 columns (includes all 50 states plus DC and possibly territories)

**Columns:**
- `State` - State name
- `Electric (EV)` - Count of fully electric vehicles
- `Plug-In Hybrid Electric (PHEV)` - Count of plug-in hybrid electric vehicles
- `Hybrid Electric (HEV)` - Count of hybrid electric vehicles
- `Biodiesel` - Count of biodiesel vehicles
- `Ethanol/Flex (E85)` - Count of ethanol/flex fuel vehicles
- `Compressed Natural Gas (CNG)` - Count of CNG vehicles
- `Propane` - Count of propane vehicles
- `Hydrogen` - Count of hydrogen fuel cell vehicles
- `Methanol` - Count of methanol vehicles
- `Gasoline` - Count of gasoline vehicles
- `Diesel` - Count of diesel vehicles
- `Unknown Fuel` - Count of vehicles with unknown fuel type

**Parsing rule (used by the pipeline):**

- **Sheets = years**: the code extracts the year from the sheet name using a `19xx/20xx` regex (so sheet names like `2024` or `Year 2024` are both supported).\n+- **State column**: uses a case-insensitive match for `State`; if missing, the code falls back to the first column.\n+- **Fleet total**: for each state-year, `Fleet_total_state_year = sum(all vehicle-type columns)` (i.e., all numeric columns other than the state column, including `Unknown Fuel` if present).

---

### 2. ev_incentive_scores.xlsx

**Purpose:** Contains EV incentive scores and information for each state, quantifying the level of state-level incentives available for EV adoption.

**Format:** Excel file (.xlsx)

**Shape:** 51 rows × 6 columns

**Columns:**
- `Unnamed: 0` - State name (appears to be index column)
- `State` - State name
- `Score` - Numeric score representing incentive level
- `Unnamed: 3` - Additional column (purpose unclear)
- `Number of Incentives` - Count of available incentives
- `Notes` - Textual description of incentives available in the state

---

### 3. all_geocodes.xlsx

**Purpose:** Contains FIPS (Federal Information Processing Standards) codes for geographic areas including states, counties, county subdivisions, places, and consolidated cities.

**Format:** Excel file (.xlsx)

**Size:** ~1.6 MB

**Columns:**
- `State Code (FIPS)` - FIPS state code
- `County Code (FIPS)` - FIPS county code
- `County Subdivision Code (FIPS)` - FIPS county subdivision code
- `Place Code (FIPS)` - FIPS place code
- `Consolidtated City Code (FIPS)` - FIPS consolidated city code (note: typo in column name)
- `Area Name (including legal/statistical area description)` - Full name of the geographic area

---

### 4. population_census_tract.csv

**Purpose:** Contains population data at the census tract level, including tract identifiers, county and state information, and population counts.

**Format:** CSV file

**Size:** ~5.6 MB

**Columns:**
- `Tract ID` - Unique identifier for the census tract
- `Tract Number` - Tract number
- `County ID` - County identifier
- `County Name` - Name of the county
- `State ID` - State identifier
- `State Name` - Name of the state
- `Population in Tract` - Total population count in the tract
- `Unnamed: 7` through `Unnamed: 18` - Additional columns (may contain demographic breakdowns or be empty)

**Note:** Some unnamed columns may be empty or contain additional demographic data.

---

### 5. household_income_census_tract.csv

**Purpose:** Contains household income data at the census tract level, including income distribution across various brackets and median/mean income statistics.

**Format:** CSV file

**Size:** ~10 MB

**Columns:**
- `Tract ID` - Census tract identifier (format: 1400000US + tract code)
- `Geographic Area Name` - Full geographic area name
- `Estimate  Households  Total` - Total number of households
- `Estimate  Households  Total  Less than $10,000` - Households with income < $10,000
- `Estimate  Households  Total  $10,000 to $14,999` - Households with income $10,000-$14,999
- `Estimate  Households  Total  $15,000 to $24,999` - Households with income $15,000-$24,999
- `Estimate  Households  Total  $25,000 to $34,999` - Households with income $25,000-$34,999
- `Estimate  Households  Total  $35,000 to $49,999` - Households with income $35,000-$49,999
- `Estimate  Households  Total  $50,000 to $74,999` - Households with income $50,000-$74,999
- `Estimate  Households  Total  $75,000 to $99,999` - Households with income $75,000-$99,999
- `Estimate  Households  Total  $100,000 to $149,999` - Households with income $100,000-$149,999
- `Estimate  Households  Total  $150,000 to $199,999` - Households with income $150,000-$199,999
- `Estimate  Households  Total  $200,000 or more` - Households with income ≥ $200,000
- `Estimate  Households  Median income (dollars)` - Median household income
- `Estimate!!Households!!Mean income (dollars)` - Mean household income

---

### 6. education_level_count.csv

**Purpose:** Contains education level statistics by county, broken down by age groups and education attainment levels.

**Format:** CSV file

**Size:** ~160 KB

**Shape:** 856 rows × 29 columns

**Columns:**
- `County ID` - County identifier
- `County Name` - Name of the county
- `Estimate Total   18 to 24 years` - Total population aged 18-24
- `Estimate Total   18 to 24 years Less than high school graduate`
- `Estimate Total   18 to 24 years High school graduate (includes equivalency)`
- `Estimate Total   18 to 24 years Some college or associate's degree`
- `Estimate Total   18 to 24 years Bachelor's degree or higher`
- `Estimate Total   25 years and over` - Total population aged 25+
- `Estimate Total   25 years and over Less than 9th grade`
- `Estimate Total   25 years and over 9th to 12th grade, no diploma`
- `Estimate Total   25 years and over High school graduate (includes equivalency)`
- `Estimate Total   25 years and over Some college, no degree`
- `Estimate Total   25 years and over Associate's degree`
- `Estimate Total   25 years and over Bachelor's degree`
- `Estimate Total   25 years and over Graduate or professional degree`
- `Estimate Total   25 years and over High school graduate or higher`
- `Estimate Total   25 years and over Bachelor's degree or higher`
- `Estimate Total   25 to 34 years` - Population aged 25-34
- `Estimate Total   25 to 34 years High school graduate or higher`
- `Estimate Total   25 to 34 years Bachelor's degree or higher`
- `Estimate Total   35 to 44 years` - Population aged 35-44
- `Estimate Total   35 to 44 years High school graduate or higher`
- `Estimate Total   35 to 44 years Bachelor's degree or higher`
- `Estimate Total   45 to 64 years` - Population aged 45-64
- `Estimate Total   45 to 64 years High school graduate or higher`
- `Estimate Total   45 to 64 years Bachelor's degree or higher`
- `Estimate Total   65 years and over` - Population aged 65+
- `Estimate Total   65 years and over High school graduate or higher`
- `Estimate Total   65 years and over Bachelor's degree or higher`

---

### 7. coordinate_census_tract.csv

**Purpose:** Contains geographic coordinates (latitude/longitude) and area information for census tracts, enabling spatial analysis and mapping of tract-level data.

**Format:** CSV file

**Size:** ~7.5 MB

**Shape:** 85,034 rows × 8 columns

**Columns:**
- `Tract ID` - Census tract identifier
- `ALAND` - Land area in square meters
- `AWATER` - Water area in square meters
- `Lat` - Latitude coordinate (decimal degrees)
- `Long` - Longitude coordinate (decimal degrees)
- `NAME` - Full tract name (e.g., "Census Tract 621.15")
- `State` - Full state name (e.g., "Florida")
- `County` - Full county name (e.g., "Brevard County")

**Note:** This file provides spatial reference data for census tracts, useful for mapping, distance calculations, and geographic visualizations. The coordinates likely represent the centroid or representative point of each tract.

---

### 8. ZIP_tract_spatial_join.csv

**Purpose:** Contains spatial join data mapping ZIP codes to census tracts, enabling cross-referencing between ZIP code and tract-level data.

**Format:** CSV file

**Size:** ~5.3 MB

**Columns:**
- `ZIP code` - ZIP code
- `State Code` - State FIPS code
- `Tract ID` - Census tract identifier
- `County ID` - County identifier
- `TARGET_FID` - Target feature ID (GIS/spatial reference)
- `GEOID` - Geographic identifier
- `Tract Number` - Tract number
- `Tract Name` - Full tract name (e.g., "Census Tract 30.03")
- `State Name` - State abbreviation (e.g., "AZ", "FL")

**Note:** This file enables joining ZIP code-level EV data with tract-level demographic data.

---

## EV_counts_county/ Directory

**Purpose:** Contains EV count data aggregated at the county level, organized by state and year.

**Structure:** Each state has its own subdirectory (ca, fl, mt, tn, va) containing Excel files for each available year.

**File Naming Convention:** `ev_count_by_county_YYYY.xlsx` where YYYY is the year.

**Available States and Year Ranges:**
- **California (ca):** 2010-2020 (11 files)
- **Florida (fl):** 2018-2021 (4 files)
- **Montana (mt):** 2017-2023 (7 files)
- **Tennessee (tn):** 2019-2024 (6 files)
- **Virginia (va):** 2005-2024 (missing 2008, 2010) (18 files)

**File Format:** Excel (.xlsx)

**Columns (example from California 2020):**
- `County Name` - Name of the county
- `County FIPS Code` - FIPS code for the county
- `EV Count` - Number of electric vehicles registered in the county

---

## EV_counts_ZIP_code/ Directory

**Purpose:** Contains EV count data aggregated at the ZIP code level, organized by state and year.

**Structure:** Each state has its own subdirectory containing CSV files for each available year.

**File Naming Convention:** `EV_Counts_[State Name]_YYYY.csv` where YYYY is the year.

**Available States and Year Ranges:**
- **Colorado:** 2010-2024 (15 files)
- **Connecticut:** 2014-2024 (11 files)
- **Maine:** 2011-2024 (missing 2013) (13 files)
- **Minnesota:** 2008-2024 (missing 2010) (16 files)
- **New Jersey:** 2011-2024 (14 files)
- **New Mexico:** 2010-2024 (15 files)
- **New York:** 2011-2024 (14 files)
- **North Carolina:** 2005-2024 (20 files)
- **Oregon:** 2002-2024 (23 files)
- **Vermont:** 2017-2024 (8 files)
- **Washington:** 2010-2024 (15 files)
- **Wisconsin:** 2016-2024 (9 files)

**File Format:** CSV (.csv)

**Columns (example from Colorado 2020):**
- `ZIP Code` - ZIP code
- `EV Count` - Number of electric vehicles registered in the ZIP code
- `State of Registration` - State abbreviation (e.g., "CO")
- `State Present` - Full state name (e.g., "Colorado")

### abnormal_zip_codes.xlsx

**Purpose:** Contains a list of ZIP codes that are flagged as abnormal or problematic, likely due to data quality issues, formatting problems, or invalid values.

**Location:** `EV_counts_ZIP_code/abnormal_zip_codes.xlsx`

**Format:** Excel file (.xlsx)

**Shape:** 2,451 rows × 1 column

**Columns:**
- `Abnormal ZIP Code` - ZIP code values that have been identified as abnormal (may include numeric values that don't conform to standard ZIP code format)

**Note:** This file likely serves as a filter or exclusion list when processing ZIP code-level EV data.

---

## Data Relationships

1. **Geographic Hierarchy:**
   - States → Counties → Census Tracts
   - ZIP codes can span multiple tracts (see `ZIP_tract_spatial_join.csv`)

2. **EV Data Aggregation Levels:**
   - State level: `EV_counts_state.xlsx`
   - County level: `EV_counts_county/[state]/ev_count_by_county_YYYY.xlsx`
   - ZIP code level: `EV_counts_ZIP_code/[State]/EV_Counts_[State]_YYYY.csv`

3. **Demographic Data:**
   - Tract level: `population_census_tract.csv`, `household_income_census_tract.csv`
   - County level: `education_level_count.csv`

4. **Spatial/Geographic Data:**
   - `coordinate_census_tract.csv` provides latitude/longitude coordinates and area information for census tracts
   - `ZIP_tract_spatial_join.csv` enables joining ZIP code EV data with tract-level demographics
   - `all_geocodes.xlsx` provides FIPS code mappings for geographic areas

5. **Policy/Incentive Data:**
   - `ev_incentive_scores.xlsx` provides state-level incentive information

---

## Notes

- Year ranges vary by state and data source
- Some years may be missing for certain states (e.g., Virginia missing 2008 and 2010)
- ZIP code data is available for 12 states, while county data is available for 5 states
- Census tract data covers all states
- File sizes range from ~11 KB (incentive scores) to ~10 MB (household income data)
- `coordinate_census_tract.csv` contains 85,034 census tracts with geographic coordinates

---

## Last Updated

This metadata document was generated on: [Date of generation - to be filled manually or via script]

