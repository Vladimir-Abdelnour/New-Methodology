# Level 2 tariff inventory

Characterization of residential rate structures for the 215 retail utilities already in the study. Charging profiles and scenarios are not modified.

Source: OpenEI U.S. Utility Rate Database, approved-rates snapshot downloaded from `https://apps.openei.org/USURDB/download/usurdb.json.gz` on 2026-10-05. The file is in `raw/` and is gitignored. Rebuild with:

Raw inputs, including the screening workbook and the two research reports, are in `raw/`. The bulk USURDB download stays gitignored.

Implementation: `src/evload/extensions/tariffs/`. Data and figures stay under this directory (`tables/`, `figures/`, `findings/`, `raw/`).

```bash
.venv/bin/python scripts/run_tariffs_collect.py
.venv/bin/python scripts/run_tariffs_consolidate.py   # also assigns archetypes
.venv/bin/python scripts/run_tariffs_plot_heatmap.py
```

Optional: `.venv/bin/python scripts/run_tariffs_assign_archetypes.py` re-runs archetype columns only (after editing `archetypes.py`) without rebuilding consolidation.

```bash
.venv/bin/python scripts/run_tariffs_alignment.py
.venv/bin/python scripts/run_tariffs_delay_cost.py
.venv/bin/python scripts/run_tariffs_delay_cost_scenarios.py  # all five S; verifies S=1.00 first
.venv/bin/python scripts/run_tariffs_national_savings.py     # §3.3 summer-weekday nationwide table
.venv/bin/python scripts/run_tariffs_winter_savings.py      # optional weekday-year experiment (not §3.3)
```

## Local delay cost — tariff timing and the utility's own profile

For each utility with a summer weekday price in $/kWh and a modeled weekday charging profile,

$$C_{u,s}=\sum_t p_{u,t}P_{u,s,t}\Delta t, \qquad \Delta C_u=C_{u,\max}-C_{u,\min}.$$

$P_{u,s,t}$ is that utility's 2050 $S=1.00$ EV-weighted weekday county profile (`min_delay` or `max_delay`). $\Delta C_u < 0$ means the local schedule makes local `max_delay` cheaper. Flat schedules stay near zero. When the inventory plots a researched peak window, summer $/kWh still comes from the utility's USURDB temporal schedule when one exists; Gulf Power and Duke Progress borrow FPL and Duke Carolinas USURDB schedules. Alaska and Hawaii use the national EVI-Pro reference profile for charging load because county blends are not built there. PNG figures only, in `figures/local_delay_cost/`. Write-up: `findings/local_delay_cost.md`. Utility results: `tables/local_delay_cost.csv`.

The same inner product at $S=0.20$, $0.40$, $0.60$, and $0.80$ is `run_delay_cost_scenarios.py`. Tariffs and county $\ell_c$ are unchanged; only 2050 county EV weights are replaced. Write-up: `findings/tariff_cost_by_adoption_scenario.md`. Tables: `tariff_cost_by_adoption_scenario.csv`, `tariff_cost_scenario_summary.csv`. A comparison figure is written only if $S$ moves $\Delta C$ by the $\$0.01$ reporting band or changes an incentive class.

Nationwide driver savings: `run_tariffs_national_savings.py` is the source for the §3.3 table. For each priced utility, savings per EV-weekday are $C_{u,\min}-C_{u,\max}$ from the existing delay-cost inner product. Modeled totals multiply that difference by the utility's EV count and $\chi$. Nationwide totals apply the EV-weighted mean of the 185 priced utilities to the uncovered modeled fleet. **Unit is one summer weekday.** Winter and weekend prices are not used. Write-up: `findings/consumer_savings_national.md`. Tables: `consumer_savings_2050_S100_table.csv`, `consumer_savings_by_scenario.csv`, `consumer_savings_by_year_scenario.csv`. The weekday-year experiment in `run_tariffs_winter_savings.py` is not the manuscript number.

## Level 3A — tariff alignment and existing X

$A_u$ is the mean normalized price in 12:00–20:00 minus the mean outside that window. A positive value means the tariff is more expensive in the hours the grid analysis already treats as consequential. **$X$ is not chosen from $A_u$.** $X$ stays the share of customers on EVI-Pro `max_delay` versus `min_delay`.

Write-up: `findings/level3a_alignment.md`. Utility scores: `tables/tariff_alignment.csv`. Figures: `tariff_alignment_histogram`, `tariff_alignment_by_archetype`, `tariff_alignment_existing_x_response`.


## Level 2 findings (two parts)

1. **Prevalence** — Every study utility gets one **tariff archetype** (mutually exclusive). Counts are in `figures/tariff_archetype_distribution.*` and `tables/tariff_archetype_summary.json`.
2. **Peak alignment (conditional)** — Hourly heatmaps include **only** utilities whose plotted profile has a within-day price signal (≥ $0.01/kWh spread). That answers whether expensive hours line up with the **12:00–20:00** system-peak window, without forcing flat or unresolved utilities into the same normalization.

## Tariff archetypes

Priority order when assigning a single label (see `archetypes.py`):

| Key | Label | Typical signals |
|---|---|---|
| `flat` | Flat / non-time-varying | Adopted no or N/A; no TOU and no hourly signal |
| `whole_home_tou` | Whole-home TOU | Adopted TOU or USURDB retail TOU (not EV-specific) |
| `ev_specific_tou` | EV-specific TOU | USURDB `has_ev_tou`, temporal rate kind `ev`, or verified EV rate text |
| `demand_dynamic_cpp` | Demand / dynamic / CPP | USURDB demand schedule varies by hour and/or CPP/dynamic language |
| `managed_charging_no_ev_tariff` | Managed-charging program (no EV tariff) | Managed/smart-charging program in research or notes; no EV tariff in USURDB |
| `unresolved` | Unresolved | No USURDB match, or TOU status still unknown |

Columns on `tables/consolidated_utility_tariffs.*`: `tariff_archetype`, `tariff_archetype_label`, `has_hourly_price_signal`, `temporal_tariff_archetype` (whole-home, EV, or demand/CPP only). Slim table: `tables/tariff_archetypes.csv`.


`tables/consolidated_utility_tariffs.xlsx` is one row per study utility. When sources disagree, the higher-ranked source is kept:

1. Verified research (official utility or regulator page)
2. A Partial research finding that a time-of-use rate exists
3. The OpenEI USURDB hourly schedule
4. A Partial finding that no time-of-use rate was found
5. The plainrates screening workbook

Jurisdiction-level research rows are on the `Jurisdictions` sheet. Unknown is not treated as a flat rate.

### Adopted status values

| Status | Meaning |
|---|---|
| `yes` | A residential time-of-use rate was found |
| `no` | Absence confirmed by research or the screening workbook, not only by USURDB |
| `no_tou_found` | **No TOU record was located, and nothing independent confirmed its absence.** Absence of evidence, not evidence of absence |
| `not_applicable` | Not a residential retail tariff situation |
| `unknown` | Unresolved after the source merge |

`evidence_basis` records what the status rests on: `primary_source_research`, `database_record_present`, `database_absence_corroborated`, `database_absence_only`, `screening_only`, or `unresolved`. See `figures/tariff_evidence_basis.png`.

### Which schedule gets plotted

Utilities often file several residential TOU plans, so the inventory names one and records why in `representative_plan` / `representative_plan_basis`:

1. `curated_representative_plan` — a plan named in `overrides.py` because the alternatives are closed to new enrollment (SRP is the clearest case: E-26 and E-29 retire after the November 2029 billing cycle, so **E-28** is plotted).
2. `usurdb_rate_matching_research_window` — among the utility's retail TOU rates, the one whose summer peak hours best match the researched or spot-checked window.
3. `usurdb_widest_spread_rate` / `usurdb_hourly_price` — no window to match against, so the widest-spread recent schedule is used.
4. `verified_research_window` — USURDB has no schedule that reproduces a verified window.

Export, customer-generation, low-income, and **thermal-storage / controlled water-heater** riders are excluded from this pick. Storage riders invert the usual labelling — their cheap hours are the storage window — which previously flipped CNMEC's high and low hours.

`profile_window_mismatch` flags any row whose plotted profile still disagrees with its stated window (Jaccard overlap below 0.6) instead of silently publishing it.

### Known caveats

`tables/consolidated_utility_tariffs.xlsx` also carries the random half-sample audit (`fact_check_status`, `fact_check_issue`, `fact_check_note`, `fact_check_url`) from `raw/random_half_tariff_fact_check.xlsx`. Rows independently confirmed against a utility or regulator page are `adopted_layer = fact_check`. A primary-source peak window replaces a USURDB schedule that does not match it.

`entity_caveat` and `is_retail_utility` mark rows that should not be read as ordinary residential tariffs: Gulf Power (legacy entity inside FPL), Avista (TOU pilot closed to new enrollment), ComEd (hourly pricing, no fixed block), Chugach (500-member pilot opened 2026-10-01), and MBTA (transit agency, not a retail utility). `study_state_corrected` marks the three AEP rows whose state came from a corporate address. `source_conflict` marks rows where sources disagreed and the ranking decided; `needs_confirmation` marks `yes` rows still resting on partial research.

### Source traceability

| Output | Role |
|---|---|
| `tables/consolidated_utility_tariffs.xlsx` | **Utility** sheet: `plainrates_url`, `usurdb_default_uri`, `usurdb_temporal_uri`, `research_urls`, `checked_url`, `all_source_urls`, plus `adopted_layer` (which layer won the TOU decision) |
| Same workbook — **Source_Log** | Long format: one row per source layer and field (`plainrates`, `usurdb`, `research`, `checked_example`), with document path and URL when available |
| Same workbook — **Raw_Files**, **Reference_Sources**, **Checked_Examples** | Inventory of inputs and the v1 workbook’s method / manual checks |
| `tables/consolidated_source_log.csv` | Same as the **Source_Log** sheet (for scripts) |
| `tables/consolidated_jurisdictions.csv` | Per-jurisdiction research with `source_urls` parsed from timing and notes |

Research markdown cites some verification workbooks that were never copied into `raw/`; only the two `.md` reports and `Level_2_Tariff_Characterization_v1.xlsx` are merged here.

## Archive

Prior figure runs and matching `consolidated_hourly_relative_price.parquet` snapshots are moved under `archive/<dated_label>/` (gitignored, local only). Deprecated all-utilities / TOU-only heatmaps live under `archive/20261005_pre_archetype_figures/`.

## Figures

| File | Contents |
|---|---|
| `figures/tariff_archetype_distribution.png` | **Finding 1** — six archetypes (n=215) |
| `figures/tariff_temporal_vs_flat_summary.png` | Coarse split: temporal tariff vs flat vs managed vs unresolved |
| `figures/tariff_evidence_basis.png` | **QA** — what each adopted classification rests on |
| `figures/tariff_hourly_price_signal_heatmap.png` | **Finding 2** — all utilities with hourly signal (n≈101) |
| `figures/tariff_temporal_hourly_signal_heatmap.png` | Same heatmap, temporal-tariff archetypes only (n≈98) |
| `figures/tariff_mean_relative_price_by_hour.png` | Mean profile over hourly-signal set |
| `figures/tariff_mean_relative_price_temporal_only.png` | Mean profile over temporal + signal set |
| `figures/tariff_peak_hour_histogram.png` | Distribution of peak-price hours vs system window |
| `figures/tariff_system_peak_overlap_bars.png` | USURDB overlap class (full / partial / none) |
| `figures/tariff_peak_alignment_by_archetype.png` | Share of peaks inside 12:00–20:00 by archetype |
| `figures/tariff_hourly_signal_archetype_bars.png` | Archetype mix within the hourly-signal set |
| `figures/local_delay_cost/local_delay_cost_histogram.png` | Local $\Delta C_u$: cost of `max_delay` minus cost of `min_delay` |
| `figures/local_delay_cost/local_delay_cost_outcomes.png` | That local incentive, counted by archetype |
| `figures/local_delay_cost/local_delay_cost_profiles.png` | Utility-weighted weekday profiles used in the cost |
| `figures/heatmap_meta.json` | Counts and alignment stats |
| `tables/consolidated_hourly_relative_price.parquet` | Plotted values for the hourly-signal heatmap |

Rows are sorted by hour of maximum relative price. The 12:00–20:00 system-peak window is outlined on the x-axis.

## Tables

| File | Contents |
|---|---|
| `tables/utility_tariff_summary.csv` | One row per study utility (USURDB characterization) |
| `tables/residential_rates.csv` | One row per current residential USURDB rate for those utilities |
| `tables/tariff_archetype_summary.json` | Archetype counts and hourly-signal totals |
| `tables/tariff_cost_by_adoption_scenario.csv` | Local $\Delta C$ at every $S$ (215 utilities $\times$ 5 scenarios) |
| `tables/tariff_cost_scenario_summary.csv` | One row per $S$: sample, incentive shares, median $\Delta C$ |
| `tables/consumer_savings_by_utility.csv` | Utility $\times$ year $\times$ $S$ $\times$ $\chi$: EV count, costs, weekday savings |
| `tables/consumer_savings_by_scenario.csv` | Modeled and nationwide summer-weekday savings for every $S$, $\chi$, and year |
| `tables/consumer_savings_by_year_scenario.csv` | Nationwide $M/weekday at $\chi=1$, by year and $S$ |
| `tables/consumer_savings_2050_S100_table.csv` | §3.3 table: 2050 $S=1.00$ by $\chi$, million USD per summer weekday |

A rate is current when its effective date is on or before 2026-10-05 and it has no end date before that day. Closed, frozen, legacy, and superseded rates are kept in the rate table and left out of the utility flags.

## How a rate is classified

Weekday energy price is the first-tier `rate` plus `adj`. A rate is **time-of-use** only when that price changes by at least $0.01/kWh inside a day. A seasonal flat rate or an inclining-block rate is not time-of-use. Export and customer-generation schedules are not counted as EV or time-of-use rates.

The comparison window is **12:00–20:00** on a June–September weekday (the summer month with the widest price spread, preferring July). `overlap_class = full` means all eight of those hours are maximum-price hours. `high_price_contained_in_12_20` means every maximum-price hour falls inside that window, which is the narrower afternoon/evening peak.

`temporal_*` columns are one representative schedule: an EV time-of-use rate when one exists, otherwise the most recently revised retail time-of-use rate. Single-phase is preferred over three-phase. The rate table has the other schedules.
