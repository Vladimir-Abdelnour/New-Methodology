"""
Plotting Script - Diagnostic Plots for Growth Rate Fits
Generates plots for every 50th tract showing historic points, fitted curve, and target point.

Run: python plotting.py
"""

from __future__ import annotations

import argparse
import logging
import math
import multiprocessing as mp
import os
import gc
from pathlib import Path
from typing import Optional, List, Dict, Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    psutil = None

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent
INPUTS_DIR = PROJECT_ROOT / "inputs"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
INTERMEDIATE_DIR = PROJECT_ROOT / "intermediate"
LOGS_DIR = INTERMEDIATE_DIR / "logs"
MATLAB_INPUTS_DIR = INTERMEDIATE_DIR / "matlab_inputs"
PLOTS_DIR = OUTPUTS_DIR / "plots_growth_fit"
ADOPTION_DIR = OUTPUTS_DIR / "adoption_trajectories"

# Fixed parameters
T_HALF = 2037.5
TARGET_YEAR = 2050
PLOT_INTERVAL = 50  # Plot every 50th tract
YEARS_FOR_CSV = [2025, 2030, 2035, 2040, 2045, 2050]
MAX_RAM_GB = 10.0  # User-configured maximum RAM budget for workers

# Scenarios (keep in sync with target/fitting scenarios)
SCENARIOS = [20, 40, 60, 80, 100]


def _scenario_inputs_exist(s: int) -> bool:
    """Return True if required inputs for a scenario exist."""
    gr = OUTPUTS_DIR / f"tract_growth_rates_S{s}.csv"
    fd = MATLAB_INPUTS_DIR / f"fitting_dataset_S{s}.csv"
    tp = MATLAB_INPUTS_DIR / f"tract_params_S{s}.csv"
    return gr.exists() and fd.exists() and tp.exists()


def get_available_scenarios() -> List[int]:
    """Filter configured scenarios to those with required input files present."""
    available = [s for s in SCENARIOS if _scenario_inputs_exist(s)]
    if not available:
        missing = ", ".join([f"S{s}" for s in SCENARIOS])
        raise FileNotFoundError(
            "No scenarios have all required inputs. Expected for each scenario:\n"
            f"  - outputs/tract_growth_rates_S{{S}}.csv\n"
            f"  - intermediate/matlab_inputs/fitting_dataset_S{{S}}.csv\n"
            f"  - intermediate/matlab_inputs/tract_params_S{{S}}.csv\n"
            f"Checked scenarios: {missing}"
        )
    return available

# -----------------------------------------------------------------------------
# Logging setup
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "plotting.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Utility functions
# -----------------------------------------------------------------------------


def _to_str(value: object) -> Optional[str]:
    """Convert value to string, handling NaN and None."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return None
    if "." in s:
        try:
            s = str(int(float(s)))
        except ValueError:
            pass
    return s


def standardize_tract_id(raw: object) -> Optional[str]:
    """Standardize tract ID to 11-digit GEOID."""
    s = _to_str(raw)
    if s is None:
        return None
    if s.startswith("1400000US") and len(s) >= 11:
        s = s[-11:]
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) >= 11:
        s = digits[-11:]
    if not s.isdigit():
        return None
    if len(s) > 11:
        s = s[-11:]
    return s.zfill(11)


def clamp(x: float, lb: float = 0.0, ub: float = 1.0) -> float:
    """Clamp value to [lb, ub]."""
    return max(lb, min(ub, x))


def validate_file(path: Path, required_columns: list[str]) -> None:
    """Validate file exists and has required columns."""
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    df = pd.read_csv(path, nrows=0)
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"File {path} missing required columns: {missing}")


def logistic_model(t: np.ndarray, R: float | np.ndarray, K: float | np.ndarray, t_half: float) -> np.ndarray:
    """Logistic adoption fraction model: A(t) = K / (1 + exp(-R*(t - t_half))).
    
    Supports broadcasting: t can be an array of times, R and K can be arrays (one per tract).
    """
    return K / (1 + np.exp(-R * (t - t_half)))


# -----------------------------------------------------------------------------
# Data loading
# -----------------------------------------------------------------------------


def load_growth_rates(scenario: int) -> pd.DataFrame:
    """Load MATLAB output with fitted growth rates."""
    path = OUTPUTS_DIR / f"tract_growth_rates_S{scenario}.csv"
    logger.info(f"Loading growth rates from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    # Must support plotting + adoption trajectory exports
    required_cols = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "K_i",
        "V_i",
        "R_fit",
        "R_guess",
        "PF_new",
        "n_historic_points",
        "rmse",
        "fit_status",
    ]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    return df


def load_fitting_dataset(scenario: int) -> pd.DataFrame:
    """Load fitting dataset with historic and target points."""
    path = MATLAB_INPUTS_DIR / f"fitting_dataset_S{scenario}.csv"
    logger.info(f"Loading fitting dataset from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    required_cols = ["tract_id", "year", "y_obs", "is_target_point", "K_i", "A_target_i"]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    return df


def load_tract_params(scenario: int) -> pd.DataFrame:
    """Load tract parameters."""
    path = MATLAB_INPUTS_DIR / f"tract_params_S{scenario}.csv"
    logger.info(f"Loading tract params from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    required_cols = ["tract_id", "K_i", "PF_new", "R_guess"]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    return df


# -----------------------------------------------------------------------------
# Plotting (per-tract)
# -----------------------------------------------------------------------------


def plot_tract(
    tract_id: str,
    scenario: int,
    growth_rates: pd.DataFrame,
    fitting_data: pd.DataFrame,
    tract_params: pd.DataFrame,
) -> None:
    """Generate plot for a single tract."""
    # Get tract data
    tract_growth = growth_rates[growth_rates["tract_id"] == tract_id]
    if len(tract_growth) == 0:
        logger.warning(f"Tract {tract_id} not found in growth rates")
        return
    
    tract_fitting = fitting_data[fitting_data["tract_id"] == tract_id]
    if len(tract_fitting) == 0:
        logger.warning(f"Tract {tract_id} not found in fitting dataset")
        return
    
    tract_param = tract_params[tract_params["tract_id"] == tract_id]
    if len(tract_param) == 0:
        logger.warning(f"Tract {tract_id} not found in tract params")
        return
    
    # Extract values
    K_i = tract_growth["K_i"].iloc[0]
    R_fit = tract_growth["R_fit"].iloc[0]
    R_guess = tract_growth["R_guess"].iloc[0]
    PF_new = tract_growth["PF_new"].iloc[0]
    n_historic = tract_growth["n_historic_points"].iloc[0]
    rmse = tract_growth["rmse"].iloc[0]
    fit_status = tract_growth["fit_status"].iloc[0]
    
    # Use R_fit if available, else fallback to R_guess
    R_plot = R_fit if not math.isnan(R_fit) else R_guess
    
    # Separate historic and target points
    historic = tract_fitting[tract_fitting["is_target_point"] == 0]
    target = tract_fitting[tract_fitting["is_target_point"] == 1]
    
    # Get year range
    if len(historic) > 0:
        min_year = int(historic["year"].min())
    else:
        min_year = 2010
    max_year = TARGET_YEAR
    
    # Create time grid for curve
    t_grid = np.linspace(min_year, max_year, 500)
    y_curve = logistic_model(t_grid, R_plot, K_i, T_HALF)
    
    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Plot historic points
    if len(historic) > 0:
        ax.scatter(
            historic["year"],
            historic["y_obs"],
            color="blue",
            marker="o",
            s=50,
            label="Historic",
            zorder=3,
        )
    
    # Plot target point
    if len(target) > 0:
        ax.scatter(
            target["year"],
            target["y_obs"],
            color="red",
            marker="*",
            s=200,
            label="Target (2050)",
            zorder=4,
        )
    
    # Plot fitted curve
    ax.plot(t_grid, y_curve, "g-", linewidth=2, label="Fitted curve", zorder=2)
    
    # Plot saturation line
    ax.axhline(y=K_i, color="orange", linestyle="--", linewidth=1.5, label=f"Saturation K_i={K_i:.3f}", zorder=1)
    
    # Labels and title
    ax.set_xlabel("Year", fontsize=12)
    ax.set_ylabel("Adoption fraction A(t)", fontsize=12)
    ax.set_title(f"Tract {tract_id} - Scenario S{scenario}", fontsize=14, fontweight="bold")
    ax.legend(loc="best", fontsize=10)
    ax.grid(True, alpha=0.3)
    ax.set_ylim([0, max(1.0, K_i * 1.1)])
    
    # Annotate on figure
    annotation_text = (
        f"K_i = {K_i:.4f}\n"
        f"R_fit = {R_fit:.6f}\n"
        f"R_guess = {R_guess:.6f}\n"
        f"PF_new = {PF_new:.4f}\n"
        f"t_half = {T_HALF}\n"
        f"n_historic = {n_historic}\n"
        f"RMSE = {rmse:.6f}\n"
        f"Status = {fit_status}"
    )
    ax.text(
        0.02,
        0.98,
        annotation_text,
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8),
    )
    
    # Save
    plot_path = PLOTS_DIR / f"tract_{tract_id}_S{scenario}.png"
    plt.savefig(plot_path, dpi=150, bbox_inches="tight")
    plt.close()
    
    logger.debug(f"Saved plot for tract {tract_id} scenario {scenario}")


# -----------------------------------------------------------------------------
# Per-scenario worker: plots + adoption CSV generation
# -----------------------------------------------------------------------------


def compute_adoption_csv(
    growth_rates: pd.DataFrame,
    scenario: int,
    mode: str = "pct",
) -> Dict[str, Path]:
    """
    Compute adoption trajectories for each tract.

    mode:
      - "pct": write percentages only (CSV)
      - "num": write percentages + EV counts (Excel)
      - "both": write percentages (CSV) and EV counts (Excel)
      - "adopt_num": write CSV with percentages + EV counts + V_i (fleet_total_2050)

    Output columns:
      tract_id, county_id, state_id, state_name, PF_new, K_i, R_fit, R_guess, rmse, fit_status,
      A_2025_pct, ..., A_2050_pct, optionally EV_2025, ..., EV_2050, V_i, fleet_total_2050
    """
    df = growth_rates.copy()

    # Ensure required columns exist
    required = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "PF_new",
        "K_i",
        "R_fit",
        "R_guess",
        "V_i",
        "rmse",
        "fit_status",
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"Growth rates missing required columns for adoption CSV (scenario S{scenario}): {missing}"
        )

    # Compute adoption percentages for requested years using logistic model
    R = df["R_fit"].to_numpy(dtype=float)
    K = df["K_i"].to_numpy(dtype=float)
    # IMPORTANT: V_i in MATLAB outputs is treated as fleet_total_2050 (not households).
    V = df["V_i"].to_numpy(dtype=float)
    df["fleet_total_2050"] = df["V_i"]

    for year in YEARS_FOR_CSV:
        # logistic_model broadcasts over numpy arrays - computes adoption for each tract
        A = logistic_model(np.array([year], dtype=float), R, K, T_HALF)
        A = np.clip(A, 0.0, 1.0)
        df[f"A_{year}_pct"] = A * 100.0
        if mode in ("num", "both", "adopt_num"):
            df[f"EV_{year}"] = A * V

    pct_cols = required + ["fleet_total_2050"] + [f"A_{year}_pct" for year in YEARS_FOR_CSV]
    out_pct = df[pct_cols].copy()

    ADOPTION_DIR.mkdir(parents=True, exist_ok=True)
    out_paths: Dict[str, Path] = {}

    # For adopt_num mode, write CSV with percentages + EV counts + V_i
    if mode == "adopt_num":
        # V_i is already in pct_cols (via required), so just add EV columns
        adopt_num_cols = pct_cols + [f"EV_{year}" for year in YEARS_FOR_CSV]
        out_adopt_num = df[adopt_num_cols].copy()
        out_path_adopt_num = ADOPTION_DIR / f"adoption_trajectories_S{scenario}.csv"
        out_adopt_num.to_csv(out_path_adopt_num, index=False)
        out_paths["adopt_num"] = out_path_adopt_num
        logger.info(
            f"Wrote adoption trajectories (percent + counts + V_i=fleet_total_2050) for scenario S{scenario} to {out_path_adopt_num}"
        )
        return out_paths

    # Standard modes: pct, num, both
    out_path_pct = ADOPTION_DIR / f"adoption_trajectories_S{scenario}.csv"
    out_pct.to_csv(out_path_pct, index=False)
    out_paths["pct"] = out_path_pct
    logger.info(f"Wrote adoption trajectories (percent) for scenario S{scenario} to {out_path_pct}")

    if mode in ("num", "both"):
        num_cols = pct_cols + [f"EV_{year}" for year in YEARS_FOR_CSV]
        out_num = df[num_cols].copy()
        out_path_num = ADOPTION_DIR / f"adoption_trajectories_S{scenario}_num.xlsx"
        out_num.to_excel(out_path_num, index=False)
        out_paths["num"] = out_path_num
        logger.info(f"Wrote adoption trajectories (percent + counts) for scenario S{scenario} to {out_path_num}")

    return out_paths


def process_scenario(scenario: int, mode: str = "pct") -> Dict[str, Any]:
    """
    Process a single scenario:
      - Load MATLAB outputs and inputs
      - Generate diagnostic plots for sampled tracts
      - Generate adoption trajectory CSV for requested years
    Returns a small dict summary (for logging / debugging).
    """
    logger.info("=" * 40 + f" Scenario S{scenario} " + "=" * 40)

    # Load data
    growth_rates = load_growth_rates(scenario)
    fitting_data = load_fitting_dataset(scenario)
    tract_params = load_tract_params(scenario)

    # Get unique tracts and sort
    unique_tracts = sorted(growth_rates["tract_id"].unique())
    n_tracts = len(unique_tracts)

    # Skip plotting for adopt_num mode
    missing_tracts: List[Dict[str, Any]] = []
    selected_tracts: List[str] = []
    if mode != "adopt_num":
        # Deterministic selection: every 50th tract
        selected_indices = list(range(0, n_tracts, PLOT_INTERVAL))
        selected_tracts = [unique_tracts[i] for i in selected_indices]

        logger.info(
            f"S{scenario}: {n_tracts} tracts, plotting {len(selected_tracts)} sampled "
            f"tracts (every {PLOT_INTERVAL}th)"
        )

        # Generate plots
        PLOTS_DIR.mkdir(parents=True, exist_ok=True)
        for tract_id in selected_tracts:
            try:
                plot_tract(tract_id, scenario, growth_rates, fitting_data, tract_params)
            except Exception as e:
                logger.error(f"Failed to plot tract {tract_id} scenario {scenario}: {e}")
                missing_tracts.append(
                    {"tract_id": tract_id, "scenario": scenario, "error": str(e)}
                )

        # Log missing tracts (append to a shared file)
        if missing_tracts:
            missing_df = pd.DataFrame(missing_tracts)
            missing_path = LOGS_DIR / "plotting_missing_tracts.csv"
            if missing_path.exists():
                existing = pd.read_csv(missing_path)
                missing_df = pd.concat([existing, missing_df], ignore_index=True)
            missing_df.to_csv(missing_path, index=False)
            logger.warning(f"S{scenario}: Logged {len(missing_tracts)} failed plots to {missing_path}")
    else:
        logger.info(
            f"S{scenario}: {n_tracts} tracts, skipping plots (mode=adopt_num)"
        )

    # Generate adoption CSV / Excel
    adoption_paths = compute_adoption_csv(growth_rates, scenario, mode=mode)

    return {
        "scenario": scenario,
        "n_tracts": n_tracts,
        "n_sampled_plots": len(selected_tracts),
        "n_plot_failures": len(missing_tracts),
        "adoption_paths": {k: str(v) for k, v in adoption_paths.items()},
    }


# -----------------------------------------------------------------------------
# Orchestration: memory-aware multiprocessing across scenarios
# -----------------------------------------------------------------------------


def _estimate_ram_per_worker_gb(test_scenario: int) -> float:
    """
    Estimate RAM footprint (in GB) for processing a single scenario by loading its data once.
    Falls back to a conservative default if psutil is unavailable.
    """
    if psutil is None:
        logger.warning("psutil not available; using conservative default of 2 GB per worker")
        return 2.0

    proc = psutil.Process(os.getpid())
    before = proc.memory_info().rss

    # Load data once to approximate steady-state usage
    try:
        growth_rates = load_growth_rates(test_scenario)
        fitting_data = load_fitting_dataset(test_scenario)
        tract_params = load_tract_params(test_scenario)
    finally:
        # Clean up
        for name in ("growth_rates", "fitting_data", "tract_params"):
            if name in locals():
                del locals()[name]
        gc.collect()

    after = proc.memory_info().rss
    delta_gb = max((after - before) / (1024**3), 0.1)  # at least 0.1 GB
    logger.info(f"Estimated RAM per scenario worker ~ {delta_gb:.3f} GB")
    return delta_gb


def run_all_scenarios_parallel(mode: str = "pct") -> None:
    """Run plotting and adoption CSV/Excel generation across scenarios using a process pool."""
    logger.info("=" * 80)
    logger.info("Starting parallel plotting + adoption CSV generation")
    logger.info("=" * 80)

    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    ADOPTION_DIR.mkdir(parents=True, exist_ok=True)

    scenarios = get_available_scenarios()
    if scenarios != SCENARIOS:
        logger.warning(
            "Some configured scenarios are missing inputs and will be skipped. "
            f"Will run: {scenarios}"
        )

    # Estimate memory per worker and derive max workers from RAM budget
    try:
        ram_per_worker_gb = _estimate_ram_per_worker_gb(scenarios[0])
    except Exception as e:
        logger.warning(f"Could not estimate RAM per worker ({e}); using default 2 GB")
        ram_per_worker_gb = 2.0

    if ram_per_worker_gb <= 0:
        workers_mem = 1
    else:
        workers_mem = max(1, int(MAX_RAM_GB // ram_per_worker_gb))

    max_workers = min(len(scenarios), workers_mem)
    logger.info(f"Using up to {max_workers} worker processes (RAM budget={MAX_RAM_GB} GB)")

    # Run scenarios in a process pool
    with mp.Pool(processes=max_workers) as pool:
        results = pool.starmap(process_scenario, [(s, mode) for s in scenarios])

    # Log high-level summary
    for res in results:
        logger.info(
            f"S{res['scenario']}: tracts={res['n_tracts']}, "
            f"sampled_plots={res['n_sampled_plots']}, "
            f"plot_failures={res['n_plot_failures']}, "
            f"paths={res['adoption_paths']}"
        )


def create_run_info() -> None:
    """Create run info log."""
    run_info_path = LOGS_DIR / "plotting_run_info.txt"
    with open(run_info_path, "w") as f:
        f.write("Plotting Run Info\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Parameters:\n")
        f.write(f"  T_HALF = {T_HALF}\n")
        f.write(f"  TARGET_YEAR = {TARGET_YEAR}\n")
        f.write(f"  PLOT_INTERVAL = {PLOT_INTERVAL}\n")
        f.write(f"  Scenarios: {SCENARIOS}\n")
        f.write(f"\n")
        f.write(f"Plots saved to: {PLOTS_DIR}\n")
    
    logger.info(f"Created run info: {run_info_path}")


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------


def main() -> None:
    """Main execution."""
    parser = argparse.ArgumentParser(
        description="Generate diagnostic plots and adoption trajectory CSVs/Excel files",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="pct",
        choices=["pct", "num", "both", "adopt_num"],
        help="Output mode: 'pct' (CSV with percentages only), 'num' (Excel with percentages + EV counts), "
        "'both' (both CSV and Excel), 'adopt_num' (CSV with percentages + EV counts + V_i)",
    )
    args = parser.parse_args()

    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    try:
        run_all_scenarios_parallel(mode=args.mode)
        create_run_info()
        logger.info("=" * 80)
        logger.info("SUCCESS: All plots and adoption CSVs generated")
        logger.info("=" * 80)
    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()


