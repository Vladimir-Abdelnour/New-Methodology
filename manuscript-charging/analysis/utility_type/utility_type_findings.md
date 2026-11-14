# Utility-type comparison findings

Quantitative comparison from national Voronoi substation outputs (`substation_metrics.parquet`) with ownership from EIA Form 861 Frame (2024 data year; 2023 Frame fallback for IDs absent in 2024), joined to Appendix B utilities via `eia_id` (= `SERVICE`). No new adoption or charging simulations.

## Coverage and classification

- Appendix B utilities in the crosswalk: **215** unique EIA IDs (no duplicate identifiers).
- Modeled in the Voronoi network: **208** utilities; **37,130** substations (national total 37,130).
- Appendix B utilities with **zero** modeled substations: **7**.
- EIA name mismatches (ID matched, normalized name differs): **2** (AES Indiana / Indianapolis Power & Light; CORE Electric Cooperative / Intermountain Rural).
- Other EIA ownership (federal, state, political subdivision): **15** utilities, retained separately.
- Unmatched to EIA Frame 2024/2023: **2** utilities (**209** substations).

## Representation (modeled network)

- Investor-owned: **102** utilities, **31,232** substations (84.1% of 37,130).
- Cooperative: **65** utilities, **2,862** substations (7.7%).
- Municipal: **25** utilities, **829** substations (2.2%).

## Peak additions at \(S = 1.00\), \(X = 0\)

- **2030 median / P90 / P99 [MW]:** IOU 0.17 / 1.44 / 6.27; cooperative 0.12 / 0.81 / 3.63; municipal 0.96 / 5.09 / 21.49.
- **2040 median / P90 / P99 [MW]:** IOU 2.07 / 11.70 / 33.17; cooperative 1.60 / 6.64 / 16.12; municipal 8.34 / 29.02 / 76.73.
- **2050 median / P90 / P99 [MW]:** IOU 3.09 / 18.18 / 52.85; cooperative 2.35 / 10.14 / 24.20; municipal 13.11 / 47.49 / 132.35.
- **2050 share exceeding 1 / 2.5 / 5 / 10 / 25 MW [% of class]:** IOU 75.5 / 55.5 / 37.3 / 20.4 / 5.9; cooperative 74.1 / 47.7 / 26.0 / 10.2 / 1.0; municipal 95.5 / 85.6 / 75.2 / 59.2 / 28.2.

## Energy throughput and EV allocation (2050, \(S = 1.00\), \(X = 0\))

- **Aggregate GWh/year:** IOU 924,546; cooperative 50,155; municipal 77,081.
- **Median / P90 GWh/year per substation:** investor-owned 13.0; cooperative 9.9; municipal 55.3 (median); investor-owned 76.3; cooperative 42.8; municipal 198.4 (P90).
- **Median EVs per substation:** investor-owned 3,434; cooperative 2,678; municipal 14,427.
- **Median peak kW per EV:** investor-owned 0.898; cooperative 0.898; municipal 0.892 (essentially identical; peak differences track EV counts, not a different per-vehicle load).

## Managed charging

- Median peak change vs \(X = 0\) at \(X = 0.50\) (2050): investor-owned -27.8%; cooperative -27.8%; municipal -27.5%.
- Median rebound at \(X = 1.00\) (2050): investor-owned +16.6%; cooperative +16.7%; municipal +16.8%.
- Normalized response is **not** materially different across ownership types (max spread in median percent change at any \(X\): **0.39** percentage points). Figure C omitted.
- Share of unmanaged 5 MW crossers delayed ≥5 years at \(X = 0.50\): cooperative 74.5%; investor-owned 60.3%; municipal 44.0%.

## Answers to the Section 3.4 questions

**1. Which category has larger absolute peak additions, and does that reflect substation size or EV allocation?** Municipal substations have the largest additions (2050 median 13.1 MW vs 3.1 MW IOU and 2.4 MW cooperative). Median peak kW per EV is ~0.89–0.90 in all three classes. Median EVs per municipal substation are about 4.2× the IOU median and 5.4× the cooperative median. The peak gap therefore tracks the model's EV allocation to denser municipal territories, not a different charging intensity.

**2. Which category has the largest share crossing incremental peak-addition thresholds?** Municipal, at every threshold. In 2050, 75.2% of municipal substations exceed 5 MW and 28.2% exceed 25 MW, versus 37.3% and 5.9% (IOU) and 26.0% and 1.0% (cooperative). Denominator: substations in that ownership class.

**3. Do managed-charging benefits differ by ownership?** No. Median percent peak change versus \(X = 0\) differs by less than 0.4 percentage points at every \(X\). The \(X = 1.00\) rebound is +16.6% to +16.8% in all three classes. Absolute MW reductions are larger where unmanaged peaks are larger, but the normalized profile response is the same library mix.

**4. Are there meaningful energy-throughput differences?** Per substation, yes: municipal median 55.3 GWh/year versus 13.0 (IOU) and 9.9 (cooperative) in 2050. Nationally, IOUs still dominate aggregate energy because they serve 84.1% of modeled substations (924,546 GWh/year).

**5. What is useful for planning, and what should not be generalized?** Useful: municipal territories in this sample concentrate more EVs per Voronoi polygon, so a larger *share* of their substations sit above descriptive MW addition thresholds; IOUs still contain most high-MW substations in count terms. Not to generalize: ownership is not a causal driver; ratings and base load are unavailable, so threshold exceedance is not overload; municipal \(n = 829\) and cooperative \(n = 2,862\) are much smaller than the IOU sample; 2,207 substations are `other` or `unmatched` and are excluded from Figures A–B.

## Figure recommendation

- **Include Figure A** (peak distributions by year) and **Figure B** (2050 threshold exceedance).
- **Omit Figure C.** The three ownership classes share the same normalized \(X\) response.

## Exclusions and denominators

- Threshold shares use substations **in each ownership class**, not the full 37,130, unless a national share is stated.
- Incremental MW thresholds describe modeled EV peak **additions**, not rated loading or overload.
- Seven Appendix B utilities have `n_substations = 0` in the current national run.
- `other` and `unmatched` are retained in the crosswalk and metrics but excluded from Figures A–B.
