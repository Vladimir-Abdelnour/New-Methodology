# EVI Pro data input integrator — Overview

Prepare **substation-level EV fleet sizes** (ΔEVs) for EVI-Pro Lite / SPEECh by downscaling tract adoption to census blocks and summing within each Voronoi service territory.

This replaces the tract-level ELaadNL charging-profile scaling step for the new methodology (Steps 1–2).

## Script

| Script | Role | Doc |
|--------|------|-----|
| `aggregate_ev_by_substation.py` | Block downscale + substation aggregation | [aggregate_ev_by_substation.md](aggregate_ev_by_substation.md) |

## Methodology

**Step 1 — Census-block EV downscaling (unchanged)**

\[
EV_{block,k} = \frac{EV_{tract,i}}{N_{blocks,i}}
\]

Each tract's EV count is divided evenly across its constituent blocks listed in the state mapping file.

**Step 2 — Aggregate before charging-profile tool**

\[
\Delta EV_s = \sum_{k \in blocks(s)} EV_{block,k}
\]

Block EV counts are summed for all blocks geometrically assigned to substation \(s\) (Voronoi polygon).

## Upstream / downstream

| Direction | Source | What it provides |
|-----------|--------|------------------|
| **Upstream** | Adoption Model | `adoption_trajectories_S*.csv` (tract `EV_YYYY`) |
| **Upstream** | Geospatial Assignment / Merging | `{STATE}_mapping.csv` (block → Voronoi) |
| **Downstream** | EVI-Pro Lite / SPEECh (external) | `delta_evs` → `fleet_size` / `total_evs` |
| **Downstream** | Future merging stage | Substation load profiles from EVI-Pro (not tract `ev_load_*.csv`) |

## Typical run

```bash
cd "EVI Pro data input integrator"
pip install pandas psutil tqdm
python aggregate_ev_by_substation.py
```

Single state / scenario:

```bash
python aggregate_ev_by_substation.py --state CA --scenario 60 --overwrite
```

## Outputs

| Path | Description |
|------|-------------|
| `outputs/substation_ev_counts/S{scenario}/substation_ev_counts_{STATE}.csv` | ΔEVs per Voronoi × year (primary EVI-Pro input) |
| `outputs/block_ev_counts/S{scenario}/block_ev_counts_{STATE}.csv` | Per-block EV counts (optional audit trail) |

See [aggregate_ev_by_substation.md](aggregate_ev_by_substation.md) for column definitions and memory settings.
