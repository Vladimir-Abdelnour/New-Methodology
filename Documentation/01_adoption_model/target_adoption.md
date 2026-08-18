## `target_adoption.py` (Targets + fleet totals)

### Purpose

- Computes **tract-level EV adoption targets for 2050** for scenarios \(S \in \{0.20,0.40,0.60,0.80,1.00\}\).
- Computes **state fleet totals** from `inputs/EV_counts_state.xlsx`, projects to 2050 using the required linear-from-2024 rule, and allocates **tract fleet totals for 2024 and 2050** using **PF-only** shares.

### Key inputs

- `inputs/EV_counts_state.xlsx`
  - Sheets = years (e.g., 2016–2024)
  - Fleet total per state-year = sum across vehicle-type columns (all columns other than the state column)
- `outputs/tract_propensity_factors.csv` (preferred) or computed from raw inputs under `inputs/`
  - Must include `tract_id`, `state_id`, and `PF`
  - May include `households_total` (demographic only)

### Key outputs

- `outputs/state_fleet_2016_2024.csv`: raw state fleet totals from Excel (long format)
- `outputs/state_vehicle_projection_2050.csv`: per-state `fleet_total_state_2024`, `slope_per_year`, `g_state`, `fleet_total_state_2050`
- `outputs/tract_fleet_2024_2050.csv`: tract `fleet_total_2024` and `fleet_total_2050` (PF-only allocation from state totals)
- `outputs/validation_fleet_allocation_2024_2050.csv`: per-state allocation diagnostics (tract-sum vs state total)
- `outputs/tract_targets_S{20,40,60,80,100}.csv`: tract targets for each scenario

### Fleet vs target semantics (critical)

- **Fleet totals**
  - `fleet_total_state_year` comes only from `EV_counts_state.xlsx`
  - `fleet_total_state_2050 = fleet_total_state_2024 * (1 + g_state * (2050-2024))`
  - Tract fleet allocation (PF-only):
    - `fleet_total_tract_{2024|2050} = fleet_total_state_{2024|2050} * (PF_i / sum(PF_state))`

- **EV target shares (do not change mechanism)**
  - The script keeps the existing scenario mechanism:
    - `K_i = min(1, alpha_state * PF_i)`
    - `alpha_state` is solved per state so the scenario total holds.

- **EV target counts (correct fleet multiplier)**
  - `EV_target_i = K_i * fleet_total_2050`
  - The output also includes explicit aliases:
    - `EV_target_share_2050` and `EV_target_count_2050`

