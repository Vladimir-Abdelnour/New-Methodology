# neighboorhood_effect.py

Computes tract-level **neighborhood effect** `r_neigh` from nearby tracts’ historic adoption rates, using inverse-square distance weighting.

> Filename keeps the historical spelling `neighboorhood_effect.py`.

## Purpose

For a chosen year (typically 2023):

1. Load tract centroids and historic adoption shares `A_i_y`.
2. For each tract, find neighbors within `max_distance_km` (default 100 km) via `cKDTree`.
3. Compute  
   `r_neigh_raw = Σ (A_n / D²)` and normalize by `Σ (1 / D²)`  
   (methodology Eqs. 9–10).
4. Write `r_neigh` per tract for use in PF_new fitting.

## Usage

```bash
cd "Adoption Model"
python neighboorhood_effect.py \
  --coord inputs/coordinate_census_tract.csv \
  --adoption outputs/ev_tract_historic_long.csv \
  --year 2023 \
  --max-distance-km 100 \
  --out outputs/tract_neighborhood_effect_2023.csv
```

## Inputs

| Path | Role |
|------|------|
| `inputs/coordinate_census_tract.csv` | Tract centroids (Lat, Long) |
| `outputs/ev_tract_historic_long.csv` | Historic adoption shares `A_i_y` |

## Outputs

| Path | Role |
|------|------|
| `outputs/tract_neighborhood_effect_YYYY.csv` | Per-tract `r_neigh` |

## Downstream

Consumed by [propensity_factor_fitting.md](propensity_factor_fitting.md) when building `PF_new`.

See also [overview.md](overview.md) and [glossary.md](../glossary.md).
