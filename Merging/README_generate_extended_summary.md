# Extended Summary Report Generator

## Overview

`generate_extended_summary.py` generates a comprehensive text summary report from the outputs of `priority_substations_analysis.py`. The report provides detailed breakdowns of priority substations, deferral potential, and regional/utility patterns with 3 major sections per scenario.

---

## Purpose

This script creates an extended text file that:

1. **Summarizes key statistics** from the priority substations analysis
2. **Connects statistics to regions/states/utilities** for actionable insights
3. **Organizes findings by scenario** (S60, S80, S100) with consistent structure
4. **Provides detailed breakdowns** of CUPI rankings, deferral potential, and geographic patterns

---

## Input Requirements

**Prerequisites:** Run `priority_substations_analysis.py` first to generate the required output files.

**Required Input Files:**
- `outputs/priority_substations/cupi_all.csv` (required)
- `outputs/priority_substations/deferral_potential.csv` (optional)
- `outputs/priority_substations/priority_robustness_top10.csv` (optional)

**Location:** `outputs/priority_substations/`

---

## Output

**Output File:** `outputs/priority_substations/extended_summary_report.txt`

A comprehensive text report with the following structure:

### Executive Summary
- Overall statistics across all scenarios
- Total records, unique substations, utilities, and states
- Aggregate CUPI distribution

### Per-Scenario Sections (S60, S80, S100)

Each scenario contains **3 major sections**:

#### Section 1: Priority Substations Overview
- **Scenario Overview**: Unique substations, utilities, states, analysis years
- **CUPI Distribution**: Min, mean, median, max CUPI values; top decile counts
- **Peak Power Impact**: Statistics on peak demand increases (kW, MW)
- **Annual Energy Impact**: Statistics on energy consumption increases (kWh, MWh)
- **Top 20 Priority Substations**: Lowest CUPI values with peak/energy metrics
- **Robustness Analysis**: Strict and robust priority substations across all combinations
- **Top 10 Robust Substations**: Highest robust scores with combination counts
- **Charging Profile Breakdown**: CUPI distribution by charging profile type

#### Section 2: Deferral Potential Analysis
- **Overall Deferral Statistics**: Total records and unique substations
- **Deferral by Managed Charging Profile**: 
  - `smart_25` (25% managed charging)
  - `smart_50` (50% managed charging)
  - `smart_80` (80% managed charging)
  - `smart_95` (95% managed charging)
  - For each: mean/median/max deferral %, total/mean deferred peak
- **Top 15 Substations by Deferral Potential**: Highest percentage reductions
- **Yearly Trends**: Deferral trends across analysis years

#### Section 3: Regional/State/Utility Breakdown
- **State-Level Analysis**:
  - Top 10 states by total peak impact
  - State-level priority substation counts (high-priority substations)
- **Utility-Level Analysis**:
  - Top 15 utilities by total peak impact
  - Utility-level deferral potential (top 10 by total deferral)
- **Year-over-Year Growth**: Top 10 utilities by peak growth from first to last year

---

## Usage

### Basic Usage

```bash
python generate_extended_summary.py
```

The script will:
1. Load CSV files from `outputs/priority_substations/`
2. Generate comprehensive statistics and breakdowns
3. Write the extended summary report to `outputs/priority_substations/extended_summary_report.txt`

### Requirements

**Python Dependencies:**
```bash
pip install pandas
```

**Python Version:** Python 3.10+

---

## Configuration

### Built-in Configuration

**Scenarios:**
```python
SCENARIOS = ["S60", "S80", "S100"]
```

**Thresholds:**
```python
TOP_DECILE_THRESHOLD = 0.9          # CUPI threshold for top 10th percentile
ROBUST_PRIORITY_THRESHOLD = 0.80    # Robustness score threshold
```

**Paths:**
```python
INPUT_DIR = BASE_DIR / "outputs" / "priority_substations"
OUTPUT_FILE = INPUT_DIR / "extended_summary_report.txt"
```

---

## Report Structure Details

### Formatting

- **Numbers**: Automatically formatted with units (kW, MW, kWh, MWh)
- **Percentages**: Formatted as percentages with appropriate decimal places
- **Large Numbers**: Formatted with k (thousands) or M (millions) suffixes
- **Utility Names**: Includes SERVICE_NAME when available from input data

### Key Metrics Explained

**CUPI (Composite Utility Priority Index):**
- Lower CUPI = Higher priority (more critical substation)
- CUPI = 0.0 → Highest priority in utility territory
- CUPI ≥ 0.9 → Top 10th percentile (priority candidate)

**Deferral Potential:**
- Percentage reduction in peak demand from managed charging
- Positive deferral % → Managed charging reduces peak demand
- Higher deferral % → Greater potential to defer infrastructure upgrades

**Robustness:**
- `is_priority_top10_all`: True if CUPI ≥ 0.9 in ALL available combinations
- `is_priority_top10_80pct`: True if robust_score ≥ 0.80
- `robust_score`: Fraction of conditions where substation ranks in top decile

---

## Example Output Sections

### Section 1 Example (Priority Substations Overview)

```
Section 1: Priority Substations Overview - S60
------------------------------------------------------------------------
  Scenario Overview:
    Unique Substations: 15,234
    Unique Utilities: 287
    States Covered: 48
    Analysis Years: 2025, 2030, 2035, 2040, 2045

  CUPI Distribution:
    Total Records: 228,510
    Min CUPI: 0.0000
    Mean CUPI: 0.5234
    Median CUPI: 0.5123
    Max CUPI: 1.0000
    Top Decile Records (CUPI ≥ 0.9): 22,851 (10.00%)

  Top 20 Priority Substations (Lowest CUPI - All Years/Profiles):
     1. SERVICE=ABC123 (ABC Utility), Voronoi_ID=ABC123-001: ...
     2. SERVICE=XYZ789 (XYZ Power), Voronoi_ID=XYZ789-045: ...
     ...
```

### Section 2 Example (Deferral Potential Analysis)

```
Section 2: Deferral Potential Analysis - S60
------------------------------------------------------------------------
  Overall Deferral Statistics:
    Total Deferral Records: 60,936
    Unique Substations: 15,234

  Deferral Potential by Managed Charging Profile:
    smart_25 (25% managed charging):
      Records: 15,234
      Mean Deferral %: 8.45%
      Median Deferral %: 7.23%
      Max Deferral %: 32.10%
      Total Deferred Peak: 1,234.56 MW
      Mean Deferred Peak: 81.02 kW
    ...
```

### Section 3 Example (Regional/State/Utility Breakdown)

```
Section 3: Regional/State/Utility Breakdown - S60
------------------------------------------------------------------------
  State-Level Analysis:
    Top 10 States by Total Peak Impact:
      CA: 1,234 substations, 45 utilities, total peak=567.89 MW, ...
      TX: 987 substations, 38 utilities, total peak=432.10 MW, ...
      ...

  Utility-Level Analysis:
    Top 15 Utilities by Total Peak Impact:
      SERVICE=ABC123 (ABC Utility): 234 substations, total peak=123.45 MW, ...
      ...
```

---

## Error Handling

The script handles missing input files gracefully:

- **Missing `cupi_all.csv`**: Raises `FileNotFoundError` (required)
- **Missing `deferral_potential.csv`**: Skips deferral analysis sections
- **Missing `priority_robustness_top10.csv`**: Skips robustness analysis sections

---

## Performance

- **Typical Runtime**: < 30 seconds for full dataset
- **Memory Usage**: Minimal (loads CSV files into pandas DataFrames)
- **Output File Size**: Typically 50-200 KB (text format)

---

## Troubleshooting

### Common Issues

**Issue:** "FileNotFoundError: CUPI file not found"
- **Cause:** `priority_substations_analysis.py` has not been run yet
- **Solution:** Run `priority_substations_analysis.py` first to generate input files

**Issue:** Empty sections in report
- **Cause:** No data available for that scenario or metric
- **Solution:** Verify input CSV files contain data for the scenario

**Issue:** Missing utility names (shows only SERVICE IDs)
- **Cause:** SERVICE_NAME column not present in input files
- **Solution:** Ensure service metadata GeoJSON is available when running `priority_substations_analysis.py`

---

## Related Documentation

- `README_priority_substations_analysis.md` - Documentation for the upstream analysis script
- `priority_substations_analysis.py` - Script that generates the input CSV files

---

## Version History

**Current Version:** 1.0  
**Last Updated:** January 2026  
**Status:** Production

---

## Contact & Support

For questions about report generation or issues:
1. Review this README and script docstring
2. Verify input files are present and correctly formatted
3. Check that `priority_substations_analysis.py` completed successfully
4. Contact project maintainer with specific error messages

