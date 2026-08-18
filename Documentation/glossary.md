# Glossary

Shared definitions used across Adoption, Charging, Geospatial, and Merging stages.

## Scenarios

Scenario labels `S20`, `S40`, `S60`, `S80`, `S100` refer to **national / policy ambition levels** used when setting 2050 tract EV targets (and downstream loads). Higher `S` ⇒ higher 2050 EV targets. Not every stage runs all five scenarios (Charging/Merging often use a subset such as S60/S80/S100).

## Charging profiles

Managed-charging intensity labels used in Charging Profiles and Merging:

| Label | Meaning |
|-------|---------|
| `regular` | Unmanaged / baseline charging |
| `smart_25` … `smart_100` | Increasing share of smart / deferred charging |

## Propensity factor (PF)

Tract-level socio-economic index in \([0,1]\)-style ranking space used to allocate EV counts and targets.

- **Historic PF** (in `historic_adoption.py`):  
  `PF = 0.25·r_inc + 0.25·r_edu + 0.50·r_state`
- **Fitting PF_new** (in `propensity_factor_fitting.py`): adds neighborhood effect and reweights state incentives (typically `0.10·r_neigh`, state weight `0.40`).

Exact weights are defined in the scripts; treat this glossary as the conceptual map.

## Fleet vs household vs adoption share

| Symbol / column | Meaning |
|-----------------|--------|
| **Fleet** | Count of light-duty vehicles (all fuels) in a geography |
| **EV count** | Count of electric vehicles |
| **Adoption share `A`** | `EV / fleet` (or model share on a logistic curve) — **not** EV / households |
| **`V_i` in fitting params** | Tract **fleet_2050** (capacity / scale), not household count |
| **`V_i_weight` in fitting datasets** | Typically `fleet_2024 / fleet_2050` used as a weight in MATLAB |

Historic series use a **fixed 2024 fleet denominator**:  
`A_i_y = EV_i_y / fleet_total_2024`.

State EV workbooks: the EV parent series uses the `Electric (EV)` column; **fleet** is the sum of all fuel-type vehicle columns.

## Logistic adoption model

\[
A(t) = \frac{K_i}{1 + \exp(-R_i (t - t_{\mathrm{half}}))}
\]

- `K_i` — tract saturation (from PF / scenario targets)  
- `R_i` — growth rate (`R_fit` from MATLAB)  
- `t_half` — inflection year (commonly `2037.5` in this codebase)

Projected EV counts: `EV_year = A(year) · fleet_total_2050` (see `plotting.py`).

## Geospatial IDs

| ID | Typical length | Meaning |
|----|----------------|---------|
| Tract GEOID | 11 digits | State + County + Tract |
| Block GEOID | 15 digits | Tract + block group + block |
| `Voronoi_ID` | string | Substation / Voronoi cell ID (`STATE` + territory/substation key) |
| `SERVICE` | string | Utility / retail service territory identifier |

In Merging mappings, `GEOID` is the **block** ID used to weight tract load into Voronoi cells.

## CUPI (priority substations)

Composite Utility Priority Index from `priority_substations_analysis.py`:

- Within each `SERVICE`, rank substations by peak load and by annual energy  
- Normalize ranks → `CUPI = 0.5·R_peak + 0.5·R_energy`  
- **Lower CUPI ⇒ higher priority** (top-decile style thresholds documented in the Merging priority doc)

## CRS

Geospatial processing in this repo generally uses **EPSG:3857** (Web Mercator) for joins. Export scripts often reproject to **EPSG:4326** for ArcGIS / web maps.
