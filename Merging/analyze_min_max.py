"""
Analyze minimum (non-zero) and maximum values for peak load and energy
across all scenarios and charging profiles.
"""

import pandas as pd
from pathlib import Path
import re

# Directory containing the CSV files
BASE_DIR = Path(__file__).resolve().parent
CORE_IMPACT_DIR = BASE_DIR / "outputs" / "priority_substations_analysis" / "core_impact_by_scenario"

# Pattern to match year columns
YEAR_COL_RE = re.compile(r"^(peak_kw|annual_kwh)_(\d{4})$")


def analyze_csv_file(csv_path: Path) -> dict:
    """Analyze a single CSV file and return min/max statistics."""
    df = pd.read_csv(csv_path, dtype={"Voronoi_ID": str}, low_memory=False)
    
    # Extract peak_kw and annual_kwh columns
    peak_cols = [col for col in df.columns if col.startswith("peak_kw_")]
    annual_cols = [col for col in df.columns if col.startswith("annual_kwh_")]
    
    # Get all peak_kw values (excluding zeros)
    peak_values = []
    for col in peak_cols:
        values = df[col].dropna()
        # Filter out zeros
        non_zero = values[values != 0]
        peak_values.extend(non_zero.tolist())
    
    # Get all annual_kwh values (excluding zeros)
    annual_values = []
    for col in annual_cols:
        values = df[col].dropna()
        # Filter out zeros
        non_zero = values[values != 0]
        annual_values.extend(non_zero.tolist())
    
    result = {
        "peak_load": {
            "min_non_zero": min(peak_values) if peak_values else None,
            "max": max(peak_values) if peak_values else None,
            "count_non_zero": len(peak_values),
            "total_count": len(peak_values) + sum(df[col].eq(0).sum() for col in peak_cols)
        },
        "energy": {
            "min_non_zero": min(annual_values) if annual_values else None,
            "max": max(annual_values) if annual_values else None,
            "count_non_zero": len(annual_values),
            "total_count": len(annual_values) + sum(df[col].eq(0).sum() for col in annual_cols)
        }
    }
    
    return result


def main():
    """Main function to analyze all scenarios and charging profiles."""
    if not CORE_IMPACT_DIR.exists():
        print(f"Error: Directory not found: {CORE_IMPACT_DIR}")
        return
    
    results = {}
    
    # Iterate through all scenarios
    for scenario_dir in sorted(CORE_IMPACT_DIR.iterdir()):
        if not scenario_dir.is_dir():
            continue
        
        scenario = scenario_dir.name
        results[scenario] = {}
        
        # Iterate through all CSV files (charging profiles)
        for csv_file in sorted(scenario_dir.glob("*.csv")):
            charging_profile = csv_file.stem  # filename without .csv extension
            
            print(f"Analyzing: {scenario}/{charging_profile}")
            stats = analyze_csv_file(csv_file)
            results[scenario][charging_profile] = stats
    
    # Print results in text format
    print("\n" + "="*80)
    print("MINIMUM (NON-ZERO) AND MAXIMUM VALUES BY SCENARIO AND CHARGING PROFILE")
    print("="*80 + "\n")
    
    for scenario in sorted(results.keys()):
        print(f"SCENARIO: {scenario}")
        print("-" * 80)
        
        for charging_profile in sorted(results[scenario].keys()):
            stats = results[scenario][charging_profile]
            print(f"\n  Charging Profile: {charging_profile}")
            
            # Peak Load
            peak_stats = stats["peak_load"]
            if peak_stats["min_non_zero"] is not None:
                print(f"    Peak Load (kW):")
                print(f"      Minimum (non-zero): {peak_stats['min_non_zero']:,.2f}")
                print(f"      Maximum:            {peak_stats['max']:,.2f}")
                print(f"      Non-zero count:     {peak_stats['count_non_zero']:,}")
            else:
                print(f"    Peak Load (kW): No non-zero values found")
            
            # Energy
            energy_stats = stats["energy"]
            if energy_stats["min_non_zero"] is not None:
                print(f"    Energy (kWh):")
                print(f"      Minimum (non-zero): {energy_stats['min_non_zero']:,.2f}")
                print(f"      Maximum:            {energy_stats['max']:,.2f}")
                print(f"      Non-zero count:     {energy_stats['count_non_zero']:,}")
            else:
                print(f"    Energy (kWh): No non-zero values found")
        
        print()
    
    print("="*80)


if __name__ == "__main__":
    main()
