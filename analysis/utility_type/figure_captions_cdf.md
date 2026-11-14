# Ownership CDF figure captions

Shares are **within each ownership class**. Thresholds and the x-axis are modeled incremental EV peak additions, not ratings or overload.

**Figure B (bars).** Share of substations exceeding 1, 2.5, 5, 10, and 25 MW in 2050 (\(S = 1.00\), \(X = 0\)).

**Figure B CDF.** Empirical CDF \(F(x) = P(\Delta P \le x)\) of annual peak EV load addition by ownership, 2050, \(S = 1.00\), \(X = 0\). Dotted lines are the same five thresholds. The bar heights in Figure B equal \(1 - F\) at those points.

**Figure B CCDF.** Complementary empirical CDF \(P(\Delta P > x)\). This is the continuous form of Figure B.

**CDF by year.** Empirical CDFs at \(S = 1.00\), \(X = 0\) for 2025–2050. Sample sizes: investor-owned \(n = 31{,}232\), cooperative \(n = 2{,}862\), municipal \(n = 829\).

**CDF by adoption scenario.** Empirical CDFs in 2050 at \(X = 0\) for \(S = 0.20, 0.40, 0.60, 0.80, 1.00\).

**CDF by managed-charging fraction.** Empirical CDFs in 2050 at \(S = 1.00\) for \(X = 0, 0.25, 0.50, 0.75, 1.00\).

Linear-scale companions (`*_linear.png`) use a 0–80 MW axis (major ticks every 10 MW) and cumulative-share axes at 0, 0.25, 0.5, 0.75, 1.0 (CCDF: 0–100% every 25%) so the 1–25 MW thresholds remain readable. The upper tail (to ~500 MW) is truncated; use the logarithmic versions for the full range.

**Recommendation.** Use the **2050 CCDF** (or CDF) next to Figure B. The year panels show how the municipal curve stays to the right as load grows. The \(S\) panels show the same ownership ordering at every adoption level. The \(X\) panels are nearly overlapping within each class, consistent with the finding that normalized managed-charging response does not differ by ownership.
