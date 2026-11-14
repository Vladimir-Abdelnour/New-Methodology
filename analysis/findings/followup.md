# Follow-up exploratory findings

These analyses use the **corrected national outputs** after Category 1 fixes. They do **not** change the production model, methodology, configuration, or pipeline.

Metrics table: `7,952,700` rows in `data/outputs/metrics/substation_metrics.parquet`.

## A. Why are annual peak power and annual energy throughput so strongly correlated?

**Question.** Why does the $\Delta E_{sub}^{X}$ vs $\Delta P_{sub}^{X}$ plot appear almost one-dimensional?

**Analysis performed.** Pearson and Spearman correlations of substation annual energy (`annual_kwh`) and annual peak (`peak_kw`), including log-space, by year, adoption scenario $S$, and participation $X$. Residuals from a log-log OLS identify outliers.

**Quantitative findings (all years, $S$, $X$).**

- Pearson $r$ = 0.9855 ($p$ = 0.00e+00)
- Spearman $\rho$ = 0.9972
- Pearson in log space = 0.9975
- $n$ = 7,934,400 substation-$S$-year-$X$ rows

| Slice | Pearson $r$ | Spearman $\rho$ | $n$ |
| --- | --- | --- | --- |
| year 2025 | 0.9861 | 0.9963 | 1,322,400 |
| year 2030 | 0.9856 | 0.9957 | 1,322,400 |
| year 2035 | 0.9849 | 0.9952 | 1,322,400 |
| year 2040 | 0.9845 | 0.9952 | 1,322,400 |
| year 2045 | 0.9845 | 0.9952 | 1,322,400 |
| year 2050 | 0.9846 | 0.9952 | 1,322,400 |
| $S$ = 0.20 | 0.9852 | 0.9965 | 1,586,880 |
| $S$ = 0.40 | 0.9853 | 0.9968 | 1,586,880 |
| $S$ = 0.60 | 0.9854 | 0.9971 | 1,586,880 |
| $S$ = 0.80 | 0.9853 | 0.9972 | 1,586,880 |
| $S$ = 1.00 | 0.9849 | 0.9972 | 1,586,880 |
| $X$ = 0.00 | 1.0000 | 1.0000 | 1,586,880 |
| $X$ = 0.25 | 1.0000 | 1.0000 | 1,586,880 |
| $X$ = 0.50 | 0.9999 | 1.0000 | 1,586,880 |
| $X$ = 0.75 | 0.9999 | 1.0000 | 1,586,880 |
| $X$ = 1.00 | 1.0000 | 1.0000 | 1,586,880 |

- Pearson of $EV_{sub}$ vs $\Delta P$ = 0.9853
- Pearson of $EV_{sub}$ vs $\Delta E$ = 0.9996
- Median peak/mean-kW ratio (peak / (annual kWh / 8760)) = 1.925
- Median peak kW/EV = 0.8376; energy kWh/EV = 3807.3
- Log-log slope = 1.001; 99th-percentile |residual| flags 79,344 rows (1.00%)

**Interpretation.** Incremental load is $L^X = EV_{sub}\,\ell^X$. Annual energy is $EV_{sub}$ times a nearly geography-invariant per-EV energy (county blends of the same 336-profile library; weekday/weekend annualization is national). Annual peak is $EV_{sub}$ times the max of a similarly stable per-EV shape. Therefore both metrics scale almost linearly with $EV_{sub}$, and with each other. $S$ and $X$ change the scale and the shape slightly, but not the rank-order dominance of EV count. A small residual scatter remains from county mix (temperature, DVMT, class) and from $X$ shifting the peak of $\ell^X$.

**Limitations.** Correlation is computed on modeled incremental EV load only, not total feeder load. Outliers exist but are a small share of rows.

**Further investigation.** Useful only if a production metric that is *not* scaled by $EV_{sub}$ is needed (e.g. peak kW/EV). Not required to interpret the current figures.

## B. How stable are substation priority rankings across charging scenarios?

**Question.** Do Regular and Smart 25–100% change *which* substations are highest priority, or mainly the magnitude of their peaks?

**Analysis performed.** For 2050 and each $S$, rank substations by $\Delta P_{sub}^{X}$ and compare $X$ against Regular using Spearman rank correlation, top-20 / top-100 overlap, and top-decile overlap.

**Quantitative findings (2050).**

| $S$ | $X$ | Spearman $\rho$ vs Regular | Top-20 overlap | Top-100 overlap | Top-decile overlap |
| --- | --- | --- | --- | --- | --- |
| 0.20 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.20 | 0.50 | 1.0000 | 95% | 100% | 99.8% |
| 0.20 | 0.75 | 1.0000 | 95% | 100% | 99.7% |
| 0.20 | 1.00 | 1.0000 | 95% | 100% | 99.7% |
| 0.40 | 0.25 | 1.0000 | 100% | 100% | 100.0% |
| 0.40 | 0.50 | 1.0000 | 95% | 100% | 99.7% |
| 0.40 | 0.75 | 1.0000 | 95% | 100% | 99.7% |
| 0.40 | 1.00 | 1.0000 | 95% | 99% | 99.8% |
| 0.60 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.60 | 0.50 | 1.0000 | 95% | 99% | 99.7% |
| 0.60 | 0.75 | 1.0000 | 95% | 99% | 99.7% |
| 0.60 | 1.00 | 1.0000 | 95% | 99% | 99.8% |
| 0.80 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.80 | 0.50 | 1.0000 | 100% | 99% | 99.7% |
| 0.80 | 0.75 | 1.0000 | 100% | 99% | 99.7% |
| 0.80 | 1.00 | 1.0000 | 100% | 100% | 99.8% |
| 1.00 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 1.00 | 0.50 | 1.0000 | 100% | 100% | 99.7% |
| 1.00 | 0.75 | 1.0000 | 100% | 100% | 99.6% |
| 1.00 | 1.00 | 1.0000 | 100% | 100% | 99.8% |

Median Spearman vs Regular across $S$ and $X$ = 1.0000. Median top-20 overlap = 100%.

**Interpretation.** Charging strategy changes peak *magnitudes* (and can reverse Regular vs Smart 100% at some substations) but does not substantially reshuffle the identity of the highest-priority substations. Rank is dominated by $EV_{sub}$, which is independent of $X$.

**Limitations.** Overlap uses Voronoi_ID+STATE as the asset key. Ties in peak are rare at the top of the distribution.

**Further investigation.** A production ranking that mixed peak with energy or with hosting capacity would be a methodological change and was not implemented.

## C. Why do adoption scenario $S$ and managed participation $X$ appear approximately separable?

**Question.** Do percentage peak reductions vs Regular collapse across $S$?

**Analysis performed.** For each $S$ and $X$, compute $100(\Delta P_{sub}^{0}-\Delta P_{sub}^{X})/\Delta P_{sub}^{0}$ at the national aggregate (sum of non-coincident peaks) and the median across substations.

**Quantitative findings (2050).**

| $S$ | $X$ | National % vs Regular | Median substation % vs Regular |
| --- | --- | --- | --- |
| 0.20 | 0.00 | 0.00 | 0.00 |
| 0.20 | 0.25 | 17.23 | 17.23 |
| 0.20 | 0.50 | 27.74 | 27.79 |
| 0.20 | 0.75 | 7.19 | 7.29 |
| 0.20 | 1.00 | -16.68 | -16.61 |
| 0.40 | 0.00 | 0.00 | 0.00 |
| 0.40 | 0.25 | 17.23 | 17.23 |
| 0.40 | 0.50 | 27.74 | 27.79 |
| 0.40 | 0.75 | 7.19 | 7.29 |
| 0.40 | 1.00 | -16.68 | -16.61 |
| 0.60 | 0.00 | 0.00 | 0.00 |
| 0.60 | 0.25 | 17.23 | 17.23 |
| 0.60 | 0.50 | 27.74 | 27.79 |
| 0.60 | 0.75 | 7.19 | 7.29 |
| 0.60 | 1.00 | -16.68 | -16.61 |
| 0.80 | 0.00 | 0.00 | 0.00 |
| 0.80 | 0.25 | 17.23 | 17.23 |
| 0.80 | 0.50 | 27.74 | 27.79 |
| 0.80 | 0.75 | 7.20 | 7.29 |
| 0.80 | 1.00 | -16.67 | -16.61 |
| 1.00 | 0.00 | 0.00 | 0.00 |
| 1.00 | 0.25 | 17.23 | 17.23 |
| 1.00 | 0.50 | 27.76 | 27.79 |
| 1.00 | 0.75 | 7.23 | 7.29 |
| 1.00 | 1.00 | -16.63 | -16.61 |

Spread of the national percentage across $S$ at each $X$:
- $X$ = 0.00: min 0.00, max 0.00, range 0.00 percentage points
- $X$ = 0.25: min 17.23, max 17.23, range 0.01 percentage points
- $X$ = 0.50: min 27.74, max 27.76, range 0.03 percentage points
- $X$ = 0.75: min 7.19, max 7.23, range 0.04 percentage points
- $X$ = 1.00: min -16.68, max -16.63, range 0.05 percentage points

**Interpretation.** $EV_{i,y,S}=V_{i,y} f_{i,y,S}$ scales the substation EV count with $S$. The per-EV profile is $\ell^X=(1-X)\ell^U+X\ell^M$, independent of $S$. Incremental load is $L^X=EV_{sub,S}\,\ell^X$, so both the Regular peak and the $X$ peak scale with the same $EV_{sub,S}$ **except** for the $\max_t$ operator: $\Delta P_{sub}^{X}=\max_t EV_{sub}\ell^X_t = EV_{sub}\max_t \ell^X_t$. The $EV_{sub}$ factor therefore cancels in the *percentage* $(\Delta P^0-\Delta P^X)/\Delta P^0 = 1-\max\ell^X/\max\ell^U$, which does not depend on $S$ when a substation's county mix (hence $\ell$) is fixed. National sums of non-coincident peaks inherit approximate separability because every substation's percentage is nearly $S$-invariant; residual $S$ dependence appears only where county EV shares (the mix of $\ell$) change with $S$ through spatially uneven $f_{i,y,S}$.

**Limitations.** The max operator means mixed $X$ is not a simple average of Regular and Smart 100% peaks. Approximate collapse does not imply exact equality of percentage curves.

**Further investigation.** Not required for production. A coincident national peak would *not* cancel in the same way.
