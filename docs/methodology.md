# Methodology

Parameters live in `config/methodology.yaml`. Code in `src/evload` implements these equations without substitutions. Previous paper numbers are not regression targets.

## Part 1 — EAPI (`adoption/eapi.py`, `adoption/fleet.py`)

Income uses ACS B19001-style **percent shares** (they sum to ~100). Convert to $p_{b,i} \in [0,1]$. Do not divide by household totals.

| Category | $w_b^{inc}$ |
|---|---|
| < \$50,000 | 0.00 |
| \$50,000–\$74,999 | 0.00 |
| \$75,000–\$99,999 | 0.25 |
| \$100,000–\$149,999 | 0.75 |
| ≥ \$150,000 | 1.00 |

$$
r_i^{inc} = \sum_{b} w_b^{inc}\, p_{b,i}
$$

Education is county-level (every tract inherits $c(i)$). Grouping of the 25+ ACS: less than HS $\to 0.0$; HS / some college / associate $\to 0.5$; bachelor+ $\to 1.0$.

$$
r_i^{edu} = \sum_{e} w_e^{edu}\, p_{e,c(i)}
$$

State incentive: existing `ev_incentive_scores.xlsx`, $r_i^{state} = \mathrm{Score}/100$, clipped to $[0,1]$.

$$
R_i = 0.25\, r_i^{inc} + 0.25\, r_i^{edu} + 0.50\, r_i^{state}, \quad 0 \le R_i \le 1
$$

Missing income/education/incentive values are imputed (county then state then national median) and flagged.

**Vehicle stock.** State fleet = sum of all fuel columns in `EV_counts_state.xlsx`. Allocate to tracts by $R_i$ shares within the state. AFDC sheets cover 2016–2024; 2050 is the existing linear state-fleet projection; forecast years interpolate 2024 $\to$ 2050. Historic years before 2016 use the 2016 fleet.

## Part 2 — Historical downscaling (`adoption/historical.py`)

Parent precedence: ZIP (modal ZIP from `ZIP_tract_spatial_join.csv`, abnormal ZIPs dropped) $\to$ county $\to$ state.

$$
EV_{i,y} = \frac{V_{i,y} R_i}{\sum_{n \in g(i)} V_{n,y} R_n}\, EV_{g(i),y}
$$

Verify $\sum_{i \in g} EV_{i,y} = EV_{g,y}$. A failed geography is written to the QA table and marked `failed_*`. It is never silently renormalized or dropped.

## Part 3 — 2050 scenarios (`adoption/scenarios.py`)

$$
S = \{0.20, 0.40, 0.60, 0.80, 1.00\}, \quad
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

$\gamma_i^0$ initializes NLS. $\gamma_{i,S}$ is fit on historical penetration with $K_{i,S}$ **held fixed**. The pipeline does not stop if $f_{i,2050,S} < K_{i,S}$; it records $K_{i,S} - f_{i,2050,S}$.

$$
EV_{i,y,S} = V_{i,y}\, f_{i,y,S}
$$

Years: 2025, 2030, 2035, 2040, 2045, 2050.

## Part 5 — Blocks and substations (`geospatial/allocate.py`)

Reuse `{ST}_mapping.csv`. Assignment is census-block centroid in the Voronoi polygon (already encoded). Empty GEOID rows are substation-only and are excluded from EV downscaling. Duplicate GEOIDs keep the first assignment and are listed in QA.

$$
EV_{k,y,S} = \frac{EV_{i,y,S}}{N_i^{blocks}}
$$

$$
EV_{sub,c,y,S} = \sum_{\substack{k:\\sub(k)=sub\\county(k)=c}} EV_{k,y,S}, \quad
EV_{sub,y,S} = \sum_c EV_{sub,c,y,S}
$$

## Parts 6–8 — Basis library and geographic charging inputs

Load `data/inputs/evi_pro_library/`. Verify 336 profiles. Do not call the EVI-Pro API unless a required tuple is absent (the copied library is complete).

Processed `county_dvmt.csv` / `county_temp.csv` are already clipped and interpolated; weights already sum to 1. If recomputing: clip DVMT to $[25,45]$ and temperature to $[-20,40]$; adjacent-bin weights; **do not round** to the nearest bin. Zero-pad `county_fips` to 5 digits.

Four archetypes: PHEV20, PHEV50, BEV100, BEV250. Class is **conditional on powertrain**: $q_{\mathrm{SUV}\mid\mathrm{BEV}} = 0.53$, $q_{\mathrm{SUV}\mid\mathrm{PHEV}} = 0.83$. AK/HI have no nClimGrid — skip with an explicit QA row.

## Part 9 — County profiles (`charging/county_profiles.py`)

$$
\omega_{c,\theta} = \phi^{dvmt}_{c,m}\, \phi^{temp}_{c,\tau}\, \phi^{range}_{c,z}\, \phi^{class}_{z,v}, \quad \sum_\theta \omega_{c,\theta} = 1
$$

$$
\ell_{c,d,t}^{\sigma} = \sum_{\theta \in \Theta_\sigma} \omega_{c,\theta}\, \ell_{\theta,d,t}
$$

U = unmanaged = `min_delay`; M = managed = `max_delay`.

## Part 10 — Substation profiles (`charging/substation_profiles.py`)

A substation may mix counties. Do not use the centroid county’s profile.

$$
\ell_{sub,d,t}^{\sigma} = \frac{\sum_c EV_{sub,c}\, \ell_{c,d,t}^{\sigma}}{EV_{sub}}
$$

Log relative discrepancy $|\sum_c EV_{sub,c} - EV_{sub}| / EV_{sub} > 0.001$.

## Part 11 — Managed participation — full series written

$$
X = \{0, 0.25, 0.50, 0.75, 1.00\}
$$

$$
\ell_{sub,d,t}^{X} = (1 - X) \ell_{sub,d,t}^{U} + X \ell_{sub,d,t}^{M}, \quad
L_{sub,d,t}^{X} = EV_{sub}\, \ell_{sub,d,t}^{X}
$$

The full $L_{sub,d,t}^{X}$ and $\ell$ are written for every $X$, substation, scenario, year, day type, and 15-minute interval. Interpretation: $X = 0$ Regular; 0.25/0.50/0.75/1.00 Smart 25–100%.

## Part 12 — Metrics (`metrics/substation.py`)

Non-leap convention: $N_{weekday} = 261$, $N_{weekend} = 104$, $\Delta t = 0.25$ h.

$$
\Delta P_{sub}^{X} = \max_{d,t} L_{sub,d,t}^{X}
$$

$$
\Delta E_{sub}^{X} = \sum_d N_d \sum_t L_{sub,d,t}^{X} \Delta t
$$

$$
\Delta P_{deferral,sub} = \Delta P_{sub}^{0} - \Delta P_{sub}^{1}, \quad
100\, \frac{\Delta P_{sub}^{0} - \Delta P_{sub}^{1}}{\Delta P_{sub}^{0}}
$$

Incremental EV load only. No capacity, headroom, transformer, or power-flow claims.
