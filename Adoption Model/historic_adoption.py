from __future__ import annotations

import logging
import math
import os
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
class EVDownscalingConfig:
    """
    Configuration for the historic EV downscaling pipeline.

    All paths are relative to the project root unless otherwise noted.
    """

    project_root: Path = field(
        default_factory=lambda: Path(__file__).resolve().parent
    )
    inputs_dir: Path = field(init=False)
    outputs_dir: Path = field(init=False)
    intermediate_dir: Path = field(init=False)

    # Years to process. Update as needed.
    years_to_process: List[int] = field(
        default_factory=lambda: list(range(2010, 2025))
    )

    # Parent selection precedence
    parent_precedence: Tuple[str, ...] = ("ZIP", "COUNTY", "STATE")

    # File names
    population_file: str = "population_census_tract.csv"
    income_file: str = "household_income_census_tract.csv"
    education_file: str = "education_level_count.csv"
    ev_incentive_file: str = "ev_incentive_scores.xlsx"
    zip_tract_join_file: str = "ZIP_tract_spatial_join.csv"
    abnormal_zip_file: str = os.path.join("EV_counts_ZIP_code", "abnormal_zip_codes.xlsx")
    ev_counts_zip_dir: str = "EV_counts_ZIP_code"
    ev_counts_county_dir: str = "EV_counts_county"
    ev_counts_state_file: str = "EV_counts_state.xlsx"  # Not year-specific; see notes below.

    # Output files
    tract_pf_output: str = os.path.join("outputs", "tract_propensity_factors.csv")
    ev_tract_long_output: str = os.path.join("outputs", "ev_tract_historic_long.csv")
    validation_output: str = os.path.join("outputs", "validation_parent_totals.csv")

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


logger = logging.getLogger("historic_ev_downscaling")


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
    Standardize a tract identifier to 11-digit Census tract GEOID.
    - Accepts formats like "1400000US###########" and strips the prefix.
    - Accepts bare numeric codes and zero-pads to 11 digits.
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


# -----------------------------------------------------------------------------
# Loaders for base tract data and socio-economic indices
# -----------------------------------------------------------------------------


def load_population(config: EVDownscalingConfig) -> pd.DataFrame:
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

    # Derive state_id and county_id from tract_id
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


def load_ev_incentives(config: EVDownscalingConfig) -> pd.DataFrame:
    path = config.inputs_dir / config.ev_incentive_file
    logger.info("Loading EV incentive scores from %s", path)
    df = pd.read_excel(path)
    # Use 'State' column as canonical name
    df = df.rename(columns={"State": "state_name_incentive"})
    df["state_name_incentive"] = df["state_name_incentive"].astype(str).str.strip()
    df["r_state"] = df["Score"] / 100.0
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
    missing = df["r_state"].isna().sum()
    if missing > 0:
        logger.warning(
            "r_state missing for %d tracts; attempting recovery via original state name",
            missing,
        )
        # Second attempt: use original state name where canonical failed
        if "state_name_original" in df.columns:
            incentives2 = incentives.rename(
                columns={"state_name_incentive": "state_name_original"}
            )
            df = df.merge(
                incentives2,
                on="state_name_original",
                how="left",
                suffixes=("", "_alt"),
            )
            df["r_state"] = df["r_state"].fillna(df["r_state_alt"])
            df.drop(columns=["r_state_alt"], inplace=True)
            missing = df["r_state"].isna().sum()

    if missing > 0:
        logger.warning(
            "After attempts, r_state still missing for %d tracts; "
            "will impute using overall median",
            missing,
        )
        median_val = df["r_state"].median()
        df["r_state_imputed"] = df["r_state"].isna()
        df["r_state"] = df["r_state"].fillna(median_val)
    else:
        df["r_state_imputed"] = False

    return df


def load_income_and_compute_r_inc(config: EVDownscalingConfig) -> pd.DataFrame:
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
    r_inc = r_inc.where(total_hh > 0)  # avoid divide-by-zero artefacts

    df_income = pd.DataFrame(
        {
            "tract_id": df["tract_id"],
            # IMPORTANT: households are demographic data, NOT fleet.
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

    # Overall median fallback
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


def load_education_and_compute_r_edu(config: EVDownscalingConfig) -> pd.DataFrame:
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


def attach_and_impute_r_edu(tracts_with_income: pd.DataFrame, df_edu: pd.DataFrame) -> pd.DataFrame:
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

    # Overall median fallback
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
    # PF_i = 0.25*r_inc + 0.25*r_edu + 0.50*r_state
    df["PF_raw"] = 0.25 * df["r_inc"] + 0.25 * df["r_edu"] + 0.50 * df["r_state"]
    df["PF"] = df["PF_raw"].clip(lower=0.0, upper=1.0)

    # Log missing PF and impute minimally (county median, else state median)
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

    state_median = df.groupby("state_id")["PF_raw"].median().rename(
        "PF_state_median"
    )
    df = df.merge(state_median, on="state_id", how="left")
    mask_missing = df["PF_raw"].isna()
    df.loc[mask_missing, "PF_raw"] = df.loc[mask_missing, "PF_state_median"]

    df["PF"] = df["PF_raw"].clip(lower=0.0, upper=1.0)
    df["PF_imputed"] = df["PF_missing_initial"] | df["PF_raw"].isna()

    df.drop(
        columns=["PF_county_median", "PF_state_median"],
        inplace=True,
        errors="ignore",
    )
    return df


# -----------------------------------------------------------------------------
# ZIP–tract mapping and EV parent loaders
# -----------------------------------------------------------------------------


def load_abnormal_zips(config: EVDownscalingConfig) -> List[str]:
    path = config.inputs_dir / config.abnormal_zip_file
    logger.info("Loading abnormal ZIP codes from %s", path)
    df = pd.read_excel(path)
    col = "Abnormal ZIP Code"
    if col not in df.columns:
        raise KeyError(f"Expected column '{col}' in abnormal_zip_codes.xlsx")
    zips = df[col].apply(standardize_zip).dropna().unique().tolist()
    return zips


def load_zip_tract_primary_mapping(
    config: EVDownscalingConfig, abnormal_zips: Iterable[str]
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


def load_ev_counts_zip_for_year(
    config: EVDownscalingConfig, year: int
) -> pd.DataFrame:
    """
    Load ZIP-level EV counts for a given year across all available states.

    Expected files:
    inputs/EV_counts_ZIP_code/[StateName]/EV_Counts_[StateName]_YYYY.csv
    """
    base_dir = config.inputs_dir / config.ev_counts_zip_dir
    all_rows: List[pd.DataFrame] = []

    if not base_dir.exists():
        logger.warning("ZIP EV counts directory %s does not exist", base_dir)
        return pd.DataFrame(columns=["zip5", "EV_parent"])

    for state_dir in base_dir.iterdir():
        if not state_dir.is_dir() or state_dir.name.lower() == "abnormal_zip_codes.xlsx":
            continue
        # Match files for the year
        for file in state_dir.glob(f"EV_Counts_*_{year}.csv"):
            logger.info("Loading ZIP EV counts from %s", file)
            df = pd.read_csv(file, dtype={"ZIP Code": str})
            # Handle both "EV Count" and "EV_Count" column name variations
            ev_col = None
            for col_name in ["EV Count", "EV_Count", "EVCount"]:
                if col_name in df.columns:
                    ev_col = col_name
                    break
            if ev_col is None:
                raise KeyError(
                    f"Expected 'EV Count', 'EV_Count', or 'EVCount' column in {file}. "
                    f"Found columns: {df.columns.tolist()}"
                )
            df["zip5"] = df["ZIP Code"].apply(standardize_zip)
            df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
            df = df[df["zip5"].notna()].copy()
            grouped = df.groupby("zip5", as_index=False)["EV_parent"].sum()
            all_rows.append(grouped)

    if not all_rows:
        logger.warning("No ZIP EV counts found for year %s", year)
        return pd.DataFrame(columns=["zip5", "EV_parent"])

    result = pd.concat(all_rows, ignore_index=True)
    result = result.groupby("zip5", as_index=False)["EV_parent"].sum()
    return result


def load_ev_counts_county_for_year(
    config: EVDownscalingConfig, year: int
) -> pd.DataFrame:
    """
    Load county-level EV counts for a given year across all available states.

    Expected files:
    inputs/EV_counts_county/[state]/ev_count_by_county_YYYY.xlsx
    """
    base_dir = config.inputs_dir / config.ev_counts_county_dir
    all_rows: List[pd.DataFrame] = []

    if not base_dir.exists():
        logger.warning("County EV counts directory %s does not exist", base_dir)
        return pd.DataFrame(columns=["county_id", "EV_parent"])

    for state_dir in base_dir.iterdir():
        if not state_dir.is_dir():
            continue
        file = state_dir / f"ev_count_by_county_{year}.xlsx"
        if not file.exists():
            continue
        logger.info("Loading county EV counts from %s", file)
        df = pd.read_excel(file, dtype={"County FIPS Code": str})
        # Handle both "EV Count" and "EV_Count" column name variations
        ev_col = None
        for col_name in ["EV Count", "EV_Count", "EVCount"]:
            if col_name in df.columns:
                ev_col = col_name
                break
        if ev_col is None:
            raise KeyError(
                f"Expected 'EV Count', 'EV_Count', or 'EVCount' column in {file}. "
                f"Found columns: {df.columns.tolist()}"
            )
        df["county_id"] = df["County FIPS Code"].apply(standardize_county_id)
        df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
        df = df[df["county_id"].notna()].copy()
        grouped = df.groupby("county_id", as_index=False)["EV_parent"].sum()
        all_rows.append(grouped)

    if not all_rows:
        logger.warning("No county EV counts found for year %s", year)
        return pd.DataFrame(columns=["county_id", "EV_parent"])

    result = pd.concat(all_rows, ignore_index=True)
    result = result.groupby("county_id", as_index=False)["EV_parent"].sum()
    return result


def load_ev_counts_state_for_year(
    config: EVDownscalingConfig, year: int
) -> Tuple[pd.DataFrame, Optional[pd.DataFrame]]:
    """
    Load state-level EV counts for a given year from EV_counts_state.xlsx.
    
    Expected file structure: Excel file with sheets named by year (e.g., "2016", "2017", etc.)
    Each sheet contains state-level EV counts with columns: "State", "Electric (EV)"
    
    Returns:
        Tuple of (state_ev_df, unmapped_states_df) where:
        - state_ev_df: DataFrame with columns: state_id, EV_parent
        - unmapped_states_df: DataFrame with unmapped state names (or None if none)
    """
    path = config.inputs_dir / config.ev_counts_state_file
    if not path.exists():
        logger.warning("State EV counts file %s does not exist", path)
        return pd.DataFrame(columns=["state_id", "EV_parent"]), None
    
    # Try to read the sheet for the given year
    sheet_name = str(year)
    try:
        logger.info("Loading state EV counts for year %s from sheet '%s'", year, sheet_name)
        df = pd.read_excel(path, sheet_name=sheet_name)
    except (ValueError, KeyError) as e:
        # Sheet might not exist for this year
        logger.warning(
            "Sheet '%s' not found in %s for year %s; skipping state-level EV counts",
            sheet_name,
            path,
            year,
        )
        return pd.DataFrame(columns=["state_id", "EV_parent"]), None
    
    # Handle column name variations
    if "State" not in df.columns:
        raise KeyError(f"Expected 'State' column in sheet '{sheet_name}' of {path}")
    
    ev_col = None
    for col_name in ["Electric (EV)", "EV Count", "EV_Count", "EVCount"]:
        if col_name in df.columns:
            ev_col = col_name
            break
    
    if ev_col is None:
        raise KeyError(
            f"Expected 'Electric (EV)', 'EV Count', 'EV_Count', or 'EVCount' column "
            f"in sheet '{sheet_name}' of {path}. Found columns: {df.columns.tolist()}"
        )
    
    # Map state names to state_id (FIPS)
    # Create reverse mapping: state_name -> state_id
    state_name_to_fips = {v: k for k, v in STATE_FIPS_TO_NAME.items()}
    
    df["state_name"] = df["State"].astype(str).str.strip()
    df["state_id"] = df["state_name"].map(state_name_to_fips)
    
    # Handle missing mappings (log and continue)
    missing = df["state_id"].isna().sum()
    unmapped_states_df = None
    if missing > 0:
        # Show which states couldn't be mapped
        unmapped_mask = df["state_id"].isna()
        unmapped_states_df = df[unmapped_mask][["State", "state_name", ev_col]].copy()
        unmapped_states_df.rename(columns={ev_col: "EV_count"}, inplace=True)
        unmapped_names = unmapped_states_df["state_name"].unique()
        logger.warning(
            "Could not map %d state names to FIPS codes in year %s; "
            "these states will be excluded from state-level allocation. "
            "Unmapped state names: %s",
            missing,
            year,
            list(unmapped_names),
        )
    
    df["EV_parent"] = pd.to_numeric(df[ev_col], errors="coerce").fillna(0)
    df = df[df["state_id"].notna()].copy()
    
    result = df.groupby("state_id", as_index=False)["EV_parent"].sum()
    return result, unmapped_states_df


# -----------------------------------------------------------------------------
# Parent selection and historic EV downscaling
# -----------------------------------------------------------------------------


def determine_parents_and_allocate(
    base_tracts: pd.DataFrame,
    primary_zip_df: pd.DataFrame,
    config: EVDownscalingConfig,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    For each year, determine the best available parent geography for each tract
    (ZIP > COUNTY > STATE by default), compute allocation weights and shares,
    and return:
      - ev_tract_long: long-format EV by tract-year
      - validation: parent-level validation summary
      - unmapped_states_summary: summary of states that couldn't be mapped to FIPS codes
    """
    # Merge primary ZIP into base tracts
    tracts = base_tracts.merge(primary_zip_df, on="tract_id", how="left")

    all_year_results: List[pd.DataFrame] = []
    all_validations: List[pd.DataFrame] = []
    unmapped_states_all: List[pd.DataFrame] = []

    for year in config.years_to_process:
        logger.info("Processing year %s", year)
        zip_ev = load_ev_counts_zip_for_year(config, year)
        county_ev = load_ev_counts_county_for_year(config, year)
        state_ev, unmapped_states = load_ev_counts_state_for_year(config, year)  # Load state EV counts per year
        if unmapped_states is not None and len(unmapped_states) > 0:
            unmapped_states["year"] = year
            unmapped_states_all.append(unmapped_states)

        year_df = tracts.copy()
        year_df["year"] = year

        # Attach parent EV counts candidates
        year_df = year_df.merge(
            zip_ev.rename(columns={"EV_parent": "EV_parent_zip", "zip5": "primary_zip"}),
            on="primary_zip",
            how="left",
        )
        year_df = year_df.merge(
            county_ev.rename(columns={"EV_parent": "EV_parent_county"}),
            on="county_id",
            how="left",
        )
        # Merge state EV counts
        year_df = year_df.merge(
            state_ev.rename(columns={"EV_parent": "EV_parent_state"}),
            on="state_id",
            how="left",
        )

        # Choose parent according to precedence
        parent_type_list: List[Optional[str]] = []
        parent_id_list: List[Optional[str]] = []
        EV_parent_list: List[float] = []

        precedence = [p.upper() for p in config.parent_precedence]
        for _, row in year_df.iterrows():
            chosen_type: Optional[str] = None
            chosen_id: Optional[str] = None
            chosen_ev: float = np.nan

            for pt in precedence:
                if pt == "ZIP" and not pd.isna(row.get("EV_parent_zip")):
                    chosen_type = "ZIP"
                    chosen_id = row.get("primary_zip")
                    chosen_ev = float(row.get("EV_parent_zip"))
                    break
                if pt == "COUNTY" and not pd.isna(row.get("EV_parent_county")):
                    chosen_type = "COUNTY"
                    chosen_id = row.get("county_id")
                    chosen_ev = float(row.get("EV_parent_county"))
                    break
                if pt == "STATE" and not pd.isna(row.get("EV_parent_state")):
                    chosen_type = "STATE"
                    chosen_id = row.get("state_id")
                    chosen_ev = float(row.get("EV_parent_state"))
                    break

            parent_type_list.append(chosen_type)
            parent_id_list.append(chosen_id)
            EV_parent_list.append(chosen_ev)

        year_df["parent_type"] = parent_type_list
        year_df["parent_id"] = parent_id_list
        year_df["EV_parent"] = EV_parent_list

        # Capture and log missing tracts (those without any parent)
        missing_tracts = year_df[year_df["parent_type"].isna()].copy()
        missing_parent = len(missing_tracts)
        if missing_parent > 0:
            logger.warning(
                "Year %s: %d tracts lack any parent with EV counts; they will be dropped from allocation",
                year,
                missing_parent,
            )
            # Save missing tracts to intermediate directory
            missing_tracts_out = missing_tracts[
                [
                    "tract_id",
                    "county_id",
                    "state_id",
                    "state_name",
                    "primary_zip",
                    "EV_parent_zip",
                    "EV_parent_county",
                    "EV_parent_state",
                    "V_i",
                    "PF",
                ]
            ].copy()
            missing_file = config.intermediate_dir / f"missing_tracts_{year}.csv"
            missing_tracts_out.to_csv(missing_file, index=False)
            logger.info("Saved %d missing tracts for year %s to %s", missing_parent, year, missing_file)

        year_df = year_df[year_df["parent_type"].notna()].copy()

        # Compute allocation weights and shares
        # IMPORTANT: V_i is total fleet (here: Fleet_total_tract_2024), not households.
        # W_i = V_i * PF (keeps the existing allocation mechanism but with corrected fleet totals)
        year_df["V_i"] = pd.to_numeric(year_df["V_i"], errors="coerce").astype(float)
        year_df["W_i"] = year_df["V_i"].fillna(0.0) * year_df["PF"].fillna(0.0)

        group_cols = ["year", "parent_type", "parent_id"]
        year_df["sum_W"] = year_df.groupby(group_cols)["W_i"].transform("sum")

        # Default s_i using PF-weighted shares
        with np.errstate(divide="ignore", invalid="ignore"):
            year_df["s_i"] = year_df["W_i"] / year_df["sum_W"]

        # For parents where sum_W == 0, fall back to equal shares
        zero_mask = year_df["sum_W"] == 0
        if zero_mask.any():
            logger.info(
                "Year %s: %d tracts belong to parents with sum_W == 0; "
                "using equal shares within those parents",
                year,
                zero_mask.sum(),
            )
            zero_groups = year_df[zero_mask].groupby(group_cols)["tract_id"].transform(
                "size"
            )
            year_df.loc[zero_mask, "s_i"] = 1.0 / zero_groups

        # EV_i_y and A_i_y (adoption share computed off fleet total, not households)
        year_df["EV_i_y"] = year_df["s_i"] * year_df["EV_parent"]
        with np.errstate(divide="ignore", invalid="ignore"):
            year_df["A_i_y"] = year_df["EV_i_y"] / year_df["V_i"]
        year_df.loc[~np.isfinite(year_df["A_i_y"]), "A_i_y"] = np.nan

        # Validation: sum(EV_i_y) equals EV_parent within tolerance
        validation = (
            year_df.groupby(group_cols)
            .agg(
                EV_parent=("EV_parent", "first"),
                EV_i_y_sum=("EV_i_y", "sum"),
                n_tracts=("tract_id", "size"),
            )
            .reset_index()
        )
        validation["abs_diff"] = (
            validation["EV_i_y_sum"] - validation["EV_parent"]
        ).abs()
        validation["tolerance"] = validation["EV_parent"].apply(
            lambda ev: 1e-6 * max(1.0, float(ev))
        )
        validation["within_tolerance"] = (
            validation["abs_diff"] <= validation["tolerance"]
        )
        validation["year"] = year

        all_year_results.append(
            year_df[
                [
                    "tract_id",
                    "year",
                    "parent_type",
                    "parent_id",
                    "EV_parent",
                    "fleet_total_2024",
                    "V_i",
                    "W_i",
                    "s_i",
                    "EV_i_y",
                    "A_i_y",
                ]
            ].copy()
        )
        all_validations.append(validation)

    ev_tract_long = pd.concat(all_year_results, ignore_index=True) if all_year_results else pd.DataFrame()
    validation_all = pd.concat(all_validations, ignore_index=True) if all_validations else pd.DataFrame()
    unmapped_states_summary = pd.concat(unmapped_states_all, ignore_index=True) if unmapped_states_all else pd.DataFrame()
    return ev_tract_long, validation_all, unmapped_states_summary


# -----------------------------------------------------------------------------
# Orchestration
# -----------------------------------------------------------------------------


def run_pipeline(config: Optional[EVDownscalingConfig] = None) -> None:
    if config is None:
        config = EVDownscalingConfig()

    logger.info("Starting historic EV downscaling pipeline")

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

    # 4.5) Attach tract fleet total for 2024 from EV_counts_state.xlsx and allocate to tracts using PF-only shares
    # NOTE: We only compute tract fleet totals for 2024 (no tract-fleet-by-year).
    def load_state_fleet_total_for_year(year: int = 2024) -> pd.DataFrame:
        path = config.inputs_dir / config.ev_counts_state_file
        if not path.exists():
            raise FileNotFoundError(f"Required state fleet workbook missing: {path}")
        sheets = pd.read_excel(path, sheet_name=None)

        def _extract_year_from_sheet_name(sheet_name: object) -> Optional[int]:
            if sheet_name is None:
                return None
            m = re.search(r"(19|20)\d{2}", str(sheet_name))
            if not m:
                return None
            try:
                return int(m.group(0))
            except ValueError:
                return None

        # Find the sheet for the requested year (supports names like "2024" or "Year 2024")
        df = None
        chosen_sheet = None
        for sheet_name, sdf in sheets.items():
            y = _extract_year_from_sheet_name(sheet_name)
            if y == int(year):
                df = sdf
                chosen_sheet = sheet_name
                break
        if df is None or df.empty:
            raise ValueError(f"No usable sheet found for year={year} in {path}")

        # Identify state column (case-insensitive match), else fall back to first column
        state_col = None
        for c in df.columns:
            if str(c).strip().lower() == "state":
                state_col = c
                break
        if state_col is None:
            state_col = df.columns[0]
            logger.warning(
                "Sheet %r has no 'State' column; using first column %r as state column",
                chosen_sheet,
                state_col,
            )

        tmp = df.copy()
        tmp["state_name"] = tmp[state_col].astype(str).str.strip()
        state_name_to_fips = {v: k for k, v in STATE_FIPS_TO_NAME.items()}
        tmp["state_id"] = tmp["state_name"].map(state_name_to_fips)
        tmp = tmp[tmp["state_id"].notna()].copy()

        # Vehicle-type columns are everything except the state column
        type_cols = [c for c in tmp.columns if c not in {state_col, "state_name", "state_id"}]
        if not type_cols:
            raise ValueError(f"Sheet {chosen_sheet!r} in {path} has no vehicle-type columns to sum.")
        for c in type_cols:
            tmp[c] = pd.to_numeric(tmp[c], errors="coerce")

        # Fleet total includes all vehicle types, including Unknown Fuel if present.
        tmp["fleet_total_state_2024"] = tmp[type_cols].sum(axis=1, skipna=True)
        out = tmp.groupby("state_id", as_index=False)["fleet_total_state_2024"].sum()
        return out

    logger.info("Computing tract fleet totals for 2024 from EV_counts_state.xlsx using PF-only shares")
    state_fleet_2024 = load_state_fleet_total_for_year(2024)
    tracts = tracts.merge(state_fleet_2024, on="state_id", how="left")
    tracts["PF_num"] = pd.to_numeric(tracts["PF"], errors="coerce").fillna(0.0)
    tracts["PF_sum_state"] = tracts.groupby("state_id")["PF_num"].transform("sum")
    with np.errstate(divide="ignore", invalid="ignore"):
        tracts["PF_share_state"] = tracts["PF_num"] / tracts["PF_sum_state"]
    zero_pf = tracts["PF_sum_state"] <= 0
    if zero_pf.any():
        n_state = tracts[zero_pf].groupby("state_id")["tract_id"].transform("size")
        tracts.loc[zero_pf, "PF_share_state"] = 1.0 / n_state
    tracts["fleet_total_2024"] = tracts["fleet_total_state_2024"] * tracts["PF_share_state"]

    # Adopt corrected meaning of V_i for downstream: V_i is fleet_total_2024 (not households).
    tracts["V_i"] = tracts["fleet_total_2024"]
    tracts.drop(columns=["PF_num", "PF_sum_state", "PF_share_state"], inplace=True, errors="ignore")

    # 5) ZIP–tract primary mapping
    abnormal_zips = load_abnormal_zips(config)
    primary_zip = load_zip_tract_primary_mapping(config, abnormal_zips)

    # 6) Downscaling and validation
    ev_tract_long, validation, unmapped_states_summary = determine_parents_and_allocate(
        tracts, primary_zip, config
    )

    # 7) Save outputs
    # 7.1) Tract-level PF table
    tract_pf_cols = [
        "tract_id",
        "county_id",
        "state_name",
        "r_state",
        "r_inc",
        "r_edu",
        "PF",
        "households_total",
        "fleet_total_2024",
        "primary_zip",
        "r_state_imputed",
        "r_inc_imputed",
        "r_edu_imputed",
        "PF_imputed",
    ]
    tracts_out = tracts.merge(primary_zip, on="tract_id", how="left")
    tracts_out = tracts_out.reindex(columns=tract_pf_cols)

    logger.info("Writing tract propensity factors to %s", config.tract_pf_output)
    tracts_out.to_csv(config.project_root / config.tract_pf_output, index=False)

    # 7.2) Long-format historic EV table
    logger.info("Writing tract-year EV allocations to %s", config.ev_tract_long_output)
    ev_tract_long.to_csv(config.project_root / config.ev_tract_long_output, index=False)

    # 7.3) Validation logs
    logger.info("Writing validation summary to %s", config.validation_output)
    validation.to_csv(config.project_root / config.validation_output, index=False)

    # 7.4) Unmapped states summary
    if not unmapped_states_summary.empty:
        unmapped_file = config.intermediate_dir / "unmapped_states_summary.csv"
        logger.info("Writing unmapped states summary to %s", unmapped_file)
        unmapped_states_summary.to_csv(unmapped_file, index=False)
        logger.info("Found %d unmapped state-year combinations across all years", len(unmapped_states_summary))

    logger.info("Pipeline completed successfully")


def main() -> None:
    setup_logging()
    config = EVDownscalingConfig()
    run_pipeline(config)


if __name__ == "__main__":
    main()


