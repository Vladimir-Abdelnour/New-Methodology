# Peak-period deferral findings

Deferral is the reduction of incremental EV load **during independently defined summer peak-demand hours (12:00–20:00 local time)**, not the change in the unconstrained annual EV peak. Delayed charging ($X = 1.00$) can raise the annual EV maximum (morning rebound) while still emptying the afternoon/evening system-peak window.

- Unique Voronoi polygons with a peak-window profile: **37,010**
- Adoption scenario: $S = 1.00$
- Delayed-charging case for Eq. 29: $X = 1.00$ versus $X = 0$

## National non-coincident sums (2050)

| $X$ | Annual peak vs $X=0$ | Peak-window vs $X=0$ |
| --- | ---: | ---: |
| 0.00 | +0.0% | +0.0% |
| 0.25 | -17.2% | -17.2% |
| 0.50 | -27.8% | -33.1% |
| 0.75 | -7.2% | -30.4% |
| 1.00 | +16.6% | -27.7% |

## Polygon-level Eq. 29 (2050, $X=1.00$ vs unmanaged)

- Median peak-window MW reduced: **0.853 MW**
- p90 peak-window MW reduced: **5.012 MW**
- Median peak-window percent change: **-27.7%** (negative = lower load in 12:00–8:00 p.m.)
- Median annual-peak percent change: **16.6%** (positive = morning rebound)
- Share with lower peak-window load at $X=1.00$: **100.0%**
- Share with lower annual peak at $X=1.00$: **0.0%**

## How to use this in the manuscript

- Keep Figures 23–25 for the **annual EV peak** distribution (the rebound story).
- Use Figure 29 for Nate's Eq. 29 comment: delayed charging does not cut the all-day EV maximum, but it does cut load in the defined peak-demand hours.
- Use Figures 30–31 for peak-window CDFs and the Eq. 29 map ($X=0$ minus $X=1.00$).
- Do not report pipeline `substation_deferral.parquet` (annual peak $X=0$ minus $X=1$) as peak-period deferral.
