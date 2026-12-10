# Publication figures

The adoption figures in this folder are the EAP-rate forecast with a free midpoint. The locked-midpoint copies are in `analysis/archive/2026-11-21-fixed-midpoint-a5c3417/`. Figure 3 is not in the current set.

Generated from rebuilt methodology outputs in `data/outputs/`. Numerical values are not copied from the previous paper.

PNG live in `data/outputs/figures/images/`; PDF and SVG in `pdf/` and `svg/`. Plotted-value parquets live in `data/outputs/figures/data/` (not polygon geometries).

Geographic resolution is the native resolution of each input or result, not the smallest available polygon.

| Figure | Filename | Geographic unit | Variable | Scenario | Year | Units | Source data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `figure_01_ev_adoption_rate_2050.png` | Census tract | 100 f_{i,2050} | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2050 | percent | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 2 | `figure_02_ev_adoption_counts_2050.png` | Census tract | EV_{i,2050} | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2050 | EV counts | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 3 | `figure_03_logistic_s_curves.png` | Selected Census tracts (non-map) | f_{i,y,S} with historical penetration | S = 0.60 | 2010–2050 | EV adoption rate (%) | `data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet` |
| 4 | `figure_04_socioeconomic_data.png` | A: Census tract; B: County; C: State | r_i^{inc}, r_i^{edu}, state incentive Score | n/a (inputs) | ACS / incentive table vintage | A,B: index 0–1; C: score 0–100 | `data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx` |
| 5 | `images/figure_05_evi_pro_basis_profiles.png` | Non-geographic | l_{θ,d,t} | n/a (basis library) | n/a | kW/EV | `data/inputs/evi_pro_library/profiles.parquet` |
| 6 | `images/figure_06_smart100_peak_maps.png` | Substation Voronoi polygon | ΔP_{sub}^{1} | S = 1.00, Smart 100% (X = 1.00) | 2025, 2030, 2035, 2040, 2045, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 7 | `images/figure_07_regular_peak_maps.png` | Substation Voronoi polygon | ΔP_{sub}^{0} | S = 1.00; unmanaged charging, X = 0; shared logarithmic MW scale | 2025, 2030, 2035, 2040, 2045, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 7b | `images/figure_07_regular_peak_maps_2025_2035_2050.png` | Substation Voronoi polygon | ΔP_{sub}^{0} | S = 1.00; unmanaged charging, X = 0; same logarithmic MW scale as figure 7; 600 dpi | 2025, 2035, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 8 | `images/figure_08_regular_vs_smart50.png` | Substation Voronoi polygon | ΔP_{sub}^{0} and ΔP_{sub}^{0.5} | S = 1.00; Regular vs Smart 50%; per-year ratio-sensitive scale | 2025, 2030, 2035, 2040, 2045, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 8S | `images/figure_08_smart100_peak_increase_mw.png` | Substation Voronoi polygon | ΔP_{sub}^{1} - ΔP_{sub}^{0} | S = 1.00; incremental peak MW (Smart 100% minus Regular) | 2025, 2030, 2035, 2040, 2045, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 9 | `images/figure_09_substation_peak_violins.png` | Individual substations (non-map) | histogram of 100(ΔP^1−ΔP^0)/ΔP^0 with median and IQR | S = 1.00; Smart 100% vs Regular | 2050 | percent | `data/outputs/metrics/substation_metrics.parquet` |
| 10A | `images/figure_10a_managed_charging_participation.png` | National sum of substations (non-map) | ∑(ΔP_sub^X − ΔP_sub^0) non-coincident | S = 0.20–1.00 | 2050 | GW | `data/outputs/metrics/substation_metrics.parquet` |
| 10B | `images/figure_10b_peak_deferral_map.png` | Substation Voronoi polygon | ΔP_{deferral,sub} | S = 1.00, Regular vs Smart 100% | 2050 | MW | `data/outputs/metrics/substation_deferral.parquet` |
| 11 | `figure_11_national_adoption_trajectories.png` | National (sum of Census tracts) | National EV adoption rate | S20, S40, S60, S80, S100 | 2010–2050 | EV adoption (%) | `data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet` |
| 12 | `figure_12_eapi_vs_2050_adoption.png` | Individual Census tracts (non-map) | R_i vs f_{i,2050} | S = 0.20–1.00 | 2050 | EAPI 0–1; adoption % | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 13 | `images/figure_13_peak_vs_energy.png` | Individual substations (non-map) | ΔE_{sub}^{X} vs ΔP_{sub}^{X} | S = 1.00; Regular and Smart 100% | 2050 | GWh, MW | `data/outputs/metrics/substation_metrics.parquet` |
| 14 | `images/figure_14_priority_substations_utilities.png` | Substation / utility | ΔP_{sub}^{X} ranked | S = 1.00; Regular and Smart 100% | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 15 | `images/figure_15_peak_exceedance.png` | Individual substations (non-map) | ΔP_{sub}^{X} exceedance | S = 1.00; Regular, Smart 25–100% | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 10C | `images/figure_10c_managed_charging_percent.png` | National sum of substations (non-map) | 100(ΔP^X−ΔP^0)/ΔP^0 | S = 0.20–1.00 | 2050 | percent | `data/outputs/metrics/substation_metrics.parquet` |
| 16 | `images/figure_16_xstar_shares.png` | Substations (non-map) | share with X_sub^* | S = 1.00 | 2050 | percent of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 16S | `images/figure_16_supplementary_optimal_map.png` | Substation Voronoi polygon | X_{sub}^{*} | S = 1.00 (supplementary) | 2050 | participation level | `data/outputs/metrics/substation_metrics.parquet` |
| 17 | `figure_17_realized_vs_scenario_2050.png` | National (sum of Census tracts) | Intended S vs realized 2050 penetration | S20–S100 | 2050 | percent | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 18 | `figure_18_tract_saturation_K.png` | Census tracts | share with K_i=1 | S20–S100 | 2050 | percent of tracts | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 19 | `images/figure_19_threshold_crossing.png` | Substations | count of ΔP_sub^X above MW thresholds | S = 1.00; Regular, Smart 50%, Smart 100% | 2025–2050 | count | `data/outputs/metrics/substation_metrics.parquet` |
| 20 | `images/figure_20_peak_load_pareto.png` | Substations | cumulative share of non-coincident peak EV load | S = 1.00; Regular and Smart 50% | 2050 | percent | `data/outputs/metrics/substation_metrics.parquet` |
| 21 | `images/figure_21_best_participation_comparison.png` | National sum of substations | ∑ ΔP_sub^X | S = 1.00 | 2050 | GW | `data/outputs/metrics/substation_metrics.parquet` |
| 22 | `images/figure_22_best_participation_deferral_map.png` | Substation Voronoi polygon | ΔP_sub^0 − ΔP_sub^{X*} | S = 1.00; exploratory best X | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 23 | `images/figure_23_peak_mw_violins.png` | Substations (Voronoi polygons) | distribution of ΔP_{sub}^{X} | S = 1.00; all five $X$ | 2025, 2030, 2035, 2040, 2045, 2050; one panel per year | MW, logarithmic scale | `data/outputs/metrics/substation_metrics.parquet` |
| 24 | `images/figure_24_peak_mw_cdf_by_year.png` | Substations (Voronoi polygons) | CDF of ΔP_{sub}^{0} | S = 1.00; X = 0 (unmanaged) | 2025–2050 | MW; percent of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 25 | `images/figure_25_peak_mw_cdf_by_x.png` | Substations (Voronoi polygons) | CDF of ΔP_{sub}^{X} | S = 1.00; all five X | 2050 | MW; percent of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 26 | `images/figure_26_deferral_x50_distributions.png` | Substations (Voronoi polygons) | CDF of ΔP^0 − ΔP^{0.50} and years delayed | S = 1.00; X = 0.50 vs unmanaged | 2050 (MW); 2025–2050 (delay) | MW; years | `data/outputs/metrics/substation_metrics.parquet` |
| 27 | `images/figure_27_normalized_charging_profiles.png` | Non-geographic (reference EVI-Pro Lite mix) | (1-X) ℓ^U + X ℓ^M | Reference: 35 mi/day, 20 °C, BEV250, Sedan | n/a | kW/EV | `data/inputs/evi_pro_library/profiles.parquet` |
| 28 | `images/figure_28_x50_deferral_map.png` | Substation Voronoi polygon | ΔP_{sub}^{0} - ΔP_{sub}^{0.50} | S = 1.00; X = 0.50 vs unmanaged | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 29 | `images/figure_29_annual_vs_peak_window.png` | National sum of substations (non-map) | percent change in ΔP vs ΔP^{peak} | S = 1.00; all five X | 2050 | percent vs unmanaged | `analysis/tables/peak_window_national_response_S100.parquet` |
| 30 | `images/figure_30_peak_window_cdf_by_x.png` | Substations (Voronoi polygons) | CDF of ΔP_{sub}^{peak,X} | S = 1.00; all five X | 2050 | MW; percent of substations | `analysis/tables/peak_window_cdf_by_x_2050_S100.parquet` |
| 31 | `images/figure_31_peak_window_deferral_map.png` | Substation Voronoi polygon | ΔP_{sub}^{peak,0} - ΔP_{sub}^{peak,1} | S = 1.00; X = 1.00 vs unmanaged; 12:00–8:00 p.m. | 2050 | MW | `analysis/tables/peak_window_deferral_x100_S100.parquet` |
| 32 | `images/figure_32_peak_mw_cdf_panels.png` | Substations (Voronoi polygons) | empirical CDF of annual peak EV load addition, all five X | S = 1.00 | 2025, 2030, 2035, 2040, 2045, 2050 | MW, logarithmic scale; share of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 33 | `images/figure_33_peak_mw_ccdf_by_year.png` | Substations (Voronoi polygons) | share of substations exceeding a peak addition, X = 0 | S = 1.00; unmanaged charging, X = 0 | 2025, 2030, 2035, 2040, 2045, 2050 | MW, logarithmic scale; share of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 34 | `images/figure_34_deferral_delay_all_x.png` | Substations (Voronoi polygons) | share delayed at least 5 years relative to X = 0 | S = 1.00; X = 0.25, 0.50, 0.75, 1.00 | 2025–2050 first crossing | percent of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 35 | `images/figure_35_deferral_delay_heatmap.png` | Substations (Voronoi polygons) | share delayed at least 5 years | S = 1.00; X = 0.25, 0.50, 0.75, 1.00 vs X = 0 | 2025–2050 first crossing | percent of substations | `data/outputs/metrics/substation_metrics.parquet` |
| 36 | `images/figure_36_ferc714_summer_peak_hour_heatmap.png` | FERC Form 714 planning-area respondent-years (non-map) | share of June–September annual maxima by local hour | Continental U.S. time zones; 12:00–20:00 window | 2006–2025 | share of observations | `analysis/peak_hours/out_ferc714__hourly_planning_area_demand.parquet` |
| 37 | `images/figure_37_energy_distribution.png` | Substations (Voronoi polygons) | annual EV energy throughput | S = 1.00; unmanaged charging, X = 0 | 2025, 2030, 2035, 2040, 2045, 2050 | GWh/year, logarithmic scale | `data/outputs/metrics/substation_metrics.parquet` |
| 38 | `images/figure_38_peak_vs_energy.png` | Substations (Voronoi polygons) | annual peak MW vs annual energy | S = 1.00; unmanaged charging, X = 0 | 2030 and 2050 | GWh/year; MW | `data/outputs/metrics/substation_metrics.parquet` |
| 39 | `images/figure_39_load_factor_vs_x.png` | Substations (Voronoi polygons) | median EV load factor vs managed-charging fraction | S = 1.00; all five X | 2050 | dimensionless | `data/outputs/metrics/substation_metrics.parquet` |
| 40 | `images/figure_40_energy_throughput_map.png` | Substation Voronoi polygon | annual EV energy throughput | S = 1.00; unmanaged charging, X = 0 | 2050 | GWh/year, logarithmic scale | `data/outputs/metrics/substation_energy_metrics` |
| 41 | `images/figure_41_peak_percentile_bars.png` | Substations (Voronoi polygons) | median, 90th, and 99th percentile of annual peak EV load addition, X = 0 vs X = 0.50 | S = 1.00; unmanaged (X = 0) and 50% managed (X = 0.50) | 2050 | MW | `analysis/tables/substation_energy_metrics.parquet` |

## How to generate

```bash
.venv/bin/python scripts/make_figures.py
.venv/bin/python scripts/make_figures.py --only 01 11 15
```

Census cartographic boundary files (2021, 1:500,000) are downloaded once to `data/inputs/geography/boundaries/` and simplified caches are stored under `data/outputs/figures/_cache/`. 2021 is required so Connecticut tract/county GEOIDs match the ACS adoption tables (2022+ files use planning-region GEOIDs).

Each figure is written as PNG (300 dpi) under `images/`, PDF under `pdf/`, and SVG under `svg/`. The matching parquet under `data/` is the table actually plotted.

## Manuscript 1 results package

Figures 50–55 are the adoption results package. Numbers through 41 stay with the earlier catalog, including Manuscript 2.

| Figure | File | Content |
|---|---|---|
| 50 | figure_50_calibration | Historical parent registrations and S20–S100 fitted totals; S60 parent error distribution |
| 51 | figure_51_national_trajectories | Annual EV population and net additions, 2025–2050 |
| 52 | figure_52_penetration_maps | S60 tract penetration in 2030, 2040, and 2050, one color scale |
| 52b | figure_52b_ev_count_maps | S60 tract EV counts in 2030, 2040, and 2050, one color scale |
| 53 | figure_53_penetration_dispersion | Written when the S60 2050 top-decile EV share and stock share differ by more than 2 percentage points |
| 54 | figure_54_milestone_25 | Year each tract reaches 25% penetration at S60, with tracts that never do so by 2050 |
| 55 | figure_55_income_quintiles | S60 penetration percentiles by income-index quintile |

The historical panel compares fitted curves with registrations. It is not evidence about 2050.

## Results section (EAP-rate, free midpoint)

Word-ready figures for the adoption results section. They do not replace figures 50–55. Files live under `data/outputs/figures/results_eap_rate_free_midpoint/` (`images/`, `pdf/`, `svg/`, `data/`). The index is `data/outputs/figures/results_eap_rate_free_midpoint/README.md`.

Drawn by `scripts/plot_results_section_figures.py` from `data/outputs/adoption/tract_adoption_forecast.parquet` (the EAP-rate search with a free midpoint) and from `analysis/tables/` built from that forecast.

| File | Content | Scenario | Years |
|---|---|---|---|
| `01_historical_parent_fit` | Observed vs fitted parent EV counts, and signed percent error | S = 0.60 | 2010–2024 |
| `02_national_trajectories` | National EV stock and annual net additions | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2025–2050 |
| `03_penetration_maps_s60` | Tract penetration, one shared percent scale | S = 0.60 | 2030, 2040, 2050 |
| `04_ev_count_maps_s60` | Tract EV counts, one shared count scale | S = 0.60 | 2030, 2040, 2050 |
| `05_concentration_top_decile` | Top-decile share of EVs and of vehicle stock | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2025–2050 |
| `06_state_penetration_and_counts_s60` | State penetration and EV count, each panel sorted on its own metric | S = 0.60 | 2050 |
| `07_milestone_year_map_s60` | Year a tract reaches 25 percent, with tracts that never do so by 2050 | S = 0.60 | horizon 2050 |
| `08_milestone_shares` | Share of tracts reaching 10, 25, and 50 percent, and the share that never does so by 2050 | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2030–2050 |
| `09_eap_quintile_timing_and_level` | Fitted midpoint and 2050 penetration by EV adoption potential quintile | S = 0.60 | midpoint; 2050 |
