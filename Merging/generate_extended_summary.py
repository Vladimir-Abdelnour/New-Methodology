"""
generate_extended_summary.py

Generates an extended text summary report from priority_substations_analysis.py outputs,
with 3 major headings per scenario connecting statistics to regions/states/utilities.

This script reads the CSV outputs and creates:
1. Comprehensive text summaries (3 sections per scenario)
2. Visualization graphs:
   - Graphs 1-6: Generated for all scenarios (S60, S80, S100)
     * Graph 1: Massive Impact Distribution (Log-Scale Histogram)
     * Graph 2: Smart Charging Effectiveness Curve (Bar/Line Combo)
     * Graph 3: Rank Rigidity Scatter Plot (Robustness Check)
     * Graph 4: Utility Heterogeneity: CUPI vs. Absolute Load (Scatter)
     * Graph 5: Temporal Stress Evolution (Ridge Plot)
     * Graph 6: Top 10% Geographic Distribution (State-Level Bar Chart)
   - Graphs 7-10: Generated for specific scenarios
     * Graph 7: Diminishing Returns of Smart Charging (S100 only)
     * Graph 8: Utility Vulnerability: Size vs. Stress (S100 only)
     * Graph 9: No-Regrets Investment Count (All scenarios, single graph)
     * Graph 10: Long Tail of Grid Impact (S100 only, Log-Log)
   - Graphs 11-14: High-impact, story-driven visualizations (S100 only)
     * Graph 11: The "Smart Charging Cliff" (Marginal Efficiency Curve)
     * Graph 12: The "61% Crisis" (The Unavoidable Core - Donut Chart)
     * Graph 13: The "Grid Inequality" Scatter (The Haves and Have-Nots)
     * Graph 14: The "Linear Trap" (Static Deferral Over Time)

Requirements:
    - pandas (required)
    - matplotlib (optional, for graphs)
    - seaborn (optional, for graphs)
    - numpy (optional, for statistical operations)
    - scipy (optional, for KDE in Graph 5)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

import numpy as np
import pandas as pd

try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    import seaborn as sns
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("Warning: matplotlib/seaborn not available. Graphs will be skipped.")

try:
    from scipy import stats as scipy_stats
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    print("Warning: scipy not available. Some graphs may use alternative methods.")

# Set style for professional-looking plots
# Note: Using "white" instead of "whitegrid" to avoid automatic grid lines
if MATPLOTLIB_AVAILABLE:
    sns.set_style("white")  # Changed from "whitegrid" to prevent automatic grids
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 10
    plt.rcParams['axes.labelsize'] = 11
    plt.rcParams['axes.titlesize'] = 12
    plt.rcParams['xtick.labelsize'] = 9
    plt.rcParams['ytick.labelsize'] = 9
    plt.rcParams['axes.linewidth'] = 1.5  # Bold axes
    plt.rcParams['axes.labelweight'] = 'bold'
    plt.rcParams['axes.titleweight'] = 'bold'
    plt.rcParams['xtick.major.width'] = 1.5
    plt.rcParams['ytick.major.width'] = 1.5
    plt.rcParams['xtick.major.size'] = 6
    plt.rcParams['ytick.major.size'] = 6
    # Explicitly disable grid in global rcParams
    plt.rcParams['axes.grid'] = False


def set_axis_style(ax: Any) -> None:
    """
    Apply PhD-level axis styling: bold labels, tick marks, clean borders.
    Journal-standard: no top/right spines, no grid, white background.
    """
    if not MATPLOTLIB_AVAILABLE:
        return
    
    # Remove top and right spines (journal-standard formatting)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    
    # Bold bottom and left axes lines
    ax.spines['bottom'].set_linewidth(1.5)
    ax.spines['left'].set_linewidth(1.5)
    
    # Ensure tick marks are visible
    ax.tick_params(axis='both', which='major', width=1.5, length=6)
    ax.tick_params(axis='both', which='minor', width=1.0, length=4)
    
    # Explicitly disable grid (journal-standard: no grid lines)
    ax.grid(False)
    
    # Bold labels (already set via rcParams, but ensure)
    ax.xaxis.label.set_fontweight('bold')
    ax.yaxis.label.set_fontweight('bold')
    
    # Force white background
    ax.set_facecolor('white')


def set_figure_white_background(fig: Any) -> None:
    """
    Force a clean white background for the entire figure.
    """
    if not MATPLOTLIB_AVAILABLE:
        return
    fig.patch.set_facecolor('white')


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "outputs" / "priority_substations_analysis"
OUTPUT_DIR = BASE_DIR / "outputs" / "generate_extended_summary"
GRAPH_DIR = OUTPUT_DIR / "graphs"
OUTPUT_FILE = OUTPUT_DIR / "extended_summary_report.txt"

SCENARIOS: List[str] = ["S20", "S40", "S60", "S80", "S100"]
TOP_DECILE_THRESHOLD = 0.9
ROBUST_PRIORITY_THRESHOLD = 0.80


# ---------------------------------------------------------------------------
# Helper functions (units and percentages)
# ---------------------------------------------------------------------------

def format_power_kw(value_kw: float, decimals: int = 2) -> str:
    """
    Format a power value given in kW as kW or MW.

    - |x| < 1,000 kW  -> kW
    - |x| ≥ 1,000 kW  -> MW
    """
    if pd.isna(value_kw):
        return "N/A"

    abs_val = abs(value_kw)
    if abs_val < 1_000:
        return f"{value_kw:.{decimals}f} kW"
    else:
        return f"{value_kw / 1_000:.{decimals}f} MW"


def format_energy_kwh(value_kwh: float, decimals: int = 2) -> str:
    """
    Format an energy value given in kWh as kWh or MWh.

    - |x| < 1,000 kWh  -> kWh
    - |x| ≥ 1,000 kWh  -> MWh
    """
    if pd.isna(value_kwh):
        return "N/A"

    abs_val = abs(value_kwh)
    if abs_val < 1_000:
        return f"{value_kwh:.{decimals}f} kWh"
    else:
        return f"{value_kwh / 1_000:.{decimals}f} MWh"


def format_ratio_as_percent(ratio: float, decimals: int = 2) -> str:
    """
    Format a ratio in [0, 1] as a percentage in [0%, 100%].

    Example: 0.123 -> 12.30%
    """
    if pd.isna(ratio):
        return "N/A"
    return f"{ratio * 100:.{decimals}f}%"


def format_percent_value(value: float, decimals: int = 2) -> str:
    """
    Format a value that is already in percent units (0–100).

    Example: 12.3 -> 12.30%
    """
    if pd.isna(value):
        return "N/A"
    return f"{value:.{decimals}f}%"


def safe_get_name(df: pd.DataFrame, service: str, name_col: str = "SERVICE_NAME") -> str:
    """Safely get service name or return SERVICE ID."""
    if name_col not in df.columns:
        return str(service)
    names = df[df["SERVICE"] == service][name_col].dropna().unique()
    if len(names) > 0:
        return str(names[0])
    return str(service)


# Note: set_axis_style is defined above (line 80), this duplicate is removed


# ---------------------------------------------------------------------------
# Section 1: Priority Substations Overview
# ---------------------------------------------------------------------------

def generate_priority_overview_section(
    df_cupi: pd.DataFrame,
    df_robust: pd.DataFrame,
    scenario: str,
) -> List[str]:
    """Generate Section 1: Priority Substations Overview for a scenario."""
    lines: List[str] = []
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        lines.append(f"  No data available for {scenario}.")
        return lines
    
    # Basic statistics
    unique_subs = df_s[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
    unique_utils = df_s["SERVICE"].nunique()
    unique_states = df_s["STATE"].nunique() if "STATE" in df_s.columns else "N/A"
    years = sorted(df_s["year"].dropna().unique().tolist())
    
    lines.append(f"  Scenario Overview:")
    lines.append(f"    Unique Substations: {unique_subs:,}")
    lines.append(f"    Unique Utilities: {unique_utils:,}")
    lines.append(f"    States Covered: {unique_states}")
    lines.append(f"    Analysis Years: {', '.join(str(int(y)) for y in years)}")
    lines.append("")
    
    # CUPI distribution
    cupi = df_s["CUPI"]
    top10_count = (cupi >= TOP_DECILE_THRESHOLD).sum()
    top10_pct = top10_count / len(cupi) * 100 if len(cupi) > 0 else 0
    
    lines.append(f"  CUPI Distribution:")
    lines.append(f"    Total Records: {len(cupi):,}")
    lines.append(f"    Min CUPI: {cupi.min():.4f}")
    lines.append(f"    Mean CUPI: {cupi.mean():.4f}")
    lines.append(f"    Median CUPI: {cupi.median():.4f}")
    lines.append(f"    Max CUPI: {cupi.max():.4f}")
    lines.append(f"    Top Decile Records (CUPI ≥ {TOP_DECILE_THRESHOLD}): {top10_count:,} ({top10_pct:.2f}%)")
    lines.append("")
    
    # Peak and Energy Impact Statistics
    lines.append(f"  Peak Power Impact:")
    peak_kw = df_s["peak_kw"]
    lines.append(f"    Min Peak: {format_power_kw(peak_kw.min(), 2)}")
    lines.append(f"    Mean Peak: {format_power_kw(peak_kw.mean(), 2)}")
    lines.append(f"    Median Peak: {format_power_kw(peak_kw.median(), 2)}")
    lines.append(f"    Max Peak: {format_power_kw(peak_kw.max(), 2)}")
    lines.append(f"    Total Peak: {format_power_kw(peak_kw.sum(), 2)}")
    lines.append("")
    
    lines.append(f"  Annual Energy Impact:")
    energy_kwh = df_s["annual_energy_kwh"]
    lines.append(f"    Min Energy: {format_energy_kwh(energy_kwh.min(), 2)}")
    lines.append(f"    Mean Energy: {format_energy_kwh(energy_kwh.mean(), 2)}")
    lines.append(f"    Median Energy: {format_energy_kwh(energy_kwh.median(), 2)}")
    lines.append(f"    Max Energy: {format_energy_kwh(energy_kwh.max(), 2)}")
    lines.append(f"    Total Energy: {format_energy_kwh(energy_kwh.sum(), 2)}")
    lines.append("")
    
    # Top Priority Substations (across all years/profiles)
    lines.append(f"  Top 20 Priority Substations (Lowest CUPI - All Years/Profiles):")
    
    # Get top priority by mean CUPI across all combinations
    top_priority = (
        df_s.groupby(["SERVICE", "Voronoi_ID"])
        .agg({
            "CUPI": ["mean", "min", "max", "count"],
            "peak_kw": "max",
            "annual_energy_kwh": "max",
        })
        .reset_index()
    )
    top_priority.columns = ["SERVICE", "Voronoi_ID", "CUPI_mean", "CUPI_min", "CUPI_max", "combinations", "peak_kw_max", "energy_kwh_max"]
    top_priority = top_priority.sort_values("CUPI_mean").head(20)
    
    for rank, (idx, row) in enumerate(top_priority.iterrows(), start=1):
        service_name = safe_get_name(df_s, row["SERVICE"])
        lines.append(
            f"    {rank:2d}. SERVICE={row['SERVICE']} ({service_name}), "
            f"Voronoi_ID={row['Voronoi_ID']}: "
            f"CUPI_mean={row['CUPI_mean']:.4f} "
            f"(min={row['CUPI_min']:.4f}, max={row['CUPI_max']:.4f}), "
            f"peak={format_power_kw(row['peak_kw_max'], 1)}, "
            f"energy={format_energy_kwh(row['energy_kwh_max'], 0)}"
        )
    lines.append("")
    
    # Robustness Analysis (merge with robustness data)
    if not df_robust.empty:
        # Merge with cupi to get scenario context
        df_robust_scenario = df_robust.copy()
        # Filter robustness data that corresponds to this scenario's substations
        subs_in_scenario = set(df_s[["SERVICE", "Voronoi_ID"]].drop_duplicates().apply(tuple, axis=1))
        robust_scenario_subs = df_robust_scenario[
            df_robust_scenario.apply(lambda r: (r["SERVICE"], r["Voronoi_ID"]) in subs_in_scenario, axis=1)
        ]
        
        if not robust_scenario_subs.empty:
            lines.append(f"  Robustness Analysis (across all scenarios/profiles):")
            all_priority = robust_scenario_subs["is_priority_top10_all"].sum()
            robust_80 = robust_scenario_subs["is_priority_top10_80pct"].sum()
            lines.append(f"    Strict Priority (top decile in ALL combinations): {int(all_priority):,}")
            lines.append(f"    Robust Priority (top decile in ≥80% combinations): {int(robust_80):,}")
            lines.append(f"    Mean Robust Score: {robust_scenario_subs['robust_score'].mean():.4f}")
            lines.append("")
            
            # Top robust substations
            top_robust = robust_scenario_subs.nlargest(10, "robust_score")[
                ["SERVICE", "Voronoi_ID", "robust_score", "robust_hits", "robust_total", "year"]
            ]
            lines.append(f"    Top 10 Robust Substations (Highest Robust Score):")
            for idx, row in top_robust.iterrows():
                service_name = safe_get_name(df_s, row["SERVICE"])
                lines.append(
                    f"      SERVICE={row['SERVICE']} ({service_name}), "
                    f"Voronoi_ID={row['Voronoi_ID']}, Year={int(row['year'])}, "
                    f"robust_score={row['robust_score']:.4f} "
                    f"({int(row['robust_hits'])}/{int(row['robust_total'])} combinations)"
                )
            lines.append("")
    
    # Charging Profile Breakdown
    if "charging_profile" in df_s.columns:
        lines.append(f"  CUPI Distribution by Charging Profile:")
        profile_stats = df_s.groupby("charging_profile")["CUPI"].agg(["mean", "min", "max", "count"])
        for profile, row in profile_stats.iterrows():
            top10_pct_profile = (df_s[df_s["charging_profile"] == profile]["CUPI"] >= TOP_DECILE_THRESHOLD).sum() / row["count"] * 100
            lines.append(
                f"    {profile}: mean={row['mean']:.4f}, "
                f"min={row['min']:.4f}, max={row['max']:.4f}, "
                f"records={int(row['count']):,}, "
                f"top10%={top10_pct_profile:.2f}%"
            )
        lines.append("")
    
    return lines


# ---------------------------------------------------------------------------
# Section 2: Deferral Potential Analysis (holistic, across profiles)
# ---------------------------------------------------------------------------

def generate_deferral_section(
    df_deferral: pd.DataFrame,
    df_cupi: pd.DataFrame,
    scenario: str,
) -> List[str]:
    """Generate Section 2: Deferral Potential Analysis for a scenario."""
    lines: List[str] = []
    
    df_def_s = df_deferral[df_deferral["scenario"] == scenario].copy()
    if df_def_s.empty:
        lines.append(f"  No deferral data available for {scenario}.")
        return lines
    
    # Overall deferral statistics
    lines.append(f"  Overall Deferral Statistics:")
    lines.append(f"    Total Deferral Records: {len(df_def_s):,}")
    
    unique_subs = df_def_s[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
    lines.append(f"    Unique Substations: {unique_subs:,}")
    lines.append("")
    
    # By managed profile
    lines.append(f"  Deferral Potential by Managed Charging Profile:")
    
    for profile in ["smart_25", "smart_50", "smart_75", "smart_100"]:
        df_profile = df_def_s[df_def_s["managed_profile"] == profile]
        if df_profile.empty:
            continue
        
        lines.append(f"    {profile} ({profile.split('_')[1]}% managed charging):")
        lines.append(f"      Records: {len(df_profile):,}")
        lines.append(f"      Mean Deferral %: {format_ratio_as_percent(df_profile['deferral_pct'].mean(), 2)}")
        lines.append(f"      Median Deferral %: {format_ratio_as_percent(df_profile['deferral_pct'].median(), 2)}")
        lines.append(f"      Max Deferral %: {format_ratio_as_percent(df_profile['deferral_pct'].max(), 2)}")
        lines.append(f"      Total Deferred Peak: {format_power_kw(df_profile['D_deferral_kw'].sum(), 1)}")
        lines.append(f"      Mean Deferred Peak: {format_power_kw(df_profile['D_deferral_kw'].mean(), 1)}")
        lines.append("")
    
    # Top deferral opportunities
    lines.append(f"  Top 15 Substations by Deferral Potential (All Profiles):")
    top_deferral = df_def_s.nlargest(15, "deferral_pct")[
        ["SERVICE", "Voronoi_ID", "managed_profile", "year", "peak_kw_regular", 
         "peak_kw_managed", "D_deferral_kw", "deferral_pct"]
    ]
    
    for rank, (idx, row) in enumerate(top_deferral.iterrows(), start=1):
        service_name = safe_get_name(df_cupi, row["SERVICE"]) if not df_cupi.empty else str(row["SERVICE"])
        lines.append(
            f"    {rank:2d}. SERVICE={row['SERVICE']} ({service_name}), "
            f"Voronoi_ID={row['Voronoi_ID']}, {row['managed_profile']}, Year={int(row['year'])}: "
            f"deferral={format_ratio_as_percent(row['deferral_pct'], 2)}, "
            f"reduction={format_power_kw(row['D_deferral_kw'], 1)} "
            f"({format_power_kw(row['peak_kw_regular'], 1)} → {format_power_kw(row['peak_kw_managed'], 1)})"
        )
    lines.append("")
    
    # Yearly trends
    if "year" in df_def_s.columns:
        lines.append(f"  Deferral Trends by Year:")
        yearly_stats = df_def_s.groupby("year")["deferral_pct"].agg(["mean", "count"])
        for year, row in yearly_stats.iterrows():
            lines.append(
                f"    Year {int(year)}: mean deferral={format_ratio_as_percent(row['mean'], 2)}, "
                f"records={int(row['count']):,}"
            )
        lines.append("")
    
    return lines


# ---------------------------------------------------------------------------
# Section 2b: Per-Charging-Profile Cases
# ---------------------------------------------------------------------------

def generate_profile_cases_section(
    df_cupi: pd.DataFrame,
    scenario: str,
) -> List[str]:
    """
    Per-charging-profile analysis for a given scenario.

    For each charging_profile in the scenario, report:
      - Basic counts (records, substations, states, years)
      - CUPI distribution
      - Peak and energy impact
      - Top 10 states by total peak impact (within that profile only)
      - Top 10 utilities by total peak impact (within that profile only)
    """
    lines: List[str] = []

    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty or "charging_profile" not in df_s.columns:
        lines.append("  No per-profile data available for this scenario.")
        return lines

    # Preferred profile ordering for readability
    preferred_order = ["regular", "smart_25", "smart_50", "smart_75", "smart_100"]
    available_profiles = list(df_s["charging_profile"].dropna().unique())
    # Preserve preferred order where present, then append any extras
    ordered_profiles = [p for p in preferred_order if p in available_profiles] + [
        p for p in available_profiles if p not in preferred_order
    ]

    profile_labels = {
        "regular": "regular (unmanaged baseline)",
        "smart_25": "smart_25 (≈25% managed charging)",
        "smart_50": "smart_50 (≈50% managed charging)",
        "smart_75": "smart_75 (≈75% managed charging)",
        "smart_100": "smart_100 (≈100% managed charging)",
    }

    for profile in ordered_profiles:
        df_p = df_s[df_s["charging_profile"] == profile].copy()
        if df_p.empty:
            continue

        label = profile_labels.get(profile, profile)
        lines.append(f"  Charging Profile: {label}")

        # Basic counts
        n_records = len(df_p)
        n_subs = df_p[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
        n_utils = df_p["SERVICE"].nunique()
        n_states = df_p["STATE"].nunique() if "STATE" in df_p.columns else "N/A"
        years = sorted(df_p["year"].dropna().unique().tolist())

        lines.append(f"    Records: {n_records:,}")
        lines.append(f"    Unique Substations: {n_subs:,}")
        lines.append(f"    Unique Utilities: {n_utils:,}")
        lines.append(f"    States Covered: {n_states}")
        if years:
            lines.append(f"    Analysis Years: {', '.join(str(int(y)) for y in years)}")
        lines.append("")

        # CUPI distribution within this profile
        cupi = df_p["CUPI"]
        top10_count = (cupi >= TOP_DECILE_THRESHOLD).sum()
        top10_pct = top10_count / len(cupi) * 100 if len(cupi) > 0 else 0.0
        lines.append("    CUPI Distribution (within profile):")
        lines.append(f"      Min CUPI: {cupi.min():.4f}")
        lines.append(f"      Mean CUPI: {cupi.mean():.4f}")
        lines.append(f"      Median CUPI: {cupi.median():.4f}")
        lines.append(f"      Max CUPI: {cupi.max():.4f}")
        lines.append(f"      Top Decile Records (CUPI ≥ {TOP_DECILE_THRESHOLD}): {top10_count:,} ({top10_pct:.2f}%)")
        lines.append("")

        # Peak and energy impact for this profile
        peak_kw = df_p["peak_kw"]
        energy_kwh = df_p["annual_energy_kwh"]
        lines.append("    Peak Power Impact (this profile only):")
        lines.append(f"      Min Peak: {format_power_kw(peak_kw.min(), 2)}")
        lines.append(f"      Mean Peak: {format_power_kw(peak_kw.mean(), 2)}")
        lines.append(f"      Median Peak: {format_power_kw(peak_kw.median(), 2)}")
        lines.append(f"      Max Peak: {format_power_kw(peak_kw.max(), 2)}")
        lines.append(f"      Total Peak: {format_power_kw(peak_kw.sum(), 2)}")
        lines.append("")

        lines.append("    Annual Energy Impact (this profile only):")
        lines.append(f"      Min Energy: {format_energy_kwh(energy_kwh.min(), 2)}")
        lines.append(f"      Mean Energy: {format_energy_kwh(energy_kwh.mean(), 2)}")
        lines.append(f"      Median Energy: {format_energy_kwh(energy_kwh.median(), 2)}")
        lines.append(f"      Max Energy: {format_energy_kwh(energy_kwh.max(), 2)}")
        lines.append(f"      Total Energy: {format_energy_kwh(energy_kwh.sum(), 2)}")
        lines.append("")

        # Top 10 states by total peak impact (within this profile)
        if "STATE" in df_p.columns:
            state_stats = (
                df_p.groupby("STATE")
                .agg(
                    substations=("Voronoi_ID", "nunique"),
                    utilities=("SERVICE", "nunique"),
                    peak_total_kw=("peak_kw", "sum"),
                )
                .reset_index()
            )
            state_stats = state_stats.sort_values("peak_total_kw", ascending=False)
            lines.append("    Top 10 States by Total Peak Impact (this profile):")
            for _, row in state_stats.head(10).iterrows():
                lines.append(
                    f"      {row['STATE']}: {int(row['substations']):,} substations, "
                    f"{int(row['utilities']):,} utilities, "
                    f"total peak={format_power_kw(row['peak_total_kw'], 1)}"
                )
            lines.append("")

        # Top 10 utilities by total peak impact (within this profile)
        util_stats = (
            df_p.groupby("SERVICE")
            .agg(
                substations=("Voronoi_ID", "nunique"),
                peak_total_kw=("peak_kw", "sum"),
            )
            .reset_index()
        )
        util_stats = util_stats.sort_values("peak_total_kw", ascending=False)
        lines.append("    Top 10 Utilities by Total Peak Impact (this profile):")
        for _, row in util_stats.head(10).iterrows():
            service_name = safe_get_name(df_p, row["SERVICE"])
            lines.append(
                f"      SERVICE={row['SERVICE']} ({service_name}): "
                f"{int(row['substations']):,} substations, "
                f"total peak={format_power_kw(row['peak_total_kw'], 1)}"
            )
        lines.append("")

    return lines


# ---------------------------------------------------------------------------
# Section 3: Regional Differences (priority prevalence)
# ---------------------------------------------------------------------------

def generate_regional_breakdown_section(
    df_cupi: pd.DataFrame,
    df_deferral: pd.DataFrame,
    df_robust: pd.DataFrame,
    scenario: str,
) -> List[str]:
    """Generate Section 3: Regional/State/Utility Breakdown for a scenario."""
    lines: List[str] = []
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        lines.append(f"  No data available for {scenario}.")
        return lines
    
    # State-level priority patterns (based on CUPI, not summed peaks)
    if "STATE" in df_s.columns:
        lines.append(f"  State-Level Priority Patterns:")

        records_state: List[Dict[str, Any]] = []
        for state, g in df_s.groupby("STATE"):
            total_rows = len(g)
            top10_rows = int((g["CUPI"] >= TOP_DECILE_THRESHOLD).sum())
            unique_subs = int(g[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0])
            ratio = top10_rows / float(total_rows) if total_rows > 0 else 0.0
            records_state.append(
                {
                    "STATE": state,
                    "substations": unique_subs,
                    "rows_total": total_rows,
                    "rows_top10": top10_rows,
                    "top10_ratio": ratio,
                }
            )

        if records_state:
            df_state = pd.DataFrame.from_records(records_state)
            # Top states by fraction of high-priority records
            df_state = df_state.sort_values("top10_ratio", ascending=False)
            lines.append("    Top 10 States by Fraction of Top-Decile Records:")
            for _, row in df_state.head(10).iterrows():
                lines.append(
                    f"      {row['STATE']}: "
                    f"{int(row['substations']):,} substations, "
                    f"top-decile records={int(row['rows_top10']):,} / {int(row['rows_total']):,} "
                    f"({format_ratio_as_percent(row['top10_ratio'], 1)})"
                )
            lines.append("")

            # States with the largest count of high-priority substations (CUPI < 0.1)
            state_priority = (
                df_s[df_s["CUPI"] < 0.1]
                .groupby("STATE")["Voronoi_ID"]
                .nunique()
                .sort_values(ascending=False)
            )
            lines.append("    States with Most High-Priority Substations (CUPI < 0.1):")
            for state, count in state_priority.head(15).items():
                lines.append(f"      {state}: {count:,} high-priority substations")
            lines.append("")

    # Utility-level priority patterns
    lines.append(f"  Utility-Level Priority Patterns:")

    records_util: List[Dict[str, Any]] = []
    for service, g in df_s.groupby("SERVICE"):
        total_rows = len(g)
        top10_rows = int((g["CUPI"] >= TOP_DECILE_THRESHOLD).sum())
        unique_subs = int(g[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0])
        ratio = top10_rows / float(total_rows) if total_rows > 0 else 0.0
        records_util.append(
            {
                "SERVICE": service,
                "substations": unique_subs,
                "rows_total": total_rows,
                "rows_top10": top10_rows,
                "top10_ratio": ratio,
            }
        )

    if records_util:
        df_util = pd.DataFrame.from_records(records_util)
        # Top utilities by fraction of high-priority records
        df_util = df_util.sort_values("top10_ratio", ascending=False)
        lines.append("    Top 15 Utilities by Fraction of Top-Decile Records:")
        for _, row in df_util.head(15).iterrows():
            service_name = safe_get_name(df_s, row["SERVICE"])
            lines.append(
                f"      SERVICE={row['SERVICE']} ({service_name}): "
                f"{int(row['substations']):,} substations, "
                f"top-decile records={int(row['rows_top10']):,} / {int(row['rows_total']):,} "
                f"({format_ratio_as_percent(row['top10_ratio'], 1)})"
            )
        lines.append("")
    
    # Utility-level deferral analysis
    df_def_s = df_deferral[df_deferral["scenario"] == scenario].copy()
    if not df_def_s.empty:
        lines.append(f"  Utility-Level Deferral Potential (Top 10 by Total Deferral):")
        util_deferral = df_def_s.groupby("SERVICE").agg({
            "D_deferral_kw": "sum",
            "deferral_pct": "mean",
            "Voronoi_ID": "nunique",
        }).reset_index()
        util_deferral.columns = ["SERVICE", "total_deferral_kw", "mean_deferral_pct", "substations"]
        util_deferral = util_deferral.sort_values("total_deferral_kw", ascending=False)
        
        for idx, row in util_deferral.head(10).iterrows():
            service_name = safe_get_name(df_s, row["SERVICE"])
            lines.append(
                f"      SERVICE={row['SERVICE']} ({service_name}): "
                f"{int(row['substations']):,} substations, "
                f"total deferral={format_power_kw(row['total_deferral_kw'], 1)}, "
                f"mean deferral %={format_ratio_as_percent(row['mean_deferral_pct'], 2)}"
            )
        lines.append("")
    
    # Year-over-year trends by utility
    if "year" in df_s.columns:
        lines.append(f"  Year-over-Year Growth (Top 10 Utilities by Peak Growth):")
        
        # Calculate growth from first to last year
        # Use "regular" charging profile to avoid double-counting (multiple profiles per substation)
        # If regular not available, use max across profiles per substation-year
        years = sorted(df_s["year"].dropna().unique())
        if len(years) >= 2:
            first_year = int(years[0])
            last_year = int(years[-1])
            
            # For each utility-year, get max peak per substation (across profiles), then sum
            # This avoids double-counting when same substation appears with multiple profiles
            util_first_data = df_s[df_s["year"] == first_year]
            util_last_data = df_s[df_s["year"] == last_year]
            
            # Get max peak per substation-year, then sum by utility
            util_first = (
                util_first_data.groupby(["SERVICE", "Voronoi_ID"])["peak_kw"].max()
                .groupby("SERVICE").sum()
            )
            util_last = (
                util_last_data.groupby(["SERVICE", "Voronoi_ID"])["peak_kw"].max()
                .groupby("SERVICE").sum()
            )
            
            util_growth = pd.DataFrame({
                "first_year": util_first,
                "last_year": util_last,
            }).fillna(0)
            util_growth["growth_kw"] = util_growth["last_year"] - util_growth["first_year"]
            util_growth["growth_pct"] = (
                util_growth["growth_kw"] / util_growth["first_year"].replace(0, pd.NA)
            ) * 100
            util_growth = util_growth.sort_values("growth_kw", ascending=False)
            
            for service, row in util_growth.head(10).iterrows():
                service_name = safe_get_name(df_s, service)
                # Handle case where baseline is zero: report "N/A" for percentage growth
                growth_pct_str = "N/A" if pd.isna(row["growth_pct"]) else format_percent_value(row["growth_pct"], 1)
                lines.append(
                    f"      SERVICE={service} ({service_name}): "
                    f"{format_power_kw(row['first_year'], 1)} ({first_year}) → "
                    f"{format_power_kw(row['last_year'], 1)} ({last_year}), "
                    f"growth={format_power_kw(row['growth_kw'], 1)} "
                    f"({growth_pct_str})"
                )
            lines.append("")
    
    return lines


# ---------------------------------------------------------------------------
# Graph generation functions
# ---------------------------------------------------------------------------

def save_graph_multiple_formats(
    fig: Any,
    base_filename: str,
    output_dir: Path,
    dpi: int = 200,
) -> List[str]:
    """
    Save a matplotlib figure in PNG format only.
    
    Handles Windows long path limitations by using absolute paths and error handling.
    
    Args:
        fig: matplotlib figure object
        base_filename: Base filename without extension (e.g., "graph1_histogram_S100")
        output_dir: Directory to save files
        dpi: Resolution for PNG (default 200)
    
    Returns:
        List of created filenames
    """
    import sys
    import os
    
    created_files = []
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    def _save_figure(path: Path, format_str: str, **kwargs):
        """Save figure with proper path handling for Windows long paths."""
        try:
            # Use absolute path to avoid relative path issues
            abs_path = path.resolve()
            # Ensure parent directory exists
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            # Save using string path (matplotlib works better with strings)
            fig.savefig(str(abs_path), format=format_str, **kwargs)
        except OSError as e:
            # Windows error 22 is "Invalid argument" often due to path length
            if sys.platform == 'win32' and e.errno == 22:
                # Try with extended path prefix
                abs_path_str = str(abs_path.resolve())
                if len(abs_path_str) > 260 and not abs_path_str.startswith('\\\\?\\'):
                    extended_path = '\\\\?\\' + os.path.normpath(abs_path_str)
                    try:
                        fig.savefig(extended_path, format=format_str, **kwargs)
                        return
                    except Exception:
                        pass
                # If extended path doesn't work, raise original error
            raise
    
    def _shorten_filename(filename: str) -> str:
        """Shorten filename by replacing long words with abbreviations."""
        replacements = {
            'cupi_vs_absolute_load': 'cupi_vs_load',
            'temporal_stress_evolution': 'temp_stress',
            'rank_rigidity_scatter': 'rank_rigid',
            'smart_charging_effectiveness': 'smart_charge',
            'geographic_distribution': 'geo_dist',
            'diminishing_returns': 'diminish',
            'utility_vulnerability': 'util_vuln',
            'no_regrets_investment': 'no_regrets',
            'long_tail_impact': 'long_tail',
            'smart_charging_cliff': 'smart_cliff',
            'grid_inequality': 'grid_ineq',
        }
        short_name = filename
        for long, short in replacements.items():
            short_name = short_name.replace(long, short)
        # If still too long, truncate
        if len(short_name) > 50:
            short_name = short_name[:50]
        return short_name
    
    # Save PNG only
    png_path = output_dir / f"{base_filename}.png"
    try:
        _save_figure(png_path, 'png', dpi=dpi, bbox_inches='tight')
        created_files.append(png_path.name)
    except OSError as e:
        if e.errno == 22:
            # Path too long - use shorter filename
            short_name = _shorten_filename(base_filename)
            png_path_short = output_dir / f"{short_name}.png"
            try:
                _save_figure(png_path_short, 'png', dpi=dpi, bbox_inches='tight')
                created_files.append(png_path_short.name)
            except Exception:
                raise OSError(f"Failed to save PNG (path too long): {str(png_path)}")
        else:
            raise
    
    return created_files

def create_graph_1_massive_impact_histogram(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 1: Log-scale histogram of Peak Power Increase (MW) for all substations.
    
    Shows the "long tail" distribution demonstrating that while most substations
    see manageable increases, a critical subset faces massive theoretical loads.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        return None
    
    # Get unique substations and their max peak (across all profiles/years)
    substation_peaks = (
        df_s.groupby(["SERVICE", "Voronoi_ID"])["peak_kw"]
        .max()
        .reset_index()
    )
    # Convert to MW for readability
    substation_peaks["peak_mw"] = substation_peaks["peak_kw"] / 1000.0
    
    # Filter out zeros and negatives for log scale
    valid_peaks = substation_peaks[substation_peaks["peak_mw"] > 0]["peak_mw"]
    
    if len(valid_peaks) == 0:
        return None
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Create histogram with log scale on x-axis
    bins = np.logspace(
        np.log10(valid_peaks.min()),
        np.log10(valid_peaks.max()),
        50
    )
    counts, bins, patches = ax.hist(
        valid_peaks,
        bins=bins,
        edgecolor='black',
        alpha=0.7,
        color='steelblue'
    )
    
    # Color-code by magnitude (darker = higher load)
    try:
        cm = plt.colormaps['YlOrRd']
    except (AttributeError, KeyError):
        # Fallback for older matplotlib
        cm = plt.cm.get_cmap('YlOrRd')
    bin_centers = 0.5 * (bins[:-1] + bins[1:])
    col = bin_centers / bin_centers.max()
    for c, p in zip(col, patches):
        plt.setp(p, 'facecolor', cm(c))
    
    ax.set_xscale('log')
    ax.set_xlabel('Peak Power Increase (MW)', fontweight='bold', fontsize=12)
    ax.set_ylabel('Number of Substations', fontweight='bold', fontsize=12)
    ax.set_title(
        f'Distribution of Peak Power Increases by Substation\n'
        f'Scenario {scenario} - Log Scale',
        fontweight='bold',
        fontsize=14
    )
    
    # Apply PhD-level styling
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph1_massive_impact_histogram_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_1E_energy_throughput_distribution(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 1E: Distribution of Annual Energy Throughput Impact (Log Scale)

    Contracted slice (explicit):
      - scenario={S60|S80|S100} (looped by caller)
      - charging_profile="regular"
      - year=2050

    Metric:
      - annual_energy_kwh converted to GWh/year (annual_energy_gwh = annual_energy_kwh / 1e6)
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "SERVICE", "Voronoi_ID"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    df_s = df_cupi[
        (df_cupi["scenario"] == scenario)
        & (df_cupi["charging_profile"] == "regular")
        & (df_cupi["year"] == 2050)
    ].copy()
    if df_s.empty:
        return None

    # Ensure one value per substation in this fixed slice
    df_s = df_s.drop_duplicates(subset=["SERVICE", "Voronoi_ID"])
    df_s["annual_energy_gwh"] = df_s["annual_energy_kwh"] / 1e6

    # Log scale requires strictly positive values
    valid = df_s.loc[df_s["annual_energy_gwh"] > 0, "annual_energy_gwh"].dropna()
    if len(valid) == 0:
        return None

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    bins = np.logspace(np.log10(valid.min()), np.log10(valid.max()), 50)
    _, bins, patches = ax.hist(
        valid,
        bins=bins,
        edgecolor="black",
        alpha=0.7,
        color="steelblue",
    )

    # Color-code by magnitude (darker = higher throughput)
    try:
        cm = plt.colormaps["YlOrRd"]
    except (AttributeError, KeyError):
        cm = plt.cm.get_cmap("YlOrRd")
    bin_centers = 0.5 * (bins[:-1] + bins[1:])
    col = bin_centers / bin_centers.max()
    for c, p in zip(col, patches):
        plt.setp(p, "facecolor", cm(c))

    ax.set_xscale("log")
    ax.set_xlabel("Annual EV Energy Throughput (GWh/year)", fontweight="bold", fontsize=12)
    ax.set_ylabel("Number of Substations", fontweight="bold", fontsize=12)
    ax.set_title(
        "Graph 1E: Distribution of Annual Energy Throughput Impact (Log Scale)\n"
        f"Scenario {scenario} – regular, 2050",
        fontweight="bold",
        fontsize=14,
    )
    set_axis_style(ax)

    plt.tight_layout()
    base_filename = f"graph1E_energy_throughput_distribution_{scenario}_regular_2050"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename

def create_graph_2_smart_charging_effectiveness(
    df_deferral: pd.DataFrame,
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> Optional[str]:
    """
    Graph 2: Dual-axis chart showing Average Peak Load (bars) and % Deferral (line)
    across charging profiles.

    Fix: place the legend at the FIGURE level (fig.legend), not inside the axes,
    so it will never overlap the x-axis label.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    df_def_s = df_deferral[df_deferral["scenario"] == scenario].copy()
    if df_def_s.empty:
        return None

    # Aggregate by managed profile
    profile_stats = (
        df_def_s.groupby("managed_profile")
        .agg(
            peak_kw_regular=("peak_kw_regular", "mean"),
            peak_kw_managed=("peak_kw_managed", "mean"),
            deferral_pct=("deferral_pct", "mean"),
            D_deferral_kw=("D_deferral_kw", "mean"),
        )
        .reset_index()
    )

    # Regular baseline from CUPI (preferred)
    df_cupi_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    regular_baseline = df_cupi_s.loc[
        df_cupi_s["charging_profile"] == "regular", "peak_kw"
    ].mean()

    # Fallback if needed
    if pd.isna(regular_baseline) or regular_baseline == 0:
        regular_baseline = df_def_s["peak_kw_regular"].mean()

    # Add "regular" baseline row
    regular_row = pd.DataFrame(
        {
            "managed_profile": ["regular"],
            "peak_kw_regular": [regular_baseline],
            "peak_kw_managed": [regular_baseline],
            "deferral_pct": [0.0],
            "D_deferral_kw": [0.0],
        }
    )
    profile_stats = pd.concat([regular_row, profile_stats], ignore_index=True)

    # Convert to MW
    profile_stats["peak_mw_managed"] = profile_stats["peak_kw_managed"] / 1000.0

    # Order profiles (X-axis) and keep consistent across scenarios:
    # regular ... smart_75 ... smart_100
    profile_order = ["regular", "smart_25", "smart_50", "smart_75", "smart_100"]
    profile_stats = (
        profile_stats.set_index("managed_profile")
        .reindex(profile_order)
        .reset_index()
        .rename(columns={"index": "managed_profile"})
    )

    # Figure
    fig, ax1 = plt.subplots(figsize=(8, 5.5))
    set_figure_white_background(fig)

    x = np.arange(len(profile_order))
    width = 0.6

    # Bars (left axis)
    peak_mw = profile_stats["peak_mw_managed"].values
    bars = ax1.bar(
        x,
        np.nan_to_num(peak_mw, nan=0.0),
        width,
        label="Average Peak Load (Managed)",
        color="steelblue",
        alpha=0.7,
        edgecolor="black",
    )
    # Hide bars for missing profiles (keep the x-axis slot)
    for i, val in enumerate(peak_mw):
        if pd.isna(val):
            bars[i].set_alpha(0.0)
            bars[i].set_edgecolor("none")

    # Move xlabel slightly UP (more space for legend below)
    ax1.set_xlabel("Charging Profile", fontweight="bold", fontsize=13, color="black", labelpad=10)
    ax1.set_ylabel("Average Peak Load (MW)", fontweight="bold", fontsize=13, color="black")

    ax1.set_xticks(x)
    x_labels = [p.replace("smart_", "SMART ").upper() if p != "regular" else "REGULAR" for p in profile_order]
    ax1.set_xticklabels(x_labels, rotation=0, fontsize=11, color="black")
    ax1.tick_params(axis="y", labelcolor="black", labelsize=11)
    ax1.tick_params(axis="x", labelcolor="black", labelsize=11)
    set_axis_style(ax1)
    # Consistent y-axis across scenarios for clarity
    if global_limits and "graph2_peak_mw_max" in global_limits:
        ax1.set_ylim(0, float(global_limits["graph2_peak_mw_max"]))

    # Line (right axis)
    ax2 = ax1.twinx()
    ax2.plot(
        x,
        profile_stats["deferral_pct"] * 100,
        color="darkred",
        marker="o",
        linewidth=2.5,
        markersize=8,
        label="Deferral Percentage",
    )
    ax2.set_ylabel("Deferral Percentage (%)", fontweight="bold", fontsize=13, color="black")
    ax2.tick_params(axis="y", labelcolor="black", labelsize=11)
    # Consistent y-axis across scenarios for clarity
    if global_limits and "graph2_deferral_pct_max" in global_limits:
        ax2.set_ylim(0, float(global_limits["graph2_deferral_pct_max"]))
    else:
        ax2.set_ylim(bottom=0)
    ax2.spines["top"].set_visible(False)

    ax1.set_title(
        "Smart Charging Effectiveness: Peak Load Reduction vs. Deferral Potential\n"
        f"Scenario {scenario}",
        fontweight="bold",
        fontsize=15,
        color="black",
    )

    # --- Legend FIX: use figure-level legend below everything ---
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()

    # Reserve bottom margin for legend (prevents overlap + prevents clipping)
    fig.subplots_adjust(bottom=0.28)

    fig.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.02),   # figure coords: 0.02 above bottom edge
        ncol=2,
        fontsize=11,
        frameon=True,
    )

    base_filename = f"graph2_smart_charging_effectiveness_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_2E_energy_invariance(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    year: int = 2050,
) -> Optional[str]:
    """
    Graph 2E: Smart Charging Effect on Annual Energy (Should Be ~Invariant)

    Contracted slice (explicit):
      - scenario={S60|S80|S100} (looped by caller)
      - year=2050
      - profiles: regular, smart_25, smart_50, smart_80, smart_95

    Method:
      - Compute mean annual_energy_gwh per profile (annual_energy_kwh/1e6)
      - Compute per-substation %ΔE vs regular using an inner join on (SERVICE, Voronoi_ID, year)
      - Aggregate mean %ΔE with 10th–90th percentile band
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "SERVICE", "Voronoi_ID"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    profile_order = ["regular", "smart_25", "smart_50", "smart_80", "smart_95"]

    df_s = df_cupi[(df_cupi["scenario"] == scenario) & (df_cupi["year"] == year)].copy()
    if df_s.empty:
        return None

    df_regular = (
        df_s[df_s["charging_profile"] == "regular"][["SERVICE", "Voronoi_ID", "annual_energy_kwh"]]
        .drop_duplicates()
        .copy()
    )
    if df_regular.empty:
        return None
    df_regular["annual_energy_gwh_regular"] = df_regular["annual_energy_kwh"] / 1e6

    rows: List[Dict[str, Any]] = []
    for prof in profile_order:
        df_p = (
            df_s[df_s["charging_profile"] == prof][["SERVICE", "Voronoi_ID", "annual_energy_kwh"]]
            .drop_duplicates()
            .copy()
        )
        if df_p.empty:
            rows.append(
                {
                    "charging_profile": prof,
                    "mean_energy_gwh": np.nan,
                    "mean_pct_delta": np.nan,
                    "p10_pct_delta": np.nan,
                    "p90_pct_delta": np.nan,
                    "n_substations": 0,
                }
            )
            continue

        df_p["annual_energy_gwh_managed"] = df_p["annual_energy_kwh"] / 1e6
        merged = df_p.merge(
            df_regular[["SERVICE", "Voronoi_ID", "annual_energy_gwh_regular"]],
            on=["SERVICE", "Voronoi_ID"],
            how="inner",
        )
        if merged.empty:
            rows.append(
                {
                    "charging_profile": prof,
                    "mean_energy_gwh": np.nan,
                    "mean_pct_delta": np.nan,
                    "p10_pct_delta": np.nan,
                    "p90_pct_delta": np.nan,
                    "n_substations": 0,
                }
            )
            continue

        denom = merged["annual_energy_gwh_regular"].replace(0, np.nan)
        pct_delta = (merged["annual_energy_gwh_managed"] - merged["annual_energy_gwh_regular"]) / denom * 100.0
        pct_delta = pct_delta.replace([np.inf, -np.inf], np.nan).dropna()

        rows.append(
            {
                "charging_profile": prof,
                "mean_energy_gwh": float(merged["annual_energy_gwh_managed"].mean()),
                "mean_pct_delta": float(pct_delta.mean()) if len(pct_delta) else np.nan,
                "p10_pct_delta": float(pct_delta.quantile(0.10)) if len(pct_delta) else np.nan,
                "p90_pct_delta": float(pct_delta.quantile(0.90)) if len(pct_delta) else np.nan,
                "n_substations": int(len(merged)),
            }
        )

    stats = pd.DataFrame(rows)
    if stats.empty:
        return None

    fig, ax1 = plt.subplots(figsize=(8, 5.5))
    set_figure_white_background(fig)

    x = np.arange(len(profile_order))
    width = 0.6
    ax1.bar(
        x,
        stats["mean_energy_gwh"].values,
        width,
        label="Mean Annual Energy (GWh/year)",
        color="steelblue",
        alpha=0.7,
        edgecolor="black",
    )
    ax1.set_xlabel("Charging Profile", fontweight="bold", fontsize=13, color="black", labelpad=10)
    ax1.set_ylabel("Mean Annual EV Energy Throughput (GWh/year)", fontweight="bold", fontsize=13, color="black")

    x_labels = [p.replace("smart_", "SMART ").upper() if p != "regular" else "REGULAR" for p in profile_order]
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_labels, rotation=0, fontsize=11, color="black")
    ax1.tick_params(axis="y", labelcolor="black", labelsize=11)
    ax1.tick_params(axis="x", labelcolor="black", labelsize=11)
    set_axis_style(ax1)

    ax2 = ax1.twinx()
    ax2.plot(
        x,
        stats["mean_pct_delta"].values,
        color="darkred",
        marker="o",
        linewidth=2.5,
        markersize=8,
        label="Mean ΔE vs Regular (%)",
    )
    ax2.fill_between(
        x,
        stats["p10_pct_delta"].values,
        stats["p90_pct_delta"].values,
        color="salmon",
        alpha=0.25,
        label="10th–90th %ile ΔE",
    )
    ax2.axhline(0.0, color="black", linewidth=1.0, alpha=0.6)
    ax2.set_ylabel("Mean ΔE vs Regular (%)", fontweight="bold", fontsize=13, color="black")
    ax2.tick_params(axis="y", labelcolor="black", labelsize=11)
    ax2.spines["top"].set_visible(False)

    ax1.set_title(
        "Graph 2E: Smart Charging Effect on Annual Energy (Should Be ~Invariant)\n"
        f"Scenario {scenario}; year={year}",
        fontweight="bold",
        fontsize=15,
        color="black",
    )

    # Figure-level legend (prevents overlap with x-axis label)
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    fig.subplots_adjust(bottom=0.28)
    fig.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.02),
        ncol=2,
        fontsize=11,
        frameon=True,
    )

    base_filename = f"graph2E_energy_invariance_{scenario}_{year}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_3_rank_rigidity_scatter(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> Optional[str]:
    """
    Graph 3: Scatter plot comparing Rank/Load in Regular vs Smart 100.
    
    Illustrates "Rank Rigidity": if points cluster along diagonal, it proves
    that location is destiny - worst-off substations remain worst-off.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        return None
    
    # Get regular and smart_100 data
    df_regular = df_s[df_s["charging_profile"] == "regular"].copy()
    df_smart100 = df_s[df_s["charging_profile"] == "smart_100"].copy()
    
    if df_regular.empty or df_smart100.empty:
        return None
    
    # Merge on same key (year, SERVICE, Voronoi_ID)
    merged = df_regular.merge(
        df_smart100,
        on=["year", "SERVICE", "Voronoi_ID"],
        suffixes=("_regular", "_smart100"),
        how="inner"
    )
    
    if merged.empty:
        return None
    
    # Use peak_kw for comparison (convert to MW)
    x_data_full = merged["peak_kw_regular"] / 1000.0
    y_data_full = merged["peak_kw_smart100"] / 1000.0
    
    # Filter to focus range if global limit provided
    if global_limits and 'graph4_x_max' in global_limits:
        x_max = global_limits['graph4_x_max']
        mask = (x_data_full <= x_max) & (y_data_full <= x_max)
        x_data = x_data_full[mask]
        y_data = y_data_full[mask]
    else:
        # Fallback: use 99th percentile for this scenario
        x_max = max(x_data_full.quantile(0.99), y_data_full.quantile(0.99))
        mask = (x_data_full <= x_max) & (y_data_full <= x_max)
        x_data = x_data_full[mask]
        y_data = y_data_full[mask]
    
    if len(x_data) == 0:
        # If filtering removed everything, use original data
        x_data = x_data_full
        y_data = y_data_full
        x_max = max(x_data.max(), y_data.max())
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Create scatter plot with density shading
    scatter = ax.scatter(
        x_data,
        y_data,
        alpha=0.5,
        s=10,
        c='steelblue',
        edgecolors='none'
    )
    
    # Add diagonal line (y = x) for reference
    max_val = max(x_data.max(), y_data.max())
    min_val = 0  # Always start at 0
    ax.plot(
        [min_val, x_max],
        [min_val, x_max],
        'r--',
        linewidth=2,
        label='Perfect Correlation (y = x)',
        alpha=0.8
    )
    
    # Set consistent axes
    ax.set_xlim(0, x_max)
    ax.set_ylim(0, x_max)
    
    ax.set_xlabel('Peak Load - Regular Charging (MW)', fontweight='bold', fontsize=12)
    ax.set_ylabel('Peak Load - Smart 100% Charging (MW)', fontweight='bold', fontsize=12)
    ax.set_title(
        f'Rank Rigidity: Regular vs. Smart 100% Charging\n'
        f'Scenario {scenario} - "Location is Destiny" Test (Showing up to {x_max:.1f} MW)',
        fontweight='bold',
        fontsize=14
    )
    
    # Calculate correlation coefficient
    correlation = np.corrcoef(x_data, y_data)[0, 1]
    
    # Create proper legend
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker='o', color='w', markerfacecolor='steelblue', 
               markersize=8, alpha=0.5, label=f'Substations (r={correlation:.3f}, n={len(x_data):,})'),
        Line2D([0], [0], color='red', linestyle='--', linewidth=2, 
               label='Perfect Correlation (y = x)')
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=10, frameon=True)
    
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph3_rank_rigidity_scatter_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_4_cupi_vs_absolute_load(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> Optional[str]:
    """
    Graph 4: Scatter plot of CUPI vs. Absolute Peak Load (MW), color-coded by utility size.
    
    Validates methodology: shows that small utilities with modest loads can have
    high CUPI (critical), while large utilities with high loads can have low CUPI.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        return None
    
    # Sample for performance (or use all data if manageable)
    if len(df_s) > 50000:
        df_plot = df_s.sample(n=50000, random_state=42)
    else:
        df_plot = df_s.copy()
    
    # Calculate utility size (number of substations per utility)
    utility_sizes = df_s.groupby("SERVICE")["Voronoi_ID"].nunique()
    df_plot["utility_size"] = df_plot["SERVICE"].map(utility_sizes)
    
    # Convert peak to MW
    df_plot["peak_mw"] = df_plot["peak_kw"] / 1000.0
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Filter to focus on meaningful range (exclude extreme outliers)
    if global_limits and 'graph4_x_max' in global_limits:
        x_max = global_limits['graph4_x_max']
        df_plot_filtered = df_plot[df_plot["peak_mw"] <= x_max]
    else:
        # Fallback: use 99th percentile for this scenario
        x_max = df_plot["peak_mw"].quantile(0.99)
        df_plot_filtered = df_plot[df_plot["peak_mw"] <= x_max]
    
    # Create scatter with color-coding by utility size
    scatter = ax.scatter(
        df_plot_filtered["peak_mw"],
        df_plot_filtered["CUPI"],
        c=df_plot_filtered["utility_size"],
        cmap='viridis',
        alpha=0.6,
        s=20,
        edgecolors='black',
        linewidths=0.1
    )
    
    # Add colorbar
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label('Utility Size (Number of Substations)', fontweight='bold', fontsize=11)
    cbar.ax.tick_params(labelsize=9)
    
    # Set consistent axes
    ax.set_xlim(0, x_max)
    ax.set_ylim(0, 1.0)  # CUPI is always 0-1
    
    ax.set_xlabel('Absolute Peak Power Increase (MW)', fontweight='bold', fontsize=11)
    ax.set_ylabel('Composite Upgrade Priority Index (CUPI)', fontweight='bold', fontsize=11)
    ax.set_title(
        f'CUPI vs. Absolute Load: Validation of Utility-Normalized Ranking\n'
        f'Scenario {scenario} - Color = Utility Size (Showing up to {x_max:.1f} MW, 99th percentile)',
        fontweight='bold',
        fontsize=13
    )
    
    # Remove floating text - no annotation box
    
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph4_cupi_vs_absolute_load_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_4E_cupi_vs_energy(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 4E: CUPI vs Absolute Annual Energy Throughput

    Contracted slice (explicit):
      - scenario={S60|S80|S100} (looped by caller)
      - charging_profile="regular"
      - year=2050

    x-axis: annual_energy_gwh = annual_energy_kwh / 1e6
    y-axis: CUPI
    Color: utility size (same logic as Graph 4)
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "CUPI", "SERVICE", "Voronoi_ID"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        return None

    # Slice for plotting
    df_plot = df_s[
        (df_s["charging_profile"] == "regular")
        & (df_s["year"] == 2050)
    ].copy()
    if df_plot.empty:
        return None

    # Sample for performance
    if len(df_plot) > 50000:
        df_plot = df_plot.sample(n=50000, random_state=42)

    # Utility size (number of substations per utility) - same as Graph 4
    utility_sizes = df_s.groupby("SERVICE")["Voronoi_ID"].nunique()
    df_plot["utility_size"] = df_plot["SERVICE"].map(utility_sizes)

    # Convert energy to GWh/year
    df_plot["annual_energy_gwh"] = df_plot["annual_energy_kwh"] / 1e6

    # Focus on meaningful range (exclude extreme outliers)
    x_max = df_plot["annual_energy_gwh"].quantile(0.99)
    df_plot_filtered = df_plot[df_plot["annual_energy_gwh"] <= x_max]
    if df_plot_filtered.empty:
        df_plot_filtered = df_plot
        x_max = max(df_plot["annual_energy_gwh"].max(), 1.0)

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    scatter = ax.scatter(
        df_plot_filtered["annual_energy_gwh"],
        df_plot_filtered["CUPI"],
        c=df_plot_filtered["utility_size"],
        cmap="viridis",
        alpha=0.6,
        s=20,
        edgecolors="black",
        linewidths=0.1,
    )
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label("Utility Size (Number of Substations)", fontweight="bold", fontsize=11)
    cbar.ax.tick_params(labelsize=9)

    ax.set_xlim(0, x_max)
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("Absolute Annual EV Energy Throughput (GWh/year)", fontweight="bold", fontsize=11)
    ax.set_ylabel("Composite Upgrade Priority Index (CUPI)", fontweight="bold", fontsize=11)
    ax.set_title(
        "Graph 4E: CUPI vs Absolute Annual Energy Throughput\n"
        f"Scenario {scenario} – regular, 2050 (Showing up to {x_max:.2f} GWh/year, 99th percentile)",
        fontweight="bold",
        fontsize=13,
    )
    set_axis_style(ax)

    plt.tight_layout()
    base_filename = f"graph4E_cupi_vs_energy_{scenario}_regular_2050"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_5_temporal_stress_evolution(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> Optional[str]:
    """
    Graph 5: Ridge plot (Joy plot) showing distribution of substation load by year.
    
    Visualizes the pace of the crisis: distribution "shifting right" over time,
    showing that while the shape stays the same, the scale grows relentlessly.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty or "year" not in df_s.columns:
        return None
    
    # Use regular charging profile for consistency
    df_regular = df_s[df_s["charging_profile"] == "regular"].copy()
    if df_regular.empty:
        # Fallback to any profile
        df_regular = df_s.copy()
    
    # Convert to MW
    df_regular["peak_mw"] = df_regular["peak_kw"] / 1000.0
    
    years = sorted(df_regular["year"].dropna().unique())
    if len(years) < 2:
        return None
    
    # Use larger figsize to expand the graphs (removed title, so more space for plots)
    fig, axes = plt.subplots(len(years), 1, figsize=(6.5, 5.5))
    set_figure_white_background(fig)
    if len(years) == 1:
        axes = [axes]
    
    # Common x-axis range - use global limit if provided, otherwise 99th percentile
    x_min = 0  # Always start at 0 for clarity
    if global_limits and 'graph5_x_max' in global_limits:
        x_max = global_limits['graph5_x_max']
    else:
        # Fallback: use 99th percentile for this scenario
        x_max = df_regular["peak_mw"].quantile(0.99)
        x_max = max(x_max, 50.0)  # Ensure minimum reasonable value
    
    x_range = np.linspace(x_min, x_max, 200)  # More points for smoother KDE
    
    colors = plt.cm.viridis(np.linspace(0, 1, len(years)))
    
    # Calculate global max density to preserve relative area across years
    global_max_density = 0
    if SCIPY_AVAILABLE:
        for year in years:
            year_data = df_regular[df_regular["year"] == year]["peak_mw"]
            # Filter to focus range for KDE computation
            year_data_filtered = year_data[year_data <= x_max]
            if len(year_data_filtered) > 1:
                try:
                    kde = scipy_stats.gaussian_kde(year_data_filtered)
                    y_kde = kde(x_range)
                    global_max_density = max(global_max_density, y_kde.max())
                except Exception:
                    pass
    
    # If KDE failed or unavailable, we'll use local max scaling (fallback)
    use_global_scaling = (global_max_density > 0)

    for idx, year in enumerate(years):
        year_data = df_regular[df_regular["year"] == year]["peak_mw"]
        # Filter to focus range for KDE computation (but keep all for stats)
        year_data_filtered = year_data[year_data <= x_max]
        
        # Create KDE or histogram
        if SCIPY_AVAILABLE and len(year_data_filtered) > 1:
            try:
                kde = scipy_stats.gaussian_kde(year_data_filtered)
                y_kde = kde(x_range)
                
                if use_global_scaling:
                    # Normalize by global max to preserve relative area (physics-correct)
                    # Scale to fit within y-axis step of 1.0 (e.g. max height 0.9)
                    y_plot = y_kde * (0.9 / global_max_density)
                else:
                    # Fallback: normalize locally
                    y_plot = y_kde / y_kde.max()
                
                # Offset for ridge plot effect
                y_offset = idx * 1.0
                axes[idx].fill_between(
                    x_range,
                    y_offset,
                    y_offset + y_plot,
                    alpha=0.7,
                    color=colors[idx],
                    edgecolor='none',  # Remove black outline
                    linewidth=0
                )
                axes[idx].plot(
                    x_range,
                    y_offset + y_plot,
                    color=colors[idx],  # Use same color as fill, not black
                    linewidth=1.5
                )
            except Exception:
                # Fallback to histogram if KDE fails
                axes[idx].hist(
                    year_data_filtered,
                    bins=50,
                    alpha=0.7,
                    color=colors[idx],
                    edgecolor='none',  # Remove black outline
                    orientation='horizontal',
                    density=True,
                    range=(x_min, x_max)
                )
        else:
            # Use histogram if scipy not available or insufficient data
            axes[idx].hist(
                year_data_filtered,
                bins=50,
                alpha=0.7,
                color=colors[idx],
                edgecolor='none',  # Remove black outline
                orientation='horizontal',
                density=True,
                range=(x_min, x_max)
            )
        
        # Add vertical dashed lines at 100 MW steps
        for mw_step in range(100, int(x_max) + 100, 100):
            if mw_step <= x_max:
                axes[idx].axvline(
                    x=mw_step,
                    color='gray',
                    linestyle='--',
                    linewidth=0.8,
                    alpha=0.5,
                    zorder=0  # Draw behind the main plot
                )
        
        axes[idx].set_ylabel(f'{int(year)}', fontweight='bold', fontsize=12)
        axes[idx].set_yticks([])
        axes[idx].set_xlim(x_min, x_max)
        if idx < len(years) - 1:
            axes[idx].set_xticks([])
        axes[idx].grid(False)
        set_axis_style(axes[idx])
    
    axes[-1].set_xlabel(
        f'Peak Power Increase (MW) - Showing up to {x_max:.1f} MW (99th percentile)', 
        fontweight='bold', 
        fontsize=10  # Decreased font size
    )
    # Remove title (suptitle) to expand graphs
    
    plt.tight_layout()
    base_filename = f"graph5_temporal_stress_evolution_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_5E_temporal_energy_evolution(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 5E: Temporal Evolution of Energy Throughput Distribution

    Contracted slice (explicit):
      - scenario={S60|S80|S100} (looped by caller)
      - charging_profile="regular"
      - years: 2025, 2030, 2035, 2040, 2045, 2050 (as present in data)

    Style: mirror Graph 5 ridge/KDE style; swap peak_mw -> annual_energy_gwh.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
    if df_s.empty:
        return None

    df_regular = df_s[df_s["charging_profile"] == "regular"].copy()
    if df_regular.empty:
        return None

    df_regular["annual_energy_gwh"] = df_regular["annual_energy_kwh"] / 1e6

    years = sorted(df_regular["year"].dropna().unique())
    if len(years) < 2:
        return None

    fig, axes = plt.subplots(len(years), 1, figsize=(6.5, 5.5))
    set_figure_white_background(fig)
    if len(years) == 1:
        axes = [axes]

    x_min = 0.0
    x_max = float(max(df_regular["annual_energy_gwh"].quantile(0.99), 1.0))
    x_range = np.linspace(x_min, x_max, 200)

    colors = plt.cm.viridis(np.linspace(0, 1, len(years)))

    # Global scaling for KDE heights (same approach as Graph 5)
    global_max_density = 0.0
    if SCIPY_AVAILABLE:
        for y in years:
            yd = df_regular[df_regular["year"] == y]["annual_energy_gwh"]
            yd_f = yd[(yd >= x_min) & (yd <= x_max)]
            if len(yd_f) > 1:
                try:
                    kde = scipy_stats.gaussian_kde(yd_f)
                    y_kde = kde(x_range)
                    global_max_density = max(global_max_density, float(y_kde.max()))
                except Exception:
                    pass
    use_global_scaling = global_max_density > 0

    # Step for guide lines (keep style, adapt scale)
    if x_max >= 100:
        step = 50.0
    elif x_max >= 20:
        step = 10.0
    else:
        step = 5.0

    for idx, y in enumerate(years):
        year_data = df_regular[df_regular["year"] == y]["annual_energy_gwh"]
        year_data_filtered = year_data[(year_data >= x_min) & (year_data <= x_max)]

        if SCIPY_AVAILABLE and len(year_data_filtered) > 1:
            try:
                kde = scipy_stats.gaussian_kde(year_data_filtered)
                y_kde = kde(x_range)
                if use_global_scaling:
                    y_plot = y_kde * (0.9 / global_max_density)
                else:
                    y_plot = y_kde / y_kde.max()

                y_offset = idx * 1.0
                axes[idx].fill_between(
                    x_range,
                    y_offset,
                    y_offset + y_plot,
                    alpha=0.7,
                    color=colors[idx],
                    edgecolor="none",
                    linewidth=0,
                )
                axes[idx].plot(
                    x_range,
                    y_offset + y_plot,
                    color=colors[idx],
                    linewidth=1.5,
                )
            except Exception:
                axes[idx].hist(
                    year_data_filtered,
                    bins=50,
                    alpha=0.7,
                    color=colors[idx],
                    edgecolor="none",
                    orientation="horizontal",
                    density=True,
                    range=(x_min, x_max),
                )
        else:
            axes[idx].hist(
                year_data_filtered,
                bins=50,
                alpha=0.7,
                color=colors[idx],
                edgecolor="none",
                orientation="horizontal",
                density=True,
                range=(x_min, x_max),
            )

        # Vertical dashed guide lines (style parity with Graph 5)
        v = step
        while v <= x_max:
            axes[idx].axvline(
                x=v,
                color="gray",
                linestyle="--",
                linewidth=0.8,
                alpha=0.5,
                zorder=0,
            )
            v += step

        axes[idx].set_ylabel(f"{int(y)}", fontweight="bold", fontsize=12)
        axes[idx].set_yticks([])
        axes[idx].set_xlim(x_min, x_max)
        if idx < len(years) - 1:
            axes[idx].set_xticks([])
        axes[idx].grid(False)
        set_axis_style(axes[idx])

    axes[-1].set_xlabel(
        f"Annual EV Energy Throughput (GWh/year) - Showing up to {x_max:.2f} GWh/year (99th percentile)",
        fontweight="bold",
        fontsize=10,
    )

    year_list_str = ", ".join(str(int(y)) for y in years)
    fig.suptitle(
        "Graph 5E: Temporal Evolution of Energy Throughput Distribution\n"
        f"Scenario {scenario} – regular; years={year_list_str}",
        fontweight="bold",
        fontsize=12,
        y=0.995,
    )

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    base_filename = f"graph5E_temporal_energy_evolution_{scenario}_regular"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_6_top10_geographic_map(
    df_cupi: pd.DataFrame,
    df_robust: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> Optional[str]:
    """
    Graph 6: State-level heat map showing count of "Strict Robust Priority" substations.
    
    Since lat/lon coordinates are not available, creates a state-level visualization
    showing "where" the priority substations are located geographically.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    # Check if STATE column exists in df_cupi
    if "STATE" not in df_cupi.columns:
        return None
    
    # Get strict robust priority substations (is_priority_top10_all = True)
    if not df_robust.empty:
        # Handle boolean column: convert to boolean if needed (CSV might read as int/string)
        df_robust_bool = df_robust.copy()
        df_robust_bool["is_priority_top10_all"] = df_robust_bool["is_priority_top10_all"].astype(bool)
        # df_robust doesn't have STATE, so we need to merge with df_cupi to get it
        priority_subs_robust = df_robust_bool[
            df_robust_bool["is_priority_top10_all"] == True
        ][["year", "SERVICE", "Voronoi_ID"]].drop_duplicates()
        
        # Merge with df_cupi to get STATE information
        df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
        if df_s.empty:
            return None
        
        # Get unique (SERVICE, Voronoi_ID) with STATE from df_cupi
        df_with_state = df_s[["SERVICE", "Voronoi_ID", "STATE"]].drop_duplicates()
        
        # Merge to get STATE for priority substations
        priority_subs = priority_subs_robust.merge(
            df_with_state,
            on=["SERVICE", "Voronoi_ID"],
            how="left"
        )
        
        # Filter out rows where STATE is missing
        priority_subs = priority_subs[priority_subs["STATE"].notna()]
        
        # Get unique substations (may appear in multiple years)
        priority_unique = priority_subs[["SERVICE", "Voronoi_ID", "STATE"]].drop_duplicates()
    else:
        # Fallback: use CUPI >= TOP_DECILE_THRESHOLD from cupi data
        df_s = df_cupi[df_cupi["scenario"] == scenario].copy()
        if df_s.empty:
            return None
        priority_subs = df_s[df_s["CUPI"] >= TOP_DECILE_THRESHOLD]
        priority_unique = priority_subs[["SERVICE", "Voronoi_ID", "STATE"]].drop_duplicates()
    
    if priority_unique.empty or "STATE" not in priority_unique.columns:
        return None
    
    # Count by state
    state_counts = priority_unique.groupby("STATE").size().sort_values(ascending=False)
    
    # Create bar chart (alternative to map since we don't have coordinates)
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Top 20 states
    top_states = state_counts.head(20)
    
    bars = ax.barh(
        range(len(top_states)),
        top_states.values,
        color='darkred',
        alpha=0.7,
        edgecolor='black'
    )
    
    ax.set_yticks(range(len(top_states)))
    ax.set_yticklabels(top_states.index, fontsize=10)
    ax.set_xlabel('Number of Priority Substations', fontweight='bold', fontsize=12)
    ax.set_ylabel('State', fontweight='bold', fontsize=12)
    ax.set_title(
        f'Geographic Distribution: Top 20 States by Priority Substation Count\n'
        f'Scenario {scenario} - Strict Robust Priority (Top Decile Across All Combinations)',
        fontweight='bold',
        fontsize=14
    )
    
    # Add value labels on bars
    for i, (idx, val) in enumerate(top_states.items()):
        ax.text(
            val,
            i,
            f' {val:,}',
            va='center',
            fontweight='bold',
            fontsize=9
        )

    # Consistent x-axis across scenarios (clarity)
    if global_limits and "graph6_count_max" in global_limits:
        ax.set_xlim(0, float(global_limits["graph6_count_max"]))
    
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph6_top10_geographic_distribution_{scenario}"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_6E_top_states_priority_energy(
    df_cupi: pd.DataFrame,
    df_robust: pd.DataFrame,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 6E: Top 20 States by TOTAL Annual Energy Throughput in Priority Substations

    Priority set: SAME strict robust priority set as Graph 6 (is_priority_top10_all == True).

    Throughput slice (explicit, fixed):
      - scenario="S100"
      - charging_profile="regular"
      - year=2050

    Aggregation:
      - filter df_cupi to the fixed slice
      - inner-join to robust priority substations (SERVICE, Voronoi_ID)
      - group by STATE and sum annual_energy_kwh -> GWh/year
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "SERVICE", "Voronoi_ID", "STATE"}
    if not required_cols.issubset(df_cupi.columns):
        return None
    if df_robust.empty or "is_priority_top10_all" not in df_robust.columns:
        return None

    df_robust_bool = df_robust.copy()
    df_robust_bool["is_priority_top10_all"] = df_robust_bool["is_priority_top10_all"].astype(bool)
    priority_keys = (
        df_robust_bool[df_robust_bool["is_priority_top10_all"] == True][["SERVICE", "Voronoi_ID"]]
        .drop_duplicates()
        .copy()
    )
    if priority_keys.empty:
        return None

    df_slice = df_cupi[
        (df_cupi["scenario"] == "S100")
        & (df_cupi["charging_profile"] == "regular")
        & (df_cupi["year"] == 2050)
    ].copy()
    if df_slice.empty:
        return None

    df_join = df_slice.merge(priority_keys, on=["SERVICE", "Voronoi_ID"], how="inner")
    if df_join.empty:
        return None

    state_energy = (
        df_join.groupby("STATE")["annual_energy_kwh"]
        .sum()
        .sort_values(ascending=False)
        / 1e6
    )
    top_states = state_energy.head(20)
    if top_states.empty:
        return None

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    ax.barh(
        range(len(top_states)),
        top_states.values,
        color="darkred",
        alpha=0.7,
        edgecolor="black",
    )
    ax.set_yticks(range(len(top_states)))
    ax.set_yticklabels(top_states.index, fontsize=10)
    ax.set_xlabel("Total Annual EV Energy Throughput (GWh/year)", fontweight="bold", fontsize=12)
    ax.set_ylabel("State", fontweight="bold", fontsize=12)
    ax.set_title(
        "Graph 6E: Top 20 States by TOTAL Annual Energy Throughput in Priority Substations\n"
        "Scenario S100 – regular, 2050 – strict robust priority set",
        fontweight="bold",
        fontsize=13,
    )

    for i, (_, val) in enumerate(top_states.items()):
        ax.text(
            val,
            i,
            f" {val:,.2f}",
            va="center",
            fontweight="bold",
            fontsize=9,
        )

    set_axis_style(ax)
    plt.tight_layout()
    base_filename = "graph6E_top_states_priority_energy_S100_regular_2050"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_7_diminishing_returns(
    df_deferral: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 7: Line chart with error bands showing diminishing returns of smart charging.
    
    Proves that smart charging saturates after 50% participation, changing the
    narrative from "more is better" to "optimization has limits."
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    df_s = df_deferral[df_deferral["scenario"] == "S100"].copy()
    if df_s.empty:
        return None
    
    # Aggregate by managed profile (smart_* only – baseline is added explicitly)
    stats = (
        df_s.groupby("managed_profile")["deferral_pct"]
        .agg(["mean", "min", "max"])
        .reset_index()
    )
    stats = stats[stats["managed_profile"].str.startswith("smart_")].copy()
    if stats.empty:
        return None

    # Extract participation percentage (e.g., "smart_25" -> 25)
    stats["participation"] = (
        stats["managed_profile"]
        .str.split("_", n=1, expand=True)[1]
        .astype(float)
    )
    # Updated charging profile set for Graph 7:
    # Regular (baseline) then 25%, 50%, 75%, 100% smart charging participation.
    desired_participation = {25.0, 50.0, 75.0, 100.0}
    stats = stats[stats["participation"].isin(desired_participation)].copy()
    stats = stats.sort_values("participation")

    # Build arrays including an explicit 0% (regular) baseline with 0 deferral
    participation = [0.0] + stats["participation"].tolist()
    mean_deferral = [0.0] + (stats["mean"] * 100.0).tolist()  # percentage
    min_deferral = [0.0] + (stats["min"] * 100.0).tolist()
    max_deferral = [0.0] + (stats["max"] * 100.0).tolist()
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Shade participation regions to highlight sweet spot and cliff
    ax.axvspan(0, 25, color="lightgrey", alpha=0.25, zorder=0)
    ax.axvspan(25, 50, color="palegreen", alpha=0.35, zorder=0)
    ax.axvspan(50, 75, color="khaki", alpha=0.25, zorder=0)
    ax.axvspan(75, 100, color="#f4cccc", alpha=0.35, zorder=0)

    # Plot line with error bands
    ax.plot(
        participation,
        mean_deferral,
        marker="o",
        color="navy",
        linewidth=2.5,
        markersize=10,
        label="Mean Deferral Percentage",
        zorder=3,
    )
    ax.fill_between(
        participation,
        min_deferral,
        max_deferral,
        color="lightblue",
        alpha=0.4,
        label="Min-Max Range",
        zorder=1,
    )

    # Remove floating text annotations - no percentage labels or region labels

    ax.set_xlabel("Smart Charging Participation (%)", fontweight="bold", fontsize=12)
    ax.set_ylabel("Deferral of Peak Load (%)", fontweight="bold", fontsize=12)
    ax.set_title(
        'Diminishing Returns of Smart Charging – Where Optimization Stops Helping\n'
        "Scenario S100 – Peak Load Reduction vs. Participation Level",
        fontweight="bold",
        fontsize=14
    )
    ax.set_xlim(left=0, right=100)
    ax.set_xticks([0, 25, 50, 75, 100])

    # Tight y-range around the data (they all sit around ~0–20%)
    y_min_all = min(min_deferral)
    y_max_all = max(max_deferral)
    margin = max(1.0, 0.1 * (y_max_all - y_min_all))
    ax.set_ylim(bottom=max(0.0, y_min_all - margin), top=y_max_all + margin)

    # Create legend with colors for shaded regions
    from matplotlib.patches import Rectangle
    legend_elements = [
        plt.Line2D([0], [0], color='navy', marker='o', linewidth=2.5, markersize=8, 
                   label='Mean Deferral Percentage'),
        plt.Rectangle((0, 0), 1, 1, facecolor='lightblue', alpha=0.4, 
                      label='Min-Max Range'),
        plt.Rectangle((0, 0), 1, 1, facecolor='lightgrey', alpha=0.25, 
                      label='Early gains (0→25%)'),
        plt.Rectangle((0, 0), 1, 1, facecolor='palegreen', alpha=0.35, 
                      label='Sweet spot (25→50%)'),
        plt.Rectangle((0, 0), 1, 1, facecolor='khaki', alpha=0.25, 
                      label='Diminishing returns (50→75%)'),
        plt.Rectangle((0, 0), 1, 1, facecolor='#f4cccc', alpha=0.35, 
                      label='Saturation/cliff (75→100%)'),
    ]
    ax.legend(handles=legend_elements, loc="best", fontsize=9, frameon=True)
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph7_diminishing_returns_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_7E_energy_invariance_vs_participation(
    df_cupi: pd.DataFrame,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 7E: Energy Invariance vs Participation (S100)

    Contracted slice (explicit):
      - scenario="S100" ONLY
      - years aggregated across all years present (expected 2025..2050)
      - ΔE computed relative to regular for each year/substation

    Method:
      - For each managed_profile in {smart_25, smart_50, smart_80, smart_95}:
          * inner-join managed to regular on (year, SERVICE, Voronoi_ID)
          * pct_delta_E = (E_managed - E_regular) / E_regular * 100
      - Aggregate pct_delta_E across all substations and years:
          mean, 10th, 90th percentiles
      - Add baseline point at 0% participation with ΔE=0
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "SERVICE", "Voronoi_ID"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    df_s = df_cupi[df_cupi["scenario"] == "S100"].copy()
    if df_s.empty:
        return None

    years = sorted(df_s["year"].dropna().unique())
    if not years:
        return None

    df_regular = (
        df_s[df_s["charging_profile"] == "regular"][["year", "SERVICE", "Voronoi_ID", "annual_energy_kwh"]]
        .drop_duplicates()
        .rename(columns={"annual_energy_kwh": "annual_energy_kwh_regular"})
    )
    if df_regular.empty:
        return None

    managed_profiles = ["smart_25", "smart_50", "smart_80", "smart_95"]
    rows: List[Dict[str, Any]] = []
    for prof in managed_profiles:
        df_m = (
            df_s[df_s["charging_profile"] == prof][["year", "SERVICE", "Voronoi_ID", "annual_energy_kwh"]]
            .drop_duplicates()
            .rename(columns={"annual_energy_kwh": "annual_energy_kwh_managed"})
        )
        if df_m.empty:
            continue

        merged = df_m.merge(df_regular, on=["year", "SERVICE", "Voronoi_ID"], how="inner")
        if merged.empty:
            continue

        denom = merged["annual_energy_kwh_regular"].replace(0, np.nan)
        pct_delta = (merged["annual_energy_kwh_managed"] - merged["annual_energy_kwh_regular"]) / denom * 100.0
        pct_delta = pct_delta.replace([np.inf, -np.inf], np.nan).dropna()
        if len(pct_delta) == 0:
            continue

        participation = float(prof.split("_", 1)[1])
        rows.append(
            {
                "managed_profile": prof,
                "participation": participation,
                "mean_pct_delta": float(pct_delta.mean()),
                "p10_pct_delta": float(pct_delta.quantile(0.10)),
                "p90_pct_delta": float(pct_delta.quantile(0.90)),
                "n": int(len(pct_delta)),
            }
        )

    if not rows:
        return None

    stats = pd.DataFrame(rows).sort_values("participation")

    participation = [0.0] + stats["participation"].tolist()
    mean_delta = [0.0] + stats["mean_pct_delta"].tolist()
    p10 = [0.0] + stats["p10_pct_delta"].tolist()
    p90 = [0.0] + stats["p90_pct_delta"].tolist()

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    # Reuse participation shading style from Graph 7
    ax.axvspan(0, 25, color="lightgrey", alpha=0.25, zorder=0)
    ax.axvspan(25, 50, color="palegreen", alpha=0.35, zorder=0)
    ax.axvspan(50, 80, color="khaki", alpha=0.25, zorder=0)
    ax.axvspan(80, 95, color="#f4cccc", alpha=0.35, zorder=0)

    ax.plot(
        participation,
        mean_delta,
        marker="o",
        color="darkred",
        linewidth=2.5,
        markersize=10,
        label="Mean ΔE vs regular (%)",
        zorder=3,
    )
    ax.fill_between(
        participation,
        p10,
        p90,
        color="salmon",
        alpha=0.25,
        label="10th–90th %ile ΔE",
        zorder=1,
    )
    ax.axhline(0.0, color="black", linewidth=1.0, alpha=0.6)

    ax.set_xlabel("Smart Charging Participation (%)", fontweight="bold", fontsize=12)
    ax.set_ylabel("ΔE vs regular (%)", fontweight="bold", fontsize=12)
    ax.set_title(
        "Graph 7E: Energy Invariance vs Participation (S100)\n"
        "Scenario S100; years=2025–2050; ΔE relative to regular",
        fontweight="bold",
        fontsize=13,
    )
    ax.set_xlim(left=0, right=100)

    ax.legend(loc="best", fontsize=9, frameon=True)
    set_axis_style(ax)

    plt.tight_layout()
    base_filename = "graph7E_energy_invariance_participation_S100_2025_2050"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_8_utility_vulnerability(
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 8: Scatter plot of Utility Size vs. Maximum CUPI Score.
    
    Validates the decision to use CUPI (utility-normalized ranking) instead of raw MW.
    Proves that small rural co-ops are just as "stressed" as large urban utilities.
    """
    if not MATPLOTLIB_AVAILABLE:
        return None
    
    meta_path = INPUT_DIR / "cupi_by_scenario" / "S100" / "cupi_metadata_S100.json"
    if not meta_path.exists():
        return None
    
    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception:
        return None
    
    rows, cupi_max, service_ids = [], [], []
    for sid, u in meta.get("utilities", {}).items():
        rows.append(u.get("rows", 0))
        cupi_max.append(u.get("CUPI_max", 0.0))
        service_ids.append(sid)
    
    if not rows:
        return None
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    scatter = ax.scatter(rows, cupi_max, alpha=0.7, s=50, edgecolors='black', 
                        linewidths=0.5, color='steelblue', zorder=2)
    
    ax.set_xscale('log')
    ax.set_xlabel('Utility Size (Number of Rows in CUPI Dataset)', fontweight='bold', fontsize=12)
    ax.set_ylabel('Maximum CUPI Score (0-1)', fontweight='bold', fontsize=12)
    ax.set_title(
        'Utility Vulnerability: Size vs. Stress\n'
        'Scenario S100 - Validating Utility-Normalized Ranking Methodology',
        fontweight='bold',
        fontsize=14
    )
    ax.set_ylim(0, 1.0)
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph8_utility_vulnerability_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_8E_utility_size_vs_total_energy(
    df_cupi: pd.DataFrame,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 8E: Utility Size vs Total Annual Energy Throughput (S100 regular 2050)

    Contracted slice (explicit, fixed):
      - scenario="S100"
      - charging_profile="regular"
      - year=2050

    Aggregation per utility (SERVICE):
      - utility_size = number of unique substations (Voronoi_ID) for the SERVICE in this slice
      - total_energy_gwh = sum annual_energy_kwh / 1e6
    """
    if not MATPLOTLIB_AVAILABLE:
        return None

    required_cols = {"scenario", "charging_profile", "year", "annual_energy_kwh", "SERVICE", "Voronoi_ID"}
    if not required_cols.issubset(df_cupi.columns):
        return None

    df_slice = df_cupi[
        (df_cupi["scenario"] == "S100")
        & (df_cupi["charging_profile"] == "regular")
        & (df_cupi["year"] == 2050)
    ].copy()
    if df_slice.empty:
        return None

    util = (
        df_slice.groupby("SERVICE")
        .agg(
            utility_size=("Voronoi_ID", "nunique"),
            total_energy_kwh=("annual_energy_kwh", "sum"),
        )
        .reset_index()
    )
    util["total_energy_gwh"] = util["total_energy_kwh"] / 1e6
    util = util[(util["utility_size"] > 0) & (util["total_energy_gwh"].notna())]
    if util.empty:
        return None

    # Map each utility (SERVICE) to a utility TYPE using Retail_Service_Territories.geojson
    def _normalize_service_id(v: Any) -> Optional[str]:
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        s = str(v).strip()
        if s == "":
            return None
        # Coerce common numeric-like strings safely (e.g., "10000.0" -> "10000")
        try:
            if "." in s:
                s = str(int(float(s)))
            else:
                # Leave as-is if non-numeric; otherwise normalize numeric strings
                s = str(int(s)) if s.isdigit() else s
        except Exception:
            pass
        # Normalize leading zeros (IDs in the geojson are not zero-padded)
        s2 = s.lstrip("0")
        return s2 if s2 != "" else "0"

    territories_path = BASE_DIR / "inputs" / "Retail_Service_Territories.geojson"
    type_by_service_id: Dict[str, str] = {}
    if territories_path.exists():
        try:
            with territories_path.open("r", encoding="utf-8") as f:
                territories = json.load(f)
            for feat in territories.get("features", []):
                props = (feat or {}).get("properties", {}) or {}
                sid = props.get("ID")
                typ = props.get("TYPE")
                key = _normalize_service_id(sid)
                if key is None:
                    continue
                if typ is None:
                    continue
                type_by_service_id[key] = str(typ).strip().upper()
        except Exception:
            # If the lookup fails, fall back to a single-color scatter.
            type_by_service_id = {}

    def _bucket_utility_type(raw_type: Any) -> str:
        if raw_type is None or (isinstance(raw_type, float) and np.isnan(raw_type)):
            return "Others"
        t = str(raw_type).strip().upper()
        if t in {"COOPERATIVE", "MUNICIPAL", "INVESTOR OWNED"}:
            return t
        if t in {"STATE", "FEDERAL", "POLITICAL SUBDIVISION", "UNKNOWN"}:
            return "Others"
        return "Others"

    util["SERVICE_key"] = util["SERVICE"].apply(_normalize_service_id)
    util["utility_type_raw"] = util["SERVICE_key"].map(type_by_service_id)
    util["utility_type"] = util["utility_type_raw"].apply(_bucket_utility_type)

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    type_colors = {
        "COOPERATIVE": "#2E86AB",
        "MUNICIPAL": "#A23B72",
        "INVESTOR OWNED": "#F18F01",
        "Others": "#808080",
    }
    plot_order = ["COOPERATIVE", "MUNICIPAL", "INVESTOR OWNED", "Others"]
    for t in plot_order:
        df_t = util[util["utility_type"] == t]
        if df_t.empty:
            continue
        ax.scatter(
            df_t["utility_size"],
            df_t["total_energy_gwh"],
            alpha=0.75,
            s=50,
            edgecolors="black",
            linewidths=0.5,
            color=type_colors.get(t, "#808080"),
            label=t,
            zorder=2,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Utility Size (Number of Substations)", fontweight="bold", fontsize=12)
    ax.set_ylabel("Total Annual EV Energy Throughput (GWh/year)", fontweight="bold", fontsize=12)
    # Title removed per request (keep axes/legend only)
    ax.legend(loc="best", fontsize=9, frameon=True, title="Utility Type")
    set_axis_style(ax)

    plt.tight_layout()
    base_filename = "graph8E_utility_size_vs_total_energy_S100_regular_2050"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close(fig)

    return base_filename


def create_graph_9_no_regrets(
    df_cupi: pd.DataFrame,
    df_robust: pd.DataFrame,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 9: Stacked bar chart showing "No-Regrets" investment count by scenario.
    
    Visualizes the robustness of findings. Tells policymakers: "Regardless of whether
    adoption is slow (S60) or fast (S100), these specific substations need upgrades."
    """
    if not MATPLOTLIB_AVAILABLE or df_robust.empty:
        return None
    
    # Get strict robust set: substations that are priority in ALL combinations
    # Handle boolean column: convert to boolean if needed (CSV might read as int/string)
    df_robust_bool = df_robust.copy()
    df_robust_bool["is_priority_top10_all"] = df_robust_bool["is_priority_top10_all"].astype(bool)
    strict_keys = set(
        tuple(x) for x in df_robust_bool[
            df_robust_bool["is_priority_top10_all"] == True
        ][["year", "SERVICE", "Voronoi_ID"]].drop_duplicates().values
    )
    
    scenarios = ["S60", "S80", "S100"]
    strict_counts, specific_counts = [], []
    
    for scen in scenarios:
        df_s = df_cupi[df_cupi["scenario"] == scen].copy()
        if df_s.empty:
            strict_counts.append(0)
            specific_counts.append(0)
            continue
        
        # Scenario-level priority: any profile with CUPI >= threshold
        scenario_priority = df_s[df_s["CUPI"] >= TOP_DECILE_THRESHOLD][
            ["year", "SERVICE", "Voronoi_ID"]
        ].drop_duplicates()
        scenario_keys = set(tuple(x) for x in scenario_priority.values)
        
        # Count strict robust and scenario-specific
        strict_in_scen = strict_keys & scenario_keys
        scenario_specific = scenario_keys - strict_keys
        
        strict_counts.append(len(strict_in_scen))
        specific_counts.append(len(scenario_specific))
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    x = np.arange(len(scenarios))
    width = 0.6
    
    bars1 = ax.bar(x, strict_counts, width, label='Strict Robust (All Scenarios)', 
                   color='darkred', edgecolor='black', linewidth=1.5, zorder=2)
    bars2 = ax.bar(x, specific_counts, width, bottom=strict_counts, 
                   label='Scenario-Specific', color='salmon', edgecolor='black', 
                   linewidth=1.5, zorder=2)
    
    # Add value labels on bars
    for i, (strict, specific) in enumerate(zip(strict_counts, specific_counts)):
        if strict > 0:
            ax.text(i, strict / 2, f'{strict:,}', ha='center', va='center', 
                   fontweight='bold', fontsize=9, color='white')
        if specific > 0:
            ax.text(i, strict + specific / 2, f'{specific:,}', ha='center', va='center', 
                   fontweight='bold', fontsize=9)
    
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, fontsize=11)
    ax.set_ylabel('Number of Priority Substations', fontweight='bold', fontsize=12)
    ax.set_xlabel('Scenario', fontweight='bold', fontsize=12)
    ax.set_title(
        'No-Regrets Investment Count by Scenario\n'
        'Robust Priority Substations Across All Adoption Rates',
        fontweight='bold',
        fontsize=14
    )
    ax.legend(loc='upper left', fontsize=10, frameon=True)
    set_axis_style(ax)

    # Add annotation with global strict-robust share in S100 (e.g., 22,920 / 37,281 ≈ 61%)
    try:
        df_s100 = df_cupi[df_cupi["scenario"] == "S100"].copy()
        total_subs_s100 = (
            df_s100[["SERVICE", "Voronoi_ID"]]
            .drop_duplicates()
            .shape[0]
        )
        strict_subs = (
            df_robust_bool[df_robust_bool["is_priority_top10_all"] == True][
                ["SERVICE", "Voronoi_ID"]
            ]
            .drop_duplicates()
            .shape[0]
        )
        strict_pct = (
            strict_subs / total_subs_s100 * 100.0
            if total_subs_s100 > 0
            else 0.0
        )

        ax.text(
            0.02,
            0.98,
            f"Strict no-regrets set (all scenarios): {strict_subs:,} / {total_subs_s100:,} substations ({strict_pct:.1f}%)",
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=9,
            fontweight="bold",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.7),
        )
    except Exception:
        # If anything goes wrong, skip the annotation without failing the graph
        pass

    plt.tight_layout()
    base_filename = f"graph9_no_regrets_investment"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_10_long_tail(
    df_cupi: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 10: Log-log histogram showing the "Long Tail" of grid impact.
    
    Reveals the few "Super-Hotspots" with massive theoretical loads, demonstrating
    a Power Law distribution where most substations have low impact but outliers
    extend far to the right (caused by large Voronoi polygons in rural geography).
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    df_s = df_cupi[df_cupi["scenario"] == "S100"].copy()
    if df_s.empty:
        return None
    
    # Get maximum peak per substation (across all profiles/years)
    substation_peaks = (
        df_s.groupby(["SERVICE", "Voronoi_ID"])["peak_kw"]
        .max()
        .reset_index()
    )
    # Convert to MW
    substation_peaks["peak_mw"] = substation_peaks["peak_kw"] / 1000.0
    
    # Filter out zeros and negatives for log scale
    valid_peaks = substation_peaks[substation_peaks["peak_mw"] > 0]["peak_mw"]
    
    if len(valid_peaks) == 0:
        return None
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Create log-log histogram
    bins = np.logspace(
        np.log10(valid_peaks.min()),
        np.log10(valid_peaks.max()),
        50
    )
    counts, bins, patches = ax.hist(
        valid_peaks,
        bins=bins,
        edgecolor='black',
        alpha=0.7,
        color='steelblue',
        linewidth=0.5
    )

    # Thresholds to highlight "hotspots"
    thresholds = [100.0, 1000.0]  # MW
    for thr in thresholds:
        if thr > valid_peaks.min() and thr < valid_peaks.max():
            ax.axvline(thr, color="darkred", linestyle="--", linewidth=1.5, alpha=0.8)

    # Compute counts above thresholds for annotation
    try:
        n_total = len(valid_peaks)
        text_lines = []
        for thr in thresholds:
            n_above = int((valid_peaks >= thr).sum())
            if n_total > 0:
                pct = n_above / n_total * 100.0
            else:
                pct = 0.0
            label = f">{thr:.0f} MW: {n_above:,} subs ({pct:.2f}%)"
            text_lines.append(label)
    except Exception:
        text_lines = []

    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.set_xlabel('Peak Power Increase (MW)', fontweight='bold', fontsize=12)
    ax.set_ylabel('Number of Substations', fontweight='bold', fontsize=12)
    ax.set_title(
        'Long Tail of Grid Impact: Super-Hotspots on a Power-Law Tail\n'
        'Scenario S100 - Log-Log Scale (Few Substations Drive Extreme Peaks)',
        fontweight='bold',
        fontsize=14
    )
    set_axis_style(ax)

    # Add annotation box summarizing hotspot counts
    if text_lines:
        ax.text(
            0.02,
            0.98,
            "\n".join(text_lines),
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.7),
        )

    plt.tight_layout()
    base_filename = f"graph10_long_tail_impact_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_11_smart_charging_cliff(
    df_deferral: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 11: Marginal Efficiency Curve showing the "Smart Charging Cliff".
    
    Visualizes where smart charging stops working: participation rates above 50-80%
    create diminishing returns or even rebound peaks, proving that further optimization
    is useless beyond a certain threshold.
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    df_s = df_deferral[df_deferral["scenario"] == "S100"].copy()
    if df_s.empty:
        return None
    
    # Aggregate mean deferral percentage by managed profile
    profile_stats = df_s.groupby("managed_profile")["deferral_pct"].mean().reset_index()
    profile_stats = profile_stats[profile_stats["managed_profile"].str.startswith("smart_")].copy()
    
    if len(profile_stats) < 2:
        return None
    
    # Extract participation percentage and sort
    profile_stats["participation"] = profile_stats["managed_profile"].str.split("_", n=1, expand=True)[1].astype(float)
    profile_stats = profile_stats.sort_values("participation")
    
    # Calculate cumulative deferral percentages
    participation_levels = [0.0] + profile_stats["participation"].tolist()
    cumulative_deferral = [0.0] + (profile_stats["deferral_pct"] * 100.0).tolist()
    
    # Calculate marginal gains between steps
    marginal_gains = []
    transition_labels = []
    
    for i in range(1, len(cumulative_deferral)):
        marginal = cumulative_deferral[i] - cumulative_deferral[i-1]
        marginal_gains.append(marginal)
        if i == 1:
            transition_labels.append("Regular → 25%")
        elif i == 2:
            transition_labels.append("25% → 50%")
        elif i == 3:
            transition_labels.append("50% → 80%")
        elif i == 4:
            transition_labels.append("80% → 95%")
        else:
            transition_labels.append(f"{participation_levels[i-1]:.0f}% → {participation_levels[i]:.0f}%")
    
    # Midpoints for x-axis (between participation levels)
    x_positions = [(participation_levels[i] + participation_levels[i+1]) / 2.0 
                   for i in range(len(participation_levels) - 1)]
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Color bars based on marginal gain (green for positive, red for negative)
    colors = ['darkgreen' if mg > 0 else 'darkred' for mg in marginal_gains]
    bars = ax.bar(x_positions, marginal_gains, width=8, color=colors, 
                  alpha=0.7, edgecolor='black', linewidth=1.5, zorder=2)
    
    # Add horizontal line at y=0
    ax.axhline(y=0, color='black', linestyle='-', linewidth=1, zorder=1)
    
    # Add value labels on bars
    for i, (x, mg) in enumerate(zip(x_positions, marginal_gains)):
        label_y = mg + (0.3 if mg >= 0 else -0.5)
        ax.text(x, label_y, f'{mg:.1f}%', ha='center', va='bottom' if mg >= 0 else 'top',
               fontweight='bold', fontsize=10, zorder=3)
    
    ax.set_xlabel('Smart Charging Participation Transition', fontweight='bold', fontsize=12)
    ax.set_ylabel('Marginal Gain: Additional % Peak Reduction', fontweight='bold', fontsize=12)
    ax.set_title(
        'The "Smart Charging Cliff": Diminishing Returns of Managed Charging\n'
        'Scenario S100 - Marginal Efficiency Between Participation Levels',
        fontweight='bold',
        fontsize=14
    )
    ax.set_xticks(x_positions)
    ax.set_xticklabels(transition_labels, rotation=0, fontsize=10)
    ax.set_ylim(bottom=min(min(marginal_gains) - 1, -0.5))
    ax.grid(False)
    set_axis_style(ax)
    
    plt.tight_layout()
    base_filename = f"graph11_smart_charging_cliff_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_12_61_crisis(
    df_cupi: pd.DataFrame,
    df_robust: pd.DataFrame,
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 12: Donut chart showing the priority landscape of substations.

    Shows a 2-class donut chart:
      - High-priority substations (strict robust across all combinations)
      - No-priority substations (never top-decile in S100, or priority in S100 but not strict robust)
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    # Restrict to S100
    df_s = df_cupi[df_cupi["scenario"] == "S100"].copy()
    if df_s.empty or df_robust.empty:
        return None

    # All unique substations in S100
    all_subs = df_s[["SERVICE", "Voronoi_ID"]].drop_duplicates()

    # High-priority: strict robust (top-decile in ALL combinations)
    df_robust_bool = df_robust.copy()
    df_robust_bool["is_priority_top10_all"] = df_robust_bool["is_priority_top10_all"].astype(bool)
    strict_robust = df_robust_bool[df_robust_bool["is_priority_top10_all"] == True][
        ["SERVICE", "Voronoi_ID"]
    ].drop_duplicates()

    # All substations that are ever top-decile in S100 (any profile/year)
    s100_top_decile = (
        df_s[df_s["CUPI"] >= TOP_DECILE_THRESHOLD][["SERVICE", "Voronoi_ID"]]
        .drop_duplicates()
    )

    # Join to classify categories
    strict_key = set(map(tuple, strict_robust.values))
    top_key = set(map(tuple, s100_top_decile.values))
    all_key = set(map(tuple, all_subs.values))

    high_key = strict_key
    lower_key = top_key - strict_key
    none_key = all_key - top_key

    high_count = len(high_key)
    lower_count = len(lower_key)
    none_count = len(none_key)
    # Merge lower-priority into no-priority for visualization
    none_count = none_count + lower_count
    total_subs = high_count + none_count
    if total_subs == 0:
        return None

    # Percentages
    high_pct = high_count / total_subs * 100.0
    none_pct = none_count / total_subs * 100.0

    # Map categories to colors
    color_map = {
        "high": "darkred",
        "none": "lightgray",
    }

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)

    # Create donut chart (pie chart with hole) - only high and none
    sizes = [high_count, none_count]
    colors = [color_map["high"], color_map["none"]]
    
    # Create pie chart without labels (reduce floating text)
    wedges, texts = ax.pie(sizes, labels=None, colors=colors, startangle=90)
    
    # Draw circle to create donut
    centre_circle = plt.Circle((0, 0), 0.70, fc='white')
    ax.add_artist(centre_circle)
    
    ax.set_aspect("equal")
    ax.set_title(
        'Priority Landscape: High and No-Priority Substations\n'
        f"Scenario S100 – {total_subs:,} Substations",
        fontweight="bold",
        fontsize=14,
        pad=20,
    )
    
    # Add simple legend at bottom - colors must match pie chart order
    legend_labels = [
        f"High-priority: {high_count:,} ({high_pct:.1f}%)",
        f"No-priority: {none_count:,} ({none_pct:.1f}%)",
    ]
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=colors[0], label=legend_labels[0]),  # darkred for high
        Patch(facecolor=colors[1], label=legend_labels[1]),  # lightgray for none
    ]
    ax.legend(handles=legend_elements, loc='lower center', bbox_to_anchor=(0.5, -0.1), 
              ncol=3, fontsize=10, frameon=True)

    plt.tight_layout(rect=[0, 0.1, 1, 1])  # Leave space at bottom for legend
    base_filename = f"graph12_61_crisis_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_13_grid_inequality(
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 13: Scatter plot showing "Grid Inequality" - The Haves and Have-Nots.
    
    Exposes disparity between utilities: some are completely overwhelmed (CUPI_max=1.0)
    while others are barely touched (CUPI_max=0.0), regardless of their size.
    Proves that the "National Grid Crisis" is actually specific "Local Grid Crises".
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    meta_path = INPUT_DIR / "cupi_by_scenario" / "S100" / "cupi_metadata_S100.json"
    if not meta_path.exists():
        return None
    
    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception:
        return None
    
    utilities_data = []
    for sid, u in meta.get("utilities", {}).items():
        utilities_data.append({
            "SERVICE": sid,
            "SERVICE_NAME": u.get("SERVICE_NAME", "Unknown"),
            "rows": u.get("rows", 0),
            "CUPI_max": u.get("CUPI_max", 0.0),
        })
    
    if not utilities_data:
        return None
    
    df_utils = pd.DataFrame(utilities_data)
    df_utils = df_utils[df_utils["rows"] > 0]  # Filter out utilities with no data
    
    if df_utils.empty:
        return None
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Color-code by stress level (CUPI_max)
    scatter = ax.scatter(
        df_utils["rows"],
        df_utils["CUPI_max"],
        c=df_utils["CUPI_max"],
        cmap='RdYlGn_r',  # Red (high stress) to Green (low stress), reversed
        alpha=0.6,
        s=50,
        edgecolors='black',
        linewidths=0.5,
        zorder=2,
        vmin=0,
        vmax=1
    )
    
    # Add colorbar
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label('Maximum Stress Level (CUPI_max)', fontweight='bold', fontsize=11)
    cbar.ax.tick_params(labelsize=9)
    
    # Set log scale on x-axis
    ax.set_xscale('log')
    ax.set_xlabel('Utility Size (Number of Substations/Rows)', fontweight='bold', fontsize=12)
    ax.set_ylabel('Maximum Stress Level (CUPI_max)', fontweight='bold', fontsize=12)
    ax.set_title(
        'Grid Inequality: The Haves and Have-Nots\n'
        'Scenario S100 - Utility Size vs. Maximum Stress (Validating Utility-Normalized Ranking)',
        fontweight='bold',
        fontsize=14
    )
    ax.set_ylim(-0.05, 1.05)
    ax.grid(False)
    set_axis_style(ax)

    # Vertical line at median utility size to visually separate "small" vs "large"
    try:
        median_rows = float(df_utils["rows"].median())
        ax.axvline(median_rows, color="grey", linestyle="--", linewidth=1.0, alpha=0.7)
    except Exception:
        median_rows = None

    # Highlight and annotate specific illustrative utilities if they exist
    highlight_ids = {
        "14328": "PACIFIC GAS & ELECTRIC CO. (Large, stressed)",
        "20476": "WESTERN COOP ELECTRIC ASSN INC (Small, stressed)",
        "13073": "MT WHEELER POWER, INC (Small, safe)",
    }
    for sid, label in highlight_ids.items():
        try:
            row = df_utils[df_utils["SERVICE"] == sid].iloc[0]
        except IndexError:
            continue
        ax.scatter(
            row["rows"],
            row["CUPI_max"],
            s=100,
            edgecolors="black",
            linewidths=1.5,
            facecolor="none",
            zorder=4,
        )
        ax.text(
            row["rows"],
            row["CUPI_max"] + 0.03,
            label,
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8),
        )
    
    # Add annotation regions
    ax.text(
        0.02,
        0.98,
        'Top-Left: Small, Stressed\nTop-Right: Large, Stressed\nBottom-Left: Small, Safe',
        transform=ax.transAxes,
        verticalalignment='top',
        horizontalalignment='left',
        fontsize=9,
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5),
    )
    
    plt.tight_layout()
    base_filename = f"graph13_grid_inequality_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def create_graph_14_linear_trap(
    scenario: str,
    output_dir: Path,
) -> Optional[str]:
    """
    Graph 14: Line Chart showing "The Linear Trap" - Static Deferral Over Time.
    
    Counters the optimistic assumption that "technology will improve over time."
    Shows that deferral percentage is flat (fixed at ~14.3%) from 2025 to 2050,
    proving that as the grid grows, the efficiency of smart charging does not scale up.
    """
    if not MATPLOTLIB_AVAILABLE or scenario != "S100":
        return None
    
    meta_path = INPUT_DIR / "deferral_by_scenario" / "S100" / "deferral_metadata_S100.json"
    if not meta_path.exists():
        return None
    
    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception:
        return None
    
    years_data = []
    for year_str, year_info in meta.get("years", {}).items():
        years_data.append({
            "year": int(year_str),
            "mean_deferral_pct": year_info.get("mean_deferral_pct", 0.0) * 100.0,  # Convert to percentage
            "min_deferral_pct": year_info.get("deferral_pct_min", 0.0) * 100.0,
            "max_deferral_pct": year_info.get("deferral_pct_max", 0.0) * 100.0,
        })
    
    if not years_data:
        return None
    
    df_years = pd.DataFrame(years_data)
    df_years = df_years.sort_values("year")
    
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    set_figure_white_background(fig)
    
    # Plot mean deferral as a line (it should be visually flat)
    ax.plot(
        df_years["year"],
        df_years["mean_deferral_pct"],
        marker='o',
        color='darkred',
        linewidth=2.5,
        markersize=10,
        label='Mean Deferral Percentage',
        zorder=3,
    )
    
    # Add error bands (min-max range)
    ax.fill_between(
        df_years["year"],
        df_years["min_deferral_pct"],
        df_years["max_deferral_pct"],
        color='lightcoral',
        alpha=0.3,
        label='Min-Max Range',
        zorder=1,
    )
    
    # Add horizontal reference line to emphasize flatness
    mean_val = df_years["mean_deferral_pct"].mean()
    ax.axhline(
        y=mean_val,
        color='black',
        linestyle='--',
        linewidth=1.5,
        alpha=0.7,
        label=f'Mean: {mean_val:.2f}%',
        zorder=2,
    )
    ax.set_xlabel('Year', fontweight='bold', fontsize=12)
    ax.set_ylabel('Deferral Percentage (%)', fontweight='bold', fontsize=12)
    ax.set_title(
        'The "Linear Trap": Static Deferral Efficiency Over Time\n'
        'Scenario S100 - Technology Does Not Scale With Grid Growth',
        fontweight='bold',
        fontsize=14
    )
    ax.set_xlim(df_years["year"].min() - 1, df_years["year"].max() + 1)
    # Tight y-limits around the ~14.36% band to visually expose the lack of improvement
    y_min = df_years["min_deferral_pct"].min()
    y_max = df_years["max_deferral_pct"].max()
    band_margin = max(0.2, 0.1 * (y_max - y_min))
    ax.set_ylim(y_min - band_margin, y_max + band_margin)
    ax.set_xticks(df_years["year"])
    ax.grid(False)
    ax.legend(loc='best', fontsize=10, frameon=True)
    set_axis_style(ax)
    
    # Add annotation emphasizing the flatness
    ax.text(
        0.02,
        0.98,
        'Deferral % remains flat (~14.3%)\nfrom 2025–2050 despite rapid load growth',
        transform=ax.transAxes,
        verticalalignment='top',
        horizontalalignment='left',
        fontsize=10,
        bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.7),
        fontweight='bold',
    )
    
    plt.tight_layout()
    base_filename = f"graph14_linear_trap_S100"
    save_graph_multiple_formats(fig, base_filename, output_dir, dpi=200)
    plt.close()
    
    return base_filename


def compute_global_axis_limits(
    df_cupi: pd.DataFrame,
    df_deferral: Optional[pd.DataFrame] = None,
    df_robust: Optional[pd.DataFrame] = None,
) -> Dict[str, float]:
    """
    Compute global axis limits across all scenarios for consistent plotting.
    
    Returns:
        Dictionary with axis limit keys:
        - 'graph4_x_max': Maximum x-axis (MW) for Graph 4 (99th percentile)
        - 'graph5_x_max': Maximum x-axis (MW) for Graph 5 (99th percentile)
        - 'graph2_peak_mw_max': Max y-axis (MW) for Graph 2 (99th percentile)
        - 'graph2_deferral_pct_max': Max y-axis (%) for Graph 2 (99th percentile)
        - 'graph6_count_max': Max x-axis (count) for Graph 6 (Top-20 states; max across scenarios)
    """
    limits = {}
    
    # Convert all peak_kw to MW
    all_peaks_mw = df_cupi["peak_kw"] / 1000.0
    
    # Use 99th percentile to focus on meaningful range while excluding extreme outliers
    graph4_x_max = all_peaks_mw.quantile(0.99)
    graph5_x_max = all_peaks_mw.quantile(0.99)
    
    # Ensure minimum reasonable values
    limits['graph4_x_max'] = float(max(graph4_x_max, 50.0))  # At least 50 MW
    limits['graph5_x_max'] = float(max(graph5_x_max, 50.0))  # At least 50 MW

    # Graph 2: consistent y-axes across scenarios
    limits["graph2_peak_mw_max"] = float(max(all_peaks_mw.quantile(0.99), 10.0))
    if df_deferral is not None and (not df_deferral.empty) and "deferral_pct" in df_deferral.columns:
        deferral_pct = (df_deferral["deferral_pct"].replace([np.inf, -np.inf], np.nan).dropna() * 100.0)
        limits["graph2_deferral_pct_max"] = float(max(deferral_pct.quantile(0.99), 5.0))
    else:
        limits["graph2_deferral_pct_max"] = 100.0

    # Graph 6: consistent x-axis across scenarios
    graph6_max = 0.0
    try:
        if df_robust is not None and (not df_robust.empty) and "is_priority_top10_all" in df_robust.columns:
            df_robust_bool = df_robust.copy()
            df_robust_bool["is_priority_top10_all"] = df_robust_bool["is_priority_top10_all"].astype(bool)
            priority_keys = df_robust_bool[df_robust_bool["is_priority_top10_all"] == True][
                ["SERVICE", "Voronoi_ID"]
            ].drop_duplicates()
        else:
            priority_keys = pd.DataFrame()

        if "STATE" in df_cupi.columns:
            for scen in sorted(df_cupi["scenario"].dropna().unique().tolist()):
                df_s = df_cupi[df_cupi["scenario"] == scen].copy()
                if df_s.empty:
                    continue
                df_with_state = df_s[["SERVICE", "Voronoi_ID", "STATE"]].drop_duplicates()

                if not priority_keys.empty:
                    priority_unique = priority_keys.merge(df_with_state, on=["SERVICE", "Voronoi_ID"], how="left")
                    priority_unique = priority_unique[priority_unique["STATE"].notna()].drop_duplicates()
                else:
                    priority_unique = df_s[df_s["CUPI"] >= TOP_DECILE_THRESHOLD][
                        ["SERVICE", "Voronoi_ID", "STATE"]
                    ].drop_duplicates()

                if priority_unique.empty:
                    continue
                state_counts = priority_unique.groupby("STATE").size().sort_values(ascending=False).head(20)
                if not state_counts.empty:
                    graph6_max = max(graph6_max, float(state_counts.max()))
    except Exception:
        pass

    limits["graph6_count_max"] = float(max(graph6_max, 1.0))
    
    return limits


def generate_all_graphs(
    df_cupi: pd.DataFrame,
    df_deferral: pd.DataFrame,
    df_robust: pd.DataFrame,
    scenario: str,
    output_dir: Path,
    global_limits: Optional[Dict[str, float]] = None,
) -> List[str]:
    """Generate all graphs for a scenario and return list of created file names.
    
    Generates graphs 1-6 for all scenarios, and graphs 7-10 for specific scenarios
    (S100 for graphs 7, 8, 10; all scenarios for graph 9).
    """
    if not MATPLOTLIB_AVAILABLE:
        print(f"  Warning: matplotlib/seaborn not available. Skipping graphs for {scenario}.")
        return []
    
    # Create graphs directory for publication formats (PNG, SVG, EMF)
    graph_dir = output_dir / "graphs"
    graph_dir.mkdir(parents=True, exist_ok=True)
    
    created_files = []
    
    print(f"  Generating graphs for scenario {scenario}...")
    
    # Graphs disabled per request: 1, 1E, 2E, 7E, 8, 9, 11, 13, 14
    
    # Graph 2: Smart Charging Effectiveness
    try:
        filename = create_graph_2_smart_charging_effectiveness(
            df_deferral, df_cupi, scenario, graph_dir, global_limits=global_limits
        )
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 2: {e}")
    
    # Graph 3: Rank Rigidity Scatter
    try:
        filename = create_graph_3_rank_rigidity_scatter(df_cupi, scenario, graph_dir, global_limits)
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 3: {e}")
    
    # Graph 4: CUPI vs Absolute Load
    try:
        filename = create_graph_4_cupi_vs_absolute_load(df_cupi, scenario, graph_dir, global_limits)
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 4: {e}")

    # Graph 4E: CUPI vs Absolute Annual Energy (fixed: regular, 2050)
    try:
        filename = create_graph_4E_cupi_vs_energy(df_cupi, scenario, graph_dir)
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 4E: {e}")
    
    # Graph 5: Temporal Stress Evolution
    try:
        filename = create_graph_5_temporal_stress_evolution(df_cupi, scenario, graph_dir, global_limits)
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 5: {e}")

    # Graph 5E: Temporal Energy Evolution (regular across years)
    try:
        filename = create_graph_5E_temporal_energy_evolution(df_cupi, scenario, graph_dir)
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 5E: {e}")
    
    # Graph 6: Top 10% Geographic Map
    try:
        filename = create_graph_6_top10_geographic_map(
            df_cupi, df_robust, scenario, graph_dir, global_limits=global_limits
        )
        if filename:
            created_files.append(filename)
            print(f"    Created: {filename}")
    except Exception as e:
        print(f"    Error creating Graph 6: {e}")

    # Graph 6E: Top states by TOTAL energy in strict robust set (fixed: S100 regular 2050; generate once)
    if scenario == "S100":
        try:
            filename = create_graph_6E_top_states_priority_energy(df_cupi, df_robust, graph_dir)
            if filename:
                created_files.append(filename)
                print(f"    Created: {filename}")
        except Exception as e:
            print(f"    Error creating Graph 6E: {e}")
    
    # Graph 7: Diminishing Returns (S100 only)
    if scenario == "S100":
        try:
            filename = create_graph_7_diminishing_returns(df_deferral, scenario, graph_dir)
            if filename:
                created_files.append(filename)
                print(f"    Created: {filename}")
        except Exception as e:
            print(f"    Error creating Graph 7: {e}")


    # Graph 8E: Utility size vs total energy throughput (fixed: S100 regular 2050)
    if scenario == "S100":
        try:
            filename = create_graph_8E_utility_size_vs_total_energy(df_cupi, graph_dir)
            if filename:
                created_files.append(filename)
                print(f"    Created: {filename}")
        except Exception as e:
            print(f"    Error creating Graph 8E: {e}")
    
    
    # Graph 10: Long Tail (S100 only)
    if scenario == "S100":
        try:
            filename = create_graph_10_long_tail(df_cupi, scenario, graph_dir)
            if filename:
                created_files.append(filename)
                print(f"    Created: {filename}")
        except Exception as e:
            print(f"    Error creating Graph 10: {e}")
    
    
    # Graph 12: 61% Crisis (S100 only)
    if scenario == "S100":
        try:
            filename = create_graph_12_61_crisis(df_cupi, df_robust, scenario, graph_dir)
            if filename:
                created_files.append(filename)
                print(f"    Created: {filename}")
        except Exception as e:
            print(f"    Error creating Graph 12: {e}")
    
    
    return created_files


# ---------------------------------------------------------------------------
# Main report generation
# ---------------------------------------------------------------------------

def generate_extended_summary() -> None:
    """Generate the extended summary report."""
    
    # Load input files
    cupi_path = INPUT_DIR / "cupi_all.csv"
    deferral_path = INPUT_DIR / "deferral_potential.csv"
    robust_path = INPUT_DIR / "priority_robustness_top10.csv"
    
    print(f"Loading data from {INPUT_DIR}...")
    
    if not cupi_path.exists():
        raise FileNotFoundError(f"CUPI file not found: {cupi_path}")
    
    df_cupi = pd.read_csv(cupi_path)
    print(f"  Loaded CUPI data: {len(df_cupi):,} rows")

    # Ensure SERVICE matches Voronoi_ID prefix (territory_id) to avoid
    # accidental (STATE, SERVICE) mismatches propagating into summaries.
    def _fix_service_from_voronoi(df: pd.DataFrame, label: str) -> pd.DataFrame:
        if df.empty:
            return df
        if "Voronoi_ID" not in df.columns or "SERVICE" not in df.columns:
            return df
        df["Voronoi_ID"] = df["Voronoi_ID"].astype(str).str.strip()
        df["SERVICE"] = df["SERVICE"].astype(str).str.strip()
        service_from_voronoi = df["Voronoi_ID"].str.split("-", n=1).str[0]
        mismatch_mask = service_from_voronoi != df["SERVICE"]
        mismatch_count = int(mismatch_mask.sum())
        if mismatch_count > 0:
            if "SERVICE_original" not in df.columns:
                df["SERVICE_original"] = df["SERVICE"]
            df.loc[mismatch_mask, "SERVICE"] = service_from_voronoi.loc[mismatch_mask]
            print(
                f"  WARNING: Fixed {mismatch_count:,} SERVICE mismatches in {label} "
                f"(set SERVICE=Voronoi_ID prefix; preserved SERVICE_original)."
            )
        return df

    df_cupi = _fix_service_from_voronoi(df_cupi, "cupi_all.csv")
    
    if deferral_path.exists():
        df_deferral = pd.read_csv(deferral_path)
        print(f"  Loaded deferral data: {len(df_deferral):,} rows")
        df_deferral = _fix_service_from_voronoi(df_deferral, "deferral_potential.csv")
    else:
        df_deferral = pd.DataFrame()
        print("  Deferral file not found, skipping deferral analysis")
    
    if robust_path.exists():
        df_robust = pd.read_csv(robust_path)
        print(f"  Loaded robustness data: {len(df_robust):,} rows")
        df_robust = _fix_service_from_voronoi(df_robust, "priority_robustness_top10.csv")
    else:
        df_robust = pd.DataFrame()
        print("  Robustness file not found, skipping robustness analysis")
    
    # Generate report
    lines: List[str] = []
    
    # Header
    lines.append("=" * 80)
    lines.append("PRIORITY SUBSTATIONS ANALYSIS - EXTENDED SUMMARY REPORT")
    lines.append("=" * 80)
    lines.append("")
    lines.append("This report provides a comprehensive breakdown of priority substations,")
    lines.append("deferral potential, and regional/utility patterns for each EV adoption scenario.")
    lines.append("")
    lines.append("Generated from priority_substations_analysis.py outputs")
    lines.append("")
    
    # Overall summary
    lines.append("-" * 80)
    lines.append("EXECUTIVE SUMMARY")
    lines.append("-" * 80)
    lines.append("")
    
    if not df_cupi.empty:
        total_records = len(df_cupi)
        unique_subs = df_cupi[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
        unique_utils = df_cupi["SERVICE"].nunique()
        unique_states = df_cupi["STATE"].nunique() if "STATE" in df_cupi.columns else "N/A"
        
        lines.append(f"Total Analysis Records: {total_records:,}")
        lines.append(f"Unique Substations: {unique_subs:,}")
        lines.append(f"Unique Utilities: {unique_utils:,}")
        lines.append(f"States Covered: {unique_states}")
        lines.append("")
        
        # Overall CUPI summary
        overall_top10 = (df_cupi["CUPI"] >= TOP_DECILE_THRESHOLD).sum()
        lines.append(f"Overall Top Decile Records (CUPI ≥ {TOP_DECILE_THRESHOLD}): {overall_top10:,}")
        lines.append("")
    
    # Compute global axis limits across all scenarios for consistent plotting
    global_limits = None
    if MATPLOTLIB_AVAILABLE and not df_cupi.empty:
        print("\nComputing global axis limits for consistent scaling across scenarios...")
        global_limits = compute_global_axis_limits(df_cupi, df_deferral=df_deferral, df_robust=df_robust)
        print(f"  Graph 4 x-axis max (MW): {global_limits['graph4_x_max']:.2f}")
        print(f"  Graph 5 x-axis max (MW): {global_limits['graph5_x_max']:.2f}")
    
    # Scenario-by-scenario breakdown (also write per-scenario files)
    for scenario in SCENARIOS:
        scenario_lines: List[str] = []
        scenario_lines.append("")
        scenario_lines.append("=" * 80)
        scenario_pct = {"S20": "20%", "S40": "40%", "S60": "60%", "S80": "80%", "S100": "100%"}
        scenario_lines.append(f"SCENARIO: {scenario} ({scenario_pct.get(scenario, scenario)} EV Adoption)")
        scenario_lines.append("=" * 80)
        scenario_lines.append("")

        # Section 1: Holistic Scenario Analysis (all charging profiles)
        scenario_lines.append("-" * 80)
        scenario_lines.append(f"Section 1: Holistic Scenario Analysis (All Charging Profiles) - {scenario}")
        scenario_lines.append("-" * 80)
        scenario_lines.append("")
        scenario_lines.extend(generate_priority_overview_section(df_cupi, df_robust, scenario))
        scenario_lines.extend(generate_deferral_section(df_deferral, df_cupi, scenario))

        # Section 2: Per-Charging-Profile Cases
        scenario_lines.append("-" * 80)
        scenario_lines.append(f"Section 2: Per-Charging-Profile Cases - {scenario}")
        scenario_lines.append("-" * 80)
        scenario_lines.append("")
        scenario_lines.extend(generate_profile_cases_section(df_cupi, scenario))

        # Section 3: Regional Differences
        scenario_lines.append("-" * 80)
        scenario_lines.append(f"Section 3: Regional Differences - {scenario}")
        scenario_lines.append("-" * 80)
        scenario_lines.append("")
        scenario_lines.extend(generate_regional_breakdown_section(df_cupi, df_deferral, df_robust, scenario))

        # Append scenario content to overall report
        lines.extend(scenario_lines)

        # Write separate per-scenario summary file
        scenario_file = INPUT_DIR / f"extended_summary_{scenario}.txt"
        with scenario_file.open("w", encoding="utf-8") as f:
            f.write("=" * 80 + "\n")
            f.write(f"PRIORITY SUBSTATIONS ANALYSIS – EXTENDED SUMMARY – {scenario}\n")
            f.write("=" * 80 + "\n\n")
            # Skip the leading blank line in scenario_lines
            f.write("\n".join(scenario_lines[1:]))
            f.write("\n")
        
        # Generate all graphs for this scenario with consistent axis limits
        graph_files = generate_all_graphs(df_cupi, df_deferral, df_robust, scenario, OUTPUT_DIR, global_limits)
        if graph_files:
            scenario_lines.append("\n" + "-" * 80)
            scenario_lines.append("VISUALIZATIONS GENERATED")
            scenario_lines.append("-" * 80)
            scenario_lines.append("")
            scenario_lines.append(f"The following {len(graph_files)} graph(s) have been generated for this scenario:")
            for i, graph_file in enumerate(graph_files, 1):
                scenario_lines.append(f"  {graph_file}")
            scenario_lines.append("")
            
            # Update the per-scenario file with graph info
            with scenario_file.open("a", encoding="utf-8") as f:
                f.write("\n" + "-" * 80 + "\n")
                f.write("VISUALIZATIONS GENERATED\n")
                f.write("-" * 80 + "\n\n")
                f.write(f"The following {len(graph_files)} graph(s) have been generated for this scenario:\n")
                for i, graph_file in enumerate(graph_files, 1):
                    f.write(f"  {graph_file}\n")
                f.write("\n")
    
    # Footer
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF REPORT")
    lines.append("=" * 80)
    
    # Add graph summary to overall report
    if MATPLOTLIB_AVAILABLE:
        lines.append("")
        lines.append("-" * 80)
        lines.append("VISUALIZATIONS SUMMARY")
        lines.append("-" * 80)
        lines.append("")
        lines.append("Visualization graphs have been generated:")
        lines.append("")
        lines.append("Graphs 1-6 (Generated for all scenarios - S60, S80, S100):")
        lines.append("  1. Massive Impact Distribution (Log-Scale Histogram)")
        lines.append("  2. Smart Charging Effectiveness Curve (Bar/Line Combo)")
        lines.append("  3. Rank Rigidity Scatter Plot (Robustness Check)")
        lines.append("  4. Utility Heterogeneity: CUPI vs. Absolute Load (Scatter)")
        lines.append("  5. Temporal Stress Evolution (Ridge Plot)")
        lines.append("  6. Top 10% Geographic Distribution (State-Level Bar Chart)")
        lines.append("")
        lines.append("Graphs 7-10 (Generated for specific scenarios):")
        lines.append("  7. Diminishing Returns of Smart Charging (S100 only)")
        lines.append("  8. Utility Vulnerability: Size vs. Stress (S100 only)")
        lines.append("  9. No-Regrets Investment Count (All scenarios, single graph)")
        lines.append("  10. Long Tail of Grid Impact (S100 only, Log-Log)")
        lines.append("")
        lines.append("Graphs 11-14 (High-impact, story-driven visualizations - S100 only):")
        lines.append("  11. The \"Smart Charging Cliff\" (Marginal Efficiency Curve)")
        lines.append("  12. The \"61% Crisis\" (The Unavoidable Core - Donut Chart)")
        lines.append("  13. The \"Grid Inequality\" Scatter (The Haves and Have-Nots)")
        lines.append("  14. The \"Linear Trap\" (Static Deferral Over Time)")
        lines.append("")
        lines.append(f"Graph files are saved in: {OUTPUT_DIR.relative_to(BASE_DIR)}/graphs/")
        lines.append("")
    
    # Write output
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    
    print(f"\nExtended summary report written to: {OUTPUT_FILE}")
    print(f"Total lines: {len(lines)}")
    if MATPLOTLIB_AVAILABLE:
        print(f"\nAll graphs have been generated and saved in: {OUTPUT_DIR}/graphs/")


if __name__ == "__main__":
    generate_extended_summary()
