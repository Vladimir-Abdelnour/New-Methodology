# Manuscript 1 results plan

This is the plan for the adoption results package. It does not report findings. Figures and tables below are not built yet.

Do not change `config/methodology.yaml` while implementing this plan. The checks in "Model facts to preserve" are constraints on the analysis, not permission to retune the model.

## Model facts to preserve

These are what the current code does. The results text has to follow them.

1. **`S` is a 2050 saturation target, not realized 2050 penetration.** `src/evload/adoption/scenarios.py` chooses `alpha_S` so the vehicle-stock-weighted mean of `K_i,S = min(1, alpha_S R_i)` equals `S`. `src/evload/adoption/logistic.py` then sets penetration to `f = K / (1 + exp(-gamma (year - y_half)))` with `K` held fixed. The pipeline records `saturation_gap_2050 = K - f(2050)` and does not force `f(2050) = K`. `docs/methodology.md` Part 3 writes `EV_US,2050,S = S * sum(V_i)` for that saturation stock. Part 4's forecast count is `V * f`, which can be lower. Tables must show the saturation target and the realized stock-weighted penetration as different columns. Existing figure 17 already draws this gap. It is a diagnostic, not the national-trajectory figure.

2. **Inflection year is fixed.** `y_half` is 2037.5 for every tract and scenario. Gamma changes steepness only. Historical years do not move the inflection.

3. **History constrains gamma, not the 2050 level.** The same historical penetration series is fit separately against each scenario's `K`. A close historical fit is not evidence about 2050. Do not call it validation of the forecast.

4. **The stored forecast is not annual.** `forecast_years` are 2025, 2030, 2035, 2040, 2045, and 2050. Annual paths can be evaluated from columns already on `tract_adoption_forecast.parquet` (`K_i_S`, `gamma_i_S`) plus `y_half` and the fleet endpoints on `tract_features.parquet` (`V_2024`, `vehicle_stock` = `V_2050`). That evaluation does not refit gamma and does not run charging.

5. **Historical and forecast stock denominators are not the same series.** Historical allocation uses `tract_fleet_for_year`: the AFDC state total for that year, shared by `R_i`. The logistic's `fleet_for_year` uses the 2016 fleet through 2016, a flat 2024 fleet from 2017 through 2024, then a straight line from 2024 to 2050. Calibration against registrations must multiply fitted penetration by the historical `V_i`, not by the forecast stock path.

6. **Tract history is downscaled.** `historical_tract_adoption.parquet` has `parent_type` of ZIP, COUNTY, or STATE. No tract row is a measured registration. ZIP and county parents are the reported totals. The state parent is the AFDC state electric total minus EVs already placed in ZIP and county parents. Capacity constraint can set production `EV_i_y` below `EV_i_y_raw`. Fit and error tables use the production series and must say so.

7. **Scenario ordering is guaranteed for `K`, not yet for realized `f(2050)`.** Higher `S` raises `alpha` and therefore `K`. Gamma is refit for each `K`, so a higher ceiling can produce a flatter curve. The national-trajectory script must check that realized national EV counts and penetrations are ordered by `S` at each reported year, and flag any reversal instead of hiding it.

8. **National `S` is weighted by `V_2050`.** It is not the unweighted mean of tract penetration. Map legends and dispersion statistics must name the denominator.

## What already exists

| Need | Reuse | Gap |
|---|---|---|
| Logistic curve | `logistic_f` in `src/evload/adoption/logistic.py`; figure 3 draws nine illustrative tracts at S60 | No parent-level calibration figure or error table |
| Fit diagnostics | `rmse`, `fit_status` on the forecast; `data/outputs/qa/historical_penetration_qa.parquet` | RMSE is tract penetration error, not registration error at the reporting geography |
| National paths | Figure 11, five-year stock-weighted penetration, including a historical line | Not annual counts, and no net-additions panel |
| 2050 maps | Figures 1 and 2, five scenarios, separate scales | Not 2030/2040/2050 for S60 on one shared scale per metric |
| Saturation vs realized | Figure 17 and `saturation_gap_2050` | Keep as a methods diagnostic beside the trajectory table |
| Socioeconomic inputs | Figure 4 maps the indices; figure 12 is `R_i` vs 2050 penetration; `early_adoption.py` rolls 2025 vs 2035 up to state and county | No income-quintile distributions and no weight or logistic sensitivity |
| Timing | Nothing on tract penetration milestones. `threshold_crossing.py` in Manuscript 2 counts substation megawatts | Do not reuse that module |

Inputs the scripts read, after `scripts/run.py` has written them:

- `data/outputs/adoption/tract_adoption_forecast.parquet`
- `data/outputs/adoption/tract_features.parquet`
- `data/outputs/adoption/historical_tract_adoption.parquet`
- `data/outputs/qa/historical_parent_conservation.parquet`
- `config/methodology.yaml`

## Scripts to add

All of these live under `manuscript-adoption/scripts/` and import `src/evload`. None of them change adoption equations or YAML defaults.

| Script | Role | Writes |
|---|---|---|
| `scripts/build_annual_tracts.py` | Evaluate `f(year)` and `EV = V(year) * f` for 2025–2050, every tract and `S` | `data/outputs/adoption/tract_adoption_annual.parquet` |
| `scripts/run_adoption_results.py` | Build the five result tables from the annual file plus history. No plotting | `analysis/tables/` |
| `scripts/plot_adoption_results.py` | Read those tables and write figures | `data/outputs/figures/{images,pdf,svg,data}/` and the figure README |
| `scripts/run_adoption_sensitivity.py` | Refit gamma under alternate weights and logistic settings, with `S` held at the saturation target | `analysis/tables/sensitivity/` |

`build_annual_tracts.py` is the expensive-enough step to cache. Plotting and the summary tables read the cache. Sensitivity is a separate refit. It is national, but it is not the charging model. It must not edit `config/methodology.yaml`.

### Annual tract file

Columns: `tract_id`, `year`, `scenario`, `EV_count`, `vehicle_stock`, `penetration`.

`vehicle_stock` is `fleet_for_year` between `V_2024` and `V_2050`. `penetration` is the logistic `f`, not `EV_count / vehicle_stock` recomputed in a second way. One row per tract, year, and scenario. This file is what Manuscript 2 can consume later if annual counts replace the five-year forecast. Until that handoff is explicit, Manuscript 2 keeps reading `tract_adoption_forecast.parquet`.

## Result 1 — Historical adoption and calibration

**Figure.** Two panels. Panel A: observed registrations and the fitted series over the historical years. Panel B: distribution of errors. Observed and fitted quantities are summed to the parent that supplied the registrations (`parent_type`, `parent_id`, `year`), not plotted as if each tract were a measured record. Color or facet by ZIP, county, and state so the state residual is visible. A small set of tract curves may be an appendix, using the existing figure 3 sampler, and must be labeled as downscaled.

**Fitted value.** `f(year) * V_i` from the historical row's `V_i`, summed to the parent. Compare with `EV_parent` on the historical rows (one parent total, not the sum of a total already stored on every tract). Use production `EV_i_y` after the capacity constraint. Report the count of tract-years with `source_exception == capacity` and the mass in `EV_i_y_raw - EV_i_y`.

**Table** `analysis/tables/calibration_summary.parquet` (and csv):

- Geographic coverage: tracts, counties, states, and the share of tract-years by `parent_type`
- Observation years present
- MAE of parent EV, overall and by `parent_type`
- Normalized error and its denominator, defined in the table itself: MAE divided by the mean observed parent EV in that row's group
- Bias: mean of fitted minus observed parent EV
- A column `series` with values `measured_parent` and `downscaled_tract` so tract-level MAE is not mixed into the registration score

Do not add a baseline model. Do not put 2050 in this table.

## Result 2 — National scenario trajectories

**Figure.** Two panels, five scenarios, shared year axis 2025–2050. Panel A: national EV count `sum(EV_count)`. Panel B: annual net additions `EV(year) - EV(year - 1)`, with 2025's addition left blank unless a 2024 fitted count is defined from the historical denominator and explicitly labeled as a splice. Prefer starting additions in 2026 so the stock-path change at 2024/2025 is not presented as adoption.

**Table** `analysis/tables/national_trajectories.parquet`:

- For 2030, 2035, 2040, 2045, and 2050: EV count, vehicle stock, realized penetration `sum(EV)/sum(V)`, and saturation target `S`
- Year and EV count of the maximum annual addition, per scenario
- A boolean `realized_ordered` if counts and realized penetrations increase with `S` at every reported year

## Result 3 — Geographic distribution

**Figure.** Six maps, scenario 0.60 only: penetration and EV count at 2030, 2040, and 2050. One color scale for the three penetration maps, fixed from the pooled 2030–2050 S60 penetrations. One color scale for the three count maps, fixed the same way. Use `evload.figures.geo` and the existing adoption colormaps in `evload.figures.style`.

**Table** `analysis/tables/penetration_dispersion_S60.parquet`, also computed for the other scenarios even if only S60 is mapped:

- Standard deviation and interquartile range of tract penetration, unweighted and weighted by `vehicle_stock`
- Share of EVs in the top 10% of tracts ranked by penetration
- Those tracts' share of `vehicle_stock`

**Extra figure.** Plot those two shares across years. Keep it in the paper only if the EV share and the stock share separate. The script always writes the figure and a one-line `keep_dispersion_figure` flag in `analysis/tables/dispersion_figure_flag.json` that is true when the 2050 S60 EV share and stock share differ by more than 2 percentage points. That threshold is a display rule, not a finding.

## Result 4 — Adoption timing

Penetration milestone year for threshold `p` is closed form:

`year = y_half - ln(K / p - 1) / gamma`

when `0 < p < K` and gamma is positive. Otherwise the tract has not reached `p`. "Not by 2050" means the solved year is after 2050 or the threshold is at or above `K`. Do not mark a tract as crossing in a year where `f` only reaches `p` after 2050.

**Figure.** Map of the 25% year at S60, with an explicit class for tracts that never reach 25% by 2050. Beside it, the distribution of crossing years with that same class included, not dropped.

**Table** `analysis/tables/milestone_crossing.parquet` for thresholds 10%, 25%, and 50%, all five scenarios, and years 2030, 2035, 2040, 2045, and 2050:

- Share of tracts that have reached the threshold by that year
- Share of `vehicle_stock` in those tracts
- Share that never reach it by 2050

Report both shares. Do not collapse them in the script.

## Result 5 — Socioeconomic differentiation and sensitivity

**Base figure.** Distributions of S60 penetration in 2030, 2040, and 2050 across quintiles of `income_index` on `tract_features.parquet`. Quintile edges are computed once on the tract universe and reused. This is a description of the fitted surface. The caption must say it is not a causal income effect. `R_i` also contains education and state incentives, and the logistic was fit with `K` tied to `R_i`.

**Sensitivity cases**, each solved from the same historical penetration and the same `V_2050`, with national saturation re-targeted to each `S` by `solve_alpha`:

- Income weight 0.25, 0.50 (base), 0.75, with education and incentive weights splitting the remainder equally
- Education weight 0, 0.25 (base), 0.50, same renormalization
- Incentive weight 0, 0.25 (base), 0.50, same renormalization
- `y_half` at 2032.5, 2037.5, and 2042.5
- `gamma_min` / `gamma_max` at the YAML values and at the adjacent pairs (0.12, 0.45) and (0.24, 0.75), passed as function arguments, not written back to YAML

Holding `S` fixes the stock-weighted saturation ceiling. It does **not** fix realized 2050 EV counts, because gamma changes. The sensitivity table reports that drift. Do not add a second constraint that forces realized totals back to the base run. That would be a new assumption.

**Table** `analysis/tables/sensitivity_summary.parquet`, per case and scenario, at 2030, 2040, and 2050:

- Change in national realized penetration, in percentage points
- Spearman rank correlation of tract penetration versus the base case
- Share of tracts whose penetration quintile changes
- Median shift in the 25% milestone year, and the change in the share of tracts that reach 25% by 2050

## Checks before any number is treated as a result

`scripts/run_adoption_results.py` should fail if:

- Any tract has `EV_count > vehicle_stock + 1e-6` or penetration outside `[0, 1]`
- Historical parent conservation from `historical_parent_conservation.parquet` has status `failed_conservation`
- Sum of tract `EV_i_y` in a parent differs from `EV_parent` beyond `conservation_rel_tol` on rows that were not capacity-constrained
- Realized national counts are not ordered by `S` (write the failing years into the table and exit non-zero)
- Annual file years are not the full 2025–2050 range for every scenario

## Figure registration

New adoption figures get the next numbers after the adoption set already in this folder (1–4, 11, 12, 17, 18), recorded in `data/outputs/figures/README.md` and `docs/figures.md`, with plotted parquet paths under `data/outputs/figures/data/`. Do not renumber the charging figures that now live in Manuscript 2.

## Discussion later

The discussion outline is historical calibration, geographic and temporal differences, socioeconomic sensitivity, planning use of the tract file, and limitations (fixed inflection, downscaled history, saturation versus realized penetration, stock-path splice). Write it only after these tables exist. Do not draft claims from this plan.
