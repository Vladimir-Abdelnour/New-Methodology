# Publication figures — what each one shows, the math behind it, and what changed

This file has two parts.

- **Part 1** explains every figure and the equations behind it.
- **Part 2** is the changelog for the current revision.

Everything here is generated from the latest corrected national run in `data/outputs/`.
No value is copied from a previous version of the paper. Regenerate with:

```bash
.venv/bin/python scripts/make_figures.py            # all figures
.venv/bin/python scripts/make_figures.py --only 9 13b 20
```

Each figure is written as **PNG** (300 dpi), with a sidecar
`.parquet` holding the exact values plotted (values only, not polygon geometry).
`README.md` in this folder is the machine-generated catalog table.

---

## 0. Conventions that apply to every figure

**No figure carries an internal title or an explanatory footer.** The Word manuscript
supplies the number and caption. Only axis labels, tick labels, legends, colorbars,
panel letters, scenario labels, year labels, and column/row headers appear inside the image.

**Sign convention.** Every quantity compared against Regular charging is expressed as a
*change relative to Regular*, so **negative always means the managed case lowers the peak**
and positive always means it raises it. This holds in Figures 9, 10A, 13A, 13B, and 15.

**Charging colors are reserved.** These three are never used for anything else:

| Case | Color | Hex |
| --- | --- | --- |
| Regular (`X = 0`) | blue | `#0072B2` |
| Smart 50% (`X = 0.50`) | green | `#009E73` |
| Smart 100% (`X = 1.00`) | vermillion | `#D55E00` |

Smart 25% is `#56B4E9` and Smart 75% is `#E69F00`, completing an Okabe–Ito
colorblind-safe set. The adoption scenario `S` is an *ordinal* variable, so it gets a
sequential, luminance-monotone **viridis** ramp (`S20` darkest → `S100` lightest) rather
than a categorical palette. That separation means a reader never has to ask whether a
vermillion line means `S100` or Smart 100%. All continuous maps use perceptually uniform
or single-hue sequential ramps; no `jet` or rainbow palette appears anywhere.

**One substation is one Voronoi polygon.** This matters more than it sounds. The metric
table is keyed on `Voronoi_ID × SERVICE × STATE`, and **1,109 of the 51,909 Voronoi
polygons straddle a state line**, so they appear as more than one row (53,018 rows for a
single year/scenario/`X` slice). Two rules follow, and both are enforced in the code:

1. A polygon's load is the **sum** over its slices. Counting rows would double-count those
   substations and test each fragment's partial peak against a threshold.
2. A **ratio must be recomputed from summed MW before it reaches the map.** The choropleth
   helper sums numeric columns over rows sharing a polygon, so handing it a precomputed
   percentage would literally add two identical percentages together (16.6% + 16.6% = 33.2%).
   `_voronoi_pct_change()` exists to prevent exactly this.

**Scope.** Everything plotted is *incremental EV load*. There are no capacity, headroom,
transformer-rating, or power-flow claims anywhere in this figure set.

---

## Part 1 — The figures and their math

### The model in brief

The four equations below are referenced repeatedly, so they are stated once here.
Full derivations are in `docs/methodology.md`.

**EV Adoption Potential Index (EAPI).** A tract-level 0–1 index combining income,
education, and state incentives:

$$R_i = 0.50\,r_i^{inc} + 0.25\,r_i^{edu} + 0.25\,r_i^{state}, \qquad 0 \le R_i \le 1$$

**Scenario ceiling.** For each national 2050 target share $S$, a scalar $\alpha_S$ is
solved by `brentq` so the stock-weighted mean hits $S$:

$$K_{i,S} = \min(1,\ \alpha_S R_i), \qquad \sum_i V_i K_{i,S} = S \sum_i V_i$$

**Logistic adoption path.** $K_{i,S}$ is held fixed and $\gamma_{i,S}$ is fit to
historical penetration:

$$f_{i,y,S} = \frac{K_{i,S}}{1 + \exp[-\gamma_{i,S}(y - 2037.5)]}, \qquad EV_{i,y,S} = V_{i,y} f_{i,y,S}$$

**Managed charging and substation peak.** Participation $X$ linearly mixes the unmanaged
(`min_delay`) and managed (`max_delay`) per-EV profiles; the annual peak is the maximum
over day types and 15-minute intervals:

$$\ell_{sub,d,t}^{X} = (1-X)\,\ell_{sub,d,t}^{U} + X\,\ell_{sub,d,t}^{M}, \qquad
\Delta P_{sub}^{X} = \max_{d,t} EV_{sub}\,\ell_{sub,d,t}^{X}$$

Managed charging is **maximum delay, not a peak-minimizing optimizer**. That single fact
explains the rebound that Figures 9, 13B, 15, and 21 all measure from different angles.

---

### Figure 1 — 2050 EV adoption rate by census tract
`figure_01_ev_adoption_rate_2050`

Five panels, one per scenario $S \in \{0.20, 0.40, 0.60, 0.80, 1.00\}$, mapping
$100 f_{i,2050,S}$ at 85,395 census tracts on one common 0–100% scale. The shared scale is
what makes the panels comparable; the tract is the native resolution of the adoption model,
not an aggregation choice.

### Figure 2 — 2050 EV counts by census tract
`figure_02_ev_adoption_counts_2050`

Same five panels for the absolute fleet $EV_{i,2050,S} = V_{i,2050} f_{i,2050,S}$. Figure 1
is a rate and Figure 2 is a count, so they disagree geographically wherever vehicle stock
$V_i$ is concentrated — that contrast is the point of running both. The count scale is
chosen automatically (log if the 99th/50th percentile ratio exceeds 8) and shared across
all five panels.

### Figure 3 — Logistic S-curves for representative tracts
`figure_03_logistic_s_curves`

Historical downscaled penetration plus the fitted forecast for a hand-picked set of tracts
spanning urban/rural and the four census regions, at $S = 0.60$. Shows the logistic
$f_{i,y,S}$ with $K_{i,S}$ fixed and $\gamma_{i,S}$ fitted. The vertical rule separates
observed from forecast years.

### Figure 4 — Socioeconomic inputs
`figure_04_socioeconomic_data`

Three panels, each at its own **native** resolution, which is why they are not all tracts:

- **A** — tract household income index $r_i^{inc}$ (ACS B19001 shares × category weights)
- **B** — county educational attainment $r_i^{edu}$ (every tract inherits its county $c(i)$)
- **C** — state incentive score $r_i^{state} = \mathrm{Score}/100$

These are the three terms of $R_i$, shown before weighting.

### Figure 5 — EVI-Pro Lite basis profiles
`figure_05_evi_pro_basis_profiles`

Six panels, each varying one library input while holding the rest at Regular / weekday /
35 mi/day / 20 °C / BEV250 / Sedan. Profiles are $\ell_{\theta,d,t}$ in kW per EV.

The **Regular versus Smart 100%** panel is the mechanism behind the rebound: `max_delay`
does not flatten the curve, it *relocates* the peak to the early morning. The
**electric-range** panel shows only two visually distinct curves because PHEV20 = PHEV50
and BEV100 = BEV250 in the stored library — annotated in-panel, and a data property, not a
join error.

### Figures 6 and 7 — Smart 100% and Regular peak maps
`figure_06_smart100_peak_maps`, `figure_07_regular_peak_maps`

$\Delta P_{sub}^{1}$ and $\Delta P_{sub}^{0}$ at substation Voronoi polygons for 2025,
2030, 2040, 2050. Both figures share **one** log normalization (0.05–29.6 MW) computed
once across both charging cases and all years, so all eight maps are directly comparable.

### Figure 8 / 13A — Regular versus Smart 50%
`figure_08_regular_vs_smart50` (byte-identical copy of `figure_13a_regular_vs_smart50`)

Five rows (2025, 2030, 2035, 2040, 2050) × two columns (Regular, Smart 50%) of
$\Delta P_{sub}^{X}$ on one shared scale, plus a third panel mapping the change:

$$100\,\frac{\Delta P_{sub}^{0.5} - \Delta P_{sub}^{0}}{\Delta P_{sub}^{0}}$$

**How the color scale is built, and why.** Smart 50% lowers every substation peak by
27.0–32.3% (mean 28.0%). Two separate properties of a naive scale hide that:

1. A **continuous** ramp must cover roughly 2.8 decades of geographic spread, so a 28%
   reduction moves only **5.1%** of the ramp — a smooth shift well below what the eye
   resolves. Clipping to the middle 90% of the distribution only raises this to 6.4%, so no
   amount of rescaling a continuous log ramp fixes it.
2. Evenly spaced log breaks spend classes on parts of the range where almost no substations
   sit.

The scale therefore uses **12 equal-count (quantile) classes on sequential `Reds`**,
computed once from the pooled Regular distribution across all years and applied to every
absolute panel. Discretizing converts the same 28% shift into a hard class edge that
**about half of all substations cross** (50.6% in 2050, 55.5% in 2035, 45.8% in 2030), and
equal-count placement guarantees every class is non-empty and carries ~1/12 of substations.

Crucially this is still **one shared scale**: a given red always means the same MW range in
every panel, so rows remain comparable across years and columns across charging cases. What
changed is where the boundaries fall, not whether the scale is shared. The class breaks are
0.01, 0.03, 0.07, 0.15, 0.27, 0.46, 0.76, 1.23, 1.99, 3.44, 7.04 MW, with an open top class
reaching 526 MW. Independently rescaling each column to manufacture contrast would have been
misleading and was not done.

The third panel maps the change directly and remains the quantitative statement, using
equal-count classes on a `Greens_r` ramp (green because it is the Smart 50% case).

**Why the change is drawn once instead of five times.** The percent change is
time-invariant: per-substation correlation between the 2025 and 2050 values is **0.9997**
and the distributions agree to three decimals. Five copies of one map would invite readers
to hunt for a temporal story that does not exist.

### Figure 9 — Distribution of the Smart 100% peak change
`figure_09_substation_peak_violins`

Histogram of $100(\Delta P_{sub}^{1} - \Delta P_{sub}^{0})/\Delta P_{sub}^{0}$ across all
51,787 modeled substations in 2050 at $S = 1.00$, with median and interquartile range
marked. This is the distribution of exactly what Figure 13B maps, at the same unit, so the
two figures are readable against each other.

Result: median **+16.6%**, IQR **16.1–17.0%**, full range **8.1% to 18.0%**. Every
substation is positive. Fully managed charging raises the annual peak everywhere; the only
question is by how much.

*(The filename retains `violins` for continuity with earlier drafts; the panel is a
histogram — the violin panel was removed. See Part 2.)*

### Figure 10A — Managed participation, absolute
`figure_10a_managed_charging_participation`

$\sum_{sub}(\Delta P_{sub}^{X} - \Delta P_{sub}^{0})$ in GW against participation $X$, one
viridis-ramped line per scenario $S$. This is a **non-coincident** sum: peaks are added
without regard to when they occur, so it is a substation-planning quantity, not a system
coincident peak. The V shape — down to Smart 50%, back up past it — is the core result.

### Figure 10B — Peak deferral map
`figure_10b_peak_deferral_map`

The methodology's **all-day** peak difference mapped at Voronoi polygons for 2050, $S = 1.00$:

$$\Delta P_{sub}^{0} - \Delta P_{sub}^{1}$$

This is **not** revised Eq. 29. Delayed charging ($X = 1.00$) often raises the unconstrained annual EV maximum (morning rebound), so the map is predominantly red. Peak-period deferral — load removed from independently defined 12:00–8:00 p.m. hours — is Figures 29–31.

Diverging `RdBu_r` centered exactly at zero with robust 95th-percentile symmetric limits.
Blue is a reduction, red an increase. Because it is defined against Smart 100%, it is
predominantly red — consistent with Figure 9. MW is additive, so summing across a polygon's
state slices is valid here and no ratio correction is needed.

### Figure 10C / 15 — Managed participation, percent
`figure_10c_managed_charging_percent`

$$100\,\frac{\sum_{sub}\Delta P_{sub}^{X} - \sum_{sub}\Delta P_{sub}^{0}}{\sum_{sub}\Delta P_{sub}^{0}}$$

Median across $S$ with a min–max ribbon over $S = 0.20$–$1.00$. Values: **−17.2%** at Smart
25%, **−27.7%** at Smart 50%, **−7.2%** at Smart 75%, **+16.7%** at Smart 100%. The zero
line is drawn so the Smart 100% crossover is unmissable.

The ribbon is invisible because the five scenarios agree to within **0.05 percentage
points**. Rather than leave an empty legend swatch, the legend states the measured width.

### Figure 11 — National adoption trajectories
`figure_11_national_adoption_trajectories`

$100 \sum_i EV_{i,y,S} / \sum_i V_{i,y}$ from 2010 to 2050, with the downscaled historical
series in black. $S$ is the 2050 *target* used to calibrate $K_{i,S}$; realized 2050
adoption falls slightly below it (quantified in Figure 17).

### Figure 12 — EAPI versus 2050 adoption
`figure_12_eapi_vs_2050_adoption`

Hexbin of $R_i$ against $f_{i,2050,S}$ per tract, one panel per $S$. **This is a
compositional relationship, not an empirical finding**: $R_i$ enters $K_{i,S}$ directly, so
the figure documents the model's internal structure. It should never be described as
evidence that EAPI predicts adoption.

### Figure 13 — Peak power versus annual energy
`figure_13_peak_vs_energy`

Log-log hexbin of $\Delta E_{sub}^{X}$ (GWh) against $\Delta P_{sub}^{X}$ (MW) for Regular
and Smart 100%, 2050, $S = 1.00$, where

$$\Delta E_{sub}^{X} = \sum_d N_d \sum_t L_{sub,d,t}^{X} \Delta t, \qquad N_{wd}=261,\ N_{we}=104,\ \Delta t = 0.25\text{ h}$$

Managed charging moves points vertically (peak) far more than horizontally (energy), which
is the whole point: it reshapes rather than reduces consumption.

### Figure 13B — Smart 100% percent change map
`figure_13b_smart100_pct_change`

$$100\,\frac{\Delta P_{sub}^{1} - \Delta P_{sub}^{0}}{\Delta P_{sub}^{0}}$$

mapped for 2025, 2030, 2035, 2040, 2050 on a 2×3 page layout.

**Why this uses a sequential ramp, not a zero-centered diverging one.** Every substation is
positive (8.1% to 18.0%, mean 16.3%). A diverging scale centered at zero would spend half
its range on values that do not exist and compress the real 10-point spread into one
saturated red — which is precisely what the earlier draft did. Equal-count quantile classes
on sequential `Reds` place the same number of substations in each color and make the spatial
structure legible.

Like Figure 13A's change panel, this is essentially time-invariant (2025 vs 2050 correlation
**0.9998**). The five year panels are retained deliberately, to document that the rebound
persists across the entire horizon rather than emerging late.

### Figure 14 — Highest-load substations and utilities
`figure_14_priority_substations_utilities`

Paired horizontal bars, Regular versus Smart 100%, for the top 20 substations (panel A) and
top 20 utilities (panel B) ranked by Regular peak. Substation labels use HIFLD name and
city/state; utility labels use the EIA retail-service name, falling back to `SERVICE` ID
only when the name is missing.

### Figure 15 — Peak exceedance curve
`figure_15_peak_exceedance`

For each charging case, substation peaks sorted descending against the percentage of
substations exceeding each value, on a log y-axis. Reads as "x% of substations exceed y MW."
Curves are colored by the reserved charging palette.

### Figure 16 — Participation that minimizes each substation's peak
`figure_16_xstar_shares`, with `figure_16_supplementary_optimal_map`

$$X_{sub}^{*} = \arg\min_{X \in \{0, 0.25, 0.5, 0.75, 1\}} \Delta P_{sub}^{X}$$

The bar chart is the primary figure: **100.0% of the 51,787 modeled substations
(n = 51,787) minimize their annual peak at Smart 50%** — zero substations select any other
level. Counts are printed alongside percentages so the four empty bars read as genuinely
empty rather than rounded down.

The national map is demoted to supplementary precisely because it is unanimous and
therefore carries no spatial information. The 122 polygons excluded from 51,909 have zero
modeled peak at every $X$ (EVs allocated but no county charging profile, chiefly Alaska)
and are correctly not counted as "Regular is optimal."

### Figure 17 — Intended versus realized 2050 penetration
`figure_17_realized_vs_scenario_2050`

Intended $100S$ against realized $100\sum_i EV_{i,2050,S}/\sum_i V_{i,2050}$. The gap widens
from **2.07 pp** at S20 to **3.17 pp** at S100. This is expected from the formulation, not a
calibration error: $K_{i,S}$ is a logistic *asymptote* that the curve only approaches by
2050. Deliberately drawn in neutral grays, since target-versus-achieved is not a charging
comparison and must not borrow the reserved palette.

### Figure 18 — Tract saturation at $K_i = 1$
`figure_18_tract_saturation_K`

Share of the 85,395 tracts whose ceiling is clipped by $\min(1, \alpha_S R_i)$: **0.0%** at
S20 and S40, **0.30%** at S60, **19.5%** at S80, **100%** at S100. This is the mechanism by
which socioeconomic differentiation compresses as $S$ rises — at S100 every tract shares the
same ceiling and $R_i$ can no longer differentiate them.

### Figure 19 — Threshold crossing counts
`figure_19_threshold_crossing`

Number of substations whose $\Delta P_{sub}^{X}$ exceeds 1, 5, 10, 25, and 50 MW, for
2025–2050, in three panels (Regular, Smart 50%, Smart 100%) on a shared axis.

These are **descriptive incremental-load bins, not transformer ratings**. Counts span zero
to about $4 \times 10^4$, so the axis is logarithmic; on a linear axis the 25 MW and 50 MW
series lie flat on zero and convey nothing. The right-hand axis restates counts as a share
of the 51,909 modeled substations. Thresholds are ordinal, so they use a darkness ramp with
distinct markers rather than a hue cycle that would clash with the panel names.

### Figure 20 — Load concentration (Pareto)
`figure_20_peak_load_pareto`

Substations ranked by peak, cumulative share of the aggregate non-coincident peak against
cumulative share of substations. For Regular: the top **1%** carry **12.9%** of aggregate
peak, top **5%** carry **35.1%**, top **10%** carry **51.1%**, and top **20%** carry
**69.6%**. Annotated directly on the curve.

Regular and Smart 50% are both drawn, with distinct line styles, to demonstrate that
concentration is essentially unchanged by managed charging (Smart 50%: 12.9 / 35.2 / 51.1 /
69.7%). Adding the remaining three cases would produce three more overlapping curves and no
information.

### Figure 21 — National peak versus participation
`figure_21_best_participation_comparison`

$\sum_{sub} \Delta P_{sub}^{X}$ in GW across all five tested $X$, with Regular, the
empirical minimum, and Smart 100% marked in their reserved colors. Regular **297.6 GW**,
Smart 25% 246.3 GW, Smart 50% **215.0 GW**, Smart 75% 276.1 GW, Smart 100% **347.1 GW**.
The minimum is identified from the run, never hard-coded.

### Figure 22 — Best-participation deferral map
`figure_22_best_participation_deferral_map`

Exploratory companion to Figure 10B, mapping $\Delta P_{sub}^{0} - \Delta P_{sub}^{X^{*}}$
using each substation's own best participation level. Figure 10B remains the all-day
Regular versus Smart 100% difference; peak-period Eq. 29 is Figures 29–31. This map is
explicitly labeled exploratory so the two are not conflated.

### Figure 29 — Annual peak versus peak-window peak
`figure_29_annual_vs_peak_window`

Two national response curves at $S = 1.00$, 2050. The left panel is percent change in the
**all-day** EV peak versus $X = 0$ (V-shape; $X = 1.00$ rebounds). The right panel is the
same for $\Delta P^{\mathrm{peak},X}$, the maximum inside 12:00–8:00 p.m. That window is
independent of EVI-Pro Lite (EPA + EIA-930 + FERC-714). Delayed charging ($X = 1.00$) is
the Eq. 29 case and should empty the afternoon/evening window even when the annual EV
maximum rises.

### Figure 30 — Peak-window CDF by $X$
`figure_30_peak_window_cdf_by_x`

2050 CDF of $\Delta P_{sub}^{\mathrm{peak},X}$ for all five participation levels. Unlike
the all-day CDF (Figure 25), $X = 1.00$ should sit to the left of $X = 0$ if delayed
charging removes load from the defined peak-demand hours.

### Figure 31 — Peak-window deferral map
`figure_31_peak_window_deferral_map`

Revised Eq. 29 mapped at Voronoi polygons, 2050, $S = 1.00$:

$$\Delta P_{sub}^{\mathrm{peak},0} - \Delta P_{sub}^{\mathrm{peak},1}$$

Blue is load removed from 12:00–8:00 p.m. at full delayed charging. Contrast with Figure
10B (all-day $X = 0$ minus $X = 1$), which is predominantly an increase.

### Figure 41 — 2050 incremental peak percentiles
`figure_41_peak_percentile_bars`

Grouped bars for the 2050 annual peak EV load addition at $S = 1.00$: unmanaged
charging ($X = 0$, gray) beside 50% managed charging ($X = 0.50$, maroon) at the
median, the 90th percentile, and the 99th percentile. The y-axis is linear megawatts.
Percentiles are computed from the stored polygon peaks in
`analysis/tables/substation_energy_metrics.parquet`, the same population as Figure 23.
The figure has no internal title; the caption states that these megawatts are modeled
EV load addition, not an equipment overload.

---

## Part 2 — What changed in this revision

### A. Applied to every figure

1. **Removed all internal titles and footers.** Eight `suptitle` calls and ten explanatory
   `fig.text` footers were deleted (Figures 3, 4, 5, 10B, 11, 12, 13, 14, 15, 17, 18, 21, 22).
   Panel headers, scenario labels, year labels, and axis labels were kept. The `title`
   parameter was removed outright from both choropleth helpers so a title cannot be
   reintroduced by accident.
2. **Made the sign convention uniform.** Figure 10A previously plotted *reduction*
   (positive = good) while Figure 10C plotted *change* (negative = good) — two companion
   panels reading in opposite directions. Both now plot change relative to Regular. The
   10A sidecar parquet keeps a `peak_reduction_gw` column for anyone who needs the old sign.
3. **Freed the charging colors from non-charging use.** Blue, green, and vermillion were
   being used for vehicle class, day type, daily travel category, range archetype, intended
   vs realized penetration, and tract saturation. All of those moved to non-reserved colors.
   Remaining hard-coded charging hexes were replaced with the `CHARGING_COLOR` constants.
4. **Changed the adoption-scenario palette** from categorical Okabe–Ito, which collided
   with the charging palette, to a sequential luminance-monotone viridis ramp appropriate
   for an ordinal variable and readable in grayscale.
5. **Added SVG output** alongside PNG and PDF for all 27 figures, and repaired three
   metadata records that omitted the SVG path.

### B. Corrections to figure logic

6. **Fixed double-counted substations in the threshold analysis.** Figure 19 and
   `substation_threshold_summary_S100.parquet` counted `Voronoi_ID × STATE` rows, so the
   1,109 polygons crossing a state line were counted twice and each fragment's partial peak
   was tested against the threshold. Both now sum to the polygon first. The denominator
   changes from 53,018 to **51,909** and every count shifts slightly; the numbers in
   `results_revision_findings.md` were regenerated to match.
7. **Unified the definition of $X^{*}$.** The Figure 16 bar chart computed the argmin per
   state slice while the map deduplicated to one slice per polygon, so the two disagreed
   (99.77% versus a differently-derived figure). `_best_x_table()` now sums each polygon's
   load before the argmin, and both figures plus the Figure 22 deferral map read from it.
   The corrected answer is unanimous: **100.0% of 51,787 substations at Smart 50%.** The
   earlier 0.23% "not Smart 50%" was an artifact of splitting polygons at state lines.
8. **Fixed a silent data loss in Figure 22.** It merged a polygon-level `X*` table against
   state-level Regular peaks on `Voronoi_ID + STATE`, so the inner join dropped the
   non-surviving slices of every cross-border substation. Now aggregated to the polygon on
   both sides before differencing.
9. **Put Figure 9 on the same unit as Figure 13B.** It paired on `Voronoi_ID + STATE`,
   giving n = 52,896 slices with each fragment's ratio against a partial peak, while the
   maps used 51,787 polygons. It now reuses `_voronoi_pct_change()`, so n = **51,787** and
   the histogram is exactly the distribution of the 2050 map panel.
10. **Corrected Figure 20's metadata**, which said "Regular and Smart 100%" while the
    figure plots Regular and Smart 50%.
11. **Split a duplicated catalog ID.** Both Figure 16 outputs returned `figure = "16"`, so
    the README merge collapsed them into one row. The map is now `16S` and has its own entry.

### C. Visual and layout fixes

12. **Figure 13A** — added the percent-change panel that carries the charging signal, after
    the absolute columns proved indistinguishable for the structural reason explained in
    Part 1. Then reduced that panel from five identical maps to one, having verified
    time-invariance (correlation 0.9997), and labeled it as such.
19. **Figure 8 / 13A color scale** — replaced the continuous `YlOrRd` log ramp on the two
    absolute columns with **12 equal-count classes on `Reds`**. The Regular versus Smart 50%
    difference is now directly visible in the maps themselves rather than only in the change
    panel. Measured on the rendered data, about half of all substations now cross a color
    class between the two columns (50.6% in 2050, 55.5% in 2035) where the continuous ramp
    shifted them by an imperceptible 5.1% of its range. The scale remains shared across all
    ten panels — one color still means one MW range everywhere. Figures 6 and 7 keep the
    continuous log ramp, since neither is a within-figure comparison of charging cases.
    The `MidLogisticNorm` / `ratio_sensitive_peak_norm` helper in `style.py` was evaluated
    for this and rejected: centered on a distribution pooled across years, it moved the
    typical substation only 5.4% of the ramp, barely better than the plain log scale.
13. **Figure 13B** — replaced the zero-centered `RdBu_r` diverging scale with equal-count
    quantile classes on sequential `Reds`. All values are positive, so the diverging scale
    wasted half its range and rendered the map a single saturated red. Also moved from a
    5×1 column — a 6.8 × 16.2 inch strip that does not fit a journal page — to the same 2×3
    layout as Figures 1 and 2.
14. **Figure 19** — switched to a log count axis, masked zero counts that were drawing
    spurious vertical drops to the axis floor, added a right-hand percentage axis, and
    replaced the default hue cycle with an ordinal darkness ramp plus distinct markers.
15. **Figure 10C** — annotated each point with its value and moved all labels to the open
    side of the V so none sits on a line. The invisible min–max ribbon now declares its own
    width (≤ 0.05 pp) in the legend instead of showing an empty swatch.
16. **Figure 16** — added `n` beneath each percentage so the four zero-height bars read as
    empty categories rather than rounded-down small shares.
17. **Figure 21** — colored the marked points with the reserved charging palette, removed a
    redundant marker on the connecting line, and added the missing x-axis label.
18. **Figures 17 and 18** — added missing x-axis labels; 18 now uses the scenario ramp.

### D. Known items, deliberately not changed

- **Filenames do not match paper figure numbers** in several places: paper Figure 8 is
  `figure_08_regular_vs_smart50` (a byte-identical copy of `figure_13a_*`), paper Figure 15
  is `figure_10c_*`, and paper Figure 16 is `figure_09_*`, whose name still says `violins`
  although the violin panel was removed. These were left alone so existing manuscript
  references keep resolving. The catalog in `README.md` maps every ID to its file.
- **Figures 6, 7, and 13A overlap.** All three map absolute Voronoi peaks on the same shared
  scale. They remain separate catalog entries; consider consolidating if page count matters.
- **Figure 13B keeps five year panels** despite being time-invariant, because persistence of
  the rebound across the horizon is itself the claim. Reducing it to one panel would be
  defensible if space is tight.
- **Manuscript coverage counts are not reconciled.** The latest run's tract and substation
  counts differ from the older Methods text. This is flagged in
  `analysis/tables/coverage_flag.json` and left for an explicit editorial decision
  rather than silently overwritten.
