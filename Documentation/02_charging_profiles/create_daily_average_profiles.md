# create_daily_average_profiles.py

Diagnostic helper: builds a **single average-day** 15-minute load shape for each yearly charging-profile workbook so profiles can be compared side by side.

## Purpose

1. Read every Excel file under `inputs/Yearly Charging Profiles/`.
2. Parse `date_time`, extract time-of-day (`HH:MM`).
3. Average numeric columns across all days → 96 rows (one per 15-minute slot).
4. Write one combined workbook: `outputs/daily_average_profiles.xlsx`.

This script does **not** scale by EV counts. For tract loads, use [ev_load_analysis.md](ev_load_analysis.md).

## Usage

```bash
cd "Charging Profiles"
python create_daily_average_profiles.py
```

## Inputs

- `inputs/Yearly Charging Profiles/*.xlsx`  
  Expect a datetime column (`date_time`) and numeric power columns (same sheets used by `ev_load_analysis.py`).

## Outputs

- `outputs/daily_average_profiles.xlsx` — columns for each profile’s daily-average power series, aligned on `time`.

## Notes

- Weekday flags are dropped before averaging.
- Profile column names are derived from file stems (spaces/`%` cleaned).
