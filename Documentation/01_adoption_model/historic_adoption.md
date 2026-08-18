## `historic_adoption.py` (Historic EV downscaling)

### Purpose

- Downscales historic EV counts from parent geographies (ZIP → County → State) to census tracts.
- Computes tract-year historic EV counts (`EV_i_y`) and historic EV adoption shares (`A_i_y`).

### Key inputs

- `inputs/EV_counts_ZIP_code/**/EV_Counts_*_YYYY.csv` (ZIP-level EV parent totals)
- `inputs/EV_counts_county/**/ev_count_by_county_YYYY.xlsx` (county-level EV parent totals)
- `inputs/EV_counts_state.xlsx` (state-level EV parent totals and state fleet totals)
  - For state EV parent totals: uses the `Electric (EV)` column when state fallback is used.
  - For fleet totals (critical fix): uses the **sum of all vehicle-type columns** for 2024.
- `inputs/ZIP_tract_spatial_join.csv` (ZIP→tract mapping)
- Socio-economic inputs for PF computation:
  - `inputs/household_income_census_tract.csv`
  - `inputs/education_level_count.csv`
  - `inputs/ev_incentive_scores.xlsx`

### Key outputs

- `outputs/tract_propensity_factors.csv`: PF + demographics + `fleet_total_2024`
- `outputs/ev_tract_historic_long.csv`: tract-year historic EV counts and adoption shares
- `outputs/validation_parent_totals.csv`: verifies parent EV totals are conserved after downscaling

### Fleet vs target semantics (critical)

- **Fleet total used for historic shares**: the pipeline uses a **fixed tract fleet denominator** (no tract-fleet-by-year):
  - `V_i` in `outputs/ev_tract_historic_long.csv` is treated as `fleet_total_2024`.
  - `A_i_y = EV_i_y / fleet_total_2024`.

- **Allocation weights (mechanism preserved, base corrected)**:
  - Existing mechanism: `W_i = V_i * PF_i`
  - After fix: `V_i` is fleet total (2024), not households.

