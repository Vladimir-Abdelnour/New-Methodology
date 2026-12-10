# Publication figures

Plotting lives in `src/evload/figures/`. Scripts read `data/outputs/` and `data/inputs/evi_pro_library/`; they do not recompute adoption or load.

Install extras: `uv pip install --python .venv/bin/python -e ".[figures]"` (matplotlib, geopandas, pyogrio).

```bash
.venv/bin/python scripts/make_figures.py
.venv/bin/python scripts/make_figures.py --only 01 11 15
.venv/bin/python scripts/make_figures.py --only 8 8s
.venv/bin/python scripts/make_figures.py --only 23 24 25 26 27 28 29 30 31
.venv/bin/python scripts/make_journal_revision.py
```

`python scripts/run.py` (omit `--no-figures`) calls the same writer after metrics. Census cartographic boundary files (2021, 1:500,000) download once into `data/inputs/geography/boundaries/`. Simplified polygon caches live in `data/outputs/figures/_cache/`. 2021 boundaries are used so Connecticut GEOIDs match ACS. Substation maps join metrics to polygons on `Voronoi_ID` only (utility home-state on the GeoJSON is not the join key).

Outputs are split by type:

- `data/outputs/figures/images/` — PNG (300 dpi)
- `data/outputs/figures/pdf/` — PDF
- `data/outputs/figures/svg/` — SVG
- `data/outputs/figures/data/` — parquet sidecars of plotted values (not polygon geometries)

The catalog is `data/outputs/figures/README.md` (also summarized in this page).

| Figure | File stem | Geographic unit | Variable |
|---|---|---|---|
| 1 | `figure_01_ev_adoption_rate_2050` | Census tract | $100 f_{i,2050}$ |
| 2 | `figure_02_ev_adoption_counts_2050` | Census tract | $EV_{i,2050}$ |
| 6–7 | `figure_06_smart100_peak_maps`, `figure_07_regular_peak_maps` | Substation Voronoi | $\Delta P_{sub}^{X}$. Figure 7 is unmanaged $X=0$ on a shared logarithmic MW scale. `figure_07_regular_peak_maps_2025_2035_2050` is the same scale for 2025, 2035, and 2050 at 600 dpi |
| 23 | `figure_23_peak_mw_violins` | Substations | 2×3 violins of annual peak MW, one panel per year, all five $X$ |
| 24, 33 | `figure_24_peak_mw_cdf_by_year`, `figure_33_peak_mw_ccdf_by_year` | Substations | Empirical CDF and exceedance curves by year at $X=0$, including 2045 |
| 32 | `figure_32_peak_mw_cdf_panels` | Substations | 2×3 empirical CDFs, all five $X$ |
| 34–35 | `figure_34_deferral_delay_all_x`, `figure_35_deferral_delay_heatmap` | Substations | Share of substations delayed ≥5 years, all $X>0$ vs $X=0$ |
| 36 | `figure_36_ferc714_summer_peak_hour_heatmap` | FERC-714 planning-area years | Share of summer (June–September) annual maxima by local hour, continental U.S. time zones plus pooled All Regions; outlined 12:00–20:00 window |
| 37–40 | `figure_37_energy_distribution`, `figure_38_peak_vs_energy`, `figure_39_load_factor_vs_x`, `figure_40_energy_throughput_map` | Substations | Annual energy, peak-versus-energy, load factor, 2050 energy map |
| 41 | `figure_41_peak_percentile_bars` | Substations | 2050 median, 90th, and 99th percentile of annual peak MW, $X = 0$ vs $X = 0.50$ |
| 8 | `figure_08_regular_vs_smart50` | Substation Voronoi | Regular vs Smart 50% peak MW (per-year ratio-sensitive scale) |
| 8S | `figure_08_smart100_peak_increase_mw` | Substation Voronoi | Incremental peak MW (Smart 100% − Regular) |
| 9 | `figure_09_substation_peak_violins` | Individual substations | Smart 100% vs Regular % histogram |
| 10B | `figure_10b_peak_deferral_map` | Substation Voronoi | All-day $\Delta P_{sub}^{0}-\Delta P_{sub}^{1}$ (not peak-period Eq. 29) |
| 25 | `figure_25_peak_mw_cdf_by_x` | Substations | 2050 CDF of peak MW for all five $X$ |
| 26 | `figure_26_deferral_x50_distributions` | Substations | CDF of MW reduced and years delayed at $X=0.50$ |
| 27 | `figure_27_normalized_charging_profiles` | Non-geographic | Per-vehicle kW/EV mix across $X$; shaded 12:00–8:00 p.m. |
| 28 | `figure_28_x50_deferral_map` | Substation Voronoi | $\Delta P_{sub}^{0}-\Delta P_{sub}^{0.50}$ (annual peak) |
| 29 | `figure_29_annual_vs_peak_window` | National sum | % change vs $X=0$: all-day peak vs 12:00–8:00 p.m. peak |
| 30 | `figure_30_peak_window_cdf_by_x` | Substations | 2050 CDF of peak-window MW for all five $X$ |
| 31 | `figure_31_peak_window_deferral_map` | Substation Voronoi | Peak-period Eq. 29: $\Delta P_{sub}^{\mathrm{peak},0}-\Delta P_{sub}^{\mathrm{peak},1}$ |

Maps 6–8 and 8S use every forecast year (2025, 2030, 2035, 2040, 2045, 2050). Figures 23–28 describe the **annual EV peak** (including the $X=1.00$ morning rebound). Figures 29–31 use the independently defined 12:00–8:00 p.m. window: delayed charging is $X=1.00$, matching revised Eq. 29. Figure 36 supports that window with FERC Form 714 planning-area summer maxima, 2006–2025, in local time.

Recommended caption for Figure 41: Annual peak EV load addition in 2050 at full adoption ($S = 1.00$), comparing unmanaged charging ($X = 0$) with 50% managed charging ($X = 0.50$) at the median, 90th percentile, and 99th percentile across Voronoi substations. Incremental megawatts are modeled EV load addition, not an equipment overload.

Recommended caption for Figure 36: Distribution of summer maximum-demand hours by local time zone for FERC Form 714 planning areas, 2006–2025. Cell intensity indicates the share of planning-area/year summer maxima occurring at each local hour; the outlined region denotes the 12:00–20:00 peak-demand window used in this study.

Maps use Albers equal-area CONUS with Alaska/Hawaii insets when those geographies exist in the modeled layers. Scenario panels are labeled `S = 0.20` (not `N`). Sign convention: **change relative to Regular** — negative means the managed case lowers the peak.

## Results package

`scripts/plot_adoption_results.py` writes figures 50–55 from `analysis/tables/`. The catalog in `data/outputs/figures/README.md` lists them. Figure 50 compares historical parent registrations with fitted totals. It is not evidence about 2050.

## Results section (EAP-rate, free midpoint)

`scripts/plot_results_section_figures.py` writes a separate Word set under `data/outputs/figures/results_eap_rate_free_midpoint/`. It does not renumber or overwrite figures 1–41 or 50–55. The short index is `data/outputs/figures/results_eap_rate_free_midpoint/README.md`.

The source is the EAP-rate forecast with a free midpoint (`data/outputs/adoption/tract_adoption_forecast.parquet`, which has `y_half`, and `gamma_i_S` identical across scenarios) and the `analysis/tables/` built from it. Reference maps use S = 0.60. National, concentration, and milestone charts use S = 0.20, 0.40, 0.60, 0.80, and 1.00.

| File | Content |
|---|---|
| `01_historical_parent_fit` | Parent registrations versus fitted parent totals, S = 0.60, 2010–2024 |
| `02_national_trajectories` | National EV count and net additions, 2025–2050 |
| `03_penetration_maps_s60` | Tract penetration in 2030, 2040, and 2050, one color scale |
| `04_ev_count_maps_s60` | Tract EV counts in 2030, 2040, and 2050, one color scale |
| `05_concentration_top_decile` | Top 10 percent of tracts: share of EVs and share of vehicle stock |
| `06_state_penetration_and_counts_s60` | 2050 state penetration and EV count, sorted separately |
| `07_milestone_year_map_s60` | Year each tract reaches 25 percent, including tracts that never do so by 2050 |
| `08_milestone_shares` | Share of tracts at 10, 25, and 50 percent, all five S |
| `09_eap_quintile_timing_and_level` | Fitted midpoint and 2050 penetration by adoption-potential quintile |

```bash
.venv/bin/python scripts/plot_results_section_figures.py
.venv/bin/python scripts/plot_results_section_figures.py --only 01 02
```
