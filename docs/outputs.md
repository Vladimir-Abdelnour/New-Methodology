# Outputs

Written under `data/outputs/`. Partitioned Parquet unless noted. Pipeline tables are gitignored; publication figures under `figures/` are versioned.

| Output | Path | Dimensions / columns |
|---|---|---|
| Tract features | `adoption/tract_features.parquet` | tract, state, county, $V_{2024}$, vehicle stock $V_{2050}$, income/education/incentive indices, $R_i$, imputation flags |
| Historical adoption | `adoption/historical_tract_adoption.parquet` | tract, year, parent, $V_{i,y}$, $R_i$, $EV_{i,y}$, penetration |
| Forecast | `adoption/tract_adoption_forecast.parquet` | tract, scenario, year, $R_i$, $K_{i,S}$, $\alpha_S$, $\gamma_i^0$, $\gamma_{i,S}$, penetration, EV count, 2050 saturation gap, fit status |
| Substation EV allocation | `geospatial/substation_ev_allocation.parquet` | Voronoi_ID, SERVICE, STATE, county, scenario, year, $EV_{sub,c}$, $EV_{sub}$ |
| County profiles | `charging/county_profiles/{ST}.parquet` | county, strategy U/M, day type, `time_index` 0–95, kW/EV |
| Substation profiles | `charging/substation_profiles/{Slabel}/{ST}.parquet` | Voronoi_ID, S, year, **every X**, day type, interval, `kw_per_ev`, `load_kw`, `EV_sub` |
| Metrics | `metrics/substation_metrics.parquet` | peak kW, annual kWh, per-EV rates |
| Deferral | `metrics/substation_deferral.parquet` | $\Delta P^{0} - \Delta P^{1}$ and percent |
| Aggregates | `metrics/aggregate_metrics.parquet` | county, state, utility, national |
| QA | `qa/*.parquet` plus `qa/reproducibility_manifest.json` | see [qa.md](qa.md) |
| Figures | `figures/figure_01_*.png` (+ PDF, plotted parquet) | Publication figures; see [figures.md](figures.md) |

Substation profile storage always materializes the five $X$ values. Do not store only U/M and derive $X$ at read time.
