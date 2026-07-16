# EV Load Analysis Script

## Overview

`ev_load_analysis.py` combines EV adoption trajectories (by census tract and year) with charging load profiles to compute **annual energy throughput (kWh)** and **peak yearly demand (kW)** for each tract-year under different adoption scenarios and charging strategies.

The script processes all combinations of:
- **Adoption scenarios** (e.g., S60, S80, S100)
- **Charging profiles** (regular, smart_25, smart_50, smart_80, smart_95)

It uses **parallel processing** to speed up calculations and writes **one CSV file per scenario/profile combination** to reduce memory usage.

---

## Requirements

### Python Dependencies

```bash
pip install pandas openpyxl
```

- `pandas`: Data manipulation and CSV/Excel I/O
- `openpyxl`: Reading Excel charging profile files

### Python Version

Python 3.7+ (uses `ProcessPoolExecutor` from `concurrent.futures`)

---

## Input Files

### 1. Adoption Trajectories

**Location**: `inputs/Adoption Numbers/`

**Files**: `adoption_trajectories_S60.csv`, `adoption_trajectories_S80.csv`, `adoption_trajectories_S100.csv`

**Required columns**:
- Geographic identifiers: `tract_id`, `county_id`, `state_id`, `state_name`
- EV counts by year: `EV_2025`, `EV_2030`, `EV_2035`, ..., `EV_2050`
- Optional: Additional ID columns (preserved in output)

**Format**: One row per census tract, with EV counts for each forecast year.

### 2. Charging Profiles

**Location**: `inputs/Yearly Charging Profiles/`

**Files**:
- `charging_profile_regular.xlsx`
- `charging_profile_smart 25%.xlsx`
- `charging_profile_smart 50%.xlsx`
- `charging_profile_smart 80%.xlsx`
- `charging_profile_smart 95%.xlsx`

**Required sheet**: `Absolute profile fraction`

**Required column**: `power_demand_aggregated` (kW, 15-minute resolution)

**Format**: Time series of aggregated charging demand over one year (15-minute intervals).

---

## Output Files

### Location

`outputs/`

### Naming Convention

One CSV per scenario and charging profile combination:

```
ev_load_{scenario}_{profile}.csv
```

**Examples**:
- `ev_load_S60_regular.csv`
- `ev_load_S80_smart_50.csv`
- `ev_load_S100_smart_95.csv`

### Output Columns

Each CSV contains one row per **tract-year** with:

| Column | Description |
|--------|-------------|
| `scenario` | Adoption scenario label (e.g., `S60`, `S80`, `S100`) |
| `charging_profile` | Charging profile label (e.g., `regular`, `smart_25`, `smart_50`, `smart_80`, `smart_95`) |
| `tract_id` | Census tract identifier |
| `county_id` | County identifier |
| `state_id` | State identifier |
| `state_name` | State name |
| `year` | Forecast year (e.g., 2025, 2030, ..., 2050) |
| `ev_count` | Number of EVs in this tract-year |
| `annual_energy_kwh` | Total annual energy throughput (kWh) for this tract-year |
| `peak_kw` | Peak yearly demand (kW) for this tract-year |
| *(additional ID columns)* | Any extra identifier columns from the adoption files |

**Note**: Rows with zero EV counts are automatically excluded.

---

## How to Run

### Basic Usage

```bash
python ev_load_analysis.py
```

The script will:
1. Automatically discover all `adoption_trajectories_*.csv` files in `inputs/Adoption Numbers/`
2. Process all combinations with all charging profiles in `inputs/Yearly Charging Profiles/`
3. Write CSV files to `outputs/`

### Expected Output

```
Saved per-scenario/per-profile CSV files to: outputs/
```

Check the `outputs/` directory for files like:
- `ev_load_S60_regular.csv`
- `ev_load_S60_smart_25.csv`
- `ev_load_S60_smart_50.csv`
- ... (and so on for each scenario)

---

## Configuration

Edit the constants at the top of `ev_load_analysis.py`:

### Charging Profiles

```python
CHARGING_PROFILES = {
    "regular": "charging_profile_regular.xlsx",
    "smart_25": "charging_profile_smart 25%.xlsx",
    "smart_50": "charging_profile_smart 50%.xlsx",
    "smart_80": "charging_profile_smart 80%.xlsx",
    "smart_95": "charging_profile_smart 95%.xlsx",
}
```

**To exclude a profile**: Comment out or remove its entry from the dictionary.

### Time Resolution

```python
INTERVAL_MINUTES = 15  # 15-minute intervals in charging profiles
```

Change this if your profiles use a different time resolution.

### Directory Paths

The script uses relative paths from the script location:

```python
BASE_DIR = Path(__file__).resolve().parent
INPUTS_DIR = BASE_DIR / "inputs"
ADOPTION_DIR = INPUTS_DIR / "Adoption Numbers"
PROFILES_DIR = INPUTS_DIR / "Yearly Charging Profiles"
OUTPUTS_DIR = BASE_DIR / "outputs"
```

Modify these if your directory structure differs.

---

## Calculation Methodology

### Per-Profile Parameters (Computed Once)

For each charging profile, the script computes:

1. **Annual energy per EV (kWh/EV-year)**:
   ```
   ev_annual_energy_kwh = sum(power_demand_aggregated) × (INTERVAL_MINUTES / 60)
   ```
   This is the integral of the power profile over the year.

2. **Peak demand per EV (kW/EV)**:
   ```
   peak_kw_per_ev = max(power_demand_aggregated)
   ```
   This is the highest 15-minute power value in the profile.

### Per-Tract-Year Calculations

For each tract-year under a given scenario and charging profile:

1. **Annual energy throughput (kWh)**:
   ```
   annual_energy_kwh = ev_count × ev_annual_energy_kwh
   ```

2. **Peak yearly demand (kW)**:
   ```
   peak_kw = ev_count × peak_kw_per_ev
   ```

**Assumption**: The charging profiles represent **per-EV** load shapes. The script scales these linearly by the number of EVs in each tract-year.

---

## Performance

### Parallel Processing

The script uses `ProcessPoolExecutor` to process each `(scenario, profile)` combination in parallel. This provides significant speedup on multi-core systems.

**Number of parallel tasks** = `number_of_scenarios × number_of_profiles`

Example: 3 scenarios × 5 profiles = 15 parallel tasks

### Memory Efficiency

- **No large DataFrames in memory**: Each worker processes one scenario/profile and writes directly to CSV.
- **No Excel output**: CSV files are much faster to write and don't have Excel's row limits.
- **Zero EV rows filtered**: Rows with zero EV counts are dropped early to reduce data size.

### Typical Runtime

Depends on:
- Number of census tracts (typically thousands)
- Number of years per scenario (typically 6-10)
- Number of CPU cores available

On a modern multi-core machine with ~10,000 tracts and 3 scenarios × 5 profiles, expect **several minutes** to complete.

---

## Troubleshooting

### Error: "No adoption_trajectories_*.csv files found"

**Solution**: Ensure your adoption CSV files are in `inputs/Adoption Numbers/` and follow the naming pattern `adoption_trajectories_S*.csv` (e.g., `adoption_trajectories_S60.csv`).

### Error: "'power_demand_aggregated' column not found"

**Solution**: Check that your charging profile Excel files have a sheet named `Absolute profile fraction` with a column `power_demand_aggregated`.

### Error: "No EV_* columns found"

**Solution**: Ensure your adoption CSV files have columns like `EV_2025`, `EV_2030`, etc.

### Output files are empty or missing

**Possible causes**:
- All EV counts are zero (rows are filtered out)
- File permissions issue in `outputs/` directory
- Parallel worker crashed (check for error messages)

---

## Example Workflow

1. **Prepare inputs**:
   - Place adoption trajectory CSVs in `inputs/Adoption Numbers/`
   - Place charging profile Excel files in `inputs/Yearly Charging Profiles/`

2. **Run the script**:
   ```bash
   python ev_load_analysis.py
   ```

3. **Analyze results**:
   - Load individual CSVs (e.g., `ev_load_S80_smart_50.csv`) into Python/R/Excel
   - Filter by tract, year, or aggregate by county/state
   - Compare scenarios and charging profiles

---

## Notes

- **Profile interpretation**: The script treats charging profiles as **per-EV** load shapes. If your profiles represent absolute fleet demand for a fixed number of EVs, you'll need to adjust the scaling logic.

- **Time resolution**: Assumes 15-minute intervals. If your profiles use different intervals, update `INTERVAL_MINUTES`.

- **Geographic aggregation**: The script outputs tract-level data. To aggregate to counties, states, or substations, post-process the CSV files using the geographic ID columns.

---

## License

(Add your license information here if applicable)


