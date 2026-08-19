# Publication figures

Plotting lives in `src/evload/figures/`. Scripts read `data/outputs/` and `data/inputs/evi_pro_library/`; they do not recompute adoption or load.

Install extras: `uv pip install --python .venv/bin/python -e ".[figures]"` (matplotlib, geopandas, pyogrio).

```bash
.venv/bin/python scripts/make_figures.py
.venv/bin/python scripts/make_figures.py --only 01 11 15
```

`python scripts/run.py` (omit `--no-figures`) calls the same writer after metrics. Census cartographic boundary files (2021, 1:500,000) download once into `data/inputs/geography/boundaries/`. Simplified polygon caches live in `data/outputs/figures/_cache/`. 2021 boundaries are used so Connecticut GEOIDs match ACS. Substation maps join metrics to polygons on `Voronoi_ID` only (utility home-state on the GeoJSON is not the join key).

Each figure is PNG (300 dpi) plus PDF. A parquet of the plotted values is written beside the image. The catalog is `figures/README.md` and `data/outputs/figures/README.md`.

| Figure | File | Geographic unit | Variable |
|---|---|---|---|
| 1 | `figure_01_ev_adoption_rate_2050` | Census tract | $100 f_{i,2050}$ |
| 2 | `figure_02_ev_adoption_counts_2050` | Census tract | $EV_{i,2050}$ |
| 3 | `figure_03_logistic_s_curves` | Selected Census tracts (non-map) | Historical penetration and logistic $f_{i,y,S}$ |
| 4 | `figure_04_socioeconomic_data` | Tract / county / state | $r_i^{inc}$, $r_i^{edu}$, state incentive Score |
| 5 | `figure_05_evi_pro_basis_profiles` | Non-geographic | $\ell_{\theta,d,t}$ (kW/EV) |
| 6 | `figure_06_smart100_peak_maps` | Substation Voronoi polygon | $\Delta P_{sub}^{1}$ |
| 7 | `figure_07_regular_peak_maps` | Substation Voronoi polygon | $\Delta P_{sub}^{0}$ |
| 8 | `figure_08_regular_vs_smart100_5x2` | Substation Voronoi polygon | $\Delta P_{sub}^{0}$, $\Delta P_{sub}^{1}$ |
| 9 | `figure_09_substation_peak_violins` | Individual substations | $\Delta P_{sub}^{X}$ |
| 10A | `figure_10a_managed_charging_participation` | National sum of substations | $\sum(\Delta P^{0}-\Delta P^{X})$ |
| 10B | `figure_10b_peak_deferral_map` | Substation Voronoi polygon | $\Delta P_{deferral,sub}$ |
| 11 | `figure_11_national_adoption_trajectories` | National (sum of tracts) | EV adoption (%) |
| 12 | `figure_12_eapi_vs_2050_adoption` | Individual Census tracts | $R_i$ vs $f_{i,2050}$ |
| 13 | `figure_13_peak_vs_energy` | Individual substations | $\Delta E_{sub}^{X}$ vs $\Delta P_{sub}^{X}$ |
| 14 | `figure_14_priority_substations_utilities` | Substation / utility | Ranked $\Delta P_{sub}^{X}$ |
| 15 | `figure_15_peak_exceedance` | Individual substations | Exceedance of $\Delta P_{sub}^{X}$ |

Maps use Albers equal-area CONUS with Alaska/Hawaii insets when those geographies exist in the modeled layers. Scenario panels are labeled `S = 0.20` (not `N`). Charging columns are **Regular** ($X=0$) and **Smart 100%** ($X=1$). Shared color scales are used wherever panels are compared directly. Sequential palettes only (no rainbow/jet).

County education and state incentives are drawn at county and state polygons respectively; they are not repeated onto tract polygons.
