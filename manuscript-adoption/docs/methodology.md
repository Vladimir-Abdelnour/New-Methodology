# Methodology

This manuscript is EV adoption only (Parts 1–4). Charging and substations are Manuscript 2. Parameters live in `config/methodology.yaml`. Code in `src/evload` implements these equations without substitutions. Previous paper numbers are not regression targets.

`S` is the stock-weighted saturation target for `K`. Realized 2050 penetration is `f(2050)` and can be lower. The historical gamma fit is not a validation of 2050.

## Part 1 — EAPI (`adoption/eapi.py`, `adoption/fleet.py`)

Income uses ACS B19001-style **percent shares** (they sum to ~100). Convert to $p_{b,i} \in [0,1]$. Do not divide by household totals.


| Category        | $w_b^{inc}$ |
| --------------- | ----------- |
| < 50,000        | 0.00        |
| 50,000–74,999   | 0.00        |
| 75,000–99,999   | 0.25        |
| 100,000–149,999 | 0.75        |
| ≥ 150,000       | 1.00        |


$$
r_i^{inc} = \sum_{b} w_b^{inc} p_{b,i}
$$

Education is county-level (every tract inherits $c(i)$). Grouping of the 25+ ACS: less than HS $\to 0.0$; HS / some college / associate $\to 0.5$; bachelor+ $\to 1.0$.

$$
r_i^{edu} = \sum_{e} w_e^{edu} p_{e,c(i)}
$$

State incentive: existing `ev_incentive_scores.xlsx`, $r_i^{state} = \mathrm{Score}/100$, clipped to $[0,1]$.

$$
R_i = 0.50 r_i^{inc} + 0.25 r_i^{edu} + 0.25 r_i^{state}, \quad 0 \le R_i \le 1
$$

Missing income/education/incentive values are imputed (county then state then national median) and flagged.

**Vehicle stock.** State fleet = sum of all fuel columns in `EV_counts_state.xlsx`. Allocate to tracts by $R_i$ shares within the state. AFDC sheets cover 2016–2024; 2050 is the existing linear state-fleet projection; forecast years interpolate 2024 $\to$ 2050. Historic years before 2016 use the 2016 fleet.

## Part 2 — Historical downscaling (`adoption/historical.py`)

Parent precedence: ZIP (modal ZIP from `ZIP_tract_spatial_join.csv`, abnormal ZIPs dropped) $\to$ county $\to$ state. State is a **fallback**. $EV_{g(i),y}$ for a STATE parent is the AFDC state Electric (EV) total **minus** EVs already allocated through ZIP and county parents in that state (clipped at zero). ZIP and county parents still use their own source totals.

The ZIP total is the Atlas EV Hub year-end snapshot for that calendar year: the latest DMV snapshot dated in the year, battery-electric light-duty vehicles only, summed by ZIP with `Vehicle Count`. Monthly snapshots are not added. `scripts/build_atlas_zip_snapshots.py` writes `data/inputs/adoption/atlas_zip_bev/zip_bev_snapshot.parquet`. The stacked files in `EV_counts_ZIP_code/` are not read. Washington and Wisconsin have no current Atlas ZIP file, so those tracts use the county or state parent. Texas is included from the Atlas ZIP file.

$$
EV_{i,y} = \frac{V_{i,y} R_i}{\sum_{n \in g(i)} V_{n,y} R_n} EV_{g(i),y}
$$

Verify $\sum_{i \in g} EV_{i,y} = EV_{g,y}$ on the unconstrained allocation. A failed geography is written to the QA table and marked `failed_*`. It is never silently renormalized or dropped.

If unconstrained allocation would imply $EV_{i,y} > V_{i,y}$ (so historical penetration $> 1$), a documented source exception applies: capacity-constrained placement $EV_{i,y} \le V_{i,y}$ with leftover mass recorded in QA (`source_exception_capacity` / `source_exception_parent_exceeds_fleet`). Production penetration used for logistic fitting is the constrained value. Original unconstrained $EV_{i,y}$ is stored as `EV_i_y_raw`.

Implausible AFDC Electric (EV) cells (year-over-year ratio $> 3$ with a collapsed PHEV/HEV mix) are replaced by the previous year's Electric (EV) count and flagged `source_exception_afdc_implausible`. Collapsed ZIP extracts (state ZIP total $< 20\%$ of the previous year) are treated as missing so tracts fall through the precedence order.

## Part 3 — 2050 scenarios (`adoption/scenarios.py`)

$$
S = 0.20, 0.40, 0.60, 0.80, 1.00, \quad
EV_{US,2050,S} = S \sum_i V_i, \quad
K_{i,S} = \min(1, \alpha_S R_i), \quad
EV_{i,2050,S} = K_{i,S} V_i
$$

$\alpha_S$ is a 1-D root (`brentq`) so $\sum_i V_i K_{i,S} = S \sum_i V_i$. $K_{i,S}$ is scenario-specific.

## Part 4 — Logistic (`adoption/logistic.py`)

$$
f_{i,y,S} = \frac{K_{i,S}}{1 + \exp[-\gamma_{i,S}(y - y_{half})]}, \quad y_{half} = 2037.5
$$

$$
\gamma_i^0 = 0.18 + (0.60 - 0.18) R_i
$$

$\gamma_i^0$ initializes NLS. $\gamma_{i,S}$ is fit on historical penetration with $K_{i,S}$ held fixed, and the fitted value stays inside $[\gamma_{min}, \gamma_{max}]$. The pipeline does not stop if $f_{i,2050,S} < K_{i,S}$; it records $K_{i,S} - f_{i,2050,S}$.

$$
EV_{i,y,S} = V_{i,y} f_{i,y,S}
$$

Years: 2025, 2030, 2035, 2040, 2045, 2050.

## Part 5 — Blocks and substations (`geospatial/allocate.py`)

Reuse `{ST}_mapping.csv` from the prebuilt geospatial assignment. Do not retessellate HIFLD. Assignment is census-block centroid in the Voronoi polygon (already encoded). Empty GEOID rows are substation-only and are excluded from EV downscaling. Duplicate GEOIDs are resolved as in the pre-rebuild integrator: set `SERVICE` to the `Voronoi_ID` territory prefix, then keep the first row after sorting by `Voronoi_ID`. Unresolved duplicates are listed in QA.

The loading universe is locked to `data/inputs/geography/prebuilt_substations.parquet`. That file applies upstream LV cleaning on top of the mapping resolver: keep HIFLD seeds with `MAX_VOLT` in $(0, 230]$ kV (drop 345+ kV transmission and missing voltage), then collapse co-located `TYPE=SUBSTATION` twins at the same site to one Voronoi. Rebuild with `scripts/build_prebuilt_substations.py`. The paper Methods cited 37,281 substations; the current HIFLD extract yields ~37,130 after this cleaning class.

$$
EV_{k,y,S} = \frac{EV_{i,y,S}}{N_i^{blocks}}
$$

$$
EV_{sub,c,y,S} = \sum_{\substack{k:sub(k)=subcounty(k)=c}} EV_{k,y,S}, \quad
EV_{sub,y,S} = \sum_c EV_{sub,c,y,S}
$$

## Parts 6–8 — Basis library1 and geographic charging inputs

Load `data/inputs/evi_pro_library/`. Verify 336 profiles. Do not call the EVI-Pro API unless a required tuple is absent (the copied library is complete).

Processed `county_dvmt.csv` / `county_temp.csv` are already clipped and interpolated; weights already sum to 1. If recomputing: clip DVMT to $[25,45]$ and temperature to $[-20,40]$; adjacent-bin weights; **do not round** to the nearest bin. Zero-pad `county_fips` to 5 digits.

Four archetypes: PHEV20, PHEV50, BEV100, BEV250. Class is **conditional on powertrain**: $q_{\mathrm{SUV}\mid\mathrm{BEV}} = 0.53$, $q_{\mathrm{SUV}\mid\mathrm{PHEV}} = 0.83$. AK/HI have no nClimGrid — skip with an explicit QA row.

## Part 9 — County profiles (`charging/county_profiles.py`)

$$
\omega_{c,\theta} = \phi^{dvmt}*{c,m} \phi^{temp}*{c,\tau} \phi^{range}*{c,z} \phi^{class}*{z,v}, \quad \sum_\theta \omega_{c,\theta} = 1
$$

$$
\ell_{c,d,t}^{\sigma} = \sum_{\theta \in \Theta_\sigma} \omega_{c,\theta} \ell_{\theta,d,t}
$$

U = unmanaged = `min_delay`; M = managed = `max_delay`.

## Part 10 — Substation profiles (`charging/substation_profiles.py`)

A substation may mix counties. Do not use the centroid county’s profile.

$$
\ell_{sub,d,t}^{\sigma} = \frac{\sum_c EV_{sub,c} \ell_{c,d,t}^{\sigma}}{EV_{sub}}
$$

Log relative discrepancy $|\sum_c EV_{sub,c} - EV_{sub}| / EV_{sub} > 0.001$.

## Part 11 — Managed participation — full series written

$$
X = 0, 0.25, 0.50, 0.75, 1.00
$$

$$
\ell_{sub,d,t}^{X} = (1 - X) \ell_{sub,d,t}^{U} + X \ell_{sub,d,t}^{M}, \quad
L_{sub,d,t}^{X} = EV_{sub} \ell_{sub,d,t}^{X}
$$

The full $L_{sub,d,t}^{X}$ and $\ell$ are written for every $X$, substation, scenario, year, day type, and 15-minute interval. Interpretation: $X = 0$ Regular; 0.25/0.50/0.75/1.00 Smart 25–100%.

## Part 12 — Metrics (`metrics/substation.py`)

Non-leap convention: $N_{weekday} = 261$, $N_{weekend} = 104$, $\Delta t = 0.25$ h.

The unconstrained annual EV peak is the maximum over all 96 intervals and both day types:

$$
\Delta P_{sub}^{X} = \max_{d,t} L_{sub,d,t}^{X}
$$

$$
\Delta E_{sub}^{X} = \sum_d N_d \sum_t L_{sub,d,t}^{X} \Delta t
$$

Peak-period deferral uses a window defined independently of the EVI-Pro Lite profiles. `peak_window` in `config/methodology.yaml` is 12:00–8:00 p.m. local time (end hour exclusive), matching the EPA summer peak-shifting window and the FERC-714 / EIA-930 summer maxima analyzed in `analysis/peak_hours/`. Let $\mathcal{T}_{\mathrm{peak}}$ be the 15-minute indices in that window. The peak-period addition is

$$
\Delta P_{sub}^{\mathrm{peak},X} = \max_{d,\, t \in \mathcal{T}_{\mathrm{peak}}} L_{sub,d,t}^{X}.
$$

Delayed charging can raise $\Delta P_{sub}^{X}$ (morning coincidence near 06:45) while still emptying $\mathcal{T}_{\mathrm{peak}}$. Equation 29 is therefore the reduction of EV load *during the defined peak-demand hours*, immediate charging versus fully delayed charging:

$$
\Delta P_{\mathrm{deferral},sub}^{\mathrm{peak}} = \Delta P_{sub}^{\mathrm{peak},0} - \Delta P_{sub}^{\mathrm{peak},1}.
$$

Pipeline `metrics/substation_deferral.parquet` still stores the all-day difference $\Delta P_{sub}^{0} - \Delta P_{sub}^{1}$ (Figure 10B). Peak-period Eq. 29 is written by `scripts/run_analysis.py --manuscript` to `analysis/tables/peak_window_*.parquet` and `metrics/substation_peak_window.parquet`.

Incremental EV load only. No capacity, headroom, transformer, or power-flow claims.