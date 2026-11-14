# Journal revision: distributions, maps, deferral, and energy

All statistics use the current metrics table. One substation is one Voronoi polygon (state slices summed). The high-adoption scenario is \(S = 1.00\) unless a result is stated for every adoption scenario. Managed-charging fraction is \(X\), with \(X = 0\) the unmanaged baseline. Every slice has the same 37,130 substations, including 2045, and the same 120 substations with zero addition. No threshold filter was applied before the distributions.

Annual energy is the stored `annual_kwh`. The model does not keep a separate 35,040-row year file. It stores a weekday profile and a weekend profile and expands them with 261 weekdays and 104 weekend days. Each day has 96 intervals of 0.25 h, so \(365 \times 96 = 35{,}040\) intervals, and \(261 \times 24 + 104 \times 24 = 8{,}760\) hours. `annual_kwh` is that sum.

---

## Distribution of annual peak EV load addition

Figures: `data/outputs/figures/images/figure_23_peak_mw_violins.png` (retained) and `figure_23_peak_mw_violins_linear.png` (tested and not retained). Panel CDFs: `figure_32_peak_mw_cdf_panels.png` (logarithmic \(x\); linear companion `figure_32_peak_mw_cdf_panels_linear.png`).

The linear axis is not usable. Maxima reach hundreds of MW while the 2025 median is 0.029 MW, so the body of every violin sits on the axis. The retained figures use a logarithmic MW axis. The 120 zero-addition substations stay in every count, quantile, and CDF. A logarithmic axis cannot draw a point mass at zero, so those 120 polygons are omitted from the violin density only.

Table: `analysis/tables/peak_distribution_summary_S100.csv`.

Unmanaged (\(X = 0\)) quantiles, MW:

| Year | Median | P90 | P99 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| 2025 | 0.029 | 0.37 | 2.59 | 27.2 |
| 2030 | 0.170 | 1.46 | 6.47 | 73.4 |
| 2035 | 0.812 | 5.07 | 16.2 | 169 |
| 2040 | 2.05 | 11.6 | 33.5 | 305 |
| 2045 | 2.79 | 16.1 | 46.4 | 434 |
| 2050 | 3.07 | 18.1 | 53.7 | 526 |

2050 medians by \(X\): 3.07, 2.55, 2.21, 2.84, and 3.57 MW at \(X = 0\), 0.25, 0.50, 0.75, and 1.00. The 2050 maxima are 526, 435, 382, 491, and 617 MW.

### Findings

1. The whole distribution shifts up through 2040 and then slows. The unmanaged median rises by a factor of about 5.9 from 2025 to 2030 and 4.8 from 2030 to 2035, then 2.5 from 2035 to 2040, 1.4 from 2040 to 2045, and 1.1 from 2045 to 2050. 2045 is on the slower segment, between the 2040 and 2050 medians.
2. Absolute spread widens even though the violins keep a similar shape on a log axis. The gap between the median and the 99th percentile grows from 2.6 MW in 2025 to 51 MW in 2050. The ratio of those two quantiles falls, from about 90 to about 17, so the bulk catches up relative to the far tail while the megawatt gap keeps growing.
3. Managed charging shifts the distribution without changing its shape. In 2050 the median percent change versus \(X = 0\) is −17.2% at \(X = 0.25\), −27.8% at \(X = 0.50\), −7.3% at \(X = 0.75\), and +16.6% at \(X = 1.00\). The 25th and 95th percentiles of that percent change sit within about one percentage point of the median, so nearly every positive substation moves by the same fraction.
4. The response is not monotone in \(X\). \(X = 0.50\) is the lowest distribution in every year. \(X = 1.00\) is above the unmanaged distribution: in 2050 every positive substation has a higher peak at \(X = 1.00\) than at \(X = 0\).
5. The upper tail follows the same ordering. The 2050 99th percentile is 53.7 MW unmanaged, 38.9 MW at \(X = 0.50\), and 62.7 MW at \(X = 1.00\).

### Caption, six-panel violins

Distribution of annual peak EV load addition across 37,130 modeled substations under the high-adoption scenario (\(S = 1.00\)). Each panel is one forecast year. Violins are managed-charging fractions \(X = 0\), 0.25, 0.50, 0.75, and 1.00. The vertical axis is logarithmic in MW. The bar is the interquartile range, the horizontal line is the median, and the point is the maximum. No observations were removed as outliers. Substations with zero addition (\(n = 120\) in every panel) remain in the sample; a logarithmic axis cannot show that point mass.

### Caption, six-panel CDFs

Empirical cumulative distribution of annual peak EV load addition for the same substations, years, and managed-charging fractions. The horizontal axis is logarithmic in MW and is shared across panels. The vertical axis is the share of substations at or below the indicated addition.

---

## Unmanaged geographic evolution

Figure: `data/outputs/figures/images/figure_07_regular_peak_maps.png` (PNG at 300 dpi, plus PDF and SVG). The figure is 7.2 inches wide, a single journal page width.

The previous color scale was a ratio-sensitive logistic stretch of log MW, centered near 0.85 MW. Almost all of its color range lay between about 0.5 and 2 MW, so an addition of 2 MW and an addition of 500 MW were the same dark red. That scale cannot show growth after the early 2030s. The revised map uses one logarithmic MW scale on every panel, from 0.01 MW to the unmanaged maximum (526 MW). Polygons below 0.01 MW, including the 120 zeros, are gray. Years are panel titles. The scenario is labeled once: unmanaged charging, \(X = 0\).

### Caption

Annual peak EV load addition (MW) at modeled substations under the high-adoption scenario (\(S = 1.00\)) and unmanaged charging (\(X = 0\)), 2025–2050. All panels share one logarithmic color scale. Gray polygons are below 0.01 MW. Alaska and Hawaii are inset. The quantity is incremental EV load, not an overload relative to substation capacity.

---

## Empirical CDF and exceedance at \(X = 0\)

Figures: `figure_24_peak_mw_cdf_by_year.png` and `figure_33_peak_mw_ccdf_by_year.png`. Linear-axis companions were drawn and not retained; on a shared linear axis the early years compress against the origin and the upper tail is a thin spike. Both retained figures include 2045. The exceedance figure is the complementary distribution, \(P(\text{peak addition} > x)\), and is not labeled as a CDF.

Table: `analysis/tables/peak_year_x0_quantile_thresholds_S100.csv`. Shares use all 37,130 substations as the denominator.

Share of substations exceeding the stated addition, unmanaged charging:

| Year | > 1 MW | > 2.5 MW | > 5 MW | > 10 MW | > 25 MW |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | 3.6% | 1.1% | 0.3% | 0.04% | 0.003% |
| 2030 | 15.1% | 4.8% | 1.6% | 0.4% | 0.03% |
| 2035 | 44.7% | 22.4% | 10.1% | 3.1% | 0.3% |
| 2040 | 67.7% | 44.9% | 26.7% | 12.4% | 2.3% |
| 2045 | 73.9% | 52.8% | 34.6% | 18.2% | 4.7% |
| 2050 | 75.7% | 55.3% | 37.2% | 20.4% | 5.9% |

### Findings

1. The CDF shifts right in every successive year, including 2045, and the steps get smaller after 2040.
2. The largest acceleration of the median is 2025–2035 (0.029 MW to 0.81 MW). The largest jump in the share above 1 MW is 2030–2035 (+30 percentage points), followed by 2035–2040 (+23 points). From 2040 to 2050 that share rises only from 67.7% to 75.7%.
3. The upper tail keeps moving after the median slows. The share above 10 MW rises from 3.1% in 2035 to 12.4% in 2040, 18.2% in 2045, and 20.4% in 2050. The share above 25 MW is still under 6% in 2050, while the single largest substation reaches 526 MW.
4. 2030–2040 is the period when the unmanaged distribution changes from a small-addition regime (median 0.17 MW, 15% of substations above 1 MW) to a widespread one (median 2.05 MW, 68% above 1 MW). 2025–2030 is a large multiplicative change from a low base. 2040–2050 is a continued but slower shift, and 2045 falls inside that slower interval.

### Caption

Empirical cumulative distribution of annual peak EV load addition under unmanaged charging (\(X = 0\)) and the high-adoption scenario (\(S = 1.00\)), for 37,130 substations in each year 2025–2050. The horizontal axis is logarithmic in MW. The companion exceedance figure shows the share of substations whose addition exceeds the indicated value, \(P(\text{peak} > x)\).

---

## Threshold delay for every managed-charging fraction

Figures: `figure_34_deferral_delay_all_x.png` (continuous threshold) and `figure_35_deferral_delay_heatmap.png` (1, 2.5, 5, 10, and 25 MW).

Tables: `analysis/tables/deferral_all_x_summary_S100.csv`, `deferral_all_x_continuous_S100.csv`, `deferral_all_x_crossings_S100.csv`, and `deferral_peak_response_vs_x0_S100.csv`.

A crossing is the first modeled year in which the substation’s peak addition is at least the threshold. Substations that never cross under either \(X = 0\) or the managed case are not delays. If the substation crosses under \(X = 0\) but not under managed charging by 2050, the delay is right-censored. It counts toward a delay of at least 5 years only when 2050 minus the unmanaged crossing year is at least 5. A 2050-only unmanaged crossing that never appears in the managed case is censored and is not called a 5-year delay. No imputed “30-year” delay is used. The median delay is computed only for substations that cross under both cases. Shares below use all 37,130 substations as the denominator. \(X = 0\) is the reference and is not drawn as a zero line.

Share delayed by at least 5 years:

| \(X\) | 1 MW | 2.5 MW | 5 MW | 10 MW | 25 MW |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.25 | 16.3% | 15.2% | 12.3% | 7.7% | 2.6% |
| 0.50 | 27.8% | 25.1% | 20.0% | 12.4% | 3.9% |
| 0.75 | 6.8% | 6.2% | 4.9% | 3.2% | 1.1% |
| 1.00 | 0% | 0% | 0% | 0% | 0% |

### Findings

1. Deferral is largest at \(X = 0.50\), smaller at \(X = 0.25\), smaller again at \(X = 0.75\), and absent at \(X = 1.00\). More managed charging does not produce more deferral.
2. At a 1 MW threshold, \(X = 0.50\) delays the first crossing by at least 5 years for 27.8% of all substations. That share is 20.0% at 5 MW and 12.4% at 10 MW. The continuous curve peaks near 1–2 MW and then declines, because fewer substations ever reach the higher thresholds.
3. Among substations that do cross under both \(X = 0\) and \(X = 0.50\), the median delay is 0 years at 1, 2.5, and 5 MW and 5 years at 10 and 25 MW. The ≥5-year share is a minority of common crossers plus substations that reach the threshold under unmanaged charging and still have not reached it by 2050 under \(X = 0.50\).
4. At \(X = 0.50\) and 1 MW, 6.5% of substations cross by 2050 under unmanaged charging and never cross under \(X = 0.50\). That avoided share is 2.7% at 25 MW.
5. \(X = 1.00\) delays no substations at these thresholds. In 2050 it raises the peak at every positive substation, by a median of 16.6%. Fully managed charging is not a deferral case in this model.
6. The 2050 percent change versus \(X = 0\) is nearly uniform across substations (the interquartile range is a fraction of a percentage point). Results that show only \(X = 0.50\) describe the strongest peak reduction, not the managed-charging response in general.

---

## Annual EV energy throughput

Dataset: `analysis/tables/substation_energy_metrics.parquet` (substation × year × adoption scenario × \(X\)). Summary: `analysis/tables/energy_throughput_summary.csv`. Substation energy differences versus \(X = 0\): `analysis/tables/energy_vs_x0_substation_pct.csv`. Peak–energy correlations: `analysis/tables/energy_peak_correlations_S100.csv`.

Figures: `figure_37_energy_distribution.png`, `figure_38_peak_vs_energy.png`, `figure_39_load_factor_vs_x.png`, and `figure_40_energy_throughput_map.png`.

### How much additional annual energy flows through the substations?

Under the high-adoption scenario and unmanaged charging, aggregate annual EV energy across the 37,130 substations grows from 27.9 TWh in 2025 to 93.5 TWh in 2030, 312 TWh in 2035, 712 TWh in 2040, 981 TWh in 2045, and 1,105 TWh in 2050. That is a 39.7-fold increase from 2025 to 2050.

The largest multiplicative steps are the early ones: ×3.35 from 2025 to 2030 and ×3.33 from 2030 to 2035. The largest absolute addition is from 2035 to 2040, +400 TWh. Growth then slows to ×1.38 from 2040 to 2045 (+269 TWh) and ×1.13 from 2045 to 2050 (+124 TWh). The same pattern appears at the median substation: 0.12 GWh/year in 2025, 0.72 in 2030, 3.42 in 2035, 8.66 in 2040, 11.8 in 2045, and 13.0 in 2050. The 90th percentile moves from 1.58 GWh/year to 76.0 GWh/year, and the maximum from 114 GWh/year to 2,212 GWh/year.

Adoption scenario \(S\) barely separates the national total in 2025 (18.1 TWh at \(S = 0.20\) and 27.9 TWh at \(S = 1.00\)) and separates it sharply by 2050 (205 TWh, 428 TWh, 654 TWh, 881 TWh, and 1,105 TWh at \(S = 0.20\), 0.40, 0.60, 0.80, and 1.00). The substation count does not change with \(S\), year, or \(X\).

### How heterogeneous is energy throughput?

The distribution is wide in every year. In 2050 under \(S = 1.00\) and \(X = 0\), the median substation carries 13.0 GWh/year, the 90th percentile 76 GWh/year, the 99th percentile 225 GWh/year, and the maximum 2,212 GWh/year. The same 120 substations that have zero peak addition have zero annual energy. On a logarithmic axis the distribution shifts upward and keeps a long upper tail, in parallel with the peak-addition violins. Figure 40 maps 2050 energy under unmanaged charging. High values concentrate in the same populous regions that dominate the peak map. Annual energy is an energy-delivery quantity. It is not evidence that a substation is overloaded. This study does not include transformer ratings or existing headroom.

### Does managed charging change annual energy?

It does not, at any planning-relevant precision. National energy at \(X = 1.00\) is 0.049% to 0.052% higher than at \(X = 0\), depending on year, and the difference scales linearly with \(X\). The largest substation-level percent difference in the high-adoption scenario is 0.092%. The largest absolute difference is about 1.23 GWh/year on a substation whose unmanaged throughput is thousands of GWh/year. Load factor never exceeds 1 and is never negative, which is the expected range when the annual peak is the maximum 15-minute load and energy is the integral of that same profile.

The small positive difference is not a rounding residual that flips sign. It is a slight difference between the unmanaged and managed per-vehicle daily energy, propagated by the convex combination that defines intermediate \(X\). Beside peak changes of −28% to +17%, it is negligible. Managed charging rearranges when energy is taken, not how much annual energy is taken.

### How strongly are energy and peak related?

For every year and every \(X\) in the high-adoption scenario, Pearson’s \(r\) between substation energy and substation peak is at least 0.9999, and Spearman’s rank correlation is at least 0.9999, on the 37,010 substations with positive peak and positive energy. The hexbin for 2030 and 2050 is a narrow band on logarithmic axes. Substations that carry the most annual energy are the substations with the highest peaks. Rankings by MWh and by MW identify the same substations. That is a consequence of a load factor that barely varies across substations within a given \(X\), not evidence that peak and energy are the same planning problem.

### Does managed charging change load factor?

Yes. EV load factor is annual energy (MWh) divided by 8,760 hours times annual peak (MW). Under \(S = 1.00\) the median is 0.482 at \(X = 0\), 0.582 at \(X = 0.25\), 0.666 at \(X = 0.50\), 0.519 at \(X = 0.75\), and 0.413 at \(X = 1.00\). The six forecast years overlie; the median does not move with year at the third decimal place. The interquartile range at \(X = 0\) is only 0.478 to 0.485, so within a charging fraction the substations are similarly peaky. Across charging fractions they are not. \(X = 0.50\) is the least peaky case. \(X = 1.00\) is peakier than unmanaged charging, which matches its higher MW peaks and essentially unchanged annual energy.

### Planning implications of MW versus MWh

Peak addition is the capacity quantity. It sets the thermal and equipment question, and it is the quantity managed charging actually moves. Annual energy is the delivery quantity. It grows into the hundreds of TWh and then past 1,000 TWh in the high-adoption case, and it is almost invariant to \(X\). A program that changes \(X\) can lower or raise the megawatt peak — lowering it most at \(X = 0.50\), raising it at \(X = 1.00\) — while leaving the annual energy requirement in place. Conversely, two substations with the same annual energy will, in this model, have nearly the same peak at a given \(X\), because load factor is so uniform. Prioritizing substations by energy throughput and by peak addition produces the same list. Interpreting either list as an overload list would require ratings and headroom that are not in the study.

### Strongest numerical findings for Discussion and Conclusion

1. High-adoption unmanaged energy grows from 27.9 TWh in 2025 to 1,105 TWh in 2050. The fast multiplicative growth is 2025–2035; the largest single-step addition is +400 TWh from 2035 to 2040.
2. By 2050 the median substation carries 13 GWh/year and the 99th percentile carries 225 GWh/year. The geographic pattern follows population and adoption, not a claim of overload.
3. Moving from \(X = 0\) to \(X = 1.00\) changes national annual energy by about +0.05%. It changes the 2050 median peak by +16.6%.
4. Median EV load factor peaks at 0.666 when \(X = 0.50\) and falls to 0.413 when \(X = 1.00\), in every modeled year.
5. Substation peak and substation energy have rank correlation above 0.9999 at every \(X\). Managed charging changes peakiness, not which substations are large.
6. In 2050, \(S = 0.20\) delivers 205 TWh and \(S = 1.00\) delivers 1,105 TWh through the same 37,130 substations. Adoption scenario, not charging fraction, is what sets annual energy.
