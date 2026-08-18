## `plotting.py` (Diagnostics + adoption trajectories)

### Purpose

- Generates diagnostic plots for sampled tracts using MATLAB-fitted `R_fit`.
- Produces adoption trajectory exports for 2025–2050 as shares and (optionally) EV counts.

### Key inputs

- `outputs/tract_growth_rates_S{scenario}.csv` (from MATLAB)
  - Requires `R_fit`, `K_i`, and `V_i`
  - **Meaning of `V_i`** (after the fleet fix): `fleet_total_2050`

### Key outputs

- `outputs/adoption_trajectories/adoption_trajectories_S{scenario}.csv`
  - Share columns: `A_2025_pct`, ..., `A_2050_pct`
  - Count columns (modes `num/both/adopt_num`): `EV_2025`, ..., `EV_2050`
  - Fleet columns: keeps `V_i` for backward compatibility and also writes `fleet_total_2050`

### Fleet vs share semantics (critical)

- The logistic model produces a **share** \(adoption fraction\) `A(t)`.\n+- EV counts are computed as:
  - `EV_year = A(year) * fleet_total_2050`
- This script does **not** compute fleet totals; it relies on fleet totals already embedded in MATLAB outputs.

