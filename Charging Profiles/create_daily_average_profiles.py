"""
Script to create daily average 15-minute load profiles for all charging profiles.

Reads all Excel files from inputs/Yearly Charging Profiles, computes daily averages,
and outputs all profiles side-by-side in a single Excel sheet for comparison.
"""

from pathlib import Path
import pandas as pd


# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROFILES_DIR = BASE_DIR / "inputs" / "Yearly Charging Profiles"
OUTPUT_FILE = BASE_DIR / "outputs" / "daily_average_profiles.xlsx"


def extract_time_of_day(df: pd.DataFrame, date_time_col: str = "date_time") -> pd.DataFrame:
    """
    Extract time of day (HH:MM) from date_time column.
    
    Creates a 'time' column with format 'HH:MM' representing the 15-minute interval
    within a day (00:00, 00:15, 00:30, ..., 23:45).
    """
    df = df.copy()
    
    # Convert to datetime if not already
    if not pd.api.types.is_datetime64_any_dtype(df[date_time_col]):
        df[date_time_col] = pd.to_datetime(df[date_time_col])
    
    # Extract time component (HH:MM format)
    df['time'] = df[date_time_col].dt.strftime('%H:%M')
    
    return df


def compute_daily_average(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute daily average profile by averaging values across all days for each time interval.
    
    Groups by 'time' and averages all numeric columns.
    Returns a DataFrame with one row per 15-minute interval (96 rows total).
    """
    # Remove 'weekday' column if it exists
    df = df.copy()
    if 'weekday' in df.columns:
        df = df.drop(columns=['weekday'])
    
    # Select numeric columns only (excluding date_time and time)
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    
    # Group by time and compute mean for all numeric columns
    daily_avg = df.groupby('time')[numeric_cols].mean().reset_index()
    
    # Ensure time is sorted correctly (chronological order)
    daily_avg['time_sort'] = pd.to_datetime(daily_avg['time'], format='%H:%M').dt.time
    daily_avg = daily_avg.sort_values('time_sort').drop(columns=['time_sort'])
    
    return daily_avg


def get_profile_name(filename: str) -> str:
    """Extract a clean profile name from the filename."""
    # Remove extension and directory path
    name = Path(filename).stem
    # Convert spaces to underscores and clean up
    name = name.replace(' ', '_').replace('%', '')
    return name


def process_charging_profile(file_path: Path) -> tuple[str, pd.DataFrame]:
    """
    Process a single charging profile Excel file.
    
    Returns:
        (profile_name, daily_average_df)
    """
    print(f"Processing: {file_path.name}")
    
    try:
        # Read the "Absolute profile fraction" sheet
        df = pd.read_excel(file_path, sheet_name="Absolute profile fraction")
    except ValueError as e:
        # If sheet doesn't exist, try first sheet
        print(f"  Warning: 'Absolute profile fraction' sheet not found, trying first sheet")
        df = pd.read_excel(file_path, sheet_name=0)
    
    # Extract time of day
    df = extract_time_of_day(df)
    
    # Compute daily average
    daily_avg = compute_daily_average(df)
    
    # Get profile name
    profile_name = get_profile_name(file_path.name)
    
    return profile_name, daily_avg


def combine_profiles(profiles: list[tuple[str, pd.DataFrame]]) -> pd.DataFrame:
    """
    Combine multiple daily average profiles side-by-side.
    
    All profiles must have a 'time' column. Other columns are prefixed with profile name.
    Columns are ordered: time, then all columns from profile 1, then all from profile 2, etc.
    """
    if not profiles:
        raise ValueError("No profiles provided")
    
    # Start with the first profile
    first_profile_name, first_df = profiles[0]
    combined = first_df.copy()
    
    # Prefix all columns except 'time' with profile name for first profile
    rename_dict = {col: f"{first_profile_name}_{col}" for col in combined.columns if col != "time"}
    combined = combined.rename(columns=rename_dict)
    
    # Process remaining profiles and merge
    for profile_name, df in profiles[1:]:
        df = df.copy()
        
        # Prefix all columns except 'time' with profile name
        rename_dict = {col: f"{profile_name}_{col}" for col in df.columns if col != "time"}
        df = df.rename(columns=rename_dict)
        
        # Merge on 'time' column
        combined = pd.merge(combined, df, on='time', how='outer')
    
    # Build ordered column list: time first, then all columns grouped by profile
    col_order = ['time']
    
    # Group columns by profile prefix (first part before underscore)
    for profile_name, _ in profiles:
        # Find all columns that start with this profile name
        profile_cols = [c for c in combined.columns if c != 'time' and c.startswith(f"{profile_name}_")]
        col_order.extend(sorted(profile_cols))
    
    # Reorder columns: time first, then all columns grouped by profile
    combined = combined[col_order]
    
    return combined


def main():
    """Main function to process all charging profiles and create output."""
    
    # Find all Excel files in the profiles directory
    excel_files = sorted(PROFILES_DIR.glob("*.xlsx"))
    
    if not excel_files:
        raise FileNotFoundError(f"No Excel files found in {PROFILES_DIR}")
    
    print(f"Found {len(excel_files)} charging profile files")
    print("-" * 60)
    
    # Process each profile
    profiles = []
    for file_path in excel_files:
        try:
            profile_name, daily_avg = process_charging_profile(file_path)
            profiles.append((profile_name, daily_avg))
            print(f"  ✓ Processed: {profile_name} ({len(daily_avg)} time intervals)")
        except Exception as e:
            print(f"  ✗ Error processing {file_path.name}: {e}")
            continue
    
    if not profiles:
        raise RuntimeError("No profiles were successfully processed")
    
    print("-" * 60)
    print("Combining profiles...")
    
    # Combine all profiles side-by-side
    combined = combine_profiles(profiles)
    
    # Create output directory if it doesn't exist
    OUTPUT_FILE.parent.mkdir(exist_ok=True, parents=True)
    
    # Write to Excel
    print(f"Writing output to: {OUTPUT_FILE}")
    with pd.ExcelWriter(OUTPUT_FILE, engine='openpyxl') as writer:
        combined.to_excel(writer, sheet_name='Daily Average Profiles', index=False)
    
    print(f"\n✓ Successfully created daily average profiles!")
    print(f"  Output: {OUTPUT_FILE}")
    print(f"  Profiles: {', '.join([p[0] for p in profiles])}")
    print(f"  Total columns: {len(combined.columns)}")
    print(f"  Time intervals: {len(combined)} (96 = 24 hours × 4 intervals/hour)")


if __name__ == "__main__":
    main()
