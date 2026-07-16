"""
Propensity Factor Fitting - Python Prep Script
Computes NEW PF_i, R_guess, bounds, K_i, EV_target_i and creates MATLAB-ready inputs.

Run: python propensity_factor_fitting.py
"""

from __future__ import annotations

import logging
import math
import os
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent
INPUTS_DIR = PROJECT_ROOT / "inputs"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
INTERMEDIATE_DIR = PROJECT_ROOT / "intermediate"
LOGS_DIR = INTERMEDIATE_DIR / "logs"
MATLAB_INPUTS_DIR = INTERMEDIATE_DIR / "matlab_inputs"

# Fixed parameters
W_INC = 0.25
W_EDU = 0.25
W_NEIGH = 0.10
W_STATE = 0.40
W_BASIC = 0.0
W_INTER = 0.5
W_ADV = 1.0
R_MIN = 0.05
R_MAX = 0.5
T_HALF = 2037.5
TARGET_YEAR = 2050
NEIGH_YEAR = 2023
NEIGH_MAX_DIST_KM = 100.0

# Validate weights sum to 1
assert abs(W_INC + W_EDU + W_NEIGH + W_STATE - 1.0) < 1e-6, "PF weights must sum to 1"

# Scenarios
# Must match available target files: outputs/tract_targets_S{scenario}.csv
SCENARIOS = [20, 40, 60, 80, 100]

# -----------------------------------------------------------------------------
# Logging setup
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "propensity_fitting.log"),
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


def standardize_county_id(raw: object) -> Optional[str]:
    """Standardize county ID to 5-digit FIPS."""
    s = _to_str(raw)
    if s is None:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 0:
        return None
    if len(digits) > 5:
        digits = digits[-5:]
    return digits.zfill(5)


def standardize_state_fips(raw: object) -> Optional[str]:
    """Standardize state FIPS to 2-digit."""
    s = _to_str(raw)
    if s is None:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 0:
        return None
    if len(digits) > 2:
        digits = digits[-2:]
    return digits.zfill(2)


def clamp(x: float, lb: float = 0.0, ub: float = 1.0) -> float:
    """Clamp value to [lb, ub]."""
    return max(lb, min(ub, x))


STATE_FIPS_TO_NAME: Dict[str, str] = {
    "01": "Alabama", "02": "Alaska", "04": "Arizona", "05": "Arkansas",
    "06": "California", "08": "Colorado", "09": "Connecticut", "10": "Delaware",
    "11": "District of Columbia", "12": "Florida", "13": "Georgia", "15": "Hawaii",
    "16": "Idaho", "17": "Illinois", "18": "Indiana", "19": "Iowa",
    "20": "Kansas", "21": "Kentucky", "22": "Louisiana", "23": "Maine",
    "24": "Maryland", "25": "Massachusetts", "26": "Michigan", "27": "Minnesota",
    "28": "Mississippi", "29": "Missouri", "30": "Montana", "31": "Nebraska",
    "32": "Nevada", "33": "New Hampshire", "34": "New Jersey", "35": "New Mexico",
    "36": "New York", "37": "North Carolina", "38": "North Dakota", "39": "Ohio",
    "40": "Oklahoma", "41": "Oregon", "42": "Pennsylvania", "44": "Rhode Island",
    "45": "South Carolina", "46": "South Dakota", "47": "Tennessee", "48": "Texas",
    "49": "Utah", "50": "Vermont", "51": "Virginia", "53": "Washington",
    "54": "West Virginia", "55": "Wisconsin", "56": "Wyoming",
    # Territories
    "60": "American Samoa", "66": "Guam", "69": "Northern Mariana Islands",
    "72": "Puerto Rico", "78": "Virgin Islands",
}


# -----------------------------------------------------------------------------
# File validation
# -----------------------------------------------------------------------------


def validate_file(path: Path, required_columns: list[str]) -> None:
    """Validate file exists and has required columns."""
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    df = pd.read_csv(path, nrows=0)
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"File {path} missing required columns: {missing}")


# -----------------------------------------------------------------------------
# Data loading
# -----------------------------------------------------------------------------


def load_population() -> pd.DataFrame:
    """Load population data and derive tract/county/state IDs."""
    path = INPUTS_DIR / "population_census_tract.csv"
    logger.info(f"Loading population from {path}")
    validate_file(path, ["Tract ID"])
    
    df = pd.read_csv(path, dtype={"Tract ID": str})
    df["tract_id"] = df["Tract ID"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    df["state_id"] = df["tract_id"].str.slice(0, 2)
    df["county_id"] = df["tract_id"].str.slice(0, 5)
    df["state_name"] = df["state_id"].map(STATE_FIPS_TO_NAME)
    
    # Check for invalid state IDs (e.g. territories not in map)
    if df["state_name"].isna().any():
        bad_tracts = df[df["state_name"].isna()]["tract_id"].unique()
        logger.warning(f"Found {len(bad_tracts)} tracts with unknown state_id (e.g. {bad_tracts[:5]}). Dropping them.")
        df = df[df["state_name"].notna()].copy()
    
    return df[["tract_id", "county_id", "state_id", "state_name"]].drop_duplicates()


def load_income() -> pd.DataFrame:
    """Load household income data and compute r_inc."""
    path = INPUTS_DIR / "household_income_census_tract.csv"
    logger.info(f"Loading income from {path}")
    
    required_cols = [
        "Tract ID",
        "Estimate  Households  Total",
        "Estimate  Households  Total  Less than $10,000",
        "Estimate  Households  Total  $10,000 to $14,999",
        "Estimate  Households  Total  $15,000 to $24,999",
        "Estimate  Households  Total  $25,000 to $34,999",
        "Estimate  Households  Total  $35,000 to $49,999",
        "Estimate  Households  Total  $50,000 to $74,999",
        "Estimate  Households  Total  $75,000 to $99,999",
        "Estimate  Households  Total  $100,000 to $149,999",
        "Estimate  Households  Total  $150,000 to $199,999",
        "Estimate  Households  Total  $200,000 or more",
    ]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"Tract ID": str})
    df["tract_id"] = df["Tract ID"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    # Income brackets
    low_cols = [
        "Estimate  Households  Total  Less than $10,000",
        "Estimate  Households  Total  $10,000 to $14,999",
        "Estimate  Households  Total  $15,000 to $24,999",
        "Estimate  Households  Total  $25,000 to $34,999",
        "Estimate  Households  Total  $35,000 to $49,999",
    ]
    mid_cols = [
        "Estimate  Households  Total  $50,000 to $74,999",
        "Estimate  Households  Total  $75,000 to $99,999",
    ]
    high_cols = [
        "Estimate  Households  Total  $100,000 to $149,999",
        "Estimate  Households  Total  $150,000 to $199,999",
        "Estimate  Households  Total  $200,000 or more",
    ]
    
    df["H_low"] = df[low_cols].sum(axis=1)
    df["H_mid"] = df[mid_cols].sum(axis=1)
    df["H_high"] = df[high_cols].sum(axis=1)
    df["H_total"] = df["Estimate  Households  Total"]
    
    # Compute proportions
    df["P_low"] = np.where(df["H_total"] > 0, df["H_low"] / df["H_total"], 0.0)
    df["P_mid"] = np.where(df["H_total"] > 0, df["H_mid"] / df["H_total"], 0.0)
    df["P_high"] = np.where(df["H_total"] > 0, df["H_high"] / df["H_total"], 0.0)
    
    # r_inc = 0.0*P_low + 0.5*P_mid + 1.0*P_high
    df["r_inc"] = df.apply(lambda row: clamp(0.0 * row["P_low"] + 0.5 * row["P_mid"] + 1.0 * row["P_high"]), axis=1)
    df["r_inc_imputed"] = False
    
    return df[["tract_id", "H_total", "r_inc", "r_inc_imputed"]]


def load_education() -> pd.DataFrame:
    """Load education data and compute r_edu at county level."""
    path = INPUTS_DIR / "education_level_count.csv"
    logger.info(f"Loading education from {path}")
    
    required_cols = [
        "County ID",
        "Estimate Total   25 years and over",
        "Estimate Total   25 years and over Less than 9th grade",
        "Estimate Total   25 years and over 9th to 12th grade, no diploma",
        "Estimate Total   25 years and over High school graduate (includes equivalency)",
        "Estimate Total   25 years and over Some college, no degree",
        "Estimate Total   25 years and over Associate's degree",
        "Estimate Total   25 years and over Bachelor's degree",
        "Estimate Total   25 years and over Graduate or professional degree",
    ]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"County ID": str})
    df["county_id"] = df["County ID"].apply(standardize_county_id)
    df = df[df["county_id"].notna()].copy()
    
    # Education tiers (age 25+)
    df["Total25"] = df["Estimate Total   25 years and over"]
    df["Basic"] = (
        df["Estimate Total   25 years and over Less than 9th grade"]
        + df["Estimate Total   25 years and over 9th to 12th grade, no diploma"]
    )
    df["Inter"] = (
        df["Estimate Total   25 years and over High school graduate (includes equivalency)"]
        + df["Estimate Total   25 years and over Some college, no degree"]
        + df["Estimate Total   25 years and over Associate's degree"]
    )
    df["Adv"] = (
        df["Estimate Total   25 years and over Bachelor's degree"]
        + df["Estimate Total   25 years and over Graduate or professional degree"]
    )
    
    # Proportions
    df["P_basic"] = np.where(df["Total25"] > 0, df["Basic"] / df["Total25"], 0.0)
    df["P_inter"] = np.where(df["Total25"] > 0, df["Inter"] / df["Total25"], 0.0)
    df["P_adv"] = np.where(df["Total25"] > 0, df["Adv"] / df["Total25"], 0.0)
    
    # r_edu = 0.0*P_basic + 0.5*P_inter + 1.0*P_adv
    df["r_edu"] = df.apply(
        lambda row: clamp(0.0 * row["P_basic"] + 0.5 * row["P_inter"] + 1.0 * row["P_adv"]), axis=1
    )
    df["r_edu_imputed"] = False
    
    return df[["county_id", "r_edu", "r_edu_imputed"]]


def load_state_incentives() -> pd.DataFrame:
    """Load state incentive scores and compute r_state."""
    path = INPUTS_DIR / "ev_incentive_scores.xlsx"
    logger.info(f"Loading state incentives from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    df = pd.read_excel(path)
    if "State" not in df.columns or "Score" not in df.columns:
        raise ValueError(f"File {path} missing required columns: State, Score")
    
    df["state_name"] = df["State"].astype(str).str.strip()
    df["Score"] = pd.to_numeric(df["Score"], errors="coerce")
    df = df[df["Score"].notna()].copy()
    
    # r_state = Score / 100, clamped
    df["r_state"] = df["Score"].apply(lambda x: clamp(x / 100.0))
    df["r_state_imputed"] = False
    
    return df[["state_name", "r_state", "r_state_imputed"]]


def load_neighborhood() -> pd.DataFrame:
    """Load neighborhood effect data (year=2023, max_distance_km=100.0)."""
    path = OUTPUTS_DIR / "tract_neighborhood_effect_2023.csv"
    logger.info(f"Loading neighborhood from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    required_cols = ["tract_id", "year", "max_distance_km", "r_neigh"]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    # Filter to year=2023, max_distance_km=100.0
    df = df[(df["year"] == NEIGH_YEAR) & (df["max_distance_km"] == NEIGH_MAX_DIST_KM)].copy()
    
    df["r_neigh"] = df["r_neigh"].apply(lambda x: clamp(x))
    df["r_neigh_imputed"] = False
    
    return df[["tract_id", "r_neigh", "r_neigh_imputed"]]


def load_historic() -> pd.DataFrame:
    """Load historic EV adoption data."""
    path = OUTPUTS_DIR / "ev_tract_historic_long.csv"
    logger.info(f"Loading historic data from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    validate_file(path, ["tract_id", "year"])
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    
    # Fleet denominator (fixed as 2024 tract fleet after the pipeline fix)
    if "V_i" in df.columns:
        df["fleet_total_2024"] = pd.to_numeric(df["V_i"], errors="coerce")
    elif "fleet_total_2024" in df.columns:
        df["fleet_total_2024"] = pd.to_numeric(df["fleet_total_2024"], errors="coerce")
    else:
        raise ValueError(f"File {path} must have 'V_i' (fleet) or 'fleet_total_2024' column")

    # Prefer A_i_y, compute if missing
    if "A_i_y" in df.columns:
        df["y_obs"] = df["A_i_y"].apply(lambda x: clamp(x))
    elif "EV_i_y" in df.columns:
        df["y_obs"] = (df["EV_i_y"] / df["fleet_total_2024"]).apply(lambda x: clamp(x))
    else:
        raise ValueError(f"File {path} must have either A_i_y or EV_i_y column")
    
    # Filter valid observations
    df = df[(df["fleet_total_2024"] > 0) & df["y_obs"].notna()].copy()
    
    return df[["tract_id", "year", "fleet_total_2024", "y_obs"]]


def load_scenario_targets(scenario: int) -> pd.DataFrame:
    """Load scenario target file."""
    path = OUTPUTS_DIR / f"tract_targets_S{scenario}.csv"
    logger.info(f"Loading scenario {scenario} targets from {path}")
    
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    
    # Target files may contain V_i (legacy) or V_i_weight (newer schema). We do NOT require V_i here.
    # We require tract_id + K_i and then derive A_target_i from penetration_i or EV_target_i.
    required_cols = ["tract_id", "K_i"]
    validate_file(path, required_cols)
    
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()

    # Fleet total for 2050 (preferred from target_adoption outputs)
    if "fleet_total_2050" in df.columns:
        df["fleet_total_2050"] = pd.to_numeric(df["fleet_total_2050"], errors="coerce")
    elif "V_i_2050" in df.columns:  # legacy naming
        df["fleet_total_2050"] = pd.to_numeric(df["V_i_2050"], errors="coerce")
    elif "V_i" in df.columns:
        # As a last resort, treat V_i in target files as fleet total (not recommended)
        df["fleet_total_2050"] = pd.to_numeric(df["V_i"], errors="coerce")
    else:
        df["fleet_total_2050"] = np.nan
    
    # Compute EV_target_i if missing
    if "EV_target_count_2050" in df.columns:
        df["EV_target_i"] = pd.to_numeric(df["EV_target_count_2050"], errors="coerce")
    elif "EV_target_i" in df.columns:
        df["EV_target_i"] = pd.to_numeric(df["EV_target_i"], errors="coerce")
    elif "penetration_i" in df.columns:
        df["EV_target_i"] = pd.to_numeric(df["penetration_i"], errors="coerce") * df["fleet_total_2050"]
    else:
        df["EV_target_i"] = df["K_i"] * df["fleet_total_2050"]
    
    if df["EV_target_i"].isna().any():
        raise ValueError(f"Could not compute EV_target_i for all tracts in {path}")

    # Compute A_target_i (prefer explicit share when present)
    if "EV_target_share_2050" in df.columns:
        df["A_target_i"] = pd.to_numeric(df["EV_target_share_2050"], errors="coerce")
    elif "penetration_i" in df.columns:
        df["A_target_i"] = pd.to_numeric(df["penetration_i"], errors="coerce")
    else:
        df["A_target_i"] = df["EV_target_i"] / df["fleet_total_2050"]
    df["A_target_i"] = df["A_target_i"].apply(lambda x: clamp(x))
    
    return df[["tract_id", "fleet_total_2050", "K_i", "EV_target_i", "A_target_i"]]


# -----------------------------------------------------------------------------
# Imputation
# -----------------------------------------------------------------------------


def impute_missing(
    df: pd.DataFrame,
    value_col: str,
    imputed_col: str,
    group_cols: list[str],
    fallback_order: list[str],
) -> pd.DataFrame:
    """Impute missing values hierarchically."""
    df = df.copy()
    missing_mask = df[value_col].isna()
    
    if not missing_mask.any():
        return df
    
    logger.info(f"Imputing {missing_mask.sum()} missing values for {value_col}")
    
    for level in fallback_order:
        if level == "national":
            fill_value = df[value_col].median()
            if pd.notna(fill_value):
                df.loc[missing_mask, value_col] = fill_value
                df.loc[missing_mask, imputed_col] = True
                missing_mask = df[value_col].isna()
                if not missing_mask.any():
                    break
        elif level == "county" and "county_id" in group_cols:
            county_medians = df.groupby("county_id")[value_col].transform("median")
            fill_mask = missing_mask & county_medians.notna()
            df.loc[fill_mask, value_col] = county_medians[fill_mask]
            df.loc[fill_mask, imputed_col] = True
            missing_mask = df[value_col].isna()
            if not missing_mask.any():
                break
        elif level == "state" and "state_id" in group_cols:
            state_medians = df.groupby("state_id")[value_col].transform("median")
            fill_mask = missing_mask & state_medians.notna()
            df.loc[fill_mask, value_col] = state_medians[fill_mask]
            df.loc[fill_mask, imputed_col] = True
            missing_mask = df[value_col].isna()
            if not missing_mask.any():
                break
    
    # Final fallback to national median
    if df[value_col].isna().any():
        logger.warning(f"Still have {df[value_col].isna().sum()} missing after hierarchical imputation, using national median")
        national_median = df[value_col].median()
        if pd.notna(national_median):
            df.loc[df[value_col].isna(), value_col] = national_median
            df.loc[df[value_col].isna(), imputed_col] = True
    
    return df


# -----------------------------------------------------------------------------
# Main computation
# -----------------------------------------------------------------------------


def compute_propensity_factors() -> pd.DataFrame:
    """Compute NEW PF_i and all component indices."""
    logger.info("=" * 80)
    logger.info("Computing NEW propensity factors")
    logger.info("=" * 80)
    
    # Load base tract data
    pop = load_population()
    logger.info(f"Loaded {len(pop)} tracts")
    
    # Load component data
    income = load_income()
    education = load_education()
    state_incentives = load_state_incentives()
    neighborhood = load_neighborhood()
    
    # Merge
    df = pop.copy()
    df = df.merge(income[["tract_id", "H_total", "r_inc", "r_inc_imputed"]], on="tract_id", how="left")
    df = df.merge(education[["county_id", "r_edu", "r_edu_imputed"]], on="county_id", how="left")
    df = df.merge(state_incentives[["state_name", "r_state", "r_state_imputed"]], on="state_name", how="left")
    df = df.merge(neighborhood[["tract_id", "r_neigh", "r_neigh_imputed"]], on="tract_id", how="left")
    
    # IMPORTANT: households are demographic data, NOT fleet.
    df["households_total"] = df["H_total"]
    
    # Impute missing values hierarchically
    df = impute_missing(df, "r_state", "r_state_imputed", ["state_name"], ["national"])
    df = impute_missing(df, "r_inc", "r_inc_imputed", ["county_id", "state_id"], ["county", "state", "national"])
    df = impute_missing(df, "r_edu", "r_edu_imputed", ["state_id"], ["state", "national"])
    df = impute_missing(df, "r_neigh", "r_neigh_imputed", ["county_id", "state_id"], ["county", "state", "national"])
    
    # Compute NEW PF
    df["PF_new"] = (
        W_INC * df["r_inc"]
        + W_EDU * df["r_edu"]
        + W_NEIGH * df["r_neigh"]
        + W_STATE * df["r_state"]
    )
    df["PF_new"] = df["PF_new"].apply(lambda x: clamp(x))
    df["PF_imputed"] = (
        df["r_state_imputed"] | df["r_inc_imputed"] | df["r_edu_imputed"] | df["r_neigh_imputed"]
    )
    
    # Compute R_guess
    df["R_guess"] = R_MIN + (R_MAX - R_MIN) * df["PF_new"]
    
    logger.info(f"Computed PF_new for {len(df)} tracts")
    logger.info(f"PF_new stats: min={df['PF_new'].min():.4f}, max={df['PF_new'].max():.4f}, mean={df['PF_new'].mean():.4f}")
    logger.info(f"Imputed counts: r_state={df['r_state_imputed'].sum()}, r_inc={df['r_inc_imputed'].sum()}, "
                f"r_edu={df['r_edu_imputed'].sum()}, r_neigh={df['r_neigh_imputed'].sum()}")
    
    return df


def create_fitting_datasets() -> None:
    """Create MATLAB-ready fitting datasets for each scenario."""
    logger.info("=" * 80)
    logger.info("Creating MATLAB-ready fitting datasets")
    logger.info("=" * 80)
    
    # Load historic data
    historic = load_historic()
    
    # Load PF data (demographic inputs + PF_new; households_total is NOT fleet)
    pf_df = compute_propensity_factors()
    
    # Get tract fleet total for 2024 from historic (use latest per tract)
    fleet_2024_lookup = historic.groupby("tract_id")["fleet_total_2024"].last().to_dict()
    
    for idx, scenario in enumerate(SCENARIOS, 1):
        logger.info(f"Processing scenario S{scenario} ({idx}/{len(SCENARIOS)})")
        
        # Load targets
        targets = load_scenario_targets(scenario)
        logger.info(f"  Loaded {len(targets)} target tracts")
        
        # Merge with PF
        tract_params = pf_df.merge(
            targets[["tract_id", "fleet_total_2050", "K_i", "EV_target_i", "A_target_i"]],
            on="tract_id",
            how="inner",
        )

        # Attach fleet_total_2024 for historic-point weights
        tract_params["fleet_total_2024"] = tract_params["tract_id"].map(fleet_2024_lookup)
        if tract_params["fleet_total_2024"].isna().any():
            raise ValueError(
                f"Missing fleet_total_2024 for {tract_params['fleet_total_2024'].isna().sum()} tracts "
                f"in scenario {scenario}. Ensure historic_adoption.py has been run with corrected fleet totals."
            )
        if tract_params["fleet_total_2050"].isna().any():
            raise ValueError(
                f"Missing fleet_total_2050 for {tract_params['fleet_total_2050'].isna().sum()} tracts "
                f"in scenario {scenario}. Ensure target_adoption.py has been run with corrected fleet totals."
            )
        
        # Filter historic to tracts in scenario
        historic_scenario = historic[historic["tract_id"].isin(tract_params["tract_id"])].copy()
        logger.info(f"  Found {len(historic_scenario)} historic observations for {len(tract_params)} tracts")
        
        # Create lookup dictionaries for fast access (O(1) instead of O(n))
        fleet_2024_dict = dict(zip(tract_params["tract_id"], tract_params["fleet_total_2024"]))
        fleet_2050_dict = dict(zip(tract_params["tract_id"], tract_params["fleet_total_2050"]))
        k_i_dict = dict(zip(tract_params["tract_id"], tract_params["K_i"]))
        
        # Create fitting dataset: historic + target point using vectorized operations
        logger.info("  Creating fitting dataset (vectorized)...")
        # Historic observations
        historic_fitting = historic_scenario.copy()
        historic_fitting["V_i_weight"] = historic_fitting["tract_id"].map(fleet_2024_dict)
        historic_fitting["K_i"] = historic_fitting["tract_id"].map(k_i_dict)
        historic_fitting["is_target_point"] = 0
        historic_fitting["A_target_i"] = np.nan
        historic_fitting["EV_target_i"] = np.nan
        
        # Target point (2050)
        target_fitting = tract_params.copy()
        target_fitting["year"] = TARGET_YEAR
        target_fitting["y_obs"] = target_fitting["A_target_i"]
        target_fitting["V_i_weight"] = target_fitting["tract_id"].map(fleet_2050_dict)
        target_fitting["is_target_point"] = 1
        
        # Combine and select columns
        fitting_df = pd.concat(
            [
                historic_fitting[
                    ["tract_id", "year", "y_obs", "V_i_weight", "is_target_point", "K_i", "A_target_i", "EV_target_i"]
                ],
                target_fitting[
                    ["tract_id", "year", "y_obs", "V_i_weight", "is_target_point", "K_i", "A_target_i", "EV_target_i"]
                ],
            ],
            ignore_index=True,
        )
        
        # Save fitting dataset
        logger.info(f"  Writing {len(fitting_df)} rows to CSV...")
        fitting_path = MATLAB_INPUTS_DIR / f"fitting_dataset_S{scenario}.csv"
        fitting_df.to_csv(fitting_path, index=False)
        logger.info(f"  Saved {len(fitting_df)} rows to {fitting_path}")
        
        # Create tract_params file
        # IMPORTANT: tract_params.V_i is treated downstream (MATLAB output + plotting) as fleet_total_2050.
        tract_params_out = tract_params[
            [
                "tract_id",
                "county_id",
                "state_id",
                "state_name",
                "K_i",
                "fleet_total_2050",
                "r_state",
                "r_inc",
                "r_edu",
                "r_neigh",
                "PF_new",
                "R_guess",
            ]
        ].copy()
        tract_params_out.rename(columns={"fleet_total_2050": "V_i"}, inplace=True)
        tract_params_out["R_min"] = R_MIN
        tract_params_out["R_max"] = R_MAX
        tract_params_out["r_state_imputed"] = tract_params["r_state_imputed"]
        tract_params_out["r_inc_imputed"] = tract_params["r_inc_imputed"]
        tract_params_out["r_edu_imputed"] = tract_params["r_edu_imputed"]
        tract_params_out["r_neigh_imputed"] = tract_params["r_neigh_imputed"]
        tract_params_out["PF_imputed"] = tract_params["PF_imputed"]
        
        params_path = MATLAB_INPUTS_DIR / f"tract_params_S{scenario}.csv"
        tract_params_out.to_csv(params_path, index=False)
        logger.info(f"Saved {len(tract_params_out)} tracts to {params_path}")


def create_logs() -> None:
    """Create diagnostic log files."""
    logger.info("=" * 80)
    logger.info("Creating log files")
    logger.info("=" * 80)
    
    pf_df = compute_propensity_factors()
    
    # Missing data report
    missing_report = []
    for col in ["r_state", "r_inc", "r_edu", "r_neigh"]:
        missing_count = pf_df[col].isna().sum()
        missing_report.append({"component": col, "missing_count": missing_count})
    missing_df = pd.DataFrame(missing_report)
    missing_df.to_csv(LOGS_DIR / "missing_data_report.csv", index=False)
    
    # Imputation report
    imputation_df = pf_df[[
        "tract_id", "r_state_imputed", "r_inc_imputed", "r_edu_imputed", "r_neigh_imputed", "PF_imputed"
    ]].copy()
    imputation_df.to_csv(LOGS_DIR / "imputation_report.csv", index=False)
    
    # Neighborhood diagnostics
    neigh_path = OUTPUTS_DIR / "tract_neighborhood_effect_2023.csv"
    if neigh_path.exists():
        neigh_df = pd.read_csv(neigh_path, dtype={"tract_id": str})
        neigh_df["tract_id"] = neigh_df["tract_id"].apply(standardize_tract_id)
        neigh_df = neigh_df[(neigh_df["year"] == NEIGH_YEAR) & (neigh_df["max_distance_km"] == NEIGH_MAX_DIST_KM)]
        neigh_df = neigh_df.merge(
            pf_df[["tract_id", "r_neigh_imputed"]], on="tract_id", how="left"
        )
        neigh_df.to_csv(LOGS_DIR / "neighborhood_diagnostics.csv", index=False)
    
    # Run info
    run_info_path = LOGS_DIR / "run_info_propensity.txt"
    with open(run_info_path, "w") as f:
        f.write("Propensity Factor Fitting Run Info\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Parameters:\n")
        f.write(f"  W_INC = {W_INC}\n")
        f.write(f"  W_EDU = {W_EDU}\n")
        f.write(f"  W_NEIGH = {W_NEIGH}\n")
        f.write(f"  W_STATE = {W_STATE}\n")
        f.write(f"  R_MIN = {R_MIN}\n")
        f.write(f"  R_MAX = {R_MAX}\n")
        f.write(f"  T_HALF = {T_HALF}\n")
        f.write(f"  TARGET_YEAR = {TARGET_YEAR}\n")
        f.write(f"  NEIGH_YEAR = {NEIGH_YEAR}\n")
        f.write(f"  NEIGH_MAX_DIST_KM = {NEIGH_MAX_DIST_KM}\n\n")
        f.write(f"Counts:\n")
        f.write(f"  Total tracts: {len(pf_df)}\n")
        f.write(f"  Tracts with imputed values: {pf_df['PF_imputed'].sum()}\n")
        f.write(f"  Scenarios processed: {len(SCENARIOS)}\n")


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------


def main() -> None:
    """Main execution."""
    # Create directories
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    MATLAB_INPUTS_DIR.mkdir(parents=True, exist_ok=True)
    
    try:
        create_fitting_datasets()
        create_logs()
        logger.info("=" * 80)
        logger.info("SUCCESS: All MATLAB-ready inputs created")
        logger.info("=" * 80)
    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
