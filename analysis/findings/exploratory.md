# Exploratory findings

Category-2 questions on corrected national outputs. Does **not** change the production model.

Metrics table: `5,685,900` rows in `data/outputs/metrics/substation_metrics.parquet`.
All correlations and ranks aggregate to one row per Voronoi polygon before computation.

## A. Why are annual peak power and annual energy throughput so strongly correlated?

**Question.** Why does the $\Delta E_{sub}^{X}$ vs $\Delta P_{sub}^{X}$ plot appear almost one-dimensional?

**Analysis performed.** Pearson and Spearman correlations of substation annual energy and annual peak, aggregated to one row per Voronoi polygon before correlation. Residuals from a log-log OLS identify outliers.

**Quantitative findings (all years, $S$, $X$; Voronoi-aggregated).**

- Pearson $r$ = 0.9852 ($p$ = 0.00e+00)
- Spearman $\rho$ = 0.9971
- Pearson in log space = 0.9974
- $n$ = 5,551,500 polygon-$S$-year-$X$ rows

| Slice | Pearson $r$ | Spearman $\rho$ | $n$ |
| --- | --- | --- | --- |
| year 2025 | 0.9859 | 0.9963 | 925,250 |
| year 2030 | 0.9853 | 0.9956 | 925,250 |
| year 2035 | 0.9844 | 0.9951 | 925,250 |
| year 2040 | 0.9839 | 0.9950 | 925,250 |
| year 2045 | 0.9840 | 0.9950 | 925,250 |
| year 2050 | 0.9841 | 0.9950 | 925,250 |
| $S$ = 0.20 | 0.9848 | 0.9963 | 1,110,300 |
| $S$ = 0.40 | 0.9850 | 0.9967 | 1,110,300 |
| $S$ = 0.60 | 0.9851 | 0.9970 | 1,110,300 |
| $S$ = 0.80 | 0.9849 | 0.9971 | 1,110,300 |
| $S$ = 1.00 | 0.9845 | 0.9971 | 1,110,300 |
| $X$ = 0.00 | 1.0000 | 1.0000 | 1,110,300 |
| $X$ = 0.25 | 1.0000 | 1.0000 | 1,110,300 |
| $X$ = 0.50 | 0.9999 | 1.0000 | 1,110,300 |
| $X$ = 0.75 | 0.9999 | 1.0000 | 1,110,300 |
| $X$ = 1.00 | 1.0000 | 1.0000 | 1,110,300 |

- Pearson of $EV_{sub}$ vs $\Delta P$ = 0.9850
- Pearson of $EV_{sub}$ vs $\Delta E$ = 0.9996
- Median peak/mean-kW ratio = 1.926
- Median peak kW/EV = 0.8359; energy kWh/EV = 3793.4
- Log-log slope = 1.001; 99th-percentile |residual| flags 55,515 rows (1.00%)

**Interpretation.** Incremental load scales almost linearly with $EV_{sub}$; peak and energy rank together.

## B. How stable are substation priority rankings across charging scenarios?

**Question.** Do Regular and Smart 25–100% change *which* substations are highest priority, or mainly the magnitude of their peaks?

**Analysis performed.** For 2050 and each $S$, rank Voronoi polygons by summed $\Delta P_{sub}^{X}$ and compare $X$ against Regular.

**Quantitative findings (2050; Voronoi-aggregated).**

| $S$ | $X$ | Spearman $\rho$ vs Regular | Top-20 overlap | Top-100 overlap | Top-decile overlap |
| --- | --- | --- | --- | --- | --- |
| 0.20 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.20 | 0.50 | 1.0000 | 100% | 99% | 99.7% |
| 0.20 | 0.75 | 1.0000 | 100% | 99% | 99.7% |
| 0.20 | 1.00 | 1.0000 | 100% | 99% | 99.8% |
| 0.40 | 0.25 | 1.0000 | 100% | 100% | 100.0% |
| 0.40 | 0.50 | 1.0000 | 100% | 100% | 99.8% |
| 0.40 | 0.75 | 1.0000 | 100% | 100% | 99.8% |
| 0.40 | 1.00 | 1.0000 | 100% | 100% | 99.8% |
| 0.60 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.60 | 0.50 | 1.0000 | 100% | 100% | 99.6% |
| 0.60 | 0.75 | 1.0000 | 100% | 100% | 99.6% |
| 0.60 | 1.00 | 1.0000 | 100% | 99% | 99.8% |
| 0.80 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 0.80 | 0.50 | 1.0000 | 100% | 100% | 99.7% |
| 0.80 | 0.75 | 1.0000 | 100% | 100% | 99.7% |
| 0.80 | 1.00 | 1.0000 | 100% | 100% | 99.8% |
| 1.00 | 0.25 | 1.0000 | 100% | 100% | 99.9% |
| 1.00 | 0.50 | 1.0000 | 100% | 100% | 99.6% |
| 1.00 | 0.75 | 1.0000 | 100% | 100% | 99.6% |
| 1.00 | 1.00 | 1.0000 | 100% | 100% | 99.8% |

Median Spearman vs Regular across $S$ and $X$ = 1.0000. Median top-20 overlap = 100%.

**Interpretation.** Charging strategy changes peak magnitudes but rarely reshuffles top-priority substations.

## C. Why do adoption scenario $S$ and managed participation $X$ appear approximately separable?

**Question.** Do percentage peak changes vs Regular collapse across $S$?

**Analysis performed.** For each $S$ and $X$, compute $100(\Delta P_{sub}^{X}-\Delta P_{sub}^{0})/\Delta P_{sub}^{0}$ at the national aggregate and the median across Voronoi polygons (sign: negative = managed lowers the peak).

**Quantitative findings (2050).**

| $S$ | $X$ | National % vs Regular | Median substation % vs Regular |
| --- | --- | --- | --- |
| 0.20 | 0.00 | 0.00 | 0.00 |
| 0.20 | 0.25 | -17.23 | -17.23 |
| 0.20 | 0.50 | -27.72 | -27.79 |
| 0.20 | 0.75 | -7.17 | -7.28 |
| 0.20 | 1.00 | 16.68 | 16.63 |
| 0.40 | 0.00 | 0.00 | 0.00 |
| 0.40 | 0.25 | -17.24 | -17.23 |
| 0.40 | 0.50 | -27.72 | -27.79 |
| 0.40 | 0.75 | -7.17 | -7.28 |
| 0.40 | 1.00 | 16.69 | 16.63 |
| 0.60 | 0.00 | 0.00 | 0.00 |
| 0.60 | 0.25 | -17.24 | -17.23 |
| 0.60 | 0.50 | -27.72 | -27.79 |
| 0.60 | 0.75 | -7.17 | -7.28 |
| 0.60 | 1.00 | 16.69 | 16.63 |
| 0.80 | 0.00 | 0.00 | 0.00 |
| 0.80 | 0.25 | -17.23 | -17.23 |
| 0.80 | 0.50 | -27.73 | -27.79 |
| 0.80 | 0.75 | -7.18 | -7.28 |
| 0.80 | 1.00 | 16.68 | 16.63 |
| 1.00 | 0.00 | 0.00 | 0.00 |
| 1.00 | 0.25 | -17.23 | -17.23 |
| 1.00 | 0.50 | -27.75 | -27.79 |
| 1.00 | 0.75 | -7.21 | -7.28 |
| 1.00 | 1.00 | 16.63 | 16.63 |

Spread of the national percentage across $S$ at each $X$:
- $X$ = 0.00: min 0.00, max 0.00, range 0.00 percentage points
- $X$ = 0.25: min -17.24, max -17.23, range 0.01 percentage points
- $X$ = 0.50: min -27.75, max -27.72, range 0.03 percentage points
- $X$ = 0.75: min -7.21, max -7.17, range 0.04 percentage points
- $X$ = 1.00: min 16.63, max 16.69, range 0.05 percentage points

**Interpretation.** Percentage peak change vs Regular is nearly $S$-invariant when county charging mix is fixed.
