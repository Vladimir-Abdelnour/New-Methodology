# Tract to Voronoi Yearly Metrics Aggregator

## Overview

This script (`tract_to_voronoi_profiles.py`) aggregates census tract-level electric vehicle (EV) charging metrics to Voronoi polygon-based substation service areas. It processes data in parallel across all US states and multiple EV adoption scenarios.

**Key Function:** Transform tract-level EV load data into substation-level load aggregations for grid planning analysis.

---

## Table of Contents

- [Purpose](#purpose)
- [Input Requirements](#input-requirements)
- [Output Structure](#output-structure)
- [Allocation Methodology](#allocation-methodology)
- [Usage](#usage)
- [Configuration](#configuration)
- [Performance & Parallelization](#performance--parallelization)
- [Quality Assurance](#quality-assurance)
- [Examples](#examples)

---

## Purpose

Electric vehicle load planning requires understanding load impacts at the substation level. However, EV adoption forecasts are typically available at the census tract level. This script:

1. **Maps** census tracts to substation service areas using Voronoi tessellation
2. **Allocates** tract-level EV metrics proportionally based on census block counts
3. **Aggregates** allocated loads to Voronoi polygon/substation pairs
4. **Processes** multiple scenarios and charging behaviors in parallel

---

## Input Requirements

### A. Mapping Files (Block → Voronoi)

**Location:** `inputs/mappings/`

**Files:** `{STATE_CODE}_mapping.csv` (one per state, 50 total)

**Required Columns:**
- `GEOID` - 15-digit census block identifier (string, zero-padded)
- `Voronoi_ID` - Voronoi polygon identifier linking blocks to substations
- `SERVICE` - Substation service identifier
- `STATE` - Two-letter state abbreviation

**Example:** `CA_mapping.csv`, `TX_mapping.csv`, `NY_mapping.csv`

### B. Tract Charging Profiles

**Location:** `inputs/tract_charging_profiles/`

**Files:** `ev_load_S{scenario}_{charging_type}.csv`

**Naming Convention:**
- `{scenario}`: `60`, `80`, or `100` (EV adoption percentage)
- `{charging_type}`: `regular`, `smart_25`, `smart_50`, `smart_80`, `smart_95`

**Required Columns:**
- `scenario` - Scenario identifier (S60, S80, S100)
- `charging_profile` - Charging behavior type
- `tract_id` - 11-digit census tract identifier (string, zero-padded)
- `year` - Analysis year (integer)
- `annual_energy_kwh` - Annual energy consumption in kWh (float)
- `peak_kw` - Peak power demand in kW (float)

**Example Files:**
- `ev_load_S100_regular.csv`
- `ev_load_S80_smart_50.csv`
- `ev_load_S60_smart_95.csv`

---

## Output Structure

### Output Location

```
outputs/voronoi_yearly_metrics/
└── S{scenario}/
    └── {charging_type}/
        └── voronoi_yearly_metrics_{STATE_CODE}.csv
```

**Example:**
- `outputs/voronoi_yearly_metrics/S100/regular/voronoi_yearly_metrics_CA.csv`
- `outputs/voronoi_yearly_metrics/S80/smart_50/voronoi_yearly_metrics_TX.csv`

### Output Columns

| Column | Description | Type |
|--------|-------------|------|
| `STATE` | Two-letter state abbreviation | String |
| `state_fips` | Two-digit state FIPS code | String |
| `scenario` | EV adoption scenario (S60, S80, S100) | String |
| `charging_profile` | Charging behavior type | String |
| `year` | Analysis year | Integer |
| `Voronoi_ID` | Voronoi polygon identifier | String |
| `SERVICE` | Substation service identifier | String |
| `annual_energy_kwh` | Aggregated annual energy (kWh) | Float |
| `peak_kw` | Aggregated peak demand (kW) | Float |
| `tract_count` | Number of contributing census tracts | Integer |
| `block_count` | Total census blocks in polygon | Integer |

---

## Allocation Methodology

### Geographic Hierarchy

```
Census Block (15 digits)
    ↓ first 11 digits
Census Tract (11 digits)
    ↓ spatial mapping via Voronoi
Voronoi Polygon → Substation (SERVICE)
```

**Block GEOID Structure:** `SS-CCC-TTTTTT-BBBB`
- `SS` = State FIPS (2 digits)
- `CCC` = County FIPS (3 digits)
- `TTTTTT` = Tract code (6 digits)
- `BBBB` = Block code (4 digits)

**Tract ID:** First 11 digits of Block GEOID (`SS-CCC-TTTTTT`)

### Allocation Logic

For each census tract:

1. **Calculate tract-level weights:**
   ```
   tract_total_blocks = count of all blocks in tract
   tract_polygon_blocks = count of blocks in tract assigned to each Voronoi polygon
   weight = tract_polygon_blocks / tract_total_blocks
   ```

2. **Allocate metrics proportionally:**
   ```
   annual_energy_kwh_allocated = annual_energy_kwh × weight
   peak_kw_allocated = peak_kw × weight
   ```

3. **Aggregate to Voronoi/Substation level:**
   - Sum allocated metrics across all tracts contributing to each Voronoi polygon
   - Group by: `Voronoi_ID`, `SERVICE`, `year`, `scenario`, `charging_profile`

### Peak Demand Assumption

**Additive Coincident Peak:** Voronoi-level peak demand is computed as the **sum** of allocated tract-level peaks. This assumes:
- Tract-level peaks are already coincident (occur at the same time)
- No diversity factor is applied at the aggregation level

**Note:** This is a conservative (upper-bound) estimate. In practice, diversity factors may reduce actual coincident peaks.

---

## Usage

### Basic Usage

Run all states, scenarios, and charging types:

```bash
python tract_to_voronoi_profiles.py
```

### Command-Line Options

```bash
python tract_to_voronoi_profiles.py [OPTIONS]
```

#### Options:

| Option | Description | Example |
|--------|-------------|---------|
| `--state STATE` | Process single state only | `--state CA` |
| `--scenario SCENARIO` | Process single scenario (60/80/100 or S60/S80/S100) | `--scenario 80` |
| `--charging-type TYPE` | Process single charging type | `--charging-type smart_50` |
| `--years YEARS` | Comma-separated years to process | `--years 2025,2030,2035` |
| `--overwrite` | Reprocess even if output exists | `--overwrite` |
| `--processes N` | Max parallel processes | `--processes 8` |
| `--max-gb GB` | Memory budget per worker (GB) | `--max-gb 16` |

### Examples

#### Process single state:
```bash
python tract_to_voronoi_profiles.py --state TX
```

#### Process specific scenario and charging type:
```bash
python tract_to_voronoi_profiles.py --scenario 100 --charging-type regular
```

#### Process specific years only:
```bash
python tract_to_voronoi_profiles.py --years 2025,2030,2050
```

#### Force reprocessing with higher parallelism:
```bash
python tract_to_voronoi_profiles.py --overwrite --processes 16 --max-gb 8
```

#### Process California, scenario S80, smart charging 50%, specific years:
```bash
python tract_to_voronoi_profiles.py --state CA --scenario 80 --charging-type smart_50 --years 2025,2030
```

---

## Configuration

### Built-in Configuration (Edit in script)

**Scenarios:**
```python
SCENARIOS_TO_RUN = ["60", "80", "100"]
```

**Years:**
```python
YEARS_TO_RUN = [2025, 2030, 2035, 2040, 2045, 2050]
```

**Charging Types:**
```python
CHARGING_TYPES_TO_RUN = ["regular", "smart_25", "smart_50", "smart_80", "smart_95"]
```

### State List

The script includes all 50 US states with FIPS codes and abbreviations. See `STATES` list in the script (lines 76-102).

---

## Performance & Parallelization

### Memory Management

- **Chunked Processing:** Tract metrics files are streamed in 200,000-row chunks to manage memory
- **Per-Worker Budget:** `--max-gb` parameter sets memory limit per parallel worker
- **Auto-Scaling:** Number of processes automatically limited based on available system memory

**Formula:**
```python
safe_processes = max(1, min(requested_processes, available_memory_gb // max_gb_per_worker))
```

### Parallelization Strategy

- **Job Definition:** Each (state, scenario, charging_type) combination is a separate job
- **Process Isolation:** Uses `multiprocessing` with `spawn` context for clean process isolation
- **No File Conflicts:** Each worker writes to a unique output file
- **Progress Tracking:** Real-time progress bar using `tqdm`

### Typical Performance

- **Single State Job:** 10-60 seconds depending on state size
- **Full Run (50 states × 3 scenarios × 5 charging types = 750 jobs):** 
  - 8 parallel workers: ~2-4 hours
  - 16 parallel workers: ~1-2 hours

### Memory Requirements

- **Per Worker:** 4-16 GB depending on state size (California and Texas are largest)
- **Recommended Total System Memory:** 32-64 GB for optimal parallel performance

---

## Quality Assurance

### Built-in QA Checks

1. **Column Validation:** Ensures all required columns exist before processing
2. **ID Standardization:** All geographic IDs are zero-padded strings
3. **Numeric Coercion:** Non-numeric values in metrics are logged and converted to 0
4. **Conservation Check:** Compares tract-level totals vs. aggregated Voronoi totals per year

### QA Logging

For each job, the script logs:

```
QA year {year}: Voronoi vs tract annual_energy_kwh delta = {value}
                peak_kw delta = {value}
```

**Expected Result:** Delta values should be **zero or near-zero** (accounting for floating-point precision).

**Non-zero deltas indicate:**
- Tracts with no mapping data (not assigned to any Voronoi polygon)
- Data mismatches between mapping and tract files

### QA Columns in Output

- `tract_count` - Number of unique tracts contributing to each Voronoi polygon (useful for validation)
- `block_count` - Total census blocks in the polygon (from mapping file)

### Error Handling

- **Missing Files:** Clear error messages if mapping or tract files not found
- **Missing Columns:** Validation fails early with specific column names
- **No Data:** Warns if no tract data found for a state and skips output
- **Merge Failures:** Logs sample tract IDs when join fails for debugging

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│ Input: Tract Charging Profiles                                  │
│ ev_load_S{scenario}_{charging_type}.csv                         │
│ (all states, tract-level metrics)                               │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ Filter by: state_fips, year
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│ Input: State Mapping                                            │
│ {STATE}_mapping.csv                                             │
│ (block → Voronoi assignments)                                   │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ Compute: tract-level weights
                   │ weight = blocks_in_polygon / total_blocks_in_tract
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│ Join & Allocate                                                 │
│ tract_id = TRACT_ID (first 11 digits of block GEOID)           │
│ annual_energy_kwh_alloc = annual_energy_kwh × weight            │
│ peak_kw_alloc = peak_kw × weight                                │
└──────────────────┬──────────────────────────────────────────────┘
                   │
                   │ Aggregate by: Voronoi_ID, SERVICE, year
                   │
                   ▼
┌─────────────────────────────────────────────────────────────────┐
│ Output: Voronoi Yearly Metrics                                  │
│ voronoi_yearly_metrics_{STATE}.csv                              │
│ (substation-level aggregated loads)                             │
└─────────────────────────────────────────────────────────────────┘
```

---

## Troubleshooting

### Common Issues

**Issue:** "No matching tract data found for state"
- **Cause:** State FIPS mismatch between mapping and tract files
- **Solution:** Verify tract_id in charging profiles starts with correct state FIPS

**Issue:** "No matching tract-to-Voronoi weights found"
- **Cause:** GEOID/tract_id format mismatch (padding issues)
- **Solution:** Script auto-pads IDs; check raw data for unusual formatting

**Issue:** High QA delta values
- **Cause:** Some tracts not mapped to any Voronoi polygon
- **Solution:** Review mapping files for completeness

**Issue:** Memory errors
- **Cause:** Too many parallel workers for available memory
- **Solution:** Reduce `--processes` or increase `--max-gb`

### Logging

The script provides detailed logging:
- **INFO:** Progress updates, QA results, successful completions
- **WARNING:** Coerced values, skipped files, data gaps
- **ERROR:** Failed jobs with error messages

Log format:
```
YYYY-MM-DD HH:MM:SS [LEVEL] - Message
```

---

## Technical Details

### Dependencies

```python
pandas          # Data manipulation
tqdm            # Progress bars
psutil          # Memory management
multiprocessing # Parallel processing
```

### ID Formatting Standards

All geographic identifiers are **zero-padded strings**:

```python
GEOID (15 digits):  "010010201001001"
TRACT_ID (11 digits): "01001020100"
state_fips (2 digits): "01"
```

**Critical:** IDs must be treated as strings to preserve leading zeros.

### Chunk Size

Default: **200,000 rows** per chunk when streaming tract metrics

Adjustable in code (line 302):
```python
chunksize=200_000
```

### File Validation

All input files are validated for required columns before processing. Validation occurs:
1. On mapping file load (per state)
2. On tract metrics header (before streaming)

---

## Script Metadata

**Script:** `tract_to_voronoi_profiles.py`  
**Lines of Code:** 770  
**Language:** Python 3.10+  
**Parallelization:** Multiprocessing (spawn context)  
**Memory Model:** Chunked streaming with configurable worker budgets  

---

## Contact & Support

For questions about methodology, data formats, or issues:
1. Review this README and script docstring (lines 1-64)
2. Check QA logs for diagnostic information
3. Verify input file formats match specifications
4. Contact project maintainer with specific error messages

---

## Version History

**Current Version:** 1.0  
**Last Updated:** January 2026  
**Status:** Production


