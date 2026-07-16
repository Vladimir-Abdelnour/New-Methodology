"""
priority_substations_analysis.py

Production-ready script to compute utility-normalized CUPI scores, managed
charging deferral potential, and robustness metrics for substation
Voronoi polygons, using pre-generated yearly Voronoi metrics.

Requirements:
    - pandas
    - psutil (optional but recommended for memory-aware parallelism)

This script is intentionally CLI-free; it is meant to be imported or run
directly as a module.
"""

from __future__ import annotations

import json
import logging
import multiprocessing
import os
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

import pandas as pd

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover - psutil is optional at runtime
    psutil = None

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - tqdm is optional
    # Fallback: create a no-op progress bar
    def tqdm(iterable, *args, **kwargs):
        return iterable


# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

INPUT_VORONOI_DIR = BASE_DIR / "outputs" / "voronoi_yearly_metrics"
OUTPUT_DIR = BASE_DIR / "outputs" / "priority_substations_analysis"
LOG_DIR = OUTPUT_DIR / "logs"
LOG_FILE = LOG_DIR / "priority_substations_analysis.log"

# Optional utility metadata (service territories) from GeoJSON
INPUT_SERVICE_TERRITORIES = BASE_DIR / "inputs" / "Retail_Service_Territories.geojson"

SCENARIOS: List[str] = ["S20", "S40", "S60", "S80", "S100"]
CHARGING_PROFILES: List[str] = [
    "regular",
    "smart_25",
    "smart_50",
    "smart_75",
    "smart_100",
]

REQUIRED_COLUMNS: List[str] = [
    "STATE",
    "state_fips",
    "scenario",
    "charging_profile",
    "year",
    "Voronoi_ID",
    "SERVICE",
    "annual_energy_kwh",
    "peak_kw",
]

OPTIONAL_COLUMNS: List[str] = [
    "tract_count",
    "block_count",
]

MAX_GB_PER_WORKER = 12
TOP_DECILE_THRESHOLD = 0.9
ROBUST_PRIORITY_THRESHOLD = 0.80
DEFERRAL_EPS = 1e-9

LOGGER_NAME = "priority_substations"


# ---------------------------------------------------------------------------
# Dataclasses for QA / summary
# ---------------------------------------------------------------------------

@dataclass
class ScenarioQASummary:
    scenario: str
    files_loaded: int = 0
    rows_loaded: int = 0
    rows_after_qc: int = 0
    service_id_mismatch_count: int = 0
    negative_annual_energy_fixed: int = 0
    negative_peak_kw_fixed: int = 0
    nan_annual_energy_filled: int = 0
    nan_peak_kw_filled: int = 0
    duplicate_groups_aggregated: int = 0


@dataclass
class DeferralSummary:
    rows_created: int = 0
    missing_baseline_keys: int = 0
    missing_managed_rows: Dict[str, int] | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rows_created": self.rows_created,
            "missing_baseline_keys": self.missing_baseline_keys,
            "missing_managed_rows": self.missing_managed_rows or {},
        }


# ---------------------------------------------------------------------------
# Logging utilities
# ---------------------------------------------------------------------------

def configure_logging(log_file: Path, *, file_mode: str = "a") -> logging.Logger:
    """
    Configure and return a module-level logger.

    Parameters
    ----------
    log_file : Path
        File path for log output.
    file_mode : str
        File mode for the FileHandler ("a" for append, "w" for overwrite).
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        # Logger already configured in this process
        return logger

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(processName)s - %(message)s"
    )

    file_handler = logging.FileHandler(log_file, mode=file_mode, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


# ---------------------------------------------------------------------------
# Parallelism utilities and service metadata
# ---------------------------------------------------------------------------

def compute_max_workers(measured_mem_per_worker_gb: Optional[float] = None) -> int:
    """
    Compute a safe max number of workers based on CPU and memory.
    Caps workers at 3 as requested (one per scenario).
    
    Parameters
    ----------
    measured_mem_per_worker_gb : float, optional
        Measured memory usage per worker in GB. If provided, uses this
        instead of the fixed MAX_GB_PER_WORKER estimate.
    """
    cpu_count = os.cpu_count() or 1
    max_workers_by_cpu = min(3, cpu_count)

    if psutil is None:
        # Fallback: no memory-based cap available
        return max_workers_by_cpu

    mem = psutil.virtual_memory()
    
    # Use measured memory if available, otherwise fall back to fixed estimate
    mem_per_worker_gb = measured_mem_per_worker_gb if measured_mem_per_worker_gb and measured_mem_per_worker_gb > 0 else MAX_GB_PER_WORKER
    
    if mem_per_worker_gb <= 0:
        return max_workers_by_cpu

    # Use available memory (not total) for more accurate calculation
    available_mem_gb = mem.available / (1024**3)
    # Reserve 10% for system
    available_mem_for_workers_gb = available_mem_gb * 0.90
    max_by_mem = max(int(available_mem_for_workers_gb / mem_per_worker_gb), 1)
    
    return max(1, min(max_workers_by_cpu, max_by_mem))


def load_service_metadata(path: Path) -> Optional[pd.DataFrame]:
    """
    Load optional utility / service territory metadata from a GeoJSON file.

    Expected structure (per Feature):
        properties.ID   -> service territory ID (string, should match SERVICE)
        properties.NAME -> utility name

    Returns
    -------
    pd.DataFrame with columns:
        SERVICE, service_name
    or None if file is missing or cannot be parsed.
    """
    logger = get_logger()

    if not path.exists():
        logger.warning(
            "Retail service territories GeoJSON not found at %s; "
            "SERVICE names will not be attached.",
            path,
        )
        return None

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:  # pragma: no cover - IO error path
        logger.warning(
            "Failed to read or parse %s for service metadata: %s",
            path,
            exc,
        )
        return None

    features = data.get("features", [])
    if not isinstance(features, list) or not features:
        logger.warning(
            "No 'features' array found in %s; SERVICE names will not be attached.",
            path,
        )
        return None

    records: List[Dict[str, Any]] = []
    for feat in features:
        props = feat.get("properties", {}) or {}
        service_id = str(props.get("ID", "")).strip()
        if not service_id:
            continue
        name = props.get("NAME")
        service_type = props.get("TYPE")
        holding_co = props.get("HOLDING_CO")
        records.append(
            {
                "SERVICE": service_id,
                "SERVICE_NAME": name,
                "SERVICE_TYPE": service_type,
                "SERVICE_HOLDING_CO": holding_co,
            }
        )

    if not records:
        logger.warning(
            "No usable service metadata records found in %s.", path
        )
        return None

    df_meta = pd.DataFrame.from_records(records).drop_duplicates(subset=["SERVICE"])
    logger.info(
        "Loaded %d unique service metadata records from %s.",
        df_meta.shape[0],
        path,
    )
    return df_meta


# ---------------------------------------------------------------------------
# Core loading and QA utilities
# ---------------------------------------------------------------------------

def _validate_columns(df: pd.DataFrame, source_path: Path) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        logger = get_logger()
        logger.error(
            "Missing required columns %s in file %s", missing, str(source_path)
        )
        raise ValueError(f"Missing required columns {missing} in file {source_path}")


def _standardize_id_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure key identifier columns are strings without surrounding whitespace."""
    for col in ("Voronoi_ID", "SERVICE", "state_fips"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    if "STATE" in df.columns:
        df["STATE"] = df["STATE"].astype(str).str.strip()
    return df


def _qa_service_territory_consistency(
    df: pd.DataFrame, qa: ScenarioQASummary
) -> pd.DataFrame:
    logger = get_logger()

    service_from_voronoi = df["Voronoi_ID"].astype(str).str.split("-", n=1).str[0]
    df["service_id_mismatch"] = service_from_voronoi != df["SERVICE"]
    mismatch_count = int(df["service_id_mismatch"].sum())
    qa.service_id_mismatch_count = mismatch_count

    if mismatch_count > 0:
        logger.warning(
            "SERVICE mismatch with Voronoi_ID prefix for %d rows (scenario=%s). "
            "Fixing SERVICE to match Voronoi_ID prefix (territory_id) and flagging "
            "'service_id_mismatch'.",
            mismatch_count,
            qa.scenario,
        )
        # Preserve original SERVICE for diagnostics
        if "SERVICE_original" not in df.columns:
            df["SERVICE_original"] = df["SERVICE"]
        mismatch_mask = df["service_id_mismatch"]
        df.loc[mismatch_mask, "SERVICE"] = service_from_voronoi.loc[mismatch_mask]

        # Log a small sample of the mismatches
        sample = (
            df.loc[mismatch_mask, ["STATE", "state_fips", "SERVICE_original", "SERVICE", "Voronoi_ID"]]
            .head(20)
            .to_dict(orient="records")
        )
        logger.warning("Sample SERVICE mismatches (up to 20 rows): %s", sample)

    return df


def _qa_numeric_columns(df: pd.DataFrame, qa: ScenarioQASummary) -> pd.DataFrame:
    logger = get_logger()

    # annual_energy_kwh
    df["annual_energy_kwh"] = pd.to_numeric(
        df["annual_energy_kwh"], errors="coerce"
    )
    nan_mask_energy = df["annual_energy_kwh"].isna()
    qa.nan_annual_energy_filled = int(nan_mask_energy.sum())
    if qa.nan_annual_energy_filled > 0:
        logger.warning(
            "Found %d NaN values in annual_energy_kwh (scenario=%s); setting to 0.",
            qa.nan_annual_energy_filled,
            qa.scenario,
        )
    df.loc[nan_mask_energy, "annual_energy_kwh"] = 0.0

    neg_mask_energy = df["annual_energy_kwh"] < 0
    qa.negative_annual_energy_fixed = int(neg_mask_energy.sum())
    if qa.negative_annual_energy_fixed > 0:
        logger.warning(
            "Found %d negative annual_energy_kwh values (scenario=%s); setting to 0.",
            qa.negative_annual_energy_fixed,
            qa.scenario,
        )
        df.loc[neg_mask_energy, "annual_energy_kwh"] = 0.0

    # peak_kw
    df["peak_kw"] = pd.to_numeric(df["peak_kw"], errors="coerce")
    nan_mask_peak = df["peak_kw"].isna()
    qa.nan_peak_kw_filled = int(nan_mask_peak.sum())
    if qa.nan_peak_kw_filled > 0:
        logger.warning(
            "Found %d NaN values in peak_kw (scenario=%s); setting to 0.",
            qa.nan_peak_kw_filled,
            qa.scenario,
        )
    df.loc[nan_mask_peak, "peak_kw"] = 0.0

    neg_mask_peak = df["peak_kw"] < 0
    qa.negative_peak_kw_fixed = int(neg_mask_peak.sum())
    if qa.negative_peak_kw_fixed > 0:
        logger.warning(
            "Found %d negative peak_kw values (scenario=%s); setting to 0.",
            qa.negative_peak_kw_fixed,
            qa.scenario,
        )
        df.loc[neg_mask_peak, "peak_kw"] = 0.0

    # Convenience metrics in native units
    df["peak_mw"] = df["peak_kw"] / 1000.0
    df["annual_energy_mwh"] = df["annual_energy_kwh"] / 1000.0

    # Aliases for Core Impact Metrics (Methodology: Delta P_peak and Delta E_annual)
    # The input metrics represent the yearly increase due to EV load.
    df["delta_P_peak_kw"] = df["peak_kw"]
    df["delta_E_annual_kwh"] = df["annual_energy_kwh"]

    return df


def _aggregate_duplicates(df: pd.DataFrame, qa: ScenarioQASummary) -> pd.DataFrame:
    """
    Ensure uniqueness for key:
        (scenario, charging_profile, year, SERVICE, Voronoi_ID)
    Aggregates duplicates by summing energy and taking max peak.
    """
    logger = get_logger()

    key_cols = ["scenario", "charging_profile", "year", "SERVICE", "Voronoi_ID"]
    duplicated_mask = df.duplicated(subset=key_cols, keep=False)
    if not duplicated_mask.any():
        return df

    # Count duplicate groups
    dup_groups = (
        df.loc[duplicated_mask, key_cols]
        .drop_duplicates()
        .shape[0]
    )
    qa.duplicate_groups_aggregated = int(dup_groups)
    logger.warning(
        "Found %d duplicate key groups in scenario=%s; aggregating by "
        "summing annual_energy_kwh and taking max peak_kw.",
        dup_groups,
        qa.scenario,
    )

    # Prepare aggregation dict
    agg_dict: Dict[str, Any] = {}
    for col in df.columns:
        if col in key_cols:
            continue
        elif col in ("annual_energy_kwh", "annual_energy_mwh"):
            agg_dict[col] = "sum"
        elif col in ("peak_kw", "peak_mw"):
            agg_dict[col] = "max"
        elif col == "service_id_mismatch":
            agg_dict[col] = "max"  # any mismatch flags the group
        else:
            agg_dict[col] = "first"

    grouped = df.groupby(key_cols, as_index=False).agg(agg_dict)

    # Recompute convenience numeric columns for safety
    grouped["peak_mw"] = grouped["peak_kw"] / 1000.0
    grouped["annual_energy_mwh"] = grouped["annual_energy_kwh"] / 1000.0

    # Recompute aliases after aggregation
    grouped["delta_P_peak_kw"] = grouped["peak_kw"]
    grouped["delta_E_annual_kwh"] = grouped["annual_energy_kwh"]

    return grouped


def _load_and_qc_scenario_with_memory(
    scenario: str, input_base: Path, log_file: Path
) -> Tuple[pd.DataFrame, ScenarioQASummary, List[str], float]:
    """
    Wrapper that measures peak memory usage during task execution.
    Returns (df, qa, missing_files, peak_memory_gb).
    """
    if psutil is not None:
        worker_process = psutil.Process()
        mem_before_gb = worker_process.memory_info().rss / (1024**3)
        peak_mem_gb = mem_before_gb
        
        # Sample memory at intervals during execution
        import threading
        
        stop_monitoring = threading.Event()
        
        def monitor_memory():
            nonlocal peak_mem_gb
            while not stop_monitoring.is_set():
                try:
                    current_mem_gb = worker_process.memory_info().rss / (1024**3)
                    if current_mem_gb > peak_mem_gb:
                        peak_mem_gb = current_mem_gb
                    time.sleep(0.2)  # Check every 200ms
                except Exception:
                    break
        
        monitor_thread = threading.Thread(target=monitor_memory, daemon=True)
        monitor_thread.start()
    else:
        mem_before_gb = 0.0
        peak_mem_gb = 0.0
        stop_monitoring = None
    
    try:
        result = load_and_qc_scenario(scenario, input_base, log_file)
    finally:
        if psutil is not None and stop_monitoring is not None:
            stop_monitoring.set()
            # Wait a bit for final measurement
            time.sleep(0.3)
            # Final check
            mem_after_gb = worker_process.memory_info().rss / (1024**3)
            peak_mem_gb = max(peak_mem_gb, mem_after_gb)
    
    if psutil is not None:
        # Calculate memory used (peak - initial)
        mem_used_gb = peak_mem_gb - mem_before_gb
    else:
        mem_used_gb = 0.0
    
    return (*result, mem_used_gb)


def load_and_qc_scenario(
    scenario: str, input_base: Path, log_file: Path
) -> Tuple[pd.DataFrame, ScenarioQASummary, List[str]]:
    """
    Worker entry point for each scenario:
        - Load all charging profiles across all states
        - Run QA checks
        - Compute convenience metrics and CUPI later at parent level

    Returns
    -------
    df : pd.DataFrame
        Scenario-level dataframe after QC.
    qa : ScenarioQASummary
        QA summary for this scenario.
    missing_files : list of str
        Human-readable descriptions of missing or unreadable files.
    """
    # Configure logging for worker process
    configure_logging(log_file, file_mode="a")
    logger = get_logger()

    qa = ScenarioQASummary(scenario=scenario)
    missing_files: List[str] = []

    scenario_dir = input_base / scenario
    if not scenario_dir.exists():
        msg = f"Scenario directory not found: {scenario_dir}"
        logger.error(msg)
        raise FileNotFoundError(msg)

    logger.info("Processing scenario %s in %s", scenario, scenario_dir)

    frames: List[pd.DataFrame] = []

    for charging_profile in CHARGING_PROFILES:
        profile_dir = scenario_dir / charging_profile
        if not profile_dir.exists():
            warning_msg = (
                f"Missing directory for scenario={scenario}, "
                f"charging_profile={charging_profile}: {profile_dir}"
            )
            logger.warning(warning_msg)
            missing_files.append(warning_msg)
            continue

        files = sorted(profile_dir.glob("voronoi_yearly_metrics_*.csv"))
        if not files:
            warning_msg = (
                f"No voronoi_yearly_metrics_*.csv files found for "
                f"scenario={scenario}, charging_profile={charging_profile} "
                f"in {profile_dir}"
            )
            logger.warning(warning_msg)
            missing_files.append(warning_msg)
            continue

        logger.info(
            "Found %d files for scenario=%s, charging_profile=%s",
            len(files),
            scenario,
            charging_profile,
        )

        for fpath in files:
            try:
                df_part = pd.read_csv(fpath)
            except Exception as exc:  # pragma: no cover - IO error path
                error_msg = f"Failed to read file {fpath}: {exc}"
                logger.error(error_msg)
                missing_files.append(error_msg)
                continue

            _validate_columns(df_part, fpath)
            qa.files_loaded += 1
            qa.rows_loaded += int(df_part.shape[0])

            # ID standardization
            df_part = _standardize_id_columns(df_part)

            frames.append(df_part)

    if not frames:
        logger.error("No data rows loaded for scenario=%s", scenario)
        raise ValueError(f"No data loaded for scenario {scenario}")

    df_scenario = pd.concat(frames, ignore_index=True)

    # Ensure required columns exist after concatenation
    _validate_columns(df_scenario, scenario_dir)

    # QA checks
    df_scenario = _qa_service_territory_consistency(df_scenario, qa)
    df_scenario = _qa_numeric_columns(df_scenario, qa)
    df_scenario = _aggregate_duplicates(df_scenario, qa)

    # Standardize types for scenario / charging_profile / year
    df_scenario["scenario"] = df_scenario["scenario"].astype(str).str.strip()
    df_scenario["charging_profile"] = (
        df_scenario["charging_profile"].astype(str).str.strip()
    )
    # year may be string or int; normalize to int where possible
    df_scenario["year"] = pd.to_numeric(df_scenario["year"], errors="coerce").astype(
        "Int64"
    )

    qa.rows_after_qc = int(df_scenario.shape[0])

    logger.info(
        "Finished loading scenario=%s: files_loaded=%d, rows_loaded=%d, "
        "rows_after_qc=%d",
        scenario,
        qa.files_loaded,
        qa.rows_loaded,
        qa.rows_after_qc,
    )

    return df_scenario, qa, missing_files


# ---------------------------------------------------------------------------
# CUPI computations
# ---------------------------------------------------------------------------

def compute_cupi(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute ranks, normalized ranks, and CUPI for each row.

    Ranking is done within each (scenario, charging_profile, year, SERVICE)
    group, descending by peak_kw and annual_energy_kwh.
    """
    logger = get_logger()

    if df.empty:
        logger.error("Input dataframe to compute_cupi is empty.")
        raise ValueError("Input dataframe to compute_cupi is empty.")

    def _rank_group(group: pd.DataFrame) -> pd.DataFrame:
        group = group.copy()
        n = len(group)

        # Deterministic ranks (1 = largest)
        group["rank_peak"] = group["peak_kw"].rank(
            method="min", ascending=False
        )
        group["rank_energy"] = group["annual_energy_kwh"].rank(
            method="min", ascending=False
        )

        if n > 1:
            denom = float(n - 1)
            group["rank_peak_norm"] = (group["rank_peak"] - 1.0) / denom
            group["rank_energy_norm"] = (group["rank_energy"] - 1.0) / denom
        else:
            # Single substation in territory-year-profile: normalized ranks are 0
            group["rank_peak_norm"] = 0.0
            group["rank_energy_norm"] = 0.0

        group["CUPI"] = 0.5 * group["rank_peak_norm"] + 0.5 * group["rank_energy_norm"]
        return group

    logger.info("Computing CUPI ranks within (scenario, charging_profile, year, SERVICE) groups.")

    df = df.copy()
    df = (
        df.groupby(
            ["scenario", "charging_profile", "year", "SERVICE"],
            group_keys=False,
        )
        .apply(_rank_group)
    )

    return df


# ---------------------------------------------------------------------------
# Deferral potential computations
# ---------------------------------------------------------------------------

def compute_deferral_potential(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, DeferralSummary]:
    """
    Compute deferral potential for managed charging profiles relative to
    the unmanaged 'regular' baseline for each
    (scenario, year, SERVICE, Voronoi_ID).
    
    Optimized version using vectorized pandas operations instead of Python loops.
    """
    logger = get_logger()
    logger.info("Computing deferral potential from managed charging profiles.")

    required_cols = [
        "scenario",
        "year",
        "SERVICE",
        "Voronoi_ID",
        "charging_profile",
        "peak_kw",
    ]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        logger.error(
            "Missing required columns for deferral computation: %s", missing_cols
        )
        raise ValueError(
            f"Missing required columns for deferral computation: {missing_cols}"
        )

    summary = DeferralSummary(missing_managed_rows={p: 0 for p in CHARGING_PROFILES})
    
    # Select only the columns we need for efficiency
    df_subset = df[required_cols].copy()
    
    # Pivot to wide format: one column per charging_profile
    # This is much faster than iterating through groups
    key_cols = ["scenario", "year", "SERVICE", "Voronoi_ID"]
    logger.info("Pivoting data to wide format for vectorized computation...")
    df_pivot = df_subset.pivot_table(
        index=key_cols,
        columns="charging_profile",
        values="peak_kw",
        aggfunc="first"  # Should be unique, but use first if duplicates
    )
    
    # Check for missing regular baseline
    if "regular" not in df_pivot.columns:
        logger.error("No 'regular' charging profile found in data")
        raise ValueError("Missing 'regular' baseline charging profile")
    
    # Get regular baseline
    peak_regular = df_pivot["regular"].copy()
    
    # Count missing baselines (where regular is NaN)
    summary.missing_baseline_keys = int(peak_regular.isna().sum())
    if summary.missing_baseline_keys > 0:
        logger.warning(
            "Found %d keys with missing 'regular' baseline",
            summary.missing_baseline_keys
        )
    
    # Only process keys that have a regular baseline
    valid_mask = peak_regular.notna()
    df_pivot_valid = df_pivot[valid_mask]
    peak_regular_valid = peak_regular[valid_mask]
    
    # Prepare list to collect results
    deferral_records = []
    
    # Process each managed profile
    for managed_profile in CHARGING_PROFILES:
        if managed_profile == "regular":
            continue
        
        if managed_profile not in df_pivot_valid.columns:
            logger.warning(
                "Managed profile '%s' not found in data",
                managed_profile
            )
            summary.missing_managed_rows[managed_profile] = int(len(df_pivot_valid))
            continue
        
        # Get managed peak values
        peak_managed = df_pivot_valid[managed_profile]
        
        # Find which keys have this managed profile
        has_managed = peak_managed.notna()
        
        # Count missing
        summary.missing_managed_rows[managed_profile] = int((~has_managed).sum())
        
        if not has_managed.any():
            continue
        
        # Compute deferral for keys that have both regular and managed
        peak_regular_subset = peak_regular_valid[has_managed]
        peak_managed_subset = peak_managed[has_managed]
        
        # Vectorized computation
        d_deferral = peak_regular_subset - peak_managed_subset
        denom = peak_regular_subset.replace(0, DEFERRAL_EPS)
        deferral_pct = d_deferral / denom
        
        # Parse managed share percentage
        managed_share_pct: Optional[float] = None
        if managed_profile.startswith("smart_"):
            try:
                managed_share_pct = float(managed_profile.split("_", 1)[1])
            except (IndexError, ValueError):
                managed_share_pct = None
        
        # Get index values for these rows
        index_subset = df_pivot_valid.index[has_managed]
        
        # Build records - convert to list for faster iteration
        scenarios = index_subset.get_level_values(0).tolist()
        years = index_subset.get_level_values(1).tolist()
        services = index_subset.get_level_values(2).tolist()
        sub_ids = index_subset.get_level_values(3).tolist()
        peak_regular_vals = peak_regular_subset.tolist()
        peak_managed_vals = peak_managed_subset.tolist()
        d_deferral_vals = d_deferral.tolist()
        deferral_pct_vals = deferral_pct.tolist()
        
        for i in range(len(scenarios)):
            deferral_records.append({
                "scenario": scenarios[i],
                "year": int(years[i]) if pd.notna(years[i]) else None,
                "SERVICE": services[i],
                "Voronoi_ID": sub_ids[i],
                "managed_profile": managed_profile,
                "managed_share_pct": managed_share_pct,
                "peak_kw_regular": float(peak_regular_vals[i]),
                "peak_kw_managed": float(peak_managed_vals[i]),
                "D_deferral_kw": float(d_deferral_vals[i]),
                "deferral_pct": float(deferral_pct_vals[i]),
            })
    
    df_deferral = pd.DataFrame.from_records(deferral_records)
    summary.rows_created = int(df_deferral.shape[0])

    logger.info(
        "Created %d deferral rows; missing_baseline_keys=%d",
        summary.rows_created,
        summary.missing_baseline_keys,
    )

    return df_deferral, summary


# ---------------------------------------------------------------------------
# Robustness computations
# ---------------------------------------------------------------------------

def compute_robustness(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each (year, SERVICE, Voronoi_ID), compute robustness across all
    available scenario x charging_profile combinations using CUPI.
    
    Optimized version using vectorized pandas operations instead of Python loops.
    """
    logger = get_logger()
    logger.info("Computing robustness metrics based on CUPI.")

    required_cols = [
        "scenario",
        "charging_profile",
        "year",
        "SERVICE",
        "Voronoi_ID",
        "CUPI",
    ]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        logger.error(
            "Missing required columns for robustness computation: %s", missing_cols
        )
        raise ValueError(
            f"Missing required columns for robustness computation: {missing_cols}"
        )

    df_cupi = df[required_cols].copy()
    df_cupi["is_top10"] = df_cupi["CUPI"] >= TOP_DECILE_THRESHOLD

    # Vectorized aggregation - much faster than Python loop
    grouped = df_cupi.groupby(["year", "SERVICE", "Voronoi_ID"], as_index=False)
    
    # Compute aggregations in one vectorized operation
    df_robust = grouped.agg({
        "is_top10": ["sum", "count"]
    })
    
    # Flatten column names
    df_robust.columns = ["year", "SERVICE", "Voronoi_ID", "robust_hits", "robust_total"]
    
    # Convert to int (matching original logic)
    df_robust["robust_hits"] = df_robust["robust_hits"].astype(int)
    df_robust["robust_total"] = df_robust["robust_total"].astype(int)
    
    # Vectorized computation of derived columns (same logic as original)
    denom = df_robust["robust_total"].replace(0, 1)  # Avoid division by zero (same as original: denom = robust_total if robust_total > 0 else 1)
    df_robust["robust_score"] = df_robust["robust_hits"] / denom.astype(float)
    
    # Vectorized boolean operations (same logic as original)
    df_robust["is_priority_top10_all"] = (
        (df_robust["robust_total"] > 0) & 
        (df_robust["robust_hits"] == df_robust["robust_total"])
    )
    df_robust["is_priority_top10_80pct"] = (
        df_robust["robust_score"] >= ROBUST_PRIORITY_THRESHOLD
    )
    
    # Convert year to int where possible (matching original logic)
    df_robust["year"] = pd.to_numeric(df_robust["year"], errors="coerce").astype("Int64")
    # Convert None to None for years (matching original: int(year) if pd.notna(year) else None)
    # Int64 already handles NaN as None in the output
    
    # Convert boolean columns to bool type (matching original)
    df_robust["is_priority_top10_all"] = df_robust["is_priority_top10_all"].astype(bool)
    df_robust["is_priority_top10_80pct"] = df_robust["is_priority_top10_80pct"].astype(bool)
    
    # Reorder columns to match original output format
    df_robust = df_robust[[
        "year", "SERVICE", "Voronoi_ID", "robust_hits", 
        "robust_total", "robust_score", 
        "is_priority_top10_all", "is_priority_top10_80pct"
    ]]

    logger.info(
        "Robustness computed for %d unique (year, SERVICE, Voronoi_ID) combos.",
        df_robust.shape[0],
    )

    return df_robust


# ---------------------------------------------------------------------------
# Output partitioning and human-readable summary
# ---------------------------------------------------------------------------


def write_cupi_partitioned_by_scenario_and_service(
    df: pd.DataFrame, output_base: Path
) -> Dict[str, Any]:
    """
    For each scenario, create a folder and within it write one CUPI CSV per SERVICE.
    Also return simple per-scenario metadata summaries.
    """
    logger = get_logger()
    base_dir = output_base / "cupi_by_scenario"
    base_dir.mkdir(parents=True, exist_ok=True)

    metadata: Dict[str, Any] = {}

    for scenario in SCENARIOS:
        df_s = df[df["scenario"] == scenario]
        if df_s.empty:
            continue

        scen_dir = base_dir / scenario
        scen_dir.mkdir(parents=True, exist_ok=True)

        scen_meta: Dict[str, Any] = {
            "scenario": scenario,
            "utilities": {},
            "total_rows": int(df_s.shape[0]),
        }

        for service, df_us in df_s.groupby("SERVICE"):
            safe_service = str(service).replace(os.sep, "_")
            file_path = scen_dir / f"cupi_{scenario}_{safe_service}.csv"
            df_us.to_csv(file_path, index=False)

            # Utility-level metadata
            service_name = df_us.get("SERVICE_NAME")
            service_name_val = None
            if service_name is not None:
                # Take first non-null name if available
                non_null_names = service_name.dropna().unique()
                service_name_val = str(non_null_names[0]) if len(non_null_names) > 0 else None

            scen_meta["utilities"][str(service)] = {
                "SERVICE_NAME": service_name_val,
                "rows": int(df_us.shape[0]),
                "years": sorted(
                    [int(y) for y in df_us["year"].dropna().unique().tolist()]
                ),
                "charging_profiles": sorted(
                    df_us["charging_profile"].dropna().unique().tolist()
                ),
                "CUPI_min": float(df_us["CUPI"].min()),
                "CUPI_max": float(df_us["CUPI"].max()),
            }

        # Write scenario-level metadata JSON
        meta_path = scen_dir / f"cupi_metadata_{scenario}.json"
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(scen_meta, f, indent=2)

        metadata[scenario] = scen_meta
        logger.info(
            "Wrote CUPI partitioned files and metadata for scenario %s in %s",
            scenario,
            scen_dir,
        )

    return metadata


def write_deferral_partitioned_by_scenario_and_year(
    df_deferral: pd.DataFrame, output_base: Path
) -> Dict[str, Any]:
    """
    For deferral potential, create per-scenario, per-year CSV files, plus
    per-scenario metadata summaries.
    """
    logger = get_logger()
    base_dir = output_base / "deferral_by_scenario"
    base_dir.mkdir(parents=True, exist_ok=True)

    metadata: Dict[str, Any] = {}

    for scenario in SCENARIOS:
        df_s = df_deferral[df_deferral["scenario"] == scenario]
        if df_s.empty:
            continue

        scen_dir = base_dir / scenario
        scen_dir.mkdir(parents=True, exist_ok=True)

        scen_meta: Dict[str, Any] = {
            "scenario": scenario,
            "years": {},
            "total_rows": int(df_s.shape[0]),
        }

        for year, df_sy in df_s.groupby("year"):
            year_int = int(year) if pd.notna(year) else None
            safe_year = "NA" if year_int is None else str(year_int)
            file_path = scen_dir / f"deferral_{scenario}_{safe_year}.csv"
            df_sy.to_csv(file_path, index=False)

            scen_meta["years"][safe_year] = {
                "rows": int(df_sy.shape[0]),
                "managed_profiles": sorted(
                    df_sy["managed_profile"].dropna().unique().tolist()
                ),
                "deferral_pct_min": float(df_sy["deferral_pct"].min()),
                "deferral_pct_max": float(df_sy["deferral_pct"].max()),
                "mean_deferral_pct": float(df_sy["deferral_pct"].mean()),
            }

        meta_path = scen_dir / f"deferral_metadata_{scenario}.json"
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(scen_meta, f, indent=2)

        metadata[scenario] = scen_meta
        logger.info(
            "Wrote deferral partitioned files and metadata for scenario %s in %s",
            scenario,
            scen_dir,
        )

    return metadata


def write_core_impact_pivot_by_scenario(
    df: pd.DataFrame, output_base: Path
) -> Dict[str, Any]:
    """
    For Core Impact Metrics (delta_P_peak_kw, delta_E_annual_kwh), write
    per-scenario, per-profile CSVs.
    Each file contains columns for peak and energy for all years.
    """
    logger = get_logger()
    base_dir = output_base / "core_impact_by_scenario"
    base_dir.mkdir(parents=True, exist_ok=True)

    metadata: Dict[str, Any] = {}

    for scenario in SCENARIOS:
        df_s = df[df["scenario"] == scenario]
        if df_s.empty:
            continue

        scen_dir = base_dir / scenario
        scen_dir.mkdir(parents=True, exist_ok=True)

        # Ensure years are numeric for pivot
        df_s = df_s.copy()
        df_s["year"] = pd.to_numeric(df_s["year"], errors="coerce")

        # Build a mapping of SERVICE -> SERVICE_NAME (if available)
        service_name_map: Dict[str, Any] = {}
        if "SERVICE_NAME" in df_s.columns:
            tmp = df_s[["SERVICE", "SERVICE_NAME"]].dropna().drop_duplicates()
            service_name_map = dict(zip(tmp["SERVICE"], tmp["SERVICE_NAME"]))

        # Iterate over each charging profile
        profiles = sorted(df_s["charging_profile"].dropna().unique())
        
        scen_meta = {
            "scenario": scenario,
            "substations": int(
                df_s[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
            ),
            "profiles_generated": profiles,
        }

        for profile in profiles:
            df_p = df_s[df_s["charging_profile"] == profile]
            
            # Pivot delta_P_peak_kw
            p_pivot = df_p.pivot_table(
                index=["SERVICE", "Voronoi_ID"],
                columns="year",
                values="delta_P_peak_kw",
                aggfunc="first" 
            ).sort_index(axis=1)
            
            # Rename columns: e.g. 2025 -> peak_kw_2025
            p_pivot.columns = [f"peak_kw_{col}" for col in p_pivot.columns]
            
            # Pivot delta_E_annual_kwh
            e_pivot = df_p.pivot_table(
                index=["SERVICE", "Voronoi_ID"],
                columns="year",
                values="delta_E_annual_kwh",
                aggfunc="first"
            ).sort_index(axis=1)
            
            # Rename columns: e.g. 2025 -> annual_kwh_2025
            e_pivot.columns = [f"annual_kwh_{col}" for col in e_pivot.columns]
            
            # Combine
            combined = p_pivot.join(e_pivot, how="outer").reset_index()
            
            # Attach SERVICE_NAME column if available
            if service_name_map:
                combined.insert(1, "SERVICE_NAME", combined["SERVICE"].map(service_name_map))

            # Save
            file_path = scen_dir / f"{profile}.csv"
            combined.to_csv(file_path, index=False)

        # Scenario-level metadata
        meta_path = scen_dir / f"core_impact_metadata_{scenario}.json"
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(scen_meta, f, indent=2)

        metadata[scenario] = scen_meta
        logger.info(
            "Wrote core impact per-profile files and metadata for scenario %s in %s",
            scenario,
            scen_dir,
        )

    return metadata


def write_human_readable_summary(
    df_all: pd.DataFrame,
    df_deferral: pd.DataFrame,
    df_robust: pd.DataFrame,
    output_base: Path,
) -> None:
    """
    Create a human-readable text summary that synthesizes key results for
    power systems engineers.
    """
    logger = get_logger()
    summary_path = output_base / "priority_substations_summary.txt"

    lines: List[str] = []
    lines.append("Priority Substations Analysis – Summary")
    lines.append("=======================================")
    lines.append("")

    # Overall counts
    total_rows = df_all.shape[0]
    unique_substations = df_all[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
    years = sorted([int(y) for y in df_all["year"].dropna().unique().tolist()])

    lines.append(f"Total scenario×charging_profile×year×substation records: {total_rows}")
    lines.append(f"Unique substations (SERVICE–Voronoi_ID pairs): {unique_substations}")
    lines.append(f"Years covered: {', '.join(str(y) for y in years)}")
    lines.append("")

    # Per-scenario overview
    for scenario in SCENARIOS:
        df_s = df_all[df_all["scenario"] == scenario]
        if df_s.empty:
            continue

        lines.append(f"Scenario {scenario}")
        lines.append("-" * (len("Scenario ") + len(scenario)))

        util_count = df_s["SERVICE"].nunique()
        sub_count = df_s[["SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]

        lines.append(f"  Utilities (SERVICE territories): {util_count}")
        lines.append(f"  Substations (Voronoi polygons): {sub_count}")

        # CUPI distribution
        cupi = df_s["CUPI"]
        lines.append(
            f"  CUPI distribution: min={cupi.min():.3f}, "
            f"mean={cupi.mean():.3f}, max={cupi.max():.3f}"
        )
        top10 = (cupi >= TOP_DECILE_THRESHOLD).sum()
        lines.append(
            f"  Substation-scenario-profile records in top decile (CUPI >= {TOP_DECILE_THRESHOLD:.1f}): {top10}"
        )

        # Deferral overview
        df_def_s = df_deferral[df_deferral["scenario"] == scenario]
        if not df_def_s.empty:
            lines.append("  Managed charging deferral summary (relative to regular):")
            lines.append(
                f"    Total deferral records: {df_def_s.shape[0]}"
            )
            # Group by managed profile
            for mprof, df_mp in df_def_s.groupby("managed_profile"):
                mean_pct = df_mp["deferral_pct"].mean()
                max_pct = df_mp["deferral_pct"].max()
                lines.append(
                    f"    {mprof}: mean deferral_pct={mean_pct:.3f}, "
                    f"max deferral_pct={max_pct:.3f}, records={df_mp.shape[0]}"
                )

        # Robustness overview
        df_rob_s = df_robust.merge(
            df_s[["year", "SERVICE", "Voronoi_ID"]].drop_duplicates(),
            on=["year", "SERVICE", "Voronoi_ID"],
            how="inner",
        )
        if not df_rob_s.empty:
            n_all = df_rob_s["is_priority_top10_all"].sum()
            n_80 = df_rob_s["is_priority_top10_80pct"].sum()
            lines.append("  Robust priority substations:")
            lines.append(
                f"    Strict (top decile across all available combinations): {int(n_all)}"
            )
            lines.append(
                f"    Soft (top decile in >= 80% of combinations): {int(n_80)}"
            )

        lines.append("")

    with summary_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    logger.info("Wrote human-readable summary to %s", summary_path)

def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = configure_logging(LOG_FILE, file_mode="w")
    logger.info("Starting priority_substations_analysis.")

    scenario_results: Dict[str, Dict[str, Any]] = {}
    all_missing_files: List[str] = []
    dataframes: List[pd.DataFrame] = []

    # Prepare job arguments for parallel processing
    job_args = [
        (scenario, INPUT_VORONOI_DIR, LOG_FILE)
        for scenario in SCENARIOS
    ]

    # Measure memory usage of first task in an actual worker process to determine optimal worker count
    measured_mem_per_worker_gb: Optional[float] = None
    if len(job_args) > 0 and psutil is not None:
        logger.info("Measuring memory usage of first task in worker process to determine optimal worker count...")
        try:
            # Use a single worker process to measure actual worker memory usage
            ctx = multiprocessing.get_context("spawn")
            
            # Process first scenario in a worker to measure its memory usage
            with ctx.Pool(processes=1) as pool:
                first_result_with_mem = pool.apply(_load_and_qc_scenario_with_memory, job_args[0])
            
            # Unpack result: (df, qa, missing_files, mem_used_gb)
            df_scenario, qa_summary, missing_files, mem_used_gb = first_result_with_mem
            
            # Estimate per-worker memory (use measured delta, with minimum)
            # Add 20% safety margin for worker process overhead and data transfer
            measured_mem_per_worker_gb = max(mem_used_gb * 1.2, 0.1)  # At least 0.1 GB
            logger.info(
                "Measured memory usage in worker process: %.2f GB per worker (raw: %.2f GB). Using this to determine optimal worker count.",
                measured_mem_per_worker_gb,
                mem_used_gb
            )
            # Store first result
            scenario_results[SCENARIOS[0]] = {"qa": asdict(qa_summary)}
            all_missing_files.extend(missing_files)
            dataframes.append(df_scenario)
            # Remove first job from list since we already processed it
            job_args = job_args[1:]
        except Exception as exc:
            logger.warning(
                "Failed to measure memory usage of first task: %s. Falling back to fixed estimate.",
                exc
            )
            measured_mem_per_worker_gb = None

    max_workers = compute_max_workers(measured_mem_per_worker_gb)
    
    # Log memory information if available
    if psutil is not None:
        mem = psutil.virtual_memory()
        available_mem_gb = mem.available / (1024**3)
        mem_source = "measured" if measured_mem_per_worker_gb else "estimated"
        mem_value = measured_mem_per_worker_gb if measured_mem_per_worker_gb else MAX_GB_PER_WORKER
        logger.info(
            "Available memory: %.2f GB, %s memory per worker: %.2f GB, using up to %d parallel workers for scenarios.",
            available_mem_gb,
            mem_source,
            mem_value,
            max_workers,
        )
    else:
        logger.info("Using up to %d parallel workers for scenarios.", max_workers)

    # Process remaining scenarios in parallel if any
    if job_args:
        # Use multiprocessing.Pool with spawn context (like tract_to_voronoi_profiles.py)
        ctx = multiprocessing.get_context("spawn")
        with ctx.Pool(processes=max_workers) as pool:
            # Process scenarios in parallel with progress tracking
            remaining_results = list(
                tqdm(
                    pool.starmap(load_and_qc_scenario, job_args),
                    total=len(job_args),
                    desc="Processing Scenarios",
                )
            )
        
        # Process remaining results
        for i, (scenario, _, _) in enumerate(job_args):
            try:
                df_scenario, qa_summary, missing_files = remaining_results[i]
            except Exception as exc:
                logger.error(
                    "Error while processing scenario %s: %s", scenario, exc
                )
                raise

            logger.info(
                "Scenario %s completed; rows_after_qc=%d",
                scenario,
                qa_summary.rows_after_qc,
            )

            scenario_results[scenario] = {
                "qa": asdict(qa_summary),
            }
            all_missing_files.extend(missing_files)
            dataframes.append(df_scenario)

    if not dataframes:
        logger.error("No scenario data loaded; aborting.")
        raise RuntimeError("No scenario data loaded.")

    df_all = pd.concat(dataframes, ignore_index=True)
    logger.info("Concatenated dataframe shape: %s", df_all.shape)

    # Attach optional service metadata (utility names) if available
    service_meta_df = load_service_metadata(INPUT_SERVICE_TERRITORIES)
    if service_meta_df is not None:
        df_all = df_all.merge(
            service_meta_df,
            on="SERVICE",
            how="left",
        )

    # Compute CUPI rankings
    df_all = compute_cupi(df_all)

    # Compute deferral potential
    df_deferral, deferral_summary = compute_deferral_potential(df_all)

    # Compute robustness metrics
    df_robust = compute_robustness(df_all)

    # ------------------------------------------------------------------
    # Write outputs
    # ------------------------------------------------------------------
    cupi_path = OUTPUT_DIR / "cupi_all.csv"
    deferral_path = OUTPUT_DIR / "deferral_potential.csv"
    robust_path = OUTPUT_DIR / "priority_robustness_top10.csv"
    summary_path = OUTPUT_DIR / "run_summary.json"

    logger.info("Writing CUPI results to %s", cupi_path)
    df_all.to_csv(cupi_path, index=False)

    logger.info("Writing deferral potential results to %s", deferral_path)
    df_deferral.to_csv(deferral_path, index=False)

    logger.info("Writing robustness results to %s", robust_path)
    df_robust.to_csv(robust_path, index=False)

    # ------------------------------------------------------------------
    # Additional partitioned outputs and summaries
    # ------------------------------------------------------------------
    cupi_partition_meta = write_cupi_partitioned_by_scenario_and_service(
        df_all, OUTPUT_DIR
    )
    deferral_partition_meta = write_deferral_partitioned_by_scenario_and_year(
        df_deferral, OUTPUT_DIR
    )
    core_impact_meta = write_core_impact_pivot_by_scenario(df_all, OUTPUT_DIR)

    # Human-readable text summary for power systems engineers
    write_human_readable_summary(df_all, df_deferral, df_robust, OUTPUT_DIR)

    # Run summary JSON
    run_summary: Dict[str, Any] = {
        "total_rows": int(df_all.shape[0]),
        "scenarios": scenario_results,
        "deferral": deferral_summary.to_dict(),
        "robustness": {
            "rows": int(df_robust.shape[0]),
            "unique_year_service_substations": int(
                df_robust[["year", "SERVICE", "Voronoi_ID"]].drop_duplicates().shape[0]
            ),
        },
        "cupi_partition_metadata": cupi_partition_meta,
        "deferral_partition_metadata": deferral_partition_meta,
        "core_impact_metadata": core_impact_meta,
        "missing_files": all_missing_files,
    }

    logger.info("Writing run summary to %s", summary_path)
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(run_summary, f, indent=2)

    logger.info("priority_substations_analysis completed successfully.")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()


