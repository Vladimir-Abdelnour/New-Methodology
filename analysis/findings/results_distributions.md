# Results-revision distribution findings

Locked to the current pipeline run. One substation is one Voronoi polygon. Planning deferral is $X = 0$ (unmanaged) versus $X = 0.50$, not versus $X = 1.00$.

- Unique Voronoi polygons (modeled substations): **37,130**
- Census tracts in the latest run: **85,395**
- Adoption scenario: $S = 1.00$
- Forecast years: 2025, 2030, 2035, 2040, 2045, 2050

## Peak-MW distribution (unmanaged, $X = 0$)

| Year | Median (MW) | p90 (MW) | p99 (MW) |
| --- | ---: | ---: | ---: |
| 2025 | 0.029 | 0.374 | 2.593 |
| 2030 | 0.170 | 1.460 | 6.465 |
| 2035 | 0.812 | 5.067 | 16.20 |
| 2040 | 2.055 | 11.61 | 33.53 |
| 2045 | 2.787 | 16.06 | 46.37 |
| 2050 | 3.072 | 18.07 | 53.74 |

## Peak-MW distribution ($X = 0.50$)

| Year | Median (MW) | p90 (MW) | p99 (MW) |
| --- | ---: | ---: | ---: |
| 2025 | 0.021 | 0.270 | 1.878 |
| 2030 | 0.123 | 1.057 | 4.688 |
| 2035 | 0.585 | 3.659 | 11.74 |
| 2040 | 1.480 | 8.392 | 24.27 |
| 2045 | 2.008 | 11.60 | 33.54 |
| 2050 | 2.213 | 13.06 | 38.93 |

## Deferral at $X = 0.50$ versus unmanaged (2050, $S = 1.00$)

- Median MW reduced: **0.860 MW**
- p90 MW reduced: **5.012 MW**
- Median percent change vs unmanaged: **-27.8%** (negative = lower peak)
- Share with a strictly lower peak at $X = 0.50$: **99.7%**

## Threshold delay at $X = 0.50$ (among unmanaged crossers through 2050)

| Threshold | Unmanaged crossers | Delayed ≥ 5 years | Avoided through 2050 | Median delay (common crossers) |
| --- | ---: | ---: | ---: | ---: |
| 1 MW | 28,099 (75.7%) | 39.0% | 8.6% | 0 years |
| 2.5 MW | 20,545 (55.3%) | 49.9% | 15.4% | 0 years |
| 5 MW | 13,800 (37.2%) | 60.8% | 22.0% | 0 years |
| 10 MW | 7,577 (20.4%) | 71.4% | 30.3% | 5 years |

## 2050 CDF at selected MW (share of substations with peak ≤ value)

| $X$ | ≤ 1 MW | ≤ 5 MW | ≤ 10 MW | ≤ 25 MW |
| --- | ---: | ---: | ---: | ---: |
| 0.00 | 24.8% | 63.5% | 80.2% | 94.4% |
| 0.25 | 28.5% | 68.2% | 83.9% | 96.0% |
| 0.50 | 31.3% | 71.6% | 86.2% | 97.0% |
| 0.75 | 26.3% | 65.5% | 81.7% | 95.1% |
| 1.00 | 22.1% | 59.5% | 76.8% | 92.6% |

## How to read these against the Word draft

- Use Figure 23 (violins) for distribution shape and Figure 24 for the unmanaged year-family exceedance CDF.
- Replace the discrete 1 / 5 / 10 MW threshold-share chart with Figure 24; it preserves the share-exceeding interpretation continuously over MW.
- Report deferral from Figures 26 and 28 ($X = 0.50$), not from Eq. 29 versus $X = 1.00$.
- Use Figure 25 and Figure 10C together for all five managed fractions; do not restrict Results to unmanaged versus $X = 0.50$.
- Figure 27 is the single normalized kW/EV profile panel; drop the duplicate California-substation Results figure.
