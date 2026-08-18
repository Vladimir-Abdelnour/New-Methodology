# aggregate_ev_by_substation.py

Downscales tract-level EV adoption trajectories to census blocks and aggregates EV counts by substation (Voronoi polygon) for EVI-Pro Lite / SPEECh fleet-size input.

## Requirements

```bash
pip install pandas psutil tqdm
```

Python 3.10+ recommended (uses `multiprocessing` spawn context).

## Inputs

See [inputs catalog](../../EVI%20Pro%20data%20input%20integrator/inputs/README.md).

The script searches, in order:

1. `inputs/` under this module
2. `Merging/inputs/`
3. `Geospatial Assignment/outputs/`
4. `Adoption Model/outputs/`

## Outputs

### Substation EV counts (primary)

**Path:** `outputs/substation_ev_counts/S{scenario}/substation_ev_counts_{STATE}.csv`

| Column | Description |
|--------|-------------|
| `STATE` | Two-letter state abbreviation |
| `state_fips` | Two-digit state FIPS |
| `scenario` | e.g. `S60`, `S80`, `S100` |
| `year` | Forecast year (2025–2050) |
| `Voronoi_ID` | Substation / Voronoi identifier |
| `SERVICE` | Utility service territory ID |
| `delta_evs` | **ΔEVs** — total EVs in this substation territory |
| `block_count` | Census blocks contributing |
| `tract_count` | Unique tracts contributing |

`delta_evs` is the scalar passed to EVI-Pro Lite as `fleet_size` (after any API reference-fleet scaling) or to SPEECh as `total_evs`.

### Block EV counts (audit)

**Path:** `outputs/block_ev_counts/S{scenario}/block_ev_counts_{STATE}.csv`

| Column | Description |
|--------|-------------|
| `GEOID` | 15-digit block ID |
| `TRACT_ID` | 11-digit tract ID |
| `STATE`, `state_fips` | State identifiers |
| `Voronoi_ID`, `SERVICE` | Substation assignment |
| `scenario`, `year` | Scenario and forecast year |
| `ev_count` | Downscaled EV count for this block |

Skip with `--no-block-output` to save disk space.

## Usage

```bash
cd "EVI Pro data input integrator"
python aggregate_ev_by_substation.py
```

### Options

| Option | Description |
|--------|-------------|
| `--state STATE` | Single state (e.g. `CA`) |
| `--scenario SCENARIO` | Single scenario (`60` or `S60`) |
| `--years YEARS` | Comma-separated years (default: 2025,2030,…,2050) |
| `--overwrite` | Reprocess existing outputs |
| `--processes N` | Max parallel workers |
| `--max-gb GB` | Total RAM budget (default: **10 GB**) |
| `--no-block-output` | Write substation totals only |

### Examples

```bash
# Full national run, 10 GB RAM cap (default)
python aggregate_ev_by_substation.py

# California only, scenario S80
python aggregate_ev_by_substation.py --state CA --scenario 80 --overwrite

# Two milestone years, 4 workers
python aggregate_ev_by_substation.py --years 2030,2050 --processes 4
```

## Parallelism & memory

Jobs are defined per **(state, scenario)** pair. Each worker writes unique output files.

Memory is capped to stay within a local budget (default **10 GB** on macOS), matching the pattern used in Merging and Adoption Model exports:

```python
MAX_RAM_GB = 10.0
ESTIMATED_RAM_PER_WORKER_GB = 1.0
```

Worker count:

```
safe_processes = min(requested, available_RAM × 0.90 / 1.0 GB)
```

Large states (CA, TX) use the most RAM per worker; the cap prevents oversubscription on 12–16 GB machines.

## QA

For each state job the script logs tract vs. substation EV totals per year. Non-zero deltas usually mean tracts with no mapped blocks in that state (expected for partial mapping coverage).

## EVI-Pro Lite note

The hosted API accepts discrete `fleet_size` values (`1000`, `10000`, `50000`). Use `delta_evs` from this script and scale API reference profiles:

\[
L_{EV,s,t} = \frac{\Delta EV_s}{fleet\_size_{ref}} \cdot L_{API,t}
\]

National reference parameters (`mean_dvmt`, `pev_dist`, charging strategy, etc.) are set in the external EVI-Pro workspace, not in this integrator.
