"""Part 1 — EV Adoption Potential Index (EAPI)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.ids import (
    STATE_FIPS_TO_NAME,
    STATE_NAME_TO_FIPS,
    standardize_county_id,
    standardize_state_fips,
    standardize_tract_id,
)
from evload.paths import Paths, load_methodology
from evload.progress import log


INCOME_LT50 = [
    "Estimate  Households  Total  Less than $10,000",
    "Estimate  Households  Total  $10,000 to $14,999",
    "Estimate  Households  Total  $15,000 to $24,999",
    "Estimate  Households  Total  $25,000 to $34,999",
    "Estimate  Households  Total  $35,000 to $49,999",
]
INCOME_50_75 = ["Estimate  Households  Total  $50,000 to $74,999"]
INCOME_75_100 = ["Estimate  Households  Total  $75,000 to $99,999"]
INCOME_100_150 = ["Estimate  Households  Total  $100,000 to $149,999"]
INCOME_GE150 = [
    "Estimate  Households  Total  $150,000 to $199,999",
    "Estimate  Households  Total  $200,000 or more",
]


def _share_from_bins(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    for c in cols:
        if c not in df.columns:
            raise KeyError(f"Missing income column {c}")
        df[c] = pd.to_numeric(df[c], errors="coerce")
    raw = df[cols].sum(axis=1)
    all_bins = INCOME_LT50 + INCOME_50_75 + INCOME_75_100 + INCOME_100_150 + INCOME_GE150
    total = df[all_bins].sum(axis=1)
    # ACS extract stores percentages that sum to ~100.
    percents = total.between(90, 110)
    share = pd.Series(np.nan, index=df.index, dtype=float)
    share.loc[percents] = raw.loc[percents] / 100.0
    share.loc[~percents] = np.divide(
        raw.loc[~percents],
        total.loc[~percents],
        out=np.full(int((~percents).sum()), np.nan),
        where=total.loc[~percents] > 0,
    )
    return share


def compute_income_index(income: pd.DataFrame, weights: dict) -> pd.DataFrame:
    df = income.copy()
    df["tract_id"] = df["Tract ID"].map(standardize_tract_id)
    df = df[df["tract_id"].notna()].copy()
    p0 = _share_from_bins(df, INCOME_LT50)
    p1 = _share_from_bins(df, INCOME_50_75)
    p2 = _share_from_bins(df, INCOME_75_100)
    p3 = _share_from_bins(df, INCOME_100_150)
    p4 = _share_from_bins(df, INCOME_GE150)
    r = (
        weights["below_50k"] * p0
        + weights["from_50_to_75k"] * p1
        + weights["from_75_to_100k"] * p2
        + weights["from_100_to_150k"] * p3
        + weights["from_150k"] * p4
    )
    out = pd.DataFrame({"tract_id": df["tract_id"], "r_inc_raw": r.clip(lower=0.0, upper=1.0)})
    return out.groupby("tract_id", as_index=False)["r_inc_raw"].median()


def compute_education_index(edu: pd.DataFrame, weights: dict) -> pd.DataFrame:
    df = edu.copy()
    df["county_id"] = df["County ID"].map(standardize_county_id)
    df = df[df["county_id"].notna()].copy()
    total_col = "Estimate Total   25 years and over"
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
    for c in [total_col] + basic_cols + inter_cols + adv_cols:
        if c not in df.columns:
            raise KeyError(f"Missing education column {c}")
        df[c] = pd.to_numeric(df[c], errors="coerce")
    total = df[total_col]
    basic = df[basic_cols].sum(axis=1)
    inter = df[inter_cols].sum(axis=1)
    adv = df[adv_cols].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (
            weights["less_than_hs"] * (basic / total)
            + weights["hs_some_college_associate"] * (inter / total)
            + weights["bachelor_or_higher"] * (adv / total)
        )
    r = r.where(total > 0)
    out = pd.DataFrame({"county_id": df["county_id"], "r_edu_raw": r.clip(lower=0.0, upper=1.0)})
    return out.groupby("county_id", as_index=False)["r_edu_raw"].median()


def compute_incentive_index(inc: pd.DataFrame) -> pd.DataFrame:
    df = inc.copy()
    state_col = "State" if "State" in df.columns else df.columns[0]
    df["state_name"] = df[state_col].astype(str).str.strip()
    df["state_id"] = df["state_name"].map(STATE_NAME_TO_FIPS)
    df["r_state"] = pd.to_numeric(df["Score"], errors="coerce") / 100.0
    df["r_state"] = df["r_state"].clip(lower=0.0, upper=1.0)
    return df.loc[df["state_id"].notna(), ["state_id", "state_name", "r_state"]]


def build_tract_universe(pop: pd.DataFrame) -> pd.DataFrame:
    df = pop.copy()
    df["tract_id"] = df["Tract ID"].map(standardize_tract_id)
    df["county_id"] = df["County ID"].map(standardize_county_id)
    df["state_id"] = df["State ID"].map(standardize_state_fips)
    df = df[df["tract_id"].notna() & df["county_id"].notna() & df["state_id"].notna()].copy()
    if "State Name" in df.columns:
        df["state_name"] = df["State Name"].astype(str)
    else:
        df["state_name"] = df["state_id"].map(STATE_FIPS_TO_NAME)
    if "County Name" in df.columns:
        df["county_name"] = df["County Name"].astype(str)
    else:
        df["county_name"] = ""
    df["county_id"] = df["tract_id"].str[:5]
    df["state_id"] = df["tract_id"].str[:2]
    return df[["tract_id", "county_id", "state_id", "state_name", "county_name"]].drop_duplicates(
        "tract_id"
    )


def compute_eapi(
    universe: pd.DataFrame,
    income_idx: pd.DataFrame,
    edu_idx: pd.DataFrame,
    inc_idx: pd.DataFrame,
    methodology: dict | None = None,
) -> pd.DataFrame:
    cfg = methodology or load_methodology()
    eapi = cfg["eapi"]
    w_inc, w_edu, w_state = eapi["w_inc"], eapi["w_edu"], eapi["w_state"]
    if abs(w_inc + w_edu + w_state - 1.0) > 1e-9:
        raise ValueError("EAPI weights must sum to 1")

    df = universe.merge(income_idx, on="tract_id", how="left")
    df = df.merge(edu_idx, on="county_id", how="left")
    df = df.merge(inc_idx[["state_id", "r_state"]], on="state_id", how="left")

    df["r_inc_imputed"] = df["r_inc_raw"].isna()
    df["r_edu_imputed"] = df["r_edu_raw"].isna()
    df["r_state_imputed"] = df["r_state"].isna()

    df["r_inc"] = df["r_inc_raw"]
    miss = df["r_inc"].isna()
    if miss.any():
        df.loc[miss, "r_inc"] = df.groupby("county_id")["r_inc_raw"].transform("median")[miss]
    miss = df["r_inc"].isna()
    if miss.any():
        df.loc[miss, "r_inc"] = df.groupby("state_id")["r_inc_raw"].transform("median")[miss]
    miss = df["r_inc"].isna()
    if miss.any():
        df.loc[miss, "r_inc"] = df["r_inc_raw"].median()

    df["r_edu"] = df["r_edu_raw"]
    miss = df["r_edu"].isna()
    if miss.any():
        df.loc[miss, "r_edu"] = df.groupby("state_id")["r_edu_raw"].transform("median")[miss]
    miss = df["r_edu"].isna()
    if miss.any():
        df.loc[miss, "r_edu"] = df["r_edu_raw"].median()

    miss = df["r_state"].isna()
    if miss.any():
        df.loc[miss, "r_state"] = df["r_state"].median()

    df["r_inc"] = df["r_inc"].clip(0.0, 1.0)
    df["r_edu"] = df["r_edu"].clip(0.0, 1.0)
    df["r_state"] = df["r_state"].clip(0.0, 1.0)
    df["R_i"] = (w_inc * df["r_inc"] + w_edu * df["r_edu"] + w_state * df["r_state"]).clip(0.0, 1.0)
    df["R_i_imputed"] = df["r_inc_imputed"] | df["r_edu_imputed"] | df["r_state_imputed"]
    return df


def load_and_compute_eapi(paths: Paths | None = None) -> pd.DataFrame:
    paths = paths or Paths()
    methodology = load_methodology(paths)
    log(f"  reading ACS and incentive tables from {paths.adoption_inputs}")
    pop = pd.read_csv(
        paths.adoption_inputs / "population_census_tract.csv",
        dtype={"Tract ID": str, "County ID": str, "State ID": str},
    )
    income = pd.read_csv(paths.adoption_inputs / "household_income_census_tract.csv", dtype={"Tract ID": str})
    edu = pd.read_csv(paths.adoption_inputs / "education_level_count.csv", dtype={"County ID": str})
    inc = pd.read_excel(paths.adoption_inputs / "ev_incentive_scores.xlsx")
    universe = build_tract_universe(pop)
    income_idx = compute_income_index(income, methodology["eapi"]["income_weights"])
    edu_idx = compute_education_index(edu, methodology["eapi"]["education_weights"])
    inc_idx = compute_incentive_index(inc)
    return compute_eapi(universe, income_idx, edu_idx, inc_idx, methodology)
