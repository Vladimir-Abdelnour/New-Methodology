"""
===============================================================================
EVI-Pro Data Input Integrator — Block Downscale & Substation EV Aggregation

Methodology (Steps 1–2):
  1. Distribute tract-level EV counts evenly across constituent census blocks:
         EV_block,k = EV_tract,i / N_blocks,i
  2. Sum block EV counts within each Voronoi / substation service territory:
         ΔEVs = Σ EV_block,k   for blocks k ∈ substation s

Inputs:
  - Adoption trajectories: adoption_trajectories_S*.csv (tract-level EV_YYYY)
  - Block → Voronoi mappings: {STATE}_mapping.csv (GEOID, Voronoi_ID, SERVICE, STATE)

Outputs (per state × scenario):
  - outputs/block_ev_counts/S{scenario}/block_ev_counts_{STATE}.csv
  - outputs/substation_ev_counts/S{scenario}/substation_ev_counts_{STATE}.csv

Parallelism:
  Jobs are defined per (state, scenario). Worker count is capped so total estimated
  RAM stays under MAX_RAM_GB (default 10 GB on macOS).
===============================================================================
"""

from __future__ import annotations

import argparse
import logging
import multiprocessing
import os
import re
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd
import psutil
from tqdm import tqdm

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
INPUTS_DIR = BASE_DIR / "inputs"
OUTPUTS_DIR = BASE_DIR / "outputs"
BLOCK_OUTPUT_DIR = OUTPUTS_DIR / "block_ev_counts"
SUBSTATION_OUTPUT_DIR = OUTPUTS_DIR / "substation_ev_counts"

# Memory budget for parallel workers (macOS local default)
MAX_RAM_GB = 10.0
ESTIMATED_RAM_PER_WORKER_GB = 1.0

SCENARIOS_TO_RUN = ["20", "40", "60", "80", "100"]
YEARS_TO_RUN = [2025, 2030, 2035, 2040, 2045, 2050]

STATES = [
    {"name": "Alabama", "fips": "01", "abbr": "AL"},
    {"name": "Alaska", "fips": "02", "abbr": "AK"},
    {"name": "Arizona", "fips": "04", "abbr": "AZ"},
    {"name": "Arkansas", "fips": "05", "abbr": "AR"},
    {"name": "California", "fips": "06", "abbr": "CA"},
    {"name": "Colorado", "fips": "08", "abbr": "CO"},
    {"name": "Connecticut", "fips": "09", "abbr": "CT"},
    {"name": "Delaware", "fips": "10", "abbr": "DE"},
    {"name": "Florida", "fips": "12", "abbr": "FL"},
    {"name": "Georgia", "fips": "13", "abbr": "GA"},
    {"name": "Hawaii", "fips": "15", "abbr": "HI"},
    {"name": "Idaho", "fips": "16", "abbr": "ID"},
    {"name": "Illinois", "fips": "17", "abbr": "IL"},
    {"name": "Indiana", "fips": "18", "abbr": "IN"},
    {"name": "Iowa", "fips": "19", "abbr": "IA"},
    {"name": "Kansas", "fips": "20", "abbr": "KS"},
    {"name": "Kentucky", "fips": "21", "abbr": "KY"},
    {"name": "Louisiana", "fips": "22", "abbr": "LA"},
    {"name": "Maine", "fips": "23", "abbr": "ME"},
    {"name": "Maryland", "fips": "24", "abbr": "MD"},
    {"name": "Massachusetts", "fips": "25", "abbr": "MA"},
    {"name": "Michigan", "fips": "26", "abbr": "MI"},
    {"name": "Minnesota", "fips": "27", "abbr": "MN"},
    {"name": "Mississippi", "fips": "28", "abbr": "MS"},
    {"name": "Missouri", "fips": "29", "abbr": "MO"},
    {"name": "Montana", "fips": "30", "abbr": "MT"},
    {"name": "Nebraska", "fips": "31", "abbr": "NE"},
    {"name": "Nevada", "fips": "32", "abbr": "NV"},
    {"name": "New Hampshire", "fips": "33", "abbr": "NH"},
    {"name": "New Jersey", "fips": "34", "abbr": "NJ"},
    {"name": "New Mexico", "fips": "35", "abbr": "NM"},
    {"name": "New York", "fips": "36", "abbr": "NY"},
    {"name": "North Carolina", "fips": "37", "abbr": "NC"},
    {"name": "North Dakota", "fips": "38", "abbr": "ND"},
    {"name": "Ohio", "fips": "39", "abbr": "OH"},
    {"name": "Oklahoma", "fips": "40", "abbr": "OK"},
    {"name": "Oregon", "fips": "41", "abbr": "OR"},
    {"name": "Pennsylvania", "fips": "42", "abbr": "PA"},
    {"name": "Rhode Island", "fips": "44", "abbr": "RI"},
    {"name": "South Carolina", "fips": "45", "abbr": "SC"},
    {"name": "South Dakota", "fips": "46", "abbr": "SD"},
    {"name": "Tennessee", "fips": "47", "abbr": "TN"},
    {"name": "Texas", "fips": "48", "abbr": "TX"},
    {"name": "Utah", "fips": "49", "abbr": "UT"},
    {"name": "Vermont", "fips": "50", "abbr": "VT"},
    {"name": "Virginia", "fips": "51", "abbr": "VA"},
    {"name": "Washington", "fips": "53", "abbr": "WA"},
    {"name": "West Virginia", "fips": "54", "abbr": "WV"},
    {"name": "Wisconsin", "fips": "55", "abbr": "WI"},
    {"name": "Wyoming", "fips": "56", "abbr": "WY"},
]


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def resolve_input_dir(name: str, candidates: list[Path]) -> Path:
    """Return the first existing directory from candidates, else default under inputs/."""
    for path in candidates:
        if path.is_dir():
            return path
    default = INPUTS_DIR / name
    return default


def get_mappings_dir() -> Path:
    return resolve_input_dir(
        "mappings",
        [
            INPUTS_DIR / "mappings",
            BASE_DIR.parent / "Merging" / "inputs" / "mappings",
            BASE_DIR.parent / "Geospatial Assignment" / "outputs" / "mappings",
        ],
    )


def get_adoption_dir() -> Path:
    return resolve_input_dir(
        "adoption_trajectories",
        [
            INPUTS_DIR / "adoption_trajectories",
            BASE_DIR.parent / "Merging" / "inputs" / "adoption_trajectories",
            BASE_DIR.parent / "Adoption Model" / "outputs" / "adoption_trajectories",
            BASE_DIR.parent / "Charging Profiles" / "inputs" / "Adoption Numbers",
        ],
    )


def find_adoption_file(adoption_dir: Path, scenario_code: str) -> Path:
    path = adoption_dir / f"adoption_trajectories_S{scenario_code}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Adoption file not found: {path}")
    return path


def _validate_required_columns(
    df: pd.DataFrame, required_cols: set[str], file_path: str | Path
) -> None:
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing required columns {sorted(missing)} in {file_path}"
        )


def load_mapping(mapping_file: Path, state_abbr: str, state_fips: str) -> pd.DataFrame:
    """Load and clean block → Voronoi mapping for one state."""
    required = {"GEOID", "Voronoi_ID", "SERVICE", "STATE"}
    mapping_df = pd.read_csv(mapping_file, dtype=str, low_memory=False)
    _validate_required_columns(mapping_df, required, mapping_file)

    raw_count = len(mapping_df)

    mapping_df["GEOID"] = mapping_df["GEOID"].astype(str).str.strip()
    mapping_df = mapping_df[mapping_df["GEOID"].ne("")].copy()

    # Drop placeholder / non-numeric GEOIDs (e.g. literal "nan" padded to 15 chars)
    invalid_mask = (
        mapping_df["GEOID"].str.lower().eq("nan")
        | ~mapping_df["GEOID"].str.match(r"^\d+$", na=False)
    )
    if invalid_mask.any():
        logging.warning(
            "[%s] Dropping %d mapping rows with invalid GEOID.",
            state_abbr,
            int(invalid_mask.sum()),
        )
        mapping_df = mapping_df[~invalid_mask].copy()

    mapping_df["GEOID"] = mapping_df["GEOID"].str.zfill(15)
    mapping_df = mapping_df[mapping_df["GEOID"].str.match(r"^\d{15}$", na=False)].copy()
    mapping_df["TRACT_ID"] = mapping_df["GEOID"].str[:11].str.zfill(11)
    mapping_df["Voronoi_ID"] = mapping_df["Voronoi_ID"].astype(str).str.strip()
    mapping_df["SERVICE"] = mapping_df["SERVICE"].astype(str).str.strip()
    mapping_df["STATE"] = mapping_df["STATE"].astype(str).str.strip().str.upper()
    mapping_df["state_fips"] = state_fips

    # Align SERVICE with Voronoi_ID territory prefix when they drift
    service_from_voronoi = mapping_df["Voronoi_ID"].str.split("-", n=1).str[0]
    mismatch = service_from_voronoi != mapping_df["SERVICE"]
    if mismatch.any():
        logging.warning(
            "[%s] Overwriting SERVICE with Voronoi_ID prefix on %d mapping rows.",
            state_abbr,
            int(mismatch.sum()),
        )
        mapping_df.loc[mismatch, "SERVICE"] = service_from_voronoi.loc[mismatch]

    # Each census block must map to exactly one substation. When a GEOID appears
    # in multiple Voronoi polygons (territory overlap), keep the row whose
    # SERVICE matches the Voronoi_ID territory prefix; otherwise keep first.
    dup_mask = mapping_df.duplicated(subset=["GEOID"], keep=False)
    if dup_mask.any():
        n_dup_geoids = mapping_df.loc[dup_mask, "GEOID"].nunique()
        mapping_df["_service_match"] = (
            mapping_df["SERVICE"] == service_from_voronoi
        ).astype(int)
        mapping_df = (
            mapping_df.sort_values(
                ["GEOID", "_service_match", "Voronoi_ID"],
                ascending=[True, False, True],
            )
            .drop_duplicates(subset=["GEOID"], keep="first")
            .drop(columns=["_service_match"])
        )
        logging.warning(
            "[%s] %d GEOIDs appeared in multiple Voronoi polygons; "
            "resolved to one substation per block (no double-counting).",
            state_abbr,
            n_dup_geoids,
        )

    logging.info(
        "[%s] Mapping rows: %d raw → %d valid unique blocks.",
        state_abbr,
        raw_count,
        len(mapping_df),
    )

    return mapping_df


def load_tract_ev_long(
    adoption_file: Path,
    state_fips: str,
    years: list[int],
    scenario_label: str,
) -> pd.DataFrame:
    """Load tract EV counts for one state, melted to long format."""
    df = pd.read_csv(adoption_file, dtype=str, low_memory=False)

    ev_cols = [c for c in df.columns if re.fullmatch(r"EV_\d{4}", c)]
    if not ev_cols:
        raise ValueError(f"No EV_YYYY columns found in {adoption_file}")

    year_cols = [f"EV_{y}" for y in years if f"EV_{y}" in ev_cols]
    if not year_cols:
        raise ValueError(f"None of the requested years found in {adoption_file}")

    if "tract_id" not in df.columns:
        raise ValueError(f"'tract_id' column missing in {adoption_file}")

    df["tract_id"] = df["tract_id"].astype(str).str.strip().str.zfill(11)
    df = df[df["tract_id"].str.startswith(state_fips)].copy()

    id_cols = ["tract_id"]
    for col in ("county_id", "state_id", "state_name"):
        if col in df.columns:
            id_cols.append(col)

    long_df = df.melt(
        id_vars=id_cols,
        value_vars=year_cols,
        var_name="year_col",
        value_name="ev_count",
    )
    long_df["year"] = long_df["year_col"].str.extract(r"EV_(\d{4})").astype(int)
    long_df["scenario"] = scenario_label
    long_df["ev_count"] = pd.to_numeric(long_df["ev_count"], errors="coerce").fillna(0.0)
    long_df = long_df[long_df["ev_count"] > 0].drop(columns=["year_col"])
    return long_df


def compute_block_and_substation_ev(
    mapping_df: pd.DataFrame,
    tract_ev_df: pd.DataFrame,
    state_abbr: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Downscale tract EVs to blocks and aggregate to substation (Voronoi) level.

    Uses tract block counts from the mapping file so only blocks present in the
    mapping participate in downscaling. mapping_df must already have one row
    per GEOID (enforced in load_mapping).
    """
    tract_total_blocks = (
        mapping_df.groupby("TRACT_ID")["GEOID"]
        .nunique()
        .rename("tract_total_blocks")
        .reset_index()
    )

    block_base = mapping_df[
        ["GEOID", "TRACT_ID", "Voronoi_ID", "SERVICE", "STATE", "state_fips"]
    ].drop_duplicates(subset=["GEOID"])

    block_ev = block_base.merge(tract_total_blocks, on="TRACT_ID", how="left")
    block_ev["tract_total_blocks"] = block_ev["tract_total_blocks"].replace(0, 1)

    tract_ev = tract_ev_df.rename(columns={"tract_id": "TRACT_ID"})
    block_ev = block_ev.merge(tract_ev, on="TRACT_ID", how="inner")
    block_ev["ev_count"] = block_ev["ev_count"] / block_ev["tract_total_blocks"]

    block_out = block_ev[
        [
            "GEOID",
            "TRACT_ID",
            "STATE",
            "state_fips",
            "Voronoi_ID",
            "SERVICE",
            "scenario",
            "year",
            "ev_count",
        ]
    ].copy()

    substation_ev = (
        block_out.groupby(
            ["STATE", "state_fips", "scenario", "year", "Voronoi_ID", "SERVICE"],
            as_index=False,
        )
        .agg(
            delta_evs=("ev_count", "sum"),
            block_count=("GEOID", "nunique"),
            tract_count=("TRACT_ID", "nunique"),
        )
        .sort_values(["year", "Voronoi_ID"])
    )

    return block_out, substation_ev


def qa_tract_vs_substation(
    tract_ev_df: pd.DataFrame,
    substation_ev_df: pd.DataFrame,
    mapped_tract_ids: set[str],
    state_abbr: str,
) -> list[dict]:
    """Verify substation totals match mapped-tract totals per year."""
    tract_ev_df = tract_ev_df.copy()
    tract_ev_df["TRACT_ID"] = tract_ev_df["tract_id"].astype(str).str.zfill(11)

    tract_by_year = (
        tract_ev_df[tract_ev_df["TRACT_ID"].isin(mapped_tract_ids)]
        .groupby("year")["ev_count"]
        .sum()
    )
    substation_by_year = substation_ev_df.groupby("year")["delta_evs"].sum()

    qa_rows = []
    for year in sorted(set(tract_by_year.index) | set(substation_by_year.index)):
        tract_total = float(tract_by_year.get(year, 0.0))
        substation_total = float(substation_by_year.get(year, 0.0))
        delta = substation_total - tract_total
        qa_rows.append(
            {
                "year": int(year),
                "mapped_tract_total": tract_total,
                "substation_total": substation_total,
                "delta": delta,
            }
        )
        if abs(delta) > 1e-3 and tract_total > 0:
            logging.warning(
                "[%s] QA year %s: mapped tract EV=%.4f, substation EV=%.4f, "
                "delta=%.6f.",
                state_abbr,
                year,
                tract_total,
                substation_total,
                delta,
            )
        else:
            logging.info(
                "[%s] QA year %s: mapped tract vs substation EV match (delta=%.2e).",
                state_abbr,
                year,
                delta,
            )
    return qa_rows


def _build_job_name(state_abbr: str, scenario_code: str) -> str:
    return f"{state_abbr}_S{scenario_code}"


def process_job(job: tuple) -> tuple[str, bool, float, dict]:
    """
    Worker: downscale tract EVs to blocks and aggregate to substations for one
    (state, scenario) pair.
    """
    (
        state,
        scenario_code,
        years,
        mappings_dir,
        adoption_dir,
        overwrite,
        write_blocks,
    ) = job

    state_abbr = state["abbr"]
    state_fips = state["fips"]
    scenario_label = f"S{scenario_code}"
    job_name = _build_job_name(state_abbr, scenario_code)
    start_time = time.time()

    block_out_dir = BLOCK_OUTPUT_DIR / scenario_label
    substation_out_dir = SUBSTATION_OUTPUT_DIR / scenario_label
    block_out_file = block_out_dir / f"block_ev_counts_{state_abbr}.csv"
    substation_out_file = substation_out_dir / f"substation_ev_counts_{state_abbr}.csv"

    if (
        not overwrite
        and substation_out_file.exists()
        and (not write_blocks or block_out_file.exists())
    ):
        return (
            job_name,
            True,
            time.time() - start_time,
            {"note": "skipped_existing"},
        )

    try:
        mapping_file = mappings_dir / f"{state_abbr}_mapping.csv"
        if not mapping_file.exists():
            raise FileNotFoundError(f"Mapping file not found: {mapping_file}")

        adoption_file = find_adoption_file(adoption_dir, scenario_code)

        mapping_df = load_mapping(mapping_file, state_abbr, state_fips)
        if mapping_df.empty:
            raise ValueError(f"No valid block GEOIDs in mapping file {mapping_file}")

        tract_ev_df = load_tract_ev_long(
            adoption_file, state_fips, years, scenario_label
        )
        if tract_ev_df.empty:
            logging.warning("[%s] No tract EV data for scenario %s.", job_name, scenario_label)
            substation_out_dir.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(
                columns=[
                    "STATE",
                    "state_fips",
                    "scenario",
                    "year",
                    "Voronoi_ID",
                    "SERVICE",
                    "delta_evs",
                    "block_count",
                    "tract_count",
                ]
            ).to_csv(substation_out_file, index=False)
            if write_blocks:
                block_out_dir.mkdir(parents=True, exist_ok=True)
                pd.DataFrame(
                    columns=[
                        "GEOID",
                        "TRACT_ID",
                        "STATE",
                        "state_fips",
                        "Voronoi_ID",
                        "SERVICE",
                        "scenario",
                        "year",
                        "ev_count",
                    ]
                ).to_csv(block_out_file, index=False)
            return (
                job_name,
                True,
                time.time() - start_time,
                {"note": "empty_state"},
            )

        block_ev_df, substation_ev_df = compute_block_and_substation_ev(
            mapping_df, tract_ev_df, state_abbr
        )
        mapped_tract_ids = set(mapping_df["TRACT_ID"].unique())
        qa_rows = qa_tract_vs_substation(
            tract_ev_df, substation_ev_df, mapped_tract_ids, state_abbr
        )

        substation_out_dir.mkdir(parents=True, exist_ok=True)
        substation_ev_df.to_csv(substation_out_file, index=False)

        if write_blocks:
            block_out_dir.mkdir(parents=True, exist_ok=True)
            block_ev_df.to_csv(block_out_file, index=False)

        mem_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
        return (
            job_name,
            True,
            time.time() - start_time,
            {
                "note": "ok",
                "mem_mb": mem_mb,
                "block_rows": len(block_ev_df),
                "substation_rows": len(substation_ev_df),
                "qa": qa_rows,
            },
        )

    except Exception as exc:
        logging.error("[%s] Failed: %s", job_name, exc)
        return (
            job_name,
            False,
            time.time() - start_time,
            {"error": str(exc)},
        )


def _parse_years_arg(years_arg: str | None) -> list[int]:
    if not years_arg:
        return list(YEARS_TO_RUN)
    years = [int(y.strip()) for y in years_arg.split(",") if y.strip()]
    invalid = [y for y in years if y not in YEARS_TO_RUN]
    if invalid:
        raise ValueError(
            f"Invalid years {invalid}. Valid options: {YEARS_TO_RUN}"
        )
    return years


def compute_safe_processes(requested: int | None, max_ram_gb: float) -> int:
    """Cap worker count so estimated total RAM stays under max_ram_gb."""
    cpu_cap = os.cpu_count() or 1
    requested_processes = requested or cpu_cap

    mem = psutil.virtual_memory()
    available_gb = mem.available / (1024**3)
    budget_gb = min(max_ram_gb, available_gb * 0.90)

    safe_by_memory = max(int(budget_gb // ESTIMATED_RAM_PER_WORKER_GB), 1)
    num_processes = max(1, min(requested_processes, safe_by_memory))
    return num_processes, available_gb, budget_gb


def build_job_list(args: argparse.Namespace) -> list[tuple]:
    mappings_dir = get_mappings_dir()
    adoption_dir = get_adoption_dir()
    years = _parse_years_arg(args.years)

    if args.state:
        states = [s for s in STATES if s["abbr"] == args.state.upper()]
        if not states:
            raise ValueError(f"Unknown state abbreviation: {args.state}")
    else:
        states = list(STATES)

    if args.scenario:
        scenario_arg = args.scenario.strip().upper()
        if scenario_arg.startswith("S"):
            scenario_arg = scenario_arg[1:]
        if scenario_arg not in SCENARIOS_TO_RUN:
            raise ValueError(
                f"Invalid scenario {args.scenario!r}. Valid: {SCENARIOS_TO_RUN}"
            )
        scenarios = [scenario_arg]
    else:
        scenarios = list(SCENARIOS_TO_RUN)

    jobs = []
    for state in states:
        for scenario_code in scenarios:
            jobs.append(
                (
                    state,
                    scenario_code,
                    years,
                    mappings_dir,
                    adoption_dir,
                    args.overwrite,
                    not args.no_block_output,
                )
            )
    return jobs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Downscale tract EV adoption to census blocks and aggregate EV counts "
            "by substation (Voronoi) for EVI-Pro Lite / SPEECh fleet_size input."
        )
    )
    parser.add_argument(
        "--state",
        type=str,
        help="Process a single state abbreviation (e.g., CA).",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        help="Process a single scenario (e.g., 60 or S60).",
    )
    parser.add_argument(
        "--years",
        type=str,
        help=f"Comma-separated years (default: {','.join(map(str, YEARS_TO_RUN))}).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Reprocess even if output files already exist.",
    )
    parser.add_argument(
        "--processes",
        type=int,
        default=None,
        help="Max parallel workers (also capped by --max-gb memory budget).",
    )
    parser.add_argument(
        "--max-gb",
        type=float,
        default=MAX_RAM_GB,
        help=f"Total RAM budget for all workers (default: {MAX_RAM_GB}).",
    )
    parser.add_argument(
        "--no-block-output",
        action="store_true",
        help="Skip writing per-block EV CSVs (substation totals only).",
    )
    return parser.parse_args()


def main() -> None:
    setup_logging()
    args = parse_args()

    logging.info("--- EVI-Pro Data Input Integrator ---")
    logging.info("Mappings dir: %s", get_mappings_dir())
    logging.info("Adoption dir: %s", get_adoption_dir())

    try:
        jobs = build_job_list(args)
    except Exception as exc:
        logging.error("Failed to build job list: %s", exc)
        return

    if not jobs:
        logging.info("No jobs to process.")
        return

    num_processes, available_gb, budget_gb = compute_safe_processes(
        args.processes, args.max_gb
    )
    logging.info("Created %d jobs.", len(jobs))
    logging.info(
        "Available memory: %.2f GB, RAM budget: %.2f GB, "
        "estimated %.2f GB/worker, using %d process(es).",
        available_gb,
        budget_gb,
        ESTIMATED_RAM_PER_WORKER_GB,
        num_processes,
    )

    successful = []
    failed = []

    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=num_processes) as pool:
        results = list(
            tqdm(
                pool.imap_unordered(process_job, jobs),
                total=len(jobs),
                desc="Aggregating EVs",
            )
        )

    for name, ok, duration, info in results:
        entry = {"name": name, "duration": duration, "info": info}
        if ok:
            successful.append(entry)
        else:
            failed.append(entry)

    logging.info("--- Complete: %d succeeded, %d failed ---", len(successful), len(failed))
    for entry in sorted(successful, key=lambda x: x["name"]):
        info = entry["info"] or {}
        mem = info.get("mem_mb")
        mem_msg = f", peak RAM {mem:.1f} MB" if mem else ""
        logging.info(
            "  OK %s (%.2fs%s, %s)",
            entry["name"],
            entry["duration"],
            mem_msg,
            info.get("note", ""),
        )
    for entry in failed:
        logging.error(
            "  FAIL %s: %s",
            entry["name"],
            entry["info"].get("error", "unknown"),
        )

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
