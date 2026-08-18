# EV Adoption Modeling Pipeline

This repository contains a Python-based pipeline for modeling Electric Vehicle (EV) adoption at the census tract level, including historic downscaling, propensity factor computation, target scenario generation, and adoption trajectory fitting.

## Overview

The pipeline models EV adoption using:
- **Propensity Factors (PF)**: Socio-economic indices combining income, education, state incentives, and neighborhood effects
- **Logistic Growth Model**: Fits adoption trajectories using logistic curves with tract-specific growth rates
- **Multi-level Allocation**: Downscales EV counts from ZIP codes, counties, and states to tracts using PF-weighted allocation

## Prerequisites

- Python 3.8+
- Required packages:
  ```bash
  pip install pandas numpy matplotlib scipy openpyxl
  ```
- Optional (for memory estimation in plotting):
  ```bash
  pip install psutil
  ```

## Project Structure

```
├── inputs/                    # Input data files
│   ├── population_census_tract.csv
│   ├── household_income_census_tract.csv
│   ├── education_level_count.csv
│   ├── ev_incentive_scores.xlsx
│   ├── ZIP_tract_spatial_join.csv
│   ├── coordinate_census_tract.csv
│   ├── EV_counts_ZIP_code/    # ZIP-level EV counts by state/year
│   ├── EV_counts_county/      # County-level EV counts by state/year
│   └── EV_counts_state.xlsx   # State-level EV counts (2016-2024)
├── outputs/                   # Generated output files
│   ├── tract_propensity_factors.csv
│   ├── ev_tract_historic_long.csv
│   ├── tract_targets_S{20,40,60,80,100}.csv
│   ├── adoption_trajectories_S{60,80,100}.csv
│   └── plots_growth_fit/      # Diagnostic plots
├── intermediate/              # Intermediate files
│   ├── matlab_inputs/         # MATLAB-ready input files
│   └── logs/                  # Log files
└── *.py                       # Python scripts
```

## Scripts

Per-script notes in this folder:

- [historic_adoption.md](historic_adoption.md)
- [neighborhood_effect.md](neighborhood_effect.md)
- [target_adoption.md](target_adoption.md)
- [propensity_factor_fitting.md](propensity_factor_fitting.md)
- [fitting_R_all_scenarios.md](fitting_R_all_scenarios.md) (includes `fitting_R.m`)
- [plotting.md](plotting.md)
- [export_ev_counts_geospatial.md](export_ev_counts_geospatial.md)
- [inputs.md](inputs.md)

Fleet vs household semantics: [glossary](../glossary.md).

### 1. `historic_adoption.py`

**Purpose**: Downscales historic EV counts from ZIP/County/State levels to census tracts.

**Key Features**:
- Loads tract-level socio-economic data (population, income, education, state incentives)
- Computes propensity factors (PF) using weights: `PF = 0.25*r_inc + 0.25*r_edu + 0.50*r_state`
- Allocates EV counts from parent geographies (ZIP → County → State) to tracts using PF-weighted shares
- Validates that allocations sum to parent totals

**Usage**:
```bash
python historic_adoption.py
```

**Inputs**:
- `inputs/population_census_tract.csv`
- `inputs/household_income_census_tract.csv`
- `inputs/education_level_count.csv`
- `inputs/ev_incentive_scores.xlsx`
- `inputs/ZIP_tract_spatial_join.csv`
- `inputs/EV_counts_ZIP_code/*/EV_Counts_*_YYYY.csv` (2010-2024)
- `inputs/EV_counts_county/*/ev_count_by_county_YYYY.xlsx` (2010-2024)
- `inputs/EV_counts_state.xlsx` (sheets: 2016, 2017, ..., 2024)

**Outputs**:
- `outputs/tract_propensity_factors.csv` - Tract-level PF and component indices
- `outputs/ev_tract_historic_long.csv` - Long-format historic EV adoption (tract × year)
- `outputs/validation_parent_totals.csv` - Validation summary
- `intermediate/missing_tracts_YYYY.csv` - Tracts without parent data (per year)

**Configuration**:
- Years processed: 2010-2024 (configurable in `EVDownscalingConfig`)
- Parent precedence: ZIP → COUNTY → STATE (configurable)

---

### 2. `neighboorhood_effect.py`

**Purpose**: Computes tract-level neighborhood effect (`r_neigh`) using inverse-square distance weighting of nearby tract EV adoption rates.

**Key Features**:
- Uses great-circle distances between tract centroids
- Implements Eq. 9 (raw) and Eq. 10 (normalized) from methodology
- Efficient neighbor queries using `scipy.spatial.cKDTree`
- Configurable maximum neighbor distance (default: 100 km)

**Usage**:
```bash
python neighboorhood_effect.py \
    --coord inputs/coordinate_census_tract.csv \
    --adoption outputs/ev_tract_historic_long.csv \
    --year 2023 \
    --max-distance-km 100 \
    --out outputs/tract_neighborhood_effect_2023.csv
```

**Inputs**:
- `inputs/coordinate_census_tract.csv` - Tract centroids (Lat, Long)
- `outputs/ev_tract_historic_long.csv` - Historic adoption rates (`A_i_y`)

**Outputs**:
- `outputs/tract_neighborhood_effect_YYYY.csv` - Neighborhood effect indices per tract

**Algorithm**:
- For each tract `i`, find neighbors `N(i)` within `max_distance_km`
- Compute weighted sum: `r_neigh_raw = Σ(ev_n / D_n,i²)` where `D_n,i` is distance in km
- Normalize: `r_neigh = r_neigh_raw / Σ(1 / D_n,i²)`

---

### 3. `propensity_factor_fitting.py`

**Purpose**: Computes **NEW** propensity factors (PF_new) incorporating neighborhood effects and creates MATLAB-ready input files for growth rate fitting.

**Key Features**:
- Uses updated PF formula: `PF_new = 0.25*r_inc + 0.25*r_edu + 0.10*r_neigh + 0.40*r_state`
- Computes initial growth rate guesses: `R_guess = 0.05 + 0.45 * PF_new`
- Creates fitting datasets combining historic observations and 2050 target points
- Generates tract parameter files with bounds for MATLAB optimization

**Usage**:
```bash
python propensity_factor_fitting.py
```

**Inputs**:
- All inputs from `historic_adoption.py`
- `outputs/tract_neighborhood_effect_2023.csv` - Neighborhood effects
- `outputs/tract_targets_S{60,80,100}.csv` - Scenario target adoptions

**Outputs**:
- `intermediate/matlab_inputs/fitting_dataset_S{60,80,100}.csv` - Historic + target points for fitting
- `intermediate/matlab_inputs/tract_params_S{60,80,100}.csv` - Tract parameters (PF_new, R_guess, bounds)
- `intermediate/logs/propensity_fitting.log` - Execution log
- `intermediate/logs/missing_data_report.csv` - Data completeness report

**Scenarios**: Processes S60, S80, S100 (60%, 80%, 100% EV adoption by 2050)

---

### 4. `target_adoption.py`

**Purpose**: Computes tract-level target EV adoption scenarios for 2050 using state-wise allocation and projected vehicle fleets.

**Key Features**:
- Loads or computes PF table (reuses existing if available)
- Projects state vehicle totals to 2050 using linear fit (2016-2024 data)
- Scales tract vehicle counts (`V_i`) to projected 2050 levels (`V_i_2050`) within each state
- Solves for scenario-specific alpha values per state using bisection
- Ensures each state meets its target share: `Σ EV_target_i(state) = S × Σ V_i(state)`

**Usage**:
```bash
# Use existing PF table
python target_adoption.py

# Recompute PF from raw inputs
python target_adoption.py --recompute_pf

# Adjust log level
python target_adoption.py --log-level DEBUG
```

**Inputs**:
- `outputs/tract_propensity_factors.csv` (or raw inputs if `--recompute_pf`)
- `inputs/EV_counts_state.xlsx` - State vehicle totals (2016-2024)

**Outputs**:
- `outputs/tract_targets_S{20,40,60,80,100}.csv` - Target adoptions per tract for each scenario
- `outputs/state_vehicle_projection_2050.csv` - State-level 2050 projections

**Scenarios**: Generates targets for S=0.20, 0.40, 0.60, 0.80, 1.00

**Algorithm**:
- For each state and scenario `S`, solve for `alpha_state` such that:
  - `Σ min(1, alpha_state × PF_i) × V_i_2050 = S × Σ V_i_2050`
- Then: `EV_target_i = min(1, alpha_state × PF_i) × V_i_2050`

---

### 5. `plotting.py`

**Purpose**: Generates diagnostic plots and adoption trajectory CSVs from MATLAB-fitted growth rates.

**Key Features**:
- Loads MATLAB output files (fitted growth rates `R_fit`, RMSE, fit status)
- Generates diagnostic plots for sampled tracts (every 50th tract)
- Computes adoption trajectories using logistic model: `A(t) = K_i / (1 + exp(-R × (t - t_half)))`
- Supports parallel processing across scenarios with memory-aware worker allocation

**Usage**:
```bash
# Generate plots and CSV with percentages only
python plotting.py --mode pct

# Generate CSV with percentages + EV counts
python plotting.py --mode adopt_num

# Generate both CSV and Excel files
python plotting.py --mode both
```

**Modes**:
- `pct`: CSV with adoption percentages only (default)
- `num`: Excel with percentages + EV counts
- `both`: Both CSV (pct) and Excel (num)
- `adopt_num`: CSV with percentages + EV counts + V_i (total vehicles)

**Inputs** (from MATLAB step):
- `outputs/tract_growth_rates_S{60,80,100}.csv` - Fitted growth rates
- `intermediate/matlab_inputs/fitting_dataset_S{60,80,100}.csv` - Fitting data
- `intermediate/matlab_inputs/tract_params_S{60,80,100}.csv` - Tract parameters

**Outputs**:
- `outputs/adoption_trajectories_S{60,80,100}.csv` - Adoption percentages and/or counts for years 2025-2050
- `outputs/plots_growth_fit/tract_XXXX_S{60,80,100}.png` - Diagnostic plots (sampled tracts)
- `intermediate/logs/plotting.log` - Execution log

**Parameters**:
- `T_HALF = 2037.5` - Logistic midpoint year
- Years computed: 2025, 2030, 2035, 2040, 2045, 2050

---

## Typical Workflow

1. **Historic Downscaling**:
   ```bash
   python historic_adoption.py
   ```
   Produces: `tract_propensity_factors.csv`, `ev_tract_historic_long.csv`

2. **Neighborhood Effect**:
   ```bash
   python neighboorhood_effect.py --year 2023 --max-distance-km 100
   ```
   Produces: `tract_neighborhood_effect_2023.csv`

3. **Target Scenarios**:
   ```bash
   python target_adoption.py
   ```
   Produces: `tract_targets_S{20,40,60,80,100}.csv`

4. **PF Fitting Prep** (for NEW PF with neighborhood):
   ```bash
   python propensity_factor_fitting.py
   ```
   Produces: MATLAB input files

5. **MATLAB Growth Rate Fitting** (external step):
   - Use `intermediate/matlab_inputs/*.csv` files
   - Output: `outputs/tract_growth_rates_S{60,80,100}.csv`

6. **Plotting & Trajectories**:
   ```bash
   python plotting.py --mode adopt_num
   ```
   Produces: `adoption_trajectories_S{60,80,100}.csv` and diagnostic plots

## Data Requirements

### Census Tract Data
- **Tract IDs**: 11-digit GEOIDs (format: SSCCCTTTTTT)
- **Coordinate system**: WGS84 (Lat/Long in decimal degrees)
- **Year range**: 2010-2024 for historic data

### EV Count Files
- **ZIP codes**: `EV_Counts_[StateName]_YYYY.csv` with columns `ZIP Code`, `EV Count`
- **Counties**: `ev_count_by_county_YYYY.xlsx` with columns `County FIPS Code`, `EV Count`
- **States**: `inputs/EV_counts_state.xlsx` (sheets named by year, e.g. 2016–2024)
  - For **EV parent totals** (historic downscaling fallback): uses the `Electric (EV)` column.
  - For **fleet totals** (critical fix): compute `Fleet_total_state_year = sum(all vehicle-type columns)` (e.g., `Gasoline`, `Diesel`, `Electric (EV)`, `Hybrid Electric (HEV)`, `Unknown Fuel`, etc.).

### Socio-economic Data
- **Income**: Household counts by income bracket
- **Education**: Population 25+ by education level (county-level)
- **State incentives**: Scores (0-100) mapped to `r_state = Score / 100`

## Output File Formats

### Fleet diagnostics (new)

- `outputs/state_fleet_2016_2024.csv`: raw state fleet totals computed from `EV_counts_state.xlsx` (sum across vehicle-type columns).
- `outputs/state_vehicle_projection_2050.csv`: per-state `fleet_total_state_2024`, `slope_per_year`, `g_state`, and `fleet_total_state_2050`.
- `outputs/tract_fleet_2024_2050.csv`: tract-level `fleet_total_2024` and `fleet_total_2050` allocated from state totals using PF-only shares.
- `outputs/validation_fleet_allocation_2024_2050.csv`: per-state check that tract fleet sums match state totals for 2024 and 2050.

### `tract_propensity_factors.csv`
```csv
tract_id,county_id,state_name,r_state,r_inc,r_edu,PF,households_total,fleet_total_2024,primary_zip,...
```

### `tract_targets_S{XX}.csv`
```csv
tract_id,county_id,state_id,state_name,fleet_total_2024,fleet_total_2050,PF,K_i,EV_target_i,penetration_i,EV_target_share_2050,EV_target_count_2050,scenario_S,alpha_state
```

### `adoption_trajectories_S{XX}.csv`
```csv
tract_id,county_id,state_id,state_name,PF_new,K_i,R_fit,R_guess,rmse,fit_status,
A_2025_pct,A_2030_pct,...,A_2050_pct,EV_2025,EV_2030,...,EV_2050,V_i,fleet_total_2050
```

## Configuration

Key parameters can be modified in each script:

- **PF Weights**: `historic_adoption.py` (line ~564), `propensity_factor_fitting.py` (lines ~31-34)
- **Neighborhood distance**: `neighboorhood_effect.py` (default 100 km)
- **Scenarios**: `target_adoption.py` (lines ~47-55), `propensity_factor_fitting.py` (line ~49)
- **Logistic parameters**: `plotting.py` (T_HALF = 2037.5, TARGET_YEAR = 2050)

## Troubleshooting

### Missing Parent Data
If tracts lack ZIP/County/State EV counts:
- Check `intermediate/missing_tracts_YYYY.csv` for affected tracts
- Verify input file naming conventions match expected patterns
- Consider adjusting `parent_precedence` in `historic_adoption.py`

### PF Computation Issues
- Ensure all required columns exist in input files
- Check for missing values (imputation logs in `intermediate/logs/`)
- Verify state name mappings match `STATE_FIPS_TO_NAME` dictionary

### Memory Issues (Plotting)
- Adjust `MAX_RAM_GB` in `plotting.py` (default: 10 GB)
- Script automatically limits parallel workers based on RAM budget

### Validation Failures
- Check `outputs/validation_parent_totals.csv` for allocation mismatches
- Ensure numeric precision is sufficient (default tolerance: 1e-6)

## License

[Specify license here]

## Contact

[Specify contact information here]
