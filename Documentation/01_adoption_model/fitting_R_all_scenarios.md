## MATLAB growth-rate fitting

Canonical docs live here (copied from the former `Adoption Model/docs/` notes).

| Script | Role |
|--------|------|
| `fitting_R_all_scenarios.m` | Loop all scenarios (S20–S100) |
| `fitting_R.m` | Single-scenario entry: `fitting_R` or `fitting_R(60)` |

Both fit tract-specific logistic growth rates `R_fit` with weighted least-squares on the MATLAB-ready CSVs from `propensity_factor_fitting.py`. Shared constants include `T_HALF = 2037.5` and expected `R` bounds ~0.05–0.5.

### Purpose

- Fits tract-specific logistic growth rates `R_fit` for each scenario using weighted least-squares.
- Consumes the MATLAB-ready CSVs produced by `propensity_factor_fitting.py`.

### Key inputs

- `intermediate/matlab_inputs/fitting_dataset_S{scenario}.csv`
  - Uses `V_i_weight` as weights (`sqrt(V_i_weight)` in residuals)
  - **Meaning of `V_i_weight`** (after the fleet fix):
    - Historic points: `fleet_total_2024`
    - Target point (2050): `fleet_total_2050`
- `intermediate/matlab_inputs/tract_params_S{scenario}.csv`
  - Includes `K_i`, `R_guess`, bounds, `PF_new`, and `V_i`
  - **Meaning of `V_i`** (after the fleet fix): `fleet_total_2050`

### Key outputs

- `outputs/tract_growth_rates_S{scenario}.csv`
  - Includes `R_fit`, `K_i`, `PF_new`, and `V_i` (fleet_total_2050)

### Important note

- This MATLAB script **does not read** `inputs/EV_counts_state.xlsx`.
- All fleet totals are computed in Python and passed into MATLAB via the CSV inputs.

