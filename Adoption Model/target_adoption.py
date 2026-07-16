from __future__ import annotations

import argparse
import logging
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd


# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------


@dataclass
class TargetAdoptionConfig:
    """
    Configuration for tract-level target EV adoption scenarios.

    All paths are relative to the project root unless otherwise noted.
    """

    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent)
    inputs_dir: Path = field(init=False)
    outputs_dir: Path = field(init=False)
    intermediate_dir: Path = field(init=False)

    # File names (inputs)
    population_file: str = "population_census_tract.csv"
    income_file: str = "household_income_census_tract.csv"
    education_file: str = "education_level_count.csv"
    ev_incentive_file: str = "ev_incentive_scores.xlsx"
    zip_tract_join_file: str = "ZIP_tract_spatial_join.csv"
    abnormal_zip_file: str = "EV_counts_ZIP_code/abnormal_zip_codes.xlsx"
    ev_counts_state_file: str = "EV_counts_state.xlsx"

    # PF table locations (preferred order)
    tract_pf_output: str = "outputs/tract_propensity_factors.csv"
    tract_pf_alt: str = "tract_propensity_factors.csv"

    # Scenario output templates
    scenario_files: Dict[float, str] = field(
        default_factory=lambda: {
            0.20: "outputs/tract_targets_S20.csv",
            0.40: "outputs/tract_targets_S40.csv",
            0.60: "outputs/tract_targets_S60.csv",
            0.80: "outputs/tract_targets_S80.csv",
            1.00: "outputs/tract_targets_S100.csv",
        }
    )

    def __post_init__(self) -> None:
        self.inputs_dir = self.project_root / "inputs"
        self.outputs_dir = self.project_root / "outputs"
        self.intermediate_dir = self.project_root / "intermediate"
        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        self.intermediate_dir.mkdir(parents=True, exist_ok=True)


# -----------------------------------------------------------------------------
# Logging setup
# -----------------------------------------------------------------------------


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )


logger = logging.getLogger("target_ev_adoption")


# -----------------------------------------------------------------------------
# Utility functions for ID normalization
# -----------------------------------------------------------------------------


def _to_str(value: object) -> Optional[str]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return None
    # Handle Excel float-like IDs (e.g., 6019002100.0)
    if "." in s:
        try:
            s = str(int(float(s)))
        except ValueError:
            pass
    return s


def standardize_tract_id(raw: object) -> Optional[str]:
    """
    Standardize a tract identifier to 11-digit Census tract GEOID (SSCCCTTTTTT).

    - Accepts formats like "1400000US###########" and strips the prefix.
    - Accepts bare numeric codes and zero-pads to 11 digits.
    - Never treats GEOIDs as integers.
    """
    s = _to_str(raw)
    if s is None:
        return None

    if s.startswith("1400000US") and len(s) >= 11:
        s = s[-11:]

    # Keep only the last 11 digits if string is longer and mostly numeric
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) >= 11:
        s = digits[-11:]

    if not s.isdigit():
        logger.warning("Non-numeric tract_id encountered: %r -> %r", raw, s)
        return None

    if len(s) > 11:
        s = s[-11:]
    return s.zfill(11)


def standardize_county_id(raw: object) -> Optional[str]:
    """
    Standardize a county FIPS code to 5-digit string.
    """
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
    """
    Standardize a state FIPS code to 2-digit string.
    """
    s = _to_str(raw)
    if s is None:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 0:
        return None
    if len(digits) > 2:
        digits = digits[-2:]
    return digits.zfill(2)


def standardize_zip(raw: object) -> Optional[str]:
    """
    Standardize a ZIP code to a 5-digit string.
    """
    s = _to_str(raw)
    if s is None:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 0:
        return None
    if len(digits) > 5:
        digits = digits[-5:]
    return digits.zfill(5)


def standardize_state_name(raw: object) -> Optional[str]:
    """
    Normalize a state name string for matching (stripped).
    """
    s = _to_str(raw)
    if s is None:
        return None
    s_norm = str(s).strip()
    if s_norm == "":
        return None
    return s_norm


# -----------------------------------------------------------------------------
# State name / FIPS utilities
# -----------------------------------------------------------------------------


STATE_FIPS_TO_NAME: Dict[str, str] = {
    "01": "Alabama",
    "02": "Alaska",
    "04": "Arizona",
    "05": "Arkansas",
    "06": "California",
    "08": "Colorado",
    "09": "Connecticut",
    "10": "Delaware",
    "11": "District of Columbia",
    "12": "Florida",
    "13": "Georgia",
    "15": "Hawaii",
    "16": "Idaho",
    "17": "Illinois",
    "18": "Indiana",
    "19": "Iowa",
    "20": "Kansas",
    "21": "Kentucky",
    "22": "Louisiana",
    "23": "Maine",
    "24": "Maryland",
    "25": "Massachusetts",
    "26": "Michigan",
    "27": "Minnesota",
    "28": "Mississippi",
    "29": "Missouri",
    "30": "Montana",
    "31": "Nebraska",
    "32": "Nevada",
    "33": "New Hampshire",
    "34": "New Jersey",
    "35": "New Mexico",
    "36": "New York",
    "37": "North Carolina",
    "38": "North Dakota",
    "39": "Ohio",
    "40": "Oklahoma",
    "41": "Oregon",
    "42": "Pennsylvania",
    "44": "Rhode Island",
    "45": "South Carolina",
    "46": "South Dakota",
    "47": "Tennessee",
    "48": "Texas",
    "49": "Utah",
    "50": "Vermont",
    "51": "Virginia",
    "53": "Washington",
    "54": "West Virginia",
    "55": "Wisconsin",
    "56": "Wyoming",
}

STATE_NAME_TO_FIPS: Dict[str, str] = {
    name.strip().lower(): fips for fips, name in STATE_FIPS_TO_NAME.items()
}


# -----------------------------------------------------------------------------
# Loaders for base tract data and socio-economic indices (PF computation)
# -----------------------------------------------------------------------------


def load_population(config: TargetAdoptionConfig) -> pd.DataFrame:
    path = config.inputs_dir / config.population_file
    logger.info("Loading population data from %s", path)
    df = pd.read_csv(path, dtype={"Tract ID": str, "County ID": str, "State ID": str})

    df["tract_id"] = df["Tract ID"].apply(standardize_tract_id)
    before = len(df)
    df = df[df["tract_id"].notna()].copy()
    after = len(df)
    if after < before:
        logger.warning(
            "Dropped %d rows with invalid tract IDs from population_census_tract",
            before - after,
        )

    # Derive state_id and county_id from tract_id using SSCCCTTTTTT structure
    df["state_id_from_tract"] = df["tract_id"].str.slice(0, 2)
    df["county_id_from_tract"] = df["tract_id"].str.slice(0, 5)

    # Cross-check against provided IDs, if present
    if "County ID" in df.columns:
        df["County ID_std"] = df["County ID"].apply(standardize_county_id)
        mismatches = (df["County ID_std"].notna()) & (
            df["County ID_std"] != df["county_id_from_tract"]
        )
        if mismatches.any():
            logger.warning(
                "Found %d population rows with mismatched County ID; "
                "using county_id_from_tract as canonical",
                mismatches.sum(),
            )

    if "State ID" in df.columns:
        df["State ID_std"] = df["State ID"].apply(standardize_state_fips)
        mismatches = (df["State ID_std"].notna()) & (
            df["State ID_std"] != df["state_id_from_tract"]
        )
        if mismatches.any():
            logger.warning(
                "Found %d population rows with mismatched State ID; "
                "using state_id_from_tract as canonical",
                mismatches.sum(),
            )

    df["state_id"] = df["state_id_from_tract"]
    df["county_id"] = df["county_id_from_tract"]

    # Attach canonical state name via FIPS mapping, but keep original State Name column
    df["state_name_canonical"] = df["state_id"].map(STATE_FIPS_TO_NAME)
    if "State Name" in df.columns:
        df["state_name_original"] = df["State Name"]
    else:
        df["state_name_original"] = np.nan

    cols = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name_canonical",
        "state_name_original",
        "Population in Tract",
    ]
    base = df[cols].copy()
    base.rename(
        columns={
            "state_name_canonical": "state_name",
            "Population in Tract": "population_in_tract",
        },
        inplace=True,
    )
    return base


def load_ev_incentives(config: TargetAdoptionConfig) -> pd.DataFrame:
    path = config.inputs_dir / config.ev_incentive_file
    logger.info("Loading EV incentive scores from %s", path)
    df = pd.read_excel(path)
    # Use 'State' column as canonical name
    df = df.rename(columns={"State": "state_name_incentive"})
    df["state_name_incentive"] = df["state_name_incentive"].astype(str).str.strip()
    df["r_state"] = df["Score"] / 100.0
    df["r_state"] = df["r_state"].clip(lower=0.0, upper=1.0)
    return df[["state_name_incentive", "r_state"]]


def attach_state_incentive(
    tracts: pd.DataFrame, incentives: pd.DataFrame
) -> pd.DataFrame:
    logger.info("Attaching state incentive index r_state to tracts")
    df = tracts.copy()
    df = df.merge(
        incentives,
        left_on="state_name",
        right_on="state_name_incentive",
        how="left",
    )

    # Imputation policy:
    # - First: state median r_state (effectively the state's own r_state)
    # - Then: national median if still missing
    df["r_state_imputed"] = df["r_state"].isna()

    # State-level median
    state_median = (
        df.groupby("state_id")["r_state"].median().rename("r_state_state_median")
    )
    df = df.merge(state_median, on="state_id", how="left")
    mask_missing = df["r_state"].isna()
    df.loc[mask_missing, "r_state"] = df.loc[mask_missing, "r_state_state_median"]

    # National median fallback
    mask_missing = df["r_state"].isna()
    if mask_missing.any():
        national_median = df["r_state"].median()
        df.loc[mask_missing, "r_state"] = national_median

    df["r_state"] = df["r_state"].clip(lower=0.0, upper=1.0)
    df["r_state_imputed"] |= df["r_state"].isna()

    df.drop(columns=["r_state_state_median"], inplace=True, errors="ignore")
    return df


def load_income_and_compute_r_inc(config: TargetAdoptionConfig) -> pd.DataFrame:
    path = config.inputs_dir / config.income_file
    logger.info("Loading income data from %s", path)
    df = pd.read_csv(path, dtype={"Tract ID": str})

    df["tract_id"] = df["Tract ID"].apply(standardize_tract_id)
    before = len(df)
    df = df[df["tract_id"].notna()].copy()
    after = len(df)
    if after < before:
        logger.warning(
            "Dropped %d rows with invalid tract IDs from household_income_census_tract",
            before - after,
        )

    # Column aliases
    col_total = "Estimate  Households  Total"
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

    for c in [col_total] + low_cols + mid_cols + high_cols:
        if c not in df.columns:
            raise KeyError(f"Expected income column '{c}' not found in {path}")
        df[c] = pd.to_numeric(df[c], errors="coerce")

    total_hh = df[col_total]
    low = df[low_cols].sum(axis=1)
    mid = df[mid_cols].sum(axis=1)
    high = df[high_cols].sum(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        P_low = low / total_hh
        P_mid = mid / total_hh
        P_high = high / total_hh

    # Weights: w_low=0.0, w_mid=0.5, w_high=1.0
    r_inc = 0.0 * P_low + 0.5 * P_mid + 1.0 * P_high
    r_inc = r_inc.where(total_hh > 0)  # avoid divide-by-zero artifacts

    # IMPORTANT: total households are a demographic input, NOT fleet.
    df_income = pd.DataFrame(
        {
            "tract_id": df["tract_id"],
            "households_total": total_hh,
            "r_inc_raw": r_inc,
        }
    )
    return df_income


def impute_r_inc(
    tracts_with_state: pd.DataFrame, df_income: pd.DataFrame
) -> pd.DataFrame:
    logger.info("Attaching and imputing r_inc at tract level")
    df = tracts_with_state.merge(df_income, on="tract_id", how="left")

    # Initial missing indicator
    df["r_inc_imputed"] = df["r_inc_raw"].isna()

    # County-level median imputation
    county_median = (
        df.groupby("county_id")["r_inc_raw"].median().rename("r_inc_county_median")
    )
    df = df.merge(county_median, on="county_id", how="left")
    mask_missing = df["r_inc_raw"].isna()
    df.loc[mask_missing, "r_inc_raw"] = df.loc[mask_missing, "r_inc_county_median"]

    # State-level median imputation
    state_median = (
        df.groupby("state_id")["r_inc_raw"].median().rename("r_inc_state_median")
    )
    df = df.merge(state_median, on="state_id", how="left")
    mask_missing = df["r_inc_raw"].isna()
    df.loc[mask_missing, "r_inc_raw"] = df.loc[mask_missing, "r_inc_state_median"]

    # Overall median fallback (national)
    mask_missing = df["r_inc_raw"].isna()
    if mask_missing.any():
        overall_median = df["r_inc_raw"].median()
        df.loc[mask_missing, "r_inc_raw"] = overall_median

    df["r_inc"] = df["r_inc_raw"].clip(lower=0.0, upper=1.0)
    df["r_inc_imputed"] |= df["r_inc_raw"].isna()

    df.drop(
        columns=["r_inc_county_median", "r_inc_state_median"],
        inplace=True,
        errors="ignore",
    )
    return df


def load_education_and_compute_r_edu(config: TargetAdoptionConfig) -> pd.DataFrame:
    path = config.inputs_dir / config.education_file
    logger.info("Loading education data from %s", path)
    df = pd.read_csv(path, dtype={"County ID": str})

    df["county_id"] = df["County ID"].apply(standardize_county_id)
    before = len(df)
    df = df[df["county_id"].notna()].copy()
    after = len(df)
    if after < before:
        logger.warning(
            "Dropped %d rows with invalid county IDs from education_level_count",
            before - after,
        )

    total25_col = "Estimate Total   25 years and over"
    basic_cols = [
        "Estimate Total   25 years and over Less than 9th grade",
        "Estimate Total   25 years and over 9th to 12th grade, no diploma",
    ]
    inter_cols = [
        "Estimate Total   25 years and over High school graduate (includes equivalency)",
        "Estimate Total   25 years and over Some college, no degree",
        "Estimate Total   25 years and over Associate's degree",
    ]
    adv_cols = [
        "Estimate Total   25 years and over Bachelor's degree",
        "Estimate Total   25 years and over Graduate or professional degree",
    ]

    for c in [total25_col] + basic_cols + inter_cols + adv_cols:
        if c not in df.columns:
            raise KeyError(f"Expected education column '{c}' not found in {path}")
        df[c] = pd.to_numeric(df[c], errors="coerce")

    total25 = df[total25_col]
    basic = df[basic_cols].sum(axis=1)
    inter = df[inter_cols].sum(axis=1)
    adv = df[adv_cols].sum(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        Basic = basic / total25
        Inter = inter / total25
        Adv = adv / total25

    # Weights: w_basic=0.0, w_inter=0.5, w_adv=1.0
    r_edu = 0.0 * Basic + 0.5 * Inter + 1.0 * Adv
    r_edu = r_edu.where(total25 > 0)

    df_edu = pd.DataFrame(
        {
            "county_id": df["county_id"],
            "r_edu_raw": r_edu,
        }
    )
    # Aggregate per county (median across any duplicate rows)
    df_edu = df_edu.groupby("county_id", as_index=False)["r_edu_raw"].median()
    return df_edu


def attach_and_impute_r_edu(
    tracts_with_income: pd.DataFrame, df_edu: pd.DataFrame
) -> pd.DataFrame:
    logger.info("Attaching and imputing r_edu from county to tracts")
    df = tracts_with_income.merge(df_edu, on="county_id", how="left")

    df["r_edu_imputed"] = df["r_edu_raw"].isna()

    # State-level median of county r_edu
    state_median = (
        df.groupby("state_id")["r_edu_raw"].median().rename("r_edu_state_median")
    )
    df = df.merge(state_median, on="state_id", how="left")

    mask_missing = df["r_edu_raw"].isna()
    df.loc[mask_missing, "r_edu_raw"] = df.loc[mask_missing, "r_edu_state_median"]

    # Overall median fallback (national)
    mask_missing = df["r_edu_raw"].isna()
    if mask_missing.any():
        overall_median = df["r_edu_raw"].median()
        df.loc[mask_missing, "r_edu_raw"] = overall_median

    df["r_edu"] = df["r_edu_raw"].clip(lower=0.0, upper=1.0)
    df["r_edu_imputed"] |= df["r_edu_raw"].isna()
    df.drop(columns=["r_edu_state_median"], inplace=True, errors="ignore")
    return df


def compute_pf(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Computing tract-level propensity factor PF")

    w_inc = 0.25
    w_edu = 0.25
    w_state = 0.50
    weight_sum = w_inc + w_edu + w_state
    if not math.isclose(weight_sum, 1.0, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(
            f"PF weights must sum to 1.0; got w_inc={w_inc}, w_edu={w_edu}, "
            f"w_state={w_state}, sum={weight_sum}"
        )

    # PF_i = 0.25*r_inc + 0.25*r_edu + 0.50*r_state
    df["PF_raw"] = w_inc * df["r_inc"] + w_edu * df["r_edu"] + w_state * df["r_state"]
    df["PF"] = df["PF_raw"].clip(lower=0.0, upper=1.0)

    # Log missing PF and impute minimally (county median, then state median, then national)
    df["PF_missing_initial"] = df["PF_raw"].isna()
    missing = df["PF_missing_initial"].sum()
    if missing > 0:
        logger.warning("PF initially missing for %d tracts; imputing", missing)

    county_median = df.groupby("county_id")["PF_raw"].median().rename(
        "PF_county_median"
    )
    df = df.merge(county_median, on="county_id", how="left")
    mask_missing = df["PF_raw"].isna()
    df.loc[mask_missing, "PF_raw"] = df.loc[mask_missing, "PF_county_median"]

    state_median = df.groupby("state_id")["PF_raw"].median().rename("PF_state_median")
    df = df.merge(state_median, on="state_id", how="left")
    mask_missing = df["PF_raw"].isna()
    df.loc[mask_missing, "PF_raw"] = df.loc[mask_missing, "PF_state_median"]

    mask_missing = df["PF_raw"].isna()
    if mask_missing.any():
        overall_median = df["PF_raw"].median()
        df.loc[mask_missing, "PF_raw"] = overall_median

    df["PF"] = df["PF_raw"].clip(lower=0.0, upper=1.0)
    df["PF_imputed"] = df["PF_missing_initial"] | df["PF_raw"].isna()

    df.drop(
        columns=["PF_county_median", "PF_state_median"],
        inplace=True,
        errors="ignore",
    )
    return df


# -----------------------------------------------------------------------------
# ZIP–tract mapping for deterministic primary_zip
# -----------------------------------------------------------------------------


def load_abnormal_zips(config: TargetAdoptionConfig) -> List[str]:
    path = config.inputs_dir / config.abnormal_zip_file
    if not path.exists():
        logger.warning("Abnormal ZIP codes file %s does not exist; proceeding without it", path)
        return []
    logger.info("Loading abnormal ZIP codes from %s", path)
    df = pd.read_excel(path)
    col = "Abnormal ZIP Code"
    if col not in df.columns:
        raise KeyError(f"Expected column '{col}' in abnormal_zip_codes.xlsx")
    zips = df[col].apply(standardize_zip).dropna().unique().tolist()
    return zips


def load_zip_tract_primary_mapping(
    config: TargetAdoptionConfig, abnormal_zips: Iterable[str]
) -> pd.DataFrame:
    path = config.inputs_dir / config.zip_tract_join_file
    logger.info("Loading ZIP–tract spatial join from %s", path)
    df = pd.read_csv(path, dtype=str)

    # Prefer GEOID if present, else Tract ID
    tract_col = "GEOID" if "GEOID" in df.columns else "Tract ID"
    if tract_col not in df.columns:
        raise KeyError("ZIP_tract_spatial_join.csv must contain GEOID or Tract ID")

    df["tract_id"] = df[tract_col].apply(standardize_tract_id)
    df["zip5"] = df["ZIP code"].apply(standardize_zip)
    df = df[(df["tract_id"].notna()) & (df["zip5"].notna())].copy()

    abnormal_set = set(z for z in abnormal_zips if z is not None)
    before = len(df)
    df = df[~df["zip5"].isin(abnormal_set)].copy()
    logger.info(
        "Filtered ZIP–tract join from %d to %d rows after removing abnormal ZIPs",
        before,
        len(df),
    )

    # Determine primary ZIP per tract:
    # - modal ZIP among rows
    # - tie-break by smallest ZIP string
    logger.info("Computing primary ZIP per tract (modal ZIP with deterministic tie-break)")
    grp = df.groupby(["tract_id", "zip5"]).size().reset_index(name="n")
    grp.sort_values(["tract_id", "n", "zip5"], ascending=[True, False, True], inplace=True)

    # Keep first row per tract_id after sorting (highest frequency, then smallest ZIP)
    primary = grp.drop_duplicates(subset=["tract_id"], keep="first").copy()
    primary.rename(columns={"zip5": "primary_zip"}, inplace=True)

    # For diagnostics: log tracts with ties (multiple ZIPs with same max count)
    max_counts = grp.groupby("tract_id")["n"].max().rename("max_n")
    grp = grp.merge(max_counts, on="tract_id", how="left")
    ties = grp[grp["n"] == grp["max_n"]].groupby("tract_id").size()
    tied_tracts = ties[ties > 1]
    if not tied_tracts.empty:
        logger.info(
            "Found %d tracts with ties for modal ZIP; "
            "tie-broken by smallest ZIP (logged but not fatal).",
            len(tied_tracts),
        )

    primary = primary[["tract_id", "primary_zip"]]
    return primary


# -----------------------------------------------------------------------------
# State vehicle totals (2016–2024) and 2050 projection from EV_counts_state.xlsx
# -----------------------------------------------------------------------------


def _extract_year_from_sheet_name(sheet_name: object) -> Optional[int]:
    if sheet_name is None:
        return None
    s = str(sheet_name)
    m = re.search(r"(19|20)\d{2}", s)
    if not m:
        return None
    try:
        return int(m.group(0))
    except ValueError:
        return None


def load_state_vehicle_totals_from_excel(
    config: TargetAdoptionConfig, start_year: int = 2016, end_year: int = 2024
) -> pd.DataFrame:
    """
    Load per-state total vehicle counts from inputs/EV_counts_state.xlsx.

    The workbook is expected to have one sheet per year. Each sheet contains:
      - a State column
      - multiple vehicle-type columns (numeric counts)

    Returns a long DataFrame with columns:
      - state_id (2-digit FIPS)
      - state_name (canonical)
      - year
      - total_vehicles
    """
    path = config.inputs_dir / config.ev_counts_state_file
    logger.info("Loading state vehicle counts workbook from %s", path)
    sheets = pd.read_excel(path, sheet_name=None)

    rows: List[pd.DataFrame] = []
    for sheet_name, df in sheets.items():
        year = _extract_year_from_sheet_name(sheet_name)
        if year is None or year < start_year or year > end_year:
            continue
        if df is None or df.empty:
            continue

        # Identify state column
        state_col = None
        for c in df.columns:
            if str(c).strip().lower() == "state":
                state_col = c
                break
        if state_col is None:
            # Fallback: first column
            state_col = df.columns[0]
            logger.warning(
                "Sheet %r has no 'State' column; using first column %r as state column",
                sheet_name,
                state_col,
            )

        tmp = df.copy()
        tmp["state_name_raw"] = tmp[state_col].apply(standardize_state_name)
        tmp = tmp[tmp["state_name_raw"].notna()].copy()
        tmp["state_name_norm"] = tmp["state_name_raw"].str.strip()
        tmp["state_id"] = tmp["state_name_norm"].str.lower().map(STATE_NAME_TO_FIPS)
        missing = tmp["state_id"].isna()
        if missing.any():
            examples = tmp.loc[missing, "state_name_raw"].head(20).unique().tolist()
            logger.warning(
                "Dropping %d rows in sheet %r due to unmatched state names. Examples: %s",
                int(missing.sum()),
                sheet_name,
                examples,
            )
            tmp = tmp[~missing].copy()

        # Sum across vehicle-type columns
        type_cols = [c for c in tmp.columns if c not in {state_col, "state_name_raw", "state_name_norm", "state_id"}]
        if not type_cols:
            logger.warning("Sheet %r has no vehicle-type columns after parsing; skipping", sheet_name)
            continue

        for c in type_cols:
            tmp[c] = pd.to_numeric(tmp[c], errors="coerce")

        tmp["total_vehicles"] = tmp[type_cols].sum(axis=1, skipna=True)
        out = tmp[["state_id", "total_vehicles"]].copy()
        out["year"] = int(year)
        out["state_name"] = out["state_id"].map(STATE_FIPS_TO_NAME)
        rows.append(out)

    if not rows:
        raise ValueError(
            f"No usable year sheets found in {path}. Expected sheets for years {start_year}–{end_year}."
        )

    df_all = pd.concat(rows, ignore_index=True)
    df_all = df_all.groupby(["state_id", "state_name", "year"], as_index=False)["total_vehicles"].sum()
    return df_all


def fit_linear_state_projection_to_2050(
    df_state_year: pd.DataFrame, year_target: int = 2050
) -> pd.DataFrame:
    """
    Fit a linear model total_vehicles(year) = slope*year + intercept per state and project to year_target.
    """
    required = {"state_id", "state_name", "year", "total_vehicles"}
    missing = required - set(df_state_year.columns)
    if missing:
        raise ValueError(f"df_state_year missing required columns: {sorted(missing)}")

    proj_rows: List[Dict[str, object]] = []
    for state_id, g in df_state_year.groupby("state_id"):
        g2 = g.sort_values("year").copy()
        x = g2["year"].astype(float).to_numpy()
        y = g2["total_vehicles"].astype(float).to_numpy()
        y = np.where(np.isfinite(y), y, np.nan)
        mask = np.isfinite(x) & np.isfinite(y)
        x = x[mask]
        y = y[mask]
        if len(x) < 2:
            logger.warning(
                "Not enough data points to fit state %s (need >=2 years); skipping projection",
                state_id,
            )
            continue

        slope, intercept = np.polyfit(x, y, 1)
        y2050 = float(slope * float(year_target) + intercept)
        if not np.isfinite(y2050) or y2050 < 0.0:
            y2050 = 0.0

        proj_rows.append(
            {
                "state_id": state_id,
                "state_name": g2["state_name"].iloc[0],
                "year_start": int(g2["year"].min()),
                "year_end": int(g2["year"].max()),
                "slope_per_year": float(slope),
                "intercept": float(intercept),
                "total_vehicles_2050": y2050,
            }
        )

    proj = pd.DataFrame(proj_rows)
    if proj.empty:
        raise ValueError("No states could be fit for a 2050 projection (insufficient data).")
    return proj


# -----------------------------------------------------------------------------
# PF table loading / validation
# -----------------------------------------------------------------------------


def find_existing_pf_path(config: TargetAdoptionConfig) -> Optional[Path]:
    """
    Prefer:
      1) outputs/tract_propensity_factors.csv
      2) tract_propensity_factors.csv in working directory
    """
    candidates: List[Path] = [
        config.project_root / config.tract_pf_output,  # outputs/...
        config.project_root / config.tract_pf_alt,     # direct file in project root
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _deduplicate_by_tract_id(df: pd.DataFrame) -> pd.DataFrame:
    if "tract_id" not in df.columns:
        return df
    dup_mask = df["tract_id"].duplicated(keep=False)
    if not dup_mask.any():
        return df

    logger.warning(
        "Found %d duplicated tract_id rows in PF table; resolving deterministically",
        dup_mask.sum(),
    )
    df_dup = df[dup_mask].copy()
    # Count non-null fields per row
    df_dup["_non_null_count"] = df_dup.notna().sum(axis=1)
    df_dup.sort_values(
        by=["tract_id", "_non_null_count"], ascending=[True, False], inplace=True
    )
    df_dedup = (
        df_dup.drop_duplicates(subset=["tract_id"], keep="first")
        .drop(columns=["_non_null_count"])
        .copy()
    )

    df_nondup = df[~dup_mask].copy()
    result = pd.concat([df_nondup, df_dedup], ignore_index=True)
    return result


def validate_pf_table(df: pd.DataFrame, source_path: Path) -> pd.DataFrame:
    """
    Coerce types and enforce:
      - tract_id: 11-digit string
      - county_id: 5-digit string (or derived from tract_id[:5])
      - PF in [0,1] (clamped with flag)
      - V_i strictly positive and non-null
    """
    if "tract_id" not in df.columns:
        raise ValueError(
            f"PF table at {source_path} must contain a 'tract_id' column "
            "with 11-digit GEOIDs."
        )

    df = df.copy()
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()

    # Derive state_id from tract_id (first 2 digits) for downstream state-wise allocation
    if "state_id" not in df.columns:
        df["state_id"] = df["tract_id"].str.slice(0, 2)
    else:
        df["state_id"] = df["state_id"].apply(standardize_state_fips)
        df.loc[df["state_id"].isna(), "state_id"] = df["tract_id"].str.slice(0, 2)

    # Optional: canonical state_name if missing
    if "state_name" not in df.columns:
        df["state_name"] = df["state_id"].map(STATE_FIPS_TO_NAME)

    # County_id: prefer existing, else derive from tract_id[:5]
    if "county_id" in df.columns:
        df["county_id"] = df["county_id"].apply(standardize_county_id)
    else:
        df["county_id"] = df["tract_id"].str.slice(0, 5)

    # Ensure deterministic and consistent county_id
    derived_county = df["tract_id"].str.slice(0, 5)
    mismatch = (df["county_id"].notna()) & (df["county_id"] != derived_county)
    if mismatch.any():
        logger.warning(
            "PF table has %d rows where county_id != tract_id[:5]; "
            "using tract_id-derived county_id as canonical.",
            mismatch.sum(),
        )
        df["county_id"] = derived_county

    # PF numeric and clamped
    if "PF" not in df.columns:
        raise ValueError(f"PF table at {source_path} must contain a 'PF' column.")
    df["PF"] = pd.to_numeric(df["PF"], errors="coerce")
    if "PF_clamped" not in df.columns:
        df["PF_clamped"] = False
    out_of_range = (df["PF"] < 0.0) | (df["PF"] > 1.0)
    if out_of_range.any():
        logger.warning(
            "Clamping PF values outside [0,1] for %d tracts in %s",
            out_of_range.sum(),
            source_path,
        )
        df.loc[out_of_range, "PF_clamped"] = True
    df["PF"] = df["PF"].clip(lower=0.0, upper=1.0)

    df = _deduplicate_by_tract_id(df)
    return df


def load_existing_pf(config: TargetAdoptionConfig) -> Tuple[pd.DataFrame, Path]:
    pf_path = find_existing_pf_path(config)
    if pf_path is None:
        raise FileNotFoundError(
            "No existing PF table found. Expected at either:\n"
            f" - {config.project_root / config.tract_pf_output}\n"
            f" - {config.project_root / config.tract_pf_alt}"
        )
    logger.info("Using existing PF table at %s", pf_path)
    df = pd.read_csv(pf_path)
    df = validate_pf_table(df, pf_path)
    return df, pf_path


# -----------------------------------------------------------------------------
# PF computation orchestration (only when missing or --recompute_pf)
# -----------------------------------------------------------------------------


def compute_pf_from_raw(config: TargetAdoptionConfig) -> pd.DataFrame:
    logger.info("Computing PF table from raw inputs under %s", config.inputs_dir)

    # 1) Base tract data and state incentives
    tracts = load_population(config)
    incentives = load_ev_incentives(config)
    tracts = attach_state_incentive(tracts, incentives)

    # 2) Income-based index r_inc and V_i
    df_income = load_income_and_compute_r_inc(config)
    tracts = impute_r_inc(tracts, df_income)

    # 3) Education index r_edu (county-level to tracts)
    df_edu = load_education_and_compute_r_edu(config)
    tracts = attach_and_impute_r_edu(tracts, df_edu)

    # 4) Propensity factor PF
    tracts = compute_pf(tracts)

    # 5) Deterministic primary_zip from ZIP_tract_spatial_join
    abnormal_zips = load_abnormal_zips(config)
    primary_zip = load_zip_tract_primary_mapping(config, abnormal_zips)

    pf_df = tracts.merge(primary_zip, on="tract_id", how="left")

    # Ensure required fields are present
    required_cols = ["tract_id", "county_id", "state_name", "PF"]
    missing = [c for c in required_cols if c not in pf_df.columns]
    if missing:
        raise ValueError(
            "Computed PF table is missing required columns: "
            f"{missing}. Ensure raw inputs contain the necessary fields."
        )

    return pf_df


def save_pf_table(pf_df: pd.DataFrame, config: TargetAdoptionConfig) -> Path:
    out_path = config.project_root / config.tract_pf_output
    cols = [
        "tract_id",
        "county_id",
        "state_name",
        "r_state",
        "r_inc",
        "r_edu",
        "PF",
        "households_total",
        "primary_zip",
        "r_state_imputed",
        "r_inc_imputed",
        "r_edu_imputed",
        "PF_imputed",
    ]
    # Keep only columns that actually exist
    cols_present = [c for c in cols if c in pf_df.columns]
    pf_out = pf_df[cols_present].copy()

    logger.info("Writing tract propensity factors to %s", out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pf_out.to_csv(out_path, index=False)
    return out_path


# -----------------------------------------------------------------------------
# Target EV adoption scenarios (bisection solver and outputs)
# -----------------------------------------------------------------------------


def compute_alpha_for_scenario(
    pf_df: pd.DataFrame,
    S: float,
    max_iter: int = 200,
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-3,
) -> float:
    """
    Solve for alpha_S such that:
        Σ_i (min(1, alpha_S * PF_i) * V_i) = EV_target_total
        where EV_target_total = S * Σ_i V_i
    using a robust monotone bisection.
    """
    PF = pf_df["PF"].astype(float).to_numpy()
    V = pf_df["V_i"].astype(float).to_numpy()

    V_total = float(V.sum())
    if V_total <= 0:
        raise ValueError("Total V_i must be positive to compute target adoption.")

    EV_target_total = S * V_total

    def F(alpha: float) -> float:
        K = np.minimum(1.0, alpha * PF)
        return float(np.dot(K, V) - EV_target_total)

    # Bounds
    low = 0.0
    f_low = F(low)  # should be -EV_target_total <= 0
    if f_low > 0:
        raise RuntimeError(
            "Unexpected positive F(0) in bisection; check PF/V_i inputs."
        )

    high = 1.0
    f_high = F(high)

    max_alpha = 1e6
    while f_high < 0.0 and high < max_alpha:
        high *= 2.0
        f_high = F(high)

    if f_high < 0.0:
        # Could not reach target even with very large alpha
        pf_stats = pf_df["PF"].describe()
        msg_lines = [
            f"Failed to bracket root for alpha_S for S={S}.",
            f"V_total={V_total}, EV_target_total={EV_target_total}",
            f"F(0)={f_low}, F({high})={f_high}",
            "PF distribution:",
            str(pf_stats),
        ]
        raise RuntimeError("\n".join(msg_lines))

    # Bisection
    target_tol = max(rel_tol * EV_target_total, abs_tol)
    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        f_mid = F(mid)
        if abs(f_mid) <= target_tol:
            return mid
        if f_mid < 0.0:
            low = mid
        else:
            high = mid

    raise RuntimeError(
        f"Bisection did not converge for S={S} within {max_iter} iterations; "
        f"last |F(mid)|={abs(f_mid)} > tolerance={target_tol}."
    )


def compute_alpha_for_scenario_with_custom_V(
    pf_df: pd.DataFrame,
    S: float,
    V_col: str,
    max_iter: int = 200,
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-3,
) -> float:
    """
    Same as compute_alpha_for_scenario, but uses a custom V column (e.g., V_i_2050).
    """
    if V_col not in pf_df.columns:
        raise ValueError(f"Expected column '{V_col}' in PF table for scenario computation.")

    PF = pf_df["PF"].astype(float).to_numpy()
    V = pd.to_numeric(pf_df[V_col], errors="coerce").astype(float).to_numpy()

    V_total = float(np.nansum(V))
    if not np.isfinite(V_total) or V_total <= 0:
        raise ValueError(f"Total {V_col} must be positive to compute target adoption.")

    EV_target_total = S * V_total

    def F(alpha: float) -> float:
        K = np.minimum(1.0, alpha * PF)
        return float(np.nansum(K * V) - EV_target_total)

    low = 0.0
    f_low = F(low)
    if f_low > 0:
        raise RuntimeError("Unexpected positive F(0) in bisection; check PF/V inputs.")

    high = 1.0
    f_high = F(high)

    max_alpha = 1e6
    while f_high < 0.0 and high < max_alpha:
        high *= 2.0
        f_high = F(high)

    if f_high < 0.0:
        pf_stats = pf_df["PF"].describe()
        raise RuntimeError(
            "\n".join(
                [
                    f"Failed to bracket root for alpha_S for S={S} using V_col={V_col}.",
                    f"V_total={V_total}, EV_target_total={EV_target_total}",
                    f"F(0)={f_low}, F({high})={f_high}",
                    "PF distribution:",
                    str(pf_stats),
                ]
            )
        )

    target_tol = max(rel_tol * EV_target_total, abs_tol)
    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        f_mid = F(mid)
        if abs(f_mid) <= target_tol:
            return mid
        if f_mid < 0.0:
            low = mid
        else:
            high = mid

    raise RuntimeError(
        f"Bisection did not converge for S={S} within {max_iter} iterations; "
        f"last |F(mid)|={abs(f_mid)} > tolerance={target_tol}."
    )


def compute_targets_for_scenario_by_state(
    pf_df: pd.DataFrame, S: float, V_col: str = "fleet_total_2050"
) -> pd.DataFrame:
    """
    Compute scenario targets state-by-state so each state meets:
        sum_i EV_target_i(state) = S * sum_i V_i(state)
    using the same PF functional form, but with separate alpha per state.
    """
    required = {"state_id", "PF", V_col}
    missing = required - set(pf_df.columns)
    if missing:
        raise ValueError(f"PF table missing required columns for state-wise targets: {sorted(missing)}")

    out_parts: List[pd.DataFrame] = []
    for state_id, g in pf_df.groupby("state_id"):
        g2 = g.copy()
        # Filter invalid V values for solver
        g2[V_col] = pd.to_numeric(g2[V_col], errors="coerce")
        g2 = g2[g2[V_col].notna() & (g2[V_col] > 0)].copy()
        if g2.empty:
            logger.warning("State %s has no valid %s rows; skipping", state_id, V_col)
            continue

        alpha_state = compute_alpha_for_scenario_with_custom_V(g2, S=S, V_col=V_col)
        g2["K_i"] = np.minimum(1.0, alpha_state * g2["PF"].astype(float))
        g2["EV_target_i"] = g2["K_i"] * g2[V_col].astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            g2["penetration_i"] = g2["EV_target_i"] / g2[V_col].astype(float)
        g2.loc[~np.isfinite(g2["penetration_i"]), "penetration_i"] = np.nan

        g2["alpha_state"] = alpha_state
        g2["scenario_S"] = S

        # Diagnostics
        V_total = float(g2[V_col].sum())
        EV_target_total = S * V_total
        EV_sum = float(g2["EV_target_i"].sum())
        tol = max(1e-6 * EV_target_total, 1e-3)
        if abs(EV_sum - EV_target_total) > tol:
            raise RuntimeError(
                f"State {state_id}, S={S}: sum(EV_target_i) mismatch. "
                f"abs_diff={abs(EV_sum - EV_target_total)}, tol={tol}"
            )

        out_parts.append(g2)

    if not out_parts:
        raise RuntimeError("No states produced outputs for state-wise scenario computation.")

    return pd.concat(out_parts, ignore_index=True)

def compute_targets_for_scenario(
    pf_df: pd.DataFrame, S: float
) -> Tuple[pd.DataFrame, float]:
    """
    For a scenario S, compute:
      - alpha_S via bisection
      - K_i = min(1, alpha_S * PF_i)
      - EV_target_i = K_i * V_i
      - penetration_i = EV_target_i / V_i
    and return the enriched DataFrame plus alpha_S.
    """
    alpha_S = compute_alpha_for_scenario(pf_df, S=S)

    df = pf_df.copy()
    df["K_i"] = np.minimum(1.0, alpha_S * df["PF"].astype(float))
    df["EV_target_i"] = df["K_i"] * df["V_i"].astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        df["penetration_i"] = df["EV_target_i"] / df["V_i"]
    df.loc[~np.isfinite(df["penetration_i"]), "penetration_i"] = np.nan

    # Validation
    V_total = float(df["V_i"].sum())
    EV_target_total = S * V_total
    EV_sum = float(df["EV_target_i"].sum())
    abs_diff = abs(EV_sum - EV_target_total)
    tol = max(1e-6 * EV_target_total, 1e-3)
    achieved_share = EV_sum / V_total if V_total > 0 else float("nan")

    if abs_diff > tol:
        raise RuntimeError(
            f"Scenario S={S}: sum(EV_target_i) does not match EV_target_total within "
            f"tolerance. abs_diff={abs_diff}, tol={tol}, "
            f"EV_sum={EV_sum}, EV_target_total={EV_target_total}"
        )

    # Diagnostics
    capped_mask = df["K_i"] >= 1.0 - 1e-12
    pct_capped = 100.0 * capped_mask.mean()
    logger.info(
        "Scenario S=%.2f: alpha_S=%.6f, V_total=%.2f, EV_target_total=%.2f, "
        "achieved_share=%.6f, capped_tracts=%.2f%%, "
        "PF[min=%.4f, max=%.4f]",
        S,
        alpha_S,
        V_total,
        EV_target_total,
        achieved_share,
        pct_capped,
        float(df['PF'].min()),
        float(df['PF'].max()),
    )

    return df, alpha_S


def compute_state_fleet_growth_from_2024(
    df_state_year: pd.DataFrame, year_base: int = 2024, year_target: int = 2050
) -> pd.DataFrame:
    """
    Compute per-state linear slope (vehicles/year) from historic data, then define:

      g_state = slope_state / Fleet_total_state_2024
      Fleet_total_state_2050 = Fleet_total_state_2024 * (1 + g_state*(2050-2024))

    This is equivalent to Fleet_total_state_2050 = Fleet_total_state_2024 + slope_state*(2050-2024).
    """
    required = {"state_id", "state_name", "year", "total_vehicles"}
    missing = required - set(df_state_year.columns)
    if missing:
        raise ValueError(f"df_state_year missing required columns: {sorted(missing)}")

    rows: List[Dict[str, object]] = []
    for state_id, g in df_state_year.groupby("state_id"):
        g2 = g.sort_values("year").copy()
        # Fit slope using all available years in df_state_year (typically 2016–2024)
        x = g2["year"].astype(float).to_numpy()
        y = g2["total_vehicles"].astype(float).to_numpy()
        mask = np.isfinite(x) & np.isfinite(y)
        x = x[mask]
        y = y[mask]
        if len(x) < 2:
            logger.warning("Not enough points to fit slope for state %s; skipping", state_id)
            continue

        slope, intercept = np.polyfit(x, y, 1)

        # Base-year fleet from observed data
        base_row = g2[g2["year"] == year_base]
        if base_row.empty:
            logger.warning("State %s missing year_base=%s in df_state_year; skipping", state_id, year_base)
            continue
        fleet_base = float(base_row["total_vehicles"].iloc[0])
        if not np.isfinite(fleet_base) or fleet_base <= 0:
            logger.warning("State %s has non-positive fleet in %s; skipping", state_id, year_base)
            continue

        g_state = float(slope / fleet_base)
        fleet_target = float(fleet_base * (1.0 + g_state * float(year_target - year_base)))
        if not np.isfinite(fleet_target) or fleet_target < 0:
            fleet_target = 0.0

        rows.append(
            {
                "state_id": state_id,
                "state_name": g2["state_name"].iloc[0],
                "year_start": int(g2["year"].min()),
                "year_end": int(g2["year"].max()),
                "fleet_total_state_2024": fleet_base,
                "slope_per_year": float(slope),
                "g_state": g_state,
                "fleet_total_state_2050": fleet_target,
            }
        )

    out = pd.DataFrame(rows)
    if out.empty:
        raise ValueError("No states produced growth-rate outputs.")
    return out


def allocate_tract_fleet_2024_2050_from_pf(
    pf_df: pd.DataFrame, state_fleet: pd.DataFrame
) -> pd.DataFrame:
    """
    Allocate state total fleets to tracts using PF-only shares:

      Fleet_total_tract_year = Fleet_total_state_year * (PF_i / sum(PF_state))

    Produces tract columns:
      - fleet_total_2024
      - fleet_total_2050
    """
    required_pf = {"tract_id", "state_id", "PF"}
    missing_pf = required_pf - set(pf_df.columns)
    if missing_pf:
        raise ValueError(f"PF table missing required columns for fleet allocation: {sorted(missing_pf)}")

    required_state = {"state_id", "fleet_total_state_2024", "fleet_total_state_2050"}
    missing_state = required_state - set(state_fleet.columns)
    if missing_state:
        raise ValueError(f"state_fleet missing required columns: {sorted(missing_state)}")

    df = pf_df.copy()
    sf = state_fleet[list(required_state)].copy()
    for c in ["fleet_total_state_2024", "fleet_total_state_2050"]:
        sf[c] = pd.to_numeric(sf[c], errors="coerce")
    df = df.merge(sf, on="state_id", how="left")

    # PF sums per state (PF-only shares). If PF sum is 0, fall back to equal shares.
    df["PF_num"] = pd.to_numeric(df["PF"], errors="coerce").fillna(0.0)
    df["PF_sum_state"] = df.groupby("state_id")["PF_num"].transform("sum")

    # Base: PF share
    with np.errstate(divide="ignore", invalid="ignore"):
        df["PF_share_state"] = df["PF_num"] / df["PF_sum_state"]

    zero_pf = df["PF_sum_state"] <= 0
    if zero_pf.any():
        # Equal shares within each zero-PF state
        n_state = df[zero_pf].groupby("state_id")["tract_id"].transform("size")
        df.loc[zero_pf, "PF_share_state"] = 1.0 / n_state

    df["fleet_total_2024"] = df["fleet_total_state_2024"] * df["PF_share_state"]
    df["fleet_total_2050"] = df["fleet_total_state_2050"] * df["PF_share_state"]

    df.drop(columns=["PF_num", "PF_sum_state", "PF_share_state"], inplace=True, errors="ignore")
    return df


def validate_tract_fleet_allocation(
    pf_with_fleet: pd.DataFrame, state_fleet: pd.DataFrame, tol_rel: float = 1e-6
) -> None:
    """
    Validate that allocated tract fleet totals sum back to state totals (2024 and 2050).
    """
    required_pf = {"state_id", "fleet_total_2024", "fleet_total_2050"}
    required_state = {"state_id", "fleet_total_state_2024", "fleet_total_state_2050"}
    if not required_pf.issubset(pf_with_fleet.columns):
        raise ValueError(f"pf_with_fleet missing required columns: {sorted(required_pf - set(pf_with_fleet.columns))}")
    if not required_state.issubset(state_fleet.columns):
        raise ValueError(f"state_fleet missing required columns: {sorted(required_state - set(state_fleet.columns))}")

    tract_sums = (
        pf_with_fleet.groupby("state_id", as_index=False)
        .agg(
            fleet_2024_sum=("fleet_total_2024", "sum"),
            fleet_2050_sum=("fleet_total_2050", "sum"),
        )
        .copy()
    )
    merged = tract_sums.merge(
        state_fleet[["state_id", "fleet_total_state_2024", "fleet_total_state_2050"]],
        on="state_id",
        how="left",
    )

    for year, tract_col, state_col in [
        (2024, "fleet_2024_sum", "fleet_total_state_2024"),
        (2050, "fleet_2050_sum", "fleet_total_state_2050"),
    ]:
        merged[tract_col] = pd.to_numeric(merged[tract_col], errors="coerce")
        merged[state_col] = pd.to_numeric(merged[state_col], errors="coerce")
        merged[f"abs_diff_{year}"] = (merged[tract_col] - merged[state_col]).abs()
        merged[f"tol_{year}"] = merged[state_col].abs().clip(lower=1.0) * float(tol_rel)
        bad = merged[f"abs_diff_{year}"] > merged[f"tol_{year}"]
        if bad.any():
            examples = merged.loc[bad, ["state_id", tract_col, state_col, f"abs_diff_{year}"]].head(10)
            raise RuntimeError(
                f"Tract fleet allocation failed validation for year={year} in {bad.sum()} states. Examples:\n"
                f"{examples.to_string(index=False)}"
            )


def compute_fleet_allocation_diagnostics(
    pf_with_fleet: pd.DataFrame, state_fleet: pd.DataFrame
) -> pd.DataFrame:
    """
    Return a per-state diagnostics table comparing allocated tract fleet sums to state totals.
    """
    tract_sums = (
        pf_with_fleet.groupby("state_id", as_index=False)
        .agg(
            fleet_total_tract_2024_sum=("fleet_total_2024", "sum"),
            fleet_total_tract_2050_sum=("fleet_total_2050", "sum"),
        )
        .copy()
    )
    merged = tract_sums.merge(
        state_fleet[["state_id", "state_name", "fleet_total_state_2024", "fleet_total_state_2050"]],
        on="state_id",
        how="left",
    )
    merged["abs_diff_2024"] = (merged["fleet_total_tract_2024_sum"] - merged["fleet_total_state_2024"]).abs()
    merged["abs_diff_2050"] = (merged["fleet_total_tract_2050_sum"] - merged["fleet_total_state_2050"]).abs()
    return merged


def write_scenario_output(
    df: pd.DataFrame, alpha_S: float, S: float, config: TargetAdoptionConfig
) -> Path:
    if S not in config.scenario_files:
        raise KeyError(f"No output path configured for scenario S={S}")
    out_path = config.project_root / config.scenario_files[S]

    # Ensure minimal required columns
    cols = [
        "tract_id",
        "county_id",
        "state_name",
        "V_i",
        "PF",
        "K_i",
        "EV_target_i",
        "penetration_i",
    ]
    cols_present = [c for c in cols if c in df.columns]
    out = df[cols_present].copy()
    out["scenario_S"] = S
    out["alpha_S"] = alpha_S

    logger.info("Writing scenario S=%.2f targets to %s", S, out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out_path


def write_scenario_output_statewise(
    df: pd.DataFrame, S: float, config: TargetAdoptionConfig
) -> Path:
    """
    Write scenario output for state-wise alpha runs. Expects df already contains:
      - K_i, EV_target_i, penetration_i
      - alpha_state
      - scenario_S
    """
    if S not in config.scenario_files:
        raise KeyError(f"No output path configured for scenario S={S}")
    out_path = config.project_root / config.scenario_files[S]

    cols = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "fleet_total_2024",
        "fleet_total_2050",
        "PF",
        "K_i",
        "EV_target_i",
        "penetration_i",
        "scenario_S",
        "alpha_state",
    ]
    cols_present = [c for c in cols if c in df.columns]
    out = df[cols_present].copy()
    # Explicit names for audit clarity
    if "penetration_i" in out.columns and "EV_target_share_2050" not in out.columns:
        out["EV_target_share_2050"] = out["penetration_i"]
    if "EV_target_i" in out.columns and "EV_target_count_2050" not in out.columns:
        out["EV_target_count_2050"] = out["EV_target_i"]

    logger.info("Writing scenario S=%.2f targets (state-wise alpha) to %s", S, out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out_path


def write_tract_fleet_2024_2050(pf_with_fleet: pd.DataFrame, config: TargetAdoptionConfig) -> Path:
    out_path = config.outputs_dir / "tract_fleet_2024_2050.csv"
    cols = ["tract_id", "state_id", "county_id", "state_name", "fleet_total_2024", "fleet_total_2050"]
    cols_present = [c for c in cols if c in pf_with_fleet.columns]
    out = pf_with_fleet[cols_present].copy()
    logger.info("Writing tract fleet totals (2024, 2050) to %s", out_path)
    out.to_csv(out_path, index=False)
    return out_path


# -----------------------------------------------------------------------------
# Orchestration
# -----------------------------------------------------------------------------


def run_pipeline(recompute_pf: bool, config: Optional[TargetAdoptionConfig] = None) -> None:
    if config is None:
        config = TargetAdoptionConfig()

    logger.info("Starting target EV adoption pipeline")

    # Step A: Load PF if present, else compute it
    if not recompute_pf:
        try:
            pf_df, pf_path = load_existing_pf(config)
            logger.info("Loaded existing PF table from %s", pf_path)
        except FileNotFoundError:
            logger.info(
                "No existing PF table found; computing PF from raw inputs instead."
            )
            pf_df = compute_pf_from_raw(config)
            pf_path = save_pf_table(pf_df, config)
            logger.info("Computed and saved PF table to %s", pf_path)
    else:
        logger.info("--recompute_pf specified; recomputing PF from raw inputs")
        pf_df = compute_pf_from_raw(config)
        pf_path = save_pf_table(pf_df, config)
        logger.info("Computed and saved PF table to %s", pf_path)

    # Ensure PF table is validated for downstream usage
    pf_df = validate_pf_table(pf_df, pf_path)

    # Step B: Compute state fleet totals (2016–2024) from EV_counts_state.xlsx,
    # derive g_state from 2024, and compute state fleet total in 2050.
    df_state_year = load_state_vehicle_totals_from_excel(config, start_year=2016, end_year=2024)
    raw_out = config.outputs_dir / "state_fleet_2016_2024.csv"
    logger.info("Writing raw state fleet totals (2016–2024) to %s", raw_out)
    df_state_year.to_csv(raw_out, index=False)
    state_fleet_growth = compute_state_fleet_growth_from_2024(df_state_year, year_base=2024, year_target=2050)

    # Persist state fleet growth/projection diagnostics
    proj_out = config.outputs_dir / "state_vehicle_projection_2050.csv"
    logger.info("Writing state fleet projection (2024->2050) to %s", proj_out)
    state_fleet_growth.to_csv(proj_out, index=False)

    # Step C: Allocate tract fleet totals for 2024 and 2050 using PF-only shares (no tract-fleet-by-year)
    pf_df = allocate_tract_fleet_2024_2050_from_pf(pf_df, state_fleet_growth)
    diag = compute_fleet_allocation_diagnostics(pf_df, state_fleet_growth)
    diag_out = config.outputs_dir / "validation_fleet_allocation_2024_2050.csv"
    logger.info("Writing fleet allocation diagnostics to %s", diag_out)
    diag.to_csv(diag_out, index=False)
    validate_tract_fleet_allocation(pf_df, state_fleet_growth)
    write_tract_fleet_2024_2050(pf_df, config)

    # Step D: Target EV adoption scenarios (state-wise totals in 2050)
    scenarios = [0.20, 0.40, 0.60, 0.80, 1.00]
    for S in scenarios:
        df_s = compute_targets_for_scenario_by_state(pf_df, S=S, V_col="fleet_total_2050")
        write_scenario_output_statewise(df_s, S=S, config=config)

    logger.info("Target EV adoption pipeline completed successfully")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compute tract-level target EV adoption scenarios S ∈ {0.20, 0.40, 0.60, 0.80, 1.00} "
            "using an existing tract-level propensity factor table if available, "
            "and computing that propensity factor only if it is missing or "
            "--recompute_pf is specified."
        )
    )
    parser.add_argument(
        "--recompute_pf",
        action="store_true",
        help="Recompute tract-level propensity factors from raw inputs even if an "
        "existing PF table is present.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging level (default: INFO).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    setup_logging(getattr(logging, args.log_level.upper(), logging.INFO))
    config = TargetAdoptionConfig()
    run_pipeline(recompute_pf=args.recompute_pf, config=config)


if __name__ == "__main__":
    raise SystemExit(main())


