# Editor / coauthor data bundle — substation loading manuscript

**Generated:** 2026-10-12  
**Pipeline run id:** `cb12da43f54b98e3` (see `tables/coverage_flag.json`)  
**Scope:** National model with **37,130** unique Voronoi substations (`Voronoi_ID`). Do not mix with older draft counts (e.g. 37,170–37,281) without reconciling Methods.

This zip supports manuscript clarifications on tariffs, peak timing, annual energy vs managed charging, article Figures 19–20 (repo figures 37 and 39), and the energy-throughput map (repo figure 40). Narrative with the same numbers: `findings/journal_revision.md`.

---

## Contents

| Path in zip | Description |
|-------------|-------------|
| `EDITOR_DATA_README.md` | This file |
| `findings/journal_revision.md` | Verified narrative (energy, load factor, deferral context) |
| `tables/coverage_flag.json` | Tract/substation counts for Methods consistency |
| `tables/energy_throughput_summary.csv` | National and distributional energy + median load factor by scenario, year, and *X* |
| `tables/energy_vs_x0_substation_pct.csv` | Substation-level % and kWh differences vs unmanaged (*X* = 0) |
| `tariffs/local_delay_cost.csv` | Per-utility summer tariff cost of max_delay vs min_delay (215 utilities) |
| `tariffs/local_delay_cost_summary.json` | Aggregated tariff pricing outcomes and thresholds |
| `tariffs/local_delay_cost.md` | Short methods + results for local delay cost |
| `peak_timing/managed_profile_peak_time_stats.json` | Library and substation-sample peak clock times (*X* = 0 vs 1) |
| `figures/data/figure_27_normalized_charging_profiles.parquet` | National normalized weekday profiles for all five *X* |
| `figures/data/figure_37_energy_distribution.parquet` | Article Fig. 19 panel stats (median, P90, P99, max by year) |
| `figures/data/figure_40_energy_throughput_map.parquet` | Map attributes: *Voronoi_ID*, energy (GWh/yr), 2050, *S* = 1, *X* = 0 |
| `figures/images/figure_39_load_factor_vs_x.png` | Article Fig. 20 (median load factor vs *X*) |
| `figures/images/figure_40_energy_throughput_map.png` | 2050 energy throughput choropleth |
| `geography/voronoi_simplified.parquet` | Simplified Voronoi polygons for map joins (key: `Voronoi_ID`) |
| `metrics/substation_energy_metrics.parquet` | Full substation × year × *S* × *X* energy (large; ~250 MB) |

---

## Quick reference (high-adoption scenario, *S* = 1.00)

### Tariffs

- **185** utilities priced in $/kWh; **11** have researched timing but `adopted_profile_without_dollar_schedule` (listed in `tariffs/local_delay_cost.md`).
- **±$0.01/EV-weekday** on Δ*C* is a reporting band; **$0.01/kWh** within-day spread defines “time-varying” in Level 2.

### Peak time (weekday, national normalized profile — figure 27)

| *X* | Peak (local) |
|-----|----------------|
| 0.00 | 18:50 |
| 0.25 | 18:15 |
| 0.50 | 07:15 |
| 0.75 | 06:45 |
| 1.00 | 06:45 |

### Annual energy vs *X*

National energy at *X* = 1 is **0.049%–0.052%** higher than at *X* = 0 (2025–2050); see `tables/energy_throughput_summary.csv` column `pct_national_energy_vs_x0` (**already in percent**).

Integration: annual kWh = Σ (load_kw × *N*_day × 0.25 h) with *N*_wd = 261, *N*_we = 104 (`config/methodology.yaml`).

### Article Figure 19 (distribution)

Use `figures/data/figure_37_energy_distribution.parquet` or substation min/median from `metrics/substation_energy_metrics.parquet` (*X* = 0). **120** substations have zero energy all years.

### Article Figure 20 (load factor)

Median LF at *S* = 1: 0.482 (*X* = 0), 0.582 (0.25), 0.666 (0.50), 0.519 (0.75), 0.413 (1.00); curves overlie across forecast years in `tables/energy_throughput_summary.csv`.

### Energy map

Join `figures/data/figure_40_energy_throughput_map.parquet` to `geography/voronoi_simplified.parquet` on **`Voronoi_ID` only** (not STATE).

---

## Not included

- **Cooperative / IOU / municipal** breakdown: not in repository; requires EIA Form 861 ownership joined to modeled SERVICE utilities.
- Raw 15-minute substation profiles (`data/outputs/charging/substation_profiles/`): very large; request separately if needed.

---

## Regenerating (maintainers)

```bash
.venv/bin/python scripts/run_tariffs_delay_cost.py
.venv/bin/python scripts/make_journal_revision.py   # energy tables + revision figures
.venv/bin/python scripts/make_figures.py --only 27 37 39 40
```

Then rebuild this zip from `analysis/editor_bundle/build_editor_zip.sh`.
