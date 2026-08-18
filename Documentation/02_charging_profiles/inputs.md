# Inputs Directory

Reference guide for the datasets used to model EV adoption trajectories and charging load profiles.

## Folder layout
- `Adoption Numbers/` – EV adoption trajectories by census tract for different scenarios.
- `Yearly Charging Profiles/` – 15‑minute charging demand profiles (kW) for baseline and smart‑charging cases.

## File details

### Adoption Numbers
Files: `adoption_trajectories_S60.csv`, `adoption_trajectories_S80.csv`, `adoption_trajectories_S100.csv`  
Purpose: Scenario-level EV uptake forecasts per census tract (S60/S80/S100 ≈ lower/medium/high adoption). Each row is one tract.

Columns:
- `tract_id`, `county_id`, `state_id`, `state_name` – geographic identifiers.
- `PF_new`, `K_i`, `R_fit`, `R_guess`, `V_i`, `rmse`, `fit_status` – model fit parameters/diagnostics.
- `A_2025_pct`, `A_2030_pct`, …, `A_2050_pct` – forecast EV adoption share (%) by year.
- `EV_2025`, `EV_2030`, …, `EV_2050` – absolute EV counts by year.

### Yearly Charging Profiles
Purpose: Hourly/quarter-hour load shapes for applying charging demand to adoption scenarios. All profiles are 15‑minute resolution unless noted.

Files:
- `charging_profile_regular.xlsx` – Uncontrolled (regular) charging profile.
  - Sheet `Absolute profile fraction`: `date_time`, `power_demand_home`, `power_demand_public`, `power_demand_fast`, `power_demand_workplace`, `power_demand_aggregated`.
- `charging_profile_smart 25%.xlsx` – Smart-charging profile with 25% smart participation.
  - Sheet `Absolute profile fraction`: `date_time`, `power_demand_home`, `power_demand_public`, `power_demand_aggregated`, `weekday`, `time`.
- `charging_profile_smart 50%.xlsx` – Smart-charging profile with 50% smart participation.
  - Same sheet/columns as 25%.
- `charging_profile_smart 80%.xlsx` – Smart-charging profile with 80% smart participation.
  - Sheet `Intro`: documentation link.
  - Sheet `Relative profile fraction`: `date_time`, `relative_home`, `relative_public`.
  - Sheet `Absolute profile fraction`: `date_time`, `power_demand_home`, `power_demand_public`, `power_demand_aggregated`, `weekday`, `time`.
- `charging_profile_smart 95%.xlsx` – Smart-charging profile with 95% smart participation.
  - Sheet `Absolute profile fraction`: `date_time`, `power_demand_home`, `power_demand_public`, `power_demand_aggregated`, `weekday`, `time`.

Notes:
- `power_demand_*` columns are aggregated load contributions (kW) for each segment; `power_demand_aggregated` sums the available segments in each file.
- `weekday`/`time` provide categorical keys useful for grouping/averaging.
- The smart profiles differ by assumed percentage of charging shifted/managed; select the file that matches the scenario being modeled.



