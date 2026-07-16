## `propensity_factor_fitting.py` (PF_new + MATLAB prep)

### Purpose

- Computes updated propensity factors `PF_new` using income, education, state incentives, and neighborhood effects.
- Prepares MATLAB-ready CSVs combining historic observations and the 2050 target point for growth-rate fitting.

### Key inputs

- Historic adoption from `outputs/ev_tract_historic_long.csv`
  - Uses `A_i_y` directly if present; otherwise computes `A_i_y = EV_i_y / fleet_total_2024`.
  - Uses `fleet_total_2024` as the **historic-point weight** (via `V_i_weight` in the fitting dataset).
- Neighborhood effect: `outputs/tract_neighborhood_effect_2023.csv`
- Scenario targets: `outputs/tract_targets_S{20,40,60,80,100}.csv`
  - Requires `K_i` (target share) and fleet total for 2050 (`fleet_total_2050` / legacy `V_i_2050`)
  - Uses `EV_target_count_2050` when present; otherwise derives `EV_target_i = K_i * fleet_total_2050`.

### Key outputs

- `intermediate/matlab_inputs/fitting_dataset_S{scenario}.csv`
  - Columns include `tract_id`, `year`, `y_obs`, `V_i_weight`, `is_target_point`, `K_i`
  - **Meaning of `V_i_weight`**:
    - Historic points: `fleet_total_2024`
    - Target point (2050): `fleet_total_2050`
- `intermediate/matlab_inputs/tract_params_S{scenario}.csv`
  - Includes `K_i`, `R_guess`, bounds, and `V_i`
  - **Meaning of `V_i`**: `fleet_total_2050` (used downstream for EV count trajectories)

### Fleet vs household semantics (critical)

- Household totals are used only to compute income-based indices; they are stored as `households_total` and are **not** used as fleet.

