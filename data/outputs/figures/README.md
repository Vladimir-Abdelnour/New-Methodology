# Publication figures

Generated from rebuilt methodology outputs in `data/outputs/`. Numerical values are not copied from the previous paper.

PNG and PDF live in `data/outputs/figures/`. Each figure has a sidecar parquet of the values actually plotted (not polygon geometries).

Geographic resolution is the native resolution of each input or result, not the smallest available polygon.

| Figure | Filename | Geographic unit | Variable | Scenario | Year | Units | Source data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `figure_01_ev_adoption_rate_2050.png` | Census tract | 100 f_{i,2050} | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2050 | percent | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 2 | `figure_02_ev_adoption_counts_2050.png` | Census tract | EV_{i,2050} | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2050 | EV counts | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 3 | `figure_03_logistic_s_curves.png` | Selected Census tracts (non-map) | f_{i,y,S} with historical penetration | S = 0.60 | 2010–2050 | EV adoption rate (%) | `data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet` |
| 4 | `figure_04_socioeconomic_data.png` | A: Census tract; B: County; C: State | r_i^{inc}, r_i^{edu}, state incentive Score | n/a (inputs) | ACS / incentive table vintage | A,B: index 0–1; C: score 0–100 | `data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx` |
| 5 | `figure_05_evi_pro_basis_profiles.png` | Non-geographic | l_{θ,d,t} | n/a (basis library) | n/a | kW/EV | `data/inputs/evi_pro_library/profiles.parquet` |
| 6 | `figure_06_smart100_peak_maps.png` | Substation Voronoi polygon | ΔP_{sub}^{1} | S = 1.00, Smart 100% (X = 1.00). | 2025, 2030, 2040, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 7 | `figure_07_regular_peak_maps.png` | Substation Voronoi polygon | ΔP_{sub}^{0} | S = 1.00, Regular (X = 0). | 2025, 2030, 2040, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 8 | `figure_08_regular_vs_smart100_5x2.png` | Substation Voronoi polygon | ΔP_{sub}^{0} and ΔP_{sub}^{1} | S = 1.00. Columns: Regular (X = 0) and Smart 100% (X = 1.00). | 2025, 2030, 2035, 2040, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 9 | `figure_09_substation_peak_violins.png` | Individual substations (non-map) | ΔP_{sub}^{X} | S = 0.60 and S = 1.00; Regular and Smart 100% | 2025, 2030, 2035, 2040, 2045, 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 10A | `figure_10a_managed_charging_participation.png` | National sum of substations (non-map) | ∑(ΔP_sub^0 − ΔP_sub^X) | S = 0.20–1.00 | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 10B | `figure_10b_peak_deferral_map.png` | Substation Voronoi polygon | ΔP_{deferral,sub} | S = 1.00, Regular vs Smart 100% | 2050 | MW | `data/outputs/metrics/substation_deferral.parquet` |
| 11 | `figure_11_national_adoption_trajectories.png` | National (sum of Census tracts) | National EV adoption rate | S20, S40, S60, S80, S100 | 2010–2050 | EV adoption (%) | `data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet` |
| 12 | `figure_12_eapi_vs_2050_adoption.png` | Individual Census tracts (non-map) | R_i vs f_{i,2050} | S = 0.20–1.00 | 2050 | EAPI 0–1; adoption % | `data/outputs/adoption/tract_adoption_forecast.parquet` |
| 13 | `figure_13_peak_vs_energy.png` | Individual substations (non-map) | ΔE_{sub}^{X} vs ΔP_{sub}^{X} | S = 1.00; Regular and Smart 100% | 2050 | GWh, MW | `data/outputs/metrics/substation_metrics.parquet` |
| 14 | `figure_14_priority_substations_utilities.png` | Substation / utility | ΔP_{sub}^{X} ranked | S = 1.00; Regular and Smart 100% | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |
| 15 | `figure_15_peak_exceedance.png` | Individual substations (non-map) | ΔP_{sub}^{X} exceedance | S = 1.00; Regular, Smart 25–100% | 2050 | MW | `data/outputs/metrics/substation_metrics.parquet` |

## How to generate

```bash
.venv/bin/python scripts/make_figures.py
.venv/bin/python scripts/make_figures.py --only 01 11 15
```

Census cartographic boundary files (2021, 1:500,000) are downloaded once to `data/inputs/geography/boundaries/` and simplified caches are stored under `data/outputs/figures/_cache/`. 2021 is required so Connecticut tract/county GEOIDs match the ACS adoption tables (2022+ files use planning-region GEOIDs).

Each figure is written as PNG (300 dpi) and PDF. The parquet beside the figure is the table actually plotted (values, not polygon geometries).
