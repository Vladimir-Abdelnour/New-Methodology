import re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import pandas as pd


# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

# Directory layout (relative to this script / project root)
BASE_DIR = Path(__file__).resolve().parent
INPUTS_DIR = BASE_DIR / "inputs"
ADOPTION_DIR = INPUTS_DIR / "Adoption Numbers"
PROFILES_DIR = INPUTS_DIR / "Yearly Charging Profiles"
OUTPUTS_DIR = BASE_DIR / "outputs"

# Map charging profile labels to Excel filenames in `inputs/Yearly Charging Profiles`
# You can comment out any profiles you don't want to use.
CHARGING_PROFILES = {
    "regular": "charging_profile_regular.xlsx",
    "smart_25": "charging_profile_smart 25%.xlsx",
    "smart_50": "charging_profile_smart 50%.xlsx",
    "smart_75": "charging_profile_smart 75%.xlsx",
    "smart_100": "charging_profile_smart 100%.xlsx",
}

# Time resolution of the charging profiles (minutes per row)
INTERVAL_MINUTES = 15


def find_adoption_files(adoption_dir: Path):
    """Return a dict {scenario_label: csv_path} for all adoption trajectory files."""
    files = sorted(adoption_dir.glob("adoption_trajectories_*.csv"))
    scenarios = {}
    pattern = re.compile(r"adoption_trajectories_(S\d+)\.csv", re.IGNORECASE)
    for f in files:
        m = pattern.match(f.name)
        if not m:
            continue
        scenarios[m.group(1)] = f
    return scenarios


def load_adoption_long(csv_path: Path) -> pd.DataFrame:
    """
    Load one adoption CSV and return a long-form DataFrame with EV counts by year.

    Expected columns (from README):
    - tract_id, county_id, state_id, state_name, ...
    - A_YYYY_pct, EV_YYYY, etc.

    The returned frame has columns:
      tract_id, county_id, state_id, state_name, ... , year, ev_count
    (All non-EV_* columns are kept as identifiers.)
    """
    df = pd.read_csv(csv_path)

    # EV columns are of the form EV_2025, EV_2030, ...
    ev_cols = [c for c in df.columns if c.startswith("EV_")]
    if not ev_cols:
        raise ValueError(f"No EV_* columns found in {csv_path}")

    id_cols = [c for c in df.columns if c not in ev_cols]

    long_df = df.melt(
        id_vars=id_cols,
        value_vars=ev_cols,
        var_name="year_col",
        value_name="ev_count",
    )

    long_df["year"] = (
        long_df["year_col"].str.extract(r"EV_(\d{4})", expand=False).astype(int)
    )
    long_df = long_df.drop(columns=["year_col"])

    # Drop rows with zero or missing EV counts to reduce size
    long_df = long_df[long_df["ev_count"].fillna(0) > 0].copy()

    return long_df


def compute_profile_energy_and_peak(
    xlsx_path: Path, sheet_name: int = 0
) -> tuple[float, float]:
    """
    Load one charging profile and compute:
      - total annual energy (kWh) = integral of power_demand_aggregated over the year
      - peak demand (kW) = maximum power_demand_aggregated over the year

    Interprets the profile as an average per-EV charging pattern.
    
    Uses the first sheet (index 0) of the Excel file.
    """
    df = pd.read_excel(xlsx_path, sheet_name=sheet_name)
    if "power_demand_aggregated" not in df.columns:
        # Get sheet name for error message
        xl_file = pd.ExcelFile(xlsx_path)
        actual_sheet_name = xl_file.sheet_names[sheet_name] if sheet_name < len(xl_file.sheet_names) else str(sheet_name)
        raise ValueError(
            f"'power_demand_aggregated' column not found in sheet '{actual_sheet_name}' (index {sheet_name}) of {xlsx_path}"
        )

    values = pd.to_numeric(df["power_demand_aggregated"], errors="coerce").fillna(0).to_numpy()
    interval_hours = INTERVAL_MINUTES / 60.0

    # Total energy over the year (kWh) for one EV following this profile
    total_energy_kwh = float(values.sum() * interval_hours)

    # Peak power over the year (kW) for one EV following this profile
    peak_kw = float(values.max())

    return total_energy_kwh, peak_kw


def process_scenario_profile(task: tuple[str, str, str]) -> None:
    """
    Worker function to process one (scenario, profile) combination in parallel.

    task = (scenario_label, adoption_csv_path_str, profile_label)
    Writes a single CSV per scenario/profile to the outputs directory.
    """
    scenario_label, adoption_csv_path_str, profile_label = task

    adoption_csv_path = Path(adoption_csv_path_str)
    adoption_long = load_adoption_long(adoption_csv_path)
    if adoption_long.empty:
        return

    # Compute per-EV energy and peak for this charging profile
    if profile_label not in CHARGING_PROFILES:
        raise KeyError(f"Unknown charging profile label: {profile_label}")
    profile_filename = CHARGING_PROFILES[profile_label]
    xlsx_path = PROFILES_DIR / profile_filename
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Charging profile file not found: {xlsx_path}")

    ev_annual_energy_kwh, peak_kw_per_ev = compute_profile_energy_and_peak(xlsx_path)

    # Add scenario column and keep only needed identifiers + ev_count
    adoption_long = adoption_long.copy()
    adoption_long["scenario"] = scenario_label

    base_cols = [
        c
        for c in adoption_long.columns
        if c
        in {
            "tract_id",
            "county_id",
            "state_id",
            "state_name",
            "year",
            "ev_count",
            "scenario",
        }
    ]

    df_profile = adoption_long[base_cols].copy()
    df_profile["charging_profile"] = profile_label

    # Annual energy and peak kW for this tract-year under this profile,
    # assuming the profile is per-EV and scaling by EV count.
    df_profile["annual_energy_kwh"] = df_profile["ev_count"] * ev_annual_energy_kwh
    df_profile["peak_kw"] = df_profile["ev_count"] * peak_kw_per_ev

    # Reorder columns for clarity and keep any extra ID columns at the end
    col_order = [
        "scenario",
        "charging_profile",
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "year",
        "ev_count",
        "annual_energy_kwh",
        "peak_kw",
    ]
    extra_cols = [c for c in df_profile.columns if c not in col_order]
    df_profile = df_profile[col_order + extra_cols]

    # Write one CSV per (scenario, profile) with a clear naming convention
    out_name = f"ev_load_{scenario_label}_{profile_label}.csv"
    out_csv = OUTPUTS_DIR / out_name
    df_profile.to_csv(out_csv, index=False)


def main():
    OUTPUTS_DIR.mkdir(exist_ok=True, parents=True)

    # 1) Discover adoption scenarios
    scenarios = find_adoption_files(ADOPTION_DIR)
    if not scenarios:
        raise FileNotFoundError(f"No adoption_trajectories_*.csv files found in {ADOPTION_DIR}")

    print(f"Discovered {len(scenarios)} adoption scenarios: {', '.join(sorted(scenarios.keys()))}")

    # 2) Build tasks for parallel processing: one per (scenario, profile)
    tasks: list[tuple[str, str, str]] = []
    for scenario_label, csv_path in scenarios.items():
        for profile_label in CHARGING_PROFILES.keys():
            tasks.append((scenario_label, str(csv_path), profile_label))

    # 3) Run calculations in parallel and write one CSV per scenario/profile
    if not tasks:
        raise RuntimeError("No (scenario, profile) tasks were generated.")

    print(f"Processing {len(tasks)} task(s): {len(scenarios)} scenario(s) × {len(CHARGING_PROFILES)} profile(s)")

    with ProcessPoolExecutor() as executor:
        list(executor.map(process_scenario_profile, tasks))

    print(f"\n✓ Saved per-scenario/per-profile CSV files to: {OUTPUTS_DIR}")


if __name__ == "__main__":
    main()


