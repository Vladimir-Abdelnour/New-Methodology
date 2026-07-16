"""
===============================================================================
Tract → Voronoi Yearly Metrics Aggregator (Parallel by State)

Description:
    This script aggregates tract-level yearly EV metrics to Voronoi polygons,
    running in parallel across US states.

    Inputs:
      A) Block → Voronoi mappings (per-state):
         - Directory: inputs/mappings/
         - Files: {STATE_CODE}_mapping.csv
         - Required columns: GEOID, Voronoi_ID, SERVICE, STATE

      B) Tract yearly metrics (all states together):
         - Directory: inputs/tract_charging_profiles/
         - Files: ev_load_S{scenario}_{charging_type}.csv
         - Required columns:
             scenario, charging_profile, tract_id, year,
             annual_energy_kwh, peak_kw

    Geography:
      - Block GEOID: 15-digit string; GEOID = state_fips(2) + county(3)
                     + tract_code(6) + block_code(4)
      - Tract GEOID: 11-digit string; TRACT_ID = GEOID[:11]

      All IDs are treated as zero-padded strings:
        - GEOID:      str.zfill(15)
        - TRACT_ID:   str.zfill(11)
        - tract_id:   str.zfill(11)
        - state_fips: str.zfill(2)

    Allocation Logic (per state, scenario, charging_type):
      1. From the mapping file, compute per-tract block counts and
         tract–Voronoi weights:
             tract_total_blocks[TRACT_ID]
             tract_polygon_blocks[TRACT_ID, Voronoi_ID, SERVICE]
             weight = tract_polygon_blocks / tract_total_blocks
      2. Stream the tract metrics CSV in chunks and, for each chunk:
           - Filter to configured years and to the state by state_fips.
           - Coerce annual_energy_kwh and peak_kw to float
             (non-numeric → 0, with logging).
           - Join to the weights on tract_id == TRACT_ID.
           - Allocate:
               annual_energy_kwh_alloc = annual_energy_kwh * weight
               peak_kw_alloc           = peak_kw * weight
           - Aggregate sums by Voronoi_ID, SERVICE, year (keeping scenario and
             charging_profile).
      3. Write one CSV per state:
           outputs/voronoi_yearly_metrics/S{scenario}/{charging_type}/
               voronoi_yearly_metrics_{STATE_CODE}.csv

    Peak Handling:
      Because only tract-level yearly scalar peaks are available, Voronoi
      peak_kw is computed as the SUM of allocated tract peaks (additive,
      coincident-peak assumption).

    Parallelism:
      - Jobs are defined per (state, scenario, charging_type).
      - Each worker writes to a unique output file.
      - Automatically determines number of parallel workers based on available
        system memory (estimating ~1.2 GB per worker for yearly metrics).
===============================================================================
"""
import os
import time
import logging
import argparse
import pandas as pd
from tqdm import tqdm
import psutil
import multiprocessing


# State mapping is required for FIPS/Abbr lookups
STATES = [
    {"name": "Alabama",     "fips": "01", "abbr": "AL"}, {"name": "Alaska",      "fips": "02", "abbr": "AK"},
    {"name": "Arizona",     "fips": "04", "abbr": "AZ"}, {"name": "Arkansas",    "fips": "05", "abbr": "AR"},
    {"name": "California",  "fips": "06", "abbr": "CA"}, {"name": "Colorado",    "fips": "08", "abbr": "CO"},
    {"name": "Connecticut", "fips": "09", "abbr": "CT"}, {"name": "Delaware",    "fips": "10", "abbr": "DE"},
    {"name": "Florida",     "fips": "12", "abbr": "FL"}, {"name": "Georgia",     "fips": "13", "abbr": "GA"},
    {"name": "Hawaii",      "fips": "15", "abbr": "HI"}, {"name": "Idaho",       "fips": "16", "abbr": "ID"},
    {"name": "Illinois",    "fips": "17", "abbr": "IL"}, {"name": "Indiana",     "fips": "18", "abbr": "IN"},
    {"name": "Iowa",        "fips": "19", "abbr": "IA"}, {"name": "Kansas",      "fips": "20", "abbr": "KS"},
    {"name": "Kentucky",    "fips": "21", "abbr": "KY"}, {"name": "Louisiana",   "fips": "22", "abbr": "LA"},
    {"name": "Maine",       "fips": "23", "abbr": "ME"}, {"name": "Maryland",    "fips": "24", "abbr": "MD"},
    {"name": "Massachusetts","fips": "25", "abbr": "MA"},{"name": "Michigan",    "fips": "26", "abbr": "MI"},
    {"name": "Minnesota",   "fips": "27", "abbr": "MN"}, {"name": "Mississippi", "fips": "28", "abbr": "MS"},
    {"name": "Missouri",    "fips": "29", "abbr": "MO"}, {"name": "Montana",     "fips": "30", "abbr": "MT"},
    {"name": "Nebraska",    "fips": "31", "abbr": "NE"}, {"name": "Nevada",      "fips": "32", "abbr": "NV"},
    {"name": "New Hampshire","fips": "33", "abbr": "NH"},{"name": "New Jersey",  "fips": "34", "abbr": "NJ"},
    {"name": "New Mexico",  "fips": "35", "abbr": "NM"}, {"name": "New York",    "fips": "36", "abbr": "NY"},
    {"name": "North Carolina","fips": "37", "abbr": "NC"},{"name": "North Dakota","fips": "38", "abbr": "ND"},
    {"name": "Ohio",        "fips": "39", "abbr": "OH"}, {"name": "Oklahoma",    "fips": "40", "abbr": "OK"},
    {"name": "Oregon",      "fips": "41", "abbr": "OR"}, {"name": "Pennsylvania","fips": "42", "abbr": "PA"},
    {"name": "Rhode Island","fips": "44", "abbr": "RI"},{"name": "South Carolina","fips": "45", "abbr": "SC"},
    {"name": "South Dakota","fips": "46", "abbr": "SD"},{"name": "Tennessee",   "fips": "47", "abbr": "TN"},
    {"name": "Texas",       "fips": "48", "abbr": "TX"}, {"name": "Utah",        "fips": "49", "abbr": "UT"},
    {"name": "Vermont",     "fips": "50", "abbr": "VT"}, {"name": "Virginia",    "fips": "51", "abbr": "VA"},
    {"name": "Washington",  "fips": "53", "abbr": "WA"}, {"name": "West Virginia","fips": "54", "abbr": "WV"},
    {"name": "Wisconsin",   "fips": "55", "abbr": "WI"}, {"name": "Wyoming",     "fips": "56", "abbr": "WY"}
]


# --- NEW CONFIGURATION FOR YEARLY METRICS ---

SCENARIOS_TO_RUN = ["20", "40", "60", "80", "100"]
YEARS_TO_RUN = [2025, 2030, 2035, 2040, 2045, 2050]
CHARGING_TYPES_TO_RUN = ["regular", "smart_25", "smart_50", "smart_75", "smart_100"]


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _validate_required_columns(df: pd.DataFrame, required_cols, file_path: str):
    """Raise a clear error if any required columns are missing."""
    missing = set(required_cols) - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in {file_path}: {sorted(missing)}")


def _parse_years_arg(years_arg: str | None) -> list[int]:
    """Parse a comma-separated years string into a list of ints."""
    if not years_arg:
        return YEARS_TO_RUN
    years: list[int] = []
    for part in years_arg.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            years.append(int(part))
        except ValueError:
            logging.warning(f"Ignoring invalid year in --years: {part!r}")
    if not years:
        raise ValueError("No valid years parsed from --years argument.")
    return years


def _build_job_name(state_abbr: str, scenario_code: str, charging_type: str) -> str:
    scenario_label = f"S{scenario_code}"
    return f"{state_abbr}-{scenario_label}-{charging_type}"


def process_state_worker(args_tuple):
    """
    Worker function that processes a single state for a given
    (scenario, charging_type) combination.

    The function:
      - Loads the state mapping, computes tract → Voronoi weights, and polygon
        block counts.
      - Streams the tract-level yearly CSV in chunks, filtering to the state
        and configured years.
      - Allocates annual_energy_kwh and peak_kw using tract-level weights.
      - Aggregates to Voronoi_ID / SERVICE / year and writes a single
        per-state output CSV.
    """
    (
        state,
        scenario_code,
        charging_type,
        years_to_run,
        overwrite,
    ) = args_tuple

    start_time = time.time()
    state_abbr = state["abbr"]
    state_fips = state["fips"].zfill(2)
    scenario_label = f"S{scenario_code}"
    job_name = _build_job_name(state_abbr, scenario_code, charging_type)

    mappings_dir = os.path.join("inputs", "mappings")
    mapping_file = os.path.join(mappings_dir, f"{state_abbr}_mapping.csv")

    tract_profiles_dir = os.path.join("inputs", "tract_charging_profiles")
    metrics_file = os.path.join(
        tract_profiles_dir, f"ev_load_S{scenario_code}_{charging_type}.csv"
    )

    output_dir = os.path.join(
        "outputs", "voronoi_yearly_metrics", scenario_label, charging_type
    )
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, f"voronoi_yearly_metrics_{state_abbr}.csv")

    if os.path.exists(output_file) and not overwrite:
        duration = time.time() - start_time
        logging.info(
            f"[{job_name}] Output already exists and --overwrite not set. Skipping."
        )
        process = psutil.Process(os.getpid())
        mem_usage_mb = process.memory_info().rss / (1024 * 1024)
        return (
            job_name,
            True,
            duration,
            {"mem_mb": mem_usage_mb, "qa_deltas": [], "note": "skipped_existing"},
        )

    try:
        # --- Validate existence of required files ---
        if not os.path.exists(mapping_file):
            raise FileNotFoundError(
                f"Mapping file not found for state {state_abbr}: {mapping_file}"
            )

        if not os.path.exists(metrics_file):
            raise FileNotFoundError(
                f"Tract metrics file not found for scenario {scenario_label}, "
                f"charging_type {charging_type}: {metrics_file}"
            )

        logging.info(
            f"[{job_name}] Starting. Using additive coincident-peak assumption: "
            f"Voronoi peak_kw is the sum of allocated tract peaks."
        )

        # --- Load and prepare mapping (block → Voronoi, SERVICE, TRACT_ID) ---
        mapping_required_cols = {"GEOID", "Voronoi_ID", "SERVICE", "STATE"}
        mapping_df = pd.read_csv(mapping_file, dtype=str)
        _validate_required_columns(mapping_df, mapping_required_cols, mapping_file)

        # Standardize IDs
        mapping_df["GEOID"] = mapping_df["GEOID"].astype(str).str.strip().str.zfill(15)
        mapping_df["TRACT_ID"] = mapping_df["GEOID"].str[:11].str.zfill(11)
        mapping_df["Voronoi_ID"] = mapping_df["Voronoi_ID"].astype(str).str.strip()
        mapping_df["SERVICE"] = mapping_df["SERVICE"].astype(str).str.strip()
        mapping_df["STATE"] = mapping_df["STATE"].astype(str).str.strip().str.upper()
        mapping_df["state_fips"] = state_fips

        # Ensure SERVICE is consistent with Voronoi_ID prefix (territory_id)
        # This prevents downstream grouping errors when SERVICE labels drift.
        service_from_voronoi = mapping_df["Voronoi_ID"].str.split("-", n=1).str[0]
        service_mismatch = service_from_voronoi != mapping_df["SERVICE"]
        mismatch_count = int(service_mismatch.sum())
        if mismatch_count > 0:
            logging.warning(
                "[%s] Found %d rows where SERVICE != Voronoi_ID prefix in %s. "
                "Overwriting SERVICE with Voronoi_ID prefix (territory_id).",
                job_name,
                mismatch_count,
                os.path.basename(mapping_file),
            )
            mapping_df.loc[service_mismatch, "SERVICE"] = service_from_voronoi.loc[service_mismatch]

        # Compute per-tract total blocks
        tract_total_blocks = (
            mapping_df.groupby("TRACT_ID")["GEOID"].nunique().rename("tract_total_blocks")
        )

        # Compute per-tract / Voronoi / SERVICE block counts
        polygon_blocks = (
            mapping_df.groupby(["TRACT_ID", "Voronoi_ID", "SERVICE"])["GEOID"]
            .nunique()
            .rename("block_count")
            .reset_index()
        )

        weights_df = polygon_blocks.merge(
            tract_total_blocks, on="TRACT_ID", how="left"
        )
        # Avoid division by zero
        weights_df["tract_total_blocks"] = weights_df["tract_total_blocks"].replace(
            0, 1
        )
        weights_df["weight"] = (
            weights_df["block_count"] / weights_df["tract_total_blocks"]
        )

        # Polygon-level total block counts for QA column
        polygon_block_counts = (
            mapping_df.groupby(["Voronoi_ID", "SERVICE"])["GEOID"]
            .nunique()
            .reset_index(name="block_count")
        )

        # --- Prepare to stream tract metrics ---
        metrics_required_cols = {
            "scenario",
            "charging_profile",
            "tract_id",
            "year",
            "annual_energy_kwh",
            "peak_kw",
        }

        # Validate columns using header only
        header_df = pd.read_csv(metrics_file, nrows=0)
        _validate_required_columns(header_df, metrics_required_cols, metrics_file)

        years_set = set(int(y) for y in years_to_run)

        # State-level QA totals (tract side)
        from collections import defaultdict

        state_totals_by_year = defaultdict(
            lambda: {"annual_energy_kwh": 0.0, "peak_kw": 0.0}
        )

        # Track numeric coercions
        coercion_counts = {"annual_energy_kwh": 0, "peak_kw": 0}

        # For optional QA column: number of unique tracts contributing
        tract_sets_by_polygon_year = defaultdict(set)

        partial_results: list[pd.DataFrame] = []

        # Stream in chunks to handle large files
        chunk_iter = pd.read_csv(
            metrics_file,
            dtype=str,
            usecols=list(metrics_required_cols),
            chunksize=200_000,
        )

        for chunk in chunk_iter:
            # Standardize IDs - ensure tract_id is exactly 11 digits with leading zeros
            chunk["tract_id"] = chunk["tract_id"].astype(str).str.strip().str.zfill(11)

            # Normalize scenario and charging_profile to our expectation
            chunk["scenario"] = scenario_label
            chunk["charging_profile"] = charging_type

            # Coerce year to numeric and filter to desired years
            chunk["year"] = pd.to_numeric(chunk["year"], errors="coerce")
            chunk = chunk[chunk["year"].isin(years_set)]
            if chunk.empty:
                continue
            chunk["year"] = chunk["year"].astype(int)

            # Filter to this state cheaply using state_fips from tract_id
            chunk = chunk[chunk["tract_id"].str[:2] == state_fips]
            if chunk.empty:
                continue

            # Coerce numeric metrics; non-numeric → 0, but log count
            for col in ("annual_energy_kwh", "peak_kw"):
                original_na = chunk[col].isna().sum()
                numeric = pd.to_numeric(chunk[col], errors="coerce")
                new_na = numeric.isna().sum()
                coerced = max(new_na - original_na, 0)
                coercion_counts[col] += coerced
                chunk[col] = numeric.fillna(0.0)

            # Update tract-side QA totals
            qa_group = (
                chunk.groupby("year")[["annual_energy_kwh", "peak_kw"]].sum().reset_index()
            )
            for _, row in qa_group.iterrows():
                y = int(row["year"])
                state_totals_by_year[y]["annual_energy_kwh"] += float(
                    row["annual_energy_kwh"]
                )
                state_totals_by_year[y]["peak_kw"] += float(row["peak_kw"])

            # Join to weights on tract_id == TRACT_ID
            # Ensure both keys are strings and properly padded (defensive programming)
            chunk["tract_id"] = chunk["tract_id"].astype(str).str.strip().str.zfill(11)
            weights_df["TRACT_ID"] = weights_df["TRACT_ID"].astype(str).str.strip().str.zfill(11)
            
            merged = chunk.merge(
                weights_df,
                left_on="tract_id",
                right_on="TRACT_ID",
                how="left",
            )

            # Drop tracts with no mapping weights
            merged = merged[merged["weight"].notna()]
            if merged.empty:
                # Log diagnostic info if merge failed
                sample_tract_ids = chunk["tract_id"].unique()[:5].tolist()
                sample_mapping_tract_ids = weights_df["TRACT_ID"].unique()[:5].tolist()
                logging.warning(
                    f"[{job_name}] No matching tract-to-Voronoi weights found for "
                    f"{len(chunk)} tract records in this chunk. "
                    f"Sample input tract_ids: {sample_tract_ids}, "
                    f"Sample mapping TRACT_IDs: {sample_mapping_tract_ids}"
                )
                continue

            # Add state_fips and STATE (constant) columns
            merged["state_fips"] = state_fips
            merged["STATE"] = state_abbr  # Add STATE column for grouping

            # Allocate metrics using tract → polygon weights
            merged["annual_energy_kwh_alloc"] = (
                merged["annual_energy_kwh"] * merged["weight"]
            )
            merged["peak_kw_alloc"] = merged["peak_kw"] * merged["weight"]

            # Track contributing tracts per (year, Voronoi_ID, SERVICE)
            grouped_tracts = (
                merged.groupby(["year", "Voronoi_ID", "SERVICE"])["TRACT_ID"]
                .unique()
                .reset_index()
            )
            for _, row in grouped_tracts.iterrows():
                key = (int(row["year"]), row["Voronoi_ID"], row["SERVICE"])
                tract_sets_by_polygon_year[key].update(row["TRACT_ID"])

            # Aggregate to Voronoi / SERVICE / year / scenario / charging_profile
            group_cols = [
                "STATE",
                "state_fips",
                "scenario",
                "charging_profile",
                "year",
                "Voronoi_ID",
                "SERVICE",
            ]
            partial = (
                merged.groupby(group_cols)[
                    ["annual_energy_kwh_alloc", "peak_kw_alloc"]
                ]
                .sum()
                .reset_index()
            )
            # Rename to final column names
            partial = partial.rename(
                columns={
                    "annual_energy_kwh_alloc": "annual_energy_kwh",
                    "peak_kw_alloc": "peak_kw",
                }
            )
            partial_results.append(partial)

        if not partial_results:
            duration = time.time() - start_time
            logging.warning(
                f"[{job_name}] No matching tract data found for state {state_abbr}. "
                f"No output file written."
            )
            process = psutil.Process(os.getpid())
            mem_usage_mb = process.memory_info().rss / (1024 * 1024)
            return (
                job_name,
                True,
                duration,
                {
                    "mem_mb": mem_usage_mb,
                    "qa_deltas": [],
                    "note": "no_data_for_state",
                },
            )

        # Combine all partial aggregations and re-aggregate to ensure uniqueness
        combined = pd.concat(partial_results, ignore_index=True)
        group_cols_final = [
            "STATE",
            "state_fips",
            "scenario",
            "charging_profile",
            "year",
            "Voronoi_ID",
            "SERVICE",
        ]
        final_df = (
            combined.groupby(group_cols_final)[["annual_energy_kwh", "peak_kw"]]
            .sum()
            .reset_index()
        )

        # Optional QA column: tract_count (unique contributing tracts)
        tract_records = []
        for (year_val, voronoi_id, service), tracts in tract_sets_by_polygon_year.items():
            tract_records.append(
                {
                    "year": int(year_val),
                    "Voronoi_ID": voronoi_id,
                    "SERVICE": service,
                    "tract_count": len(tracts),
                }
            )
        if tract_records:
            tract_df = pd.DataFrame(tract_records)
            final_df = final_df.merge(
                tract_df, on=["year", "Voronoi_ID", "SERVICE"], how="left"
            )

        # Optional QA column: block_count (total blocks in polygon)
        final_df = final_df.merge(
            polygon_block_counts, on=["Voronoi_ID", "SERVICE"], how="left"
        )

        # Write final per-state output
        final_df.to_csv(output_file, index=False)
        logging.info(
            f"[{job_name}] Wrote Voronoi yearly metrics for state {state_abbr} "
            f"to {output_file}"
        )

        # --- QA: Compare tract totals vs aggregated Voronoi totals per year ---
        qa_deltas = []
        voronoi_totals = (
            final_df.groupby("year")[["annual_energy_kwh", "peak_kw"]]
            .sum()
            .reset_index()
        )
        for _, row in voronoi_totals.iterrows():
            year_val = int(row["year"])
            tract_totals = state_totals_by_year.get(
                year_val, {"annual_energy_kwh": 0.0, "peak_kw": 0.0}
            )
            vor_energy = float(row["annual_energy_kwh"])
            vor_peak = float(row["peak_kw"])
            tract_energy = float(tract_totals["annual_energy_kwh"])
            tract_peak = float(tract_totals["peak_kw"])

            delta_energy = vor_energy - tract_energy
            delta_peak = vor_peak - tract_peak

            qa_deltas.append(
                {
                    "year": year_val,
                    "delta_annual_energy_kwh": delta_energy,
                    "delta_peak_kw": delta_peak,
                }
            )

            logging.info(
                f"[{job_name}] QA year {year_val}: "
                f"Voronoi vs tract annual_energy_kwh delta = {delta_energy:.6f}, "
                f"peak_kw delta = {delta_peak:.6f}"
            )

        # Log numeric coercion statistics
        for col, count in coercion_counts.items():
            if count > 0:
                logging.warning(
                    f"[{job_name}] Coerced {count} non-numeric values to 0 for column '{col}'."
                )

        process = psutil.Process(os.getpid())
        mem_usage_mb = process.memory_info().rss / (1024 * 1024)

        duration = time.time() - start_time
        return (
            job_name,
            True,
            duration,
            {"mem_mb": mem_usage_mb, "qa_deltas": qa_deltas, "note": "ok"},
        )

    except Exception as e:
        duration = time.time() - start_time
        logging.error(f"[{job_name}] Failed with error: {e}")
        return (job_name, False, duration, {"error": str(e)})


def get_job_list(args):
    """Build a master list of all (state, scenario, charging_type) jobs."""
    job_list = []

    # Filter states
    if args.state:
        states_to_run = [s for s in STATES if s["abbr"] == args.state.upper()]
        if not states_to_run:
            raise ValueError(f"Unknown state abbreviation: {args.state}")
    else:
        states_to_run = list(STATES)

    # Filter scenarios
    if args.scenario:
        scenario_arg = args.scenario.strip().upper()
        # Accept "60" or "S60"
        if scenario_arg.startswith("S"):
            scenario_arg = scenario_arg[1:]
        if scenario_arg not in SCENARIOS_TO_RUN:
            raise ValueError(
                f"Invalid scenario {args.scenario!r}. "
                f"Valid options: {SCENARIOS_TO_RUN}"
            )
        scenarios_to_run = [scenario_arg]
    else:
        scenarios_to_run = list(SCENARIOS_TO_RUN)

    # Filter charging types
    if args.charging_type:
        if args.charging_type not in CHARGING_TYPES_TO_RUN:
            raise ValueError(
                f"Invalid charging type {args.charging_type!r}. "
                f"Valid options: {CHARGING_TYPES_TO_RUN}"
            )
        charging_types_to_run = [args.charging_type]
    else:
        charging_types_to_run = list(CHARGING_TYPES_TO_RUN)

    # Years to run
    years_to_run = _parse_years_arg(args.years)

    for state in states_to_run:
        state_abbr = state["abbr"]
        for scenario_code in scenarios_to_run:
            scenario_label = f"S{scenario_code}"
            for charging_type in charging_types_to_run:
                output_dir = os.path.join(
                    "outputs", "voronoi_yearly_metrics", scenario_label, charging_type
                )
                output_file = os.path.join(
                    output_dir, f"voronoi_yearly_metrics_{state_abbr}.csv"
                )

                if not args.overwrite and os.path.exists(output_file):
                    logging.info(
                        f"[{_build_job_name(state_abbr, scenario_code, charging_type)}] "
                        f"Output already exists. Skipping job creation."
                    )
                    continue

                job_list.append(
                    (
                        state,
                        scenario_code,
                        charging_type,
                        years_to_run,
                        args.overwrite,
                    )
                )

    return job_list


def main(args):
    setup_logging()
    logging.info("--- Tract → Voronoi Yearly Metrics Aggregator ---")
    logging.info(
        "Assuming additive coincident peak: Voronoi peak_kw is computed as the "
        "sum of allocated tract peaks."
    )

    try:
        job_list = get_job_list(args)
    except Exception as e:
        logging.error(f"Error while building job list: {e}")
        return

    if not job_list:
        logging.info("No new jobs to process based on current configuration and files.")
        return

    logging.info(f"Created a to-do list with {len(job_list)} state-processing jobs.")

    # Automatically determine number of processes based on available memory
    available_mem_gb = psutil.virtual_memory().available / (1024**3)
    requested_processes = args.processes or (os.cpu_count() or 1)
    
    # Estimate memory per worker: ~1.2 GB for yearly metrics aggregation
    estimated_mem_per_worker_gb = 0.35
    # Reserve 10% of available memory for system
    available_mem_for_workers_gb = available_mem_gb * 0.90
    
    # Calculate safe number of workers based on memory
    safe_by_memory = max(int(available_mem_for_workers_gb // estimated_mem_per_worker_gb), 1)
    num_processes = max(1, min(requested_processes, safe_by_memory))

    logging.info(
        f"Available memory: {available_mem_gb:.2f} GB, "
        f"estimated memory per worker: {estimated_mem_per_worker_gb:.2f} GB, "
        f"requested processes: {requested_processes}, "
        f"using {num_processes} processes."
    )

    successful_runs = []
    failed_runs = []

    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=num_processes) as pool:
        results = list(
            tqdm(
                pool.imap_unordered(process_state_worker, job_list),
                total=len(job_list),
                desc="Processing States",
            )
        )

    for name, success, duration, info in results:
        if success:
            successful_runs.append(
                {"name": name, "duration": duration, "info": info}
            )
        else:
            failed_runs.append({"name": name, "duration": duration, "info": info})

    logging.info("--- Parallel processing complete. Final Summary ---")
    logging.info(f"Total jobs processed: {len(results)}")

    if successful_runs:
        logging.info(f"Successfully processed: {len(successful_runs)} jobs")
        for run in sorted(successful_runs, key=lambda x: x["name"]):
            info = run["info"] or {}
            mem_mb = info.get("mem_mb")
            note = info.get("note", "")
            qa_deltas = info.get("qa_deltas", [])
            mem_msg = f", Peak Worker Memory: {mem_mb:.2f} MB" if mem_mb else ""
            logging.info(
                f"  - {run['name']}: Took {run['duration']:.2f}s{mem_msg}, note={note}"
            )
            # Summarize QA deltas per job
            for qa in qa_deltas:
                logging.info(
                    f"      QA {run['name']} year {qa['year']}: "
                    f"delta_annual_energy_kwh={qa['delta_annual_energy_kwh']:.6f}, "
                    f"delta_peak_kw={qa['delta_peak_kw']:.6f}"
                )

    if failed_runs:
        logging.error(f"Failed: {len(failed_runs)} jobs")
        for run in sorted(failed_runs, key=lambda x: x["name"]):
            info = run["info"] or {}
            error_msg = info.get("error", "Unknown error")
            logging.error(
                f"  - {run['name']}: Failed after {run['duration']:.2f}s "
                f"with error: {error_msg}"
            )


if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(
        description=(
            "Aggregate tract-level yearly EV metrics to Voronoi polygons, "
            "parallelizing by state."
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--state",
        type=str,
        help="Optional: run for a single state abbreviation (e.g., 'CA').",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        help="Optional: single scenario to run: 20, 40, 60, 80, or 100 (or S20, S40, S60, S80, S100).",
    )
    parser.add_argument(
        "--charging-type",
        type=str,
        choices=CHARGING_TYPES_TO_RUN,
        help=(
            "Optional: single charging profile to run: "
            "regular, smart_25, smart_50, smart_75, or smart_100."
        ),
    )
    parser.add_argument(
        "--years",
        type=str,
        help=(
            "Optional: comma-separated list of years to process "
            "(e.g., '2025,2030,2035'). Defaults to all configured years."
        ),
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Force reprocessing even if per-state output files already exist.",
    )
    parser.add_argument(
        "--processes",
        type=int,
        help=(
            "Maximum number of parallel worker processes (states). "
            "Defaults to number of CPU cores, automatically limited by available memory."
        ),
    )

    args = parser.parse_args()
    main(args)

