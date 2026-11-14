# Level 3A — tariff alignment and existing X scenarios

The summer peak window (12:00–20:00 local time) is defined in `config/methodology.yaml` from the grid analysis. It is not taken from any tariff.

For each utility with a plotted hourly price vector, the normalized signal $p$ is the within-utility relative price (0 = that day's minimum, 1 = that day's maximum). Alignment is

$$A_u = \overline{p}_{u,12:00-20:00} - \overline{p}_{u,\mathrm{outside}}.$$

Hours 12 through 19 are inside the window; the other sixteen hours are outside. $A_u > 0$ means the tariff is more expensive in the same hours the grid analysis treats as consequential. $A_u \ge 0.25$ is reported as **strongly positive** (a material gap on the 0–1 scale). That cutoff is not a participation rate.

## What $A_u$ is for

A positive $A_u$ is evidence that a charging-time price signal exists and points the same direction as delayed charging. It does **not** set $X$.

$X \in \{0, 0.25, 0.50, 0.75, 1.00\}$ remains the share of customers whose residential and workplace charging follows EVI-Pro `max_delay` rather than `min_delay`. The pipeline still uses

$$\mathrm{load}(X) = (1-X)\,\mathrm{min\_delay} + X\,\mathrm{max\_delay}.$$

Chain used here:

1. Published utility tariff (Level 2 hourly profile).
2. Peak-period alignment $A_u$.
3. Evidence that a charging-time signal exists when $A_u$ is positive.
4. $X$ as a sensitivity on how many customers respond.
5. Existing national peak-window results at $S = 1.00$ (already computed; not refit from $A_u$).

## Alignment results

- Utilities: **215**
- With an hourly profile: **202**
- With a within-day signal: **101**
- Median $A_u$ among the signal set: **0.5625**
- Share of the signal set with $A_u > 0$: **0.9703**
- Share of the signal set with $A_u \ge 0.25$: **0.9208**
- Share of 2050 $S=1.00$ allocation polygons on a utility with $A_u > 0$: **0.6868** (37,130 polygons in the allocation; the peak-window profile set is 37,010)
- Share of those polygons on a utility with $A_u \ge 0.25$: **0.6373**

Class counts: no_within_day_signal=101, strongly_positive=93, no_hourly_profile=13, positive=5, non_positive=3.

## Existing X results (unchanged)

National non-coincident sums in 2050 at $S = 1.00$, from `analysis/tables/peak_window_national_response_S100.parquet`.

| X | Annual peak vs X=0 | Peak-window vs X=0 |
| ---: | ---: | ---: |
| 0.00 | +0.0% | +0.0% |
| 0.25 | -17.2% | -17.2% |
| 0.50 | -27.8% | -33.1% |
| 0.75 | -7.2% | -30.4% |
| 1.00 | +16.6% | -27.7% |

Peak-window load falls as more customers move from `min_delay` to `max_delay`. The annual EV peak falls through $X = 0.50$ and then rebounds at $X = 1.00$ because delayed charging creates a morning coincidence peak. That rebound is why $X$ stays a sensitivity rather than a tariff-optimal setpoint.

