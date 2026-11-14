# Tariff cost of max_delay versus min_delay, by adoption scenario

This extends the published local-delay-cost calculation (`findings/local_delay_cost.md`) from 2050 $S=1.00$ to every reviewed adoption scenario. Tariffs, county EVI-Pro profiles $\ell_c$, $\Delta t$, and the $\Delta C$ definition are unchanged. Only the 2050 county EV weights $EV_{u,c,S}$ are replaced.

$$P_{u,S,t}=\frac{\sum_c EV_{u,c,S}\,\ell_{c,t}}{\sum_c EV_{u,c,S}},\qquad C_{u,s,S}=\sum_t p_{u,t}P_{u,s,S,t}\Delta t,\qquad \Delta C_{u,S}=C_{u,\mathrm{max},S}-C_{u,\mathrm{min},S}.$$

Negative $\Delta C$ means `max_delay` is cheaper. A tariff is time-varying when its summer weekday within-day spread is at least $\$0.01$/kWh. $\pm\$0.01$/EV-weekday is a reporting band, not a behavioral threshold. The comparison is an *ex post* cost of the existing `min_delay` and `max_delay` shapes under published prices. It is not a prediction of enrollment or elasticity.

## S=1.00 reproduction

The $S=1.00$ recomputation matches the published table: **215** utilities, **185** priced, **95** time-varying, median $\Delta C$ **-0.1677** $/EV-weekday.

## Does $S$ change the per-EV shape?

County $\ell_c$ and $p_{u,t}$ do not depend on $S$. $S$ can change $P_{u,S}$ only by changing the county mix inside a utility. The utility-level cost is per EV, so a uniform rescaling of $EV_{u,c,S}$ cancels in $P_{u,S}$. At 2050, $K_{i,S}=\min(1,\alpha_S R_i)$. When the cap does not bind, $K_{i,S}\propto R_i$ and relative tract weights are independent of $\alpha_S$. The cap binds for high-$R_i$ tracts at high $S$, and $\gamma_{i,S}$ is fit with $K_{i,S}$ held fixed, so a multi-county territory can shift weight toward earlier-adopting counties at low $S$. A single-county utility has $P_{u,S}=\ell_c$ for every $S$. Alaska and Hawaii use the national EVI-Pro reference profile, which is also independent of $S$.

No utility enters or leaves the priced set because of a zero EV weight: **208** utilities have a 2050 allocation at every $S$, and **7** never do. Enter/leave counts versus $S=1.00$ are 0 (profile and priced sets are identical across $S$).

Utilities with no modeled 2050 allocation at any $S$:

- CITY OF EUGENE - (OR)
- CITY OF MINNEAPOLIS - (KS)
- COMMUNITY ELECTRIC COOP
- DELAWARE ELECTRIC COOPERATIVE
- EASTERN MAINE ELECTRIC COOP
- FLATHEAD ELECTRIC COOP INC
- PUD NO 1 OF GRAYS HARBOR COUNTY

## Results by $S$ (time-varying utilities)

| $S$ | Priced | Time-varying | Favors max_delay | Neutral | Favors min_delay | Median $\Delta C$ | $\Delta$ median vs $S=1.00$ | Max $|\Delta C-\Delta C_{1.00}|$ | Class changes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.20 | 185 | 95 | 87 (91.6%) | 5 (5.3%) | 3 (3.2%) | -0.1677 | -0.0000 | 0.0009 | 0 |
| 0.40 | 185 | 95 | 87 (91.6%) | 5 (5.3%) | 3 (3.2%) | -0.1677 | -0.0000 | 0.0009 | 0 |
| 0.60 | 185 | 95 | 87 (91.6%) | 5 (5.3%) | 3 (3.2%) | -0.1677 | -0.0000 | 0.0010 | 0 |
| 0.80 | 185 | 95 | 87 (91.6%) | 5 (5.3%) | 3 (3.2%) | -0.1677 | -0.0000 | 0.0009 | 0 |
| 1.00 | 185 | 95 | 87 (91.6%) | 5 (5.3%) | 3 (3.2%) | -0.1677 | +0.0000 | 0.0000 | 0 |

Largest $|\Delta C_u(S)-\Delta C_u(1.00)|$ among time-varying utilities: **0.0010** $/EV-weekday (VERMONT ELECTRIC COOPERATIVE, INC). Median absolute shift: **0.00002**. Incentive-class changes versus $S=1.00$: **0**.

Among the 185 priced utilities, **13** are single-county and **4** use the AK/HI reference profile; those rows have $\Delta C$ identical at every $S$. The remaining multi-county territories do reweight, but neighboring county $\ell_c$ are similar enough that the price inner product barely moves.

Median L1 shift of the unmanaged utility weekday profile versus $S=1.00$ (sum of absolute kW/EV differences over 96 steps): **0.0042**.

Changing $S$ does **not** change the reported incentive counts or the median $\Delta C$ at the $\$0.01$ reporting precision used in §3.3. County-mix shifts exist, but they are too small, or the counties inside a utility are too similar in $\ell_c$, to move $\Delta C$ across the reporting band. The $S=1.00$ paragraph is therefore the result for every reviewed adoption scenario.

No comparison figure is retained. A box plot of $\Delta C$ by $S$ would repeat the published $S=1.00$ histogram (and would not add information beyond article Figure 22, which is a deferral map, not a tariff-cost distribution).

Tables: `tables/tariff_cost_by_adoption_scenario.csv`, `tables/tariff_cost_scenario_summary.csv`.

## Manuscript paragraph for §3.3

The consumer cost comparison is an *ex post* evaluation of the existing `min_delay` and `max_delay` weekday shapes under each utility's published summer weekday energy price. It does not assume price elasticity or program enrollment. Of 215 modeled utilities, 185 have both a dollar summer schedule and a 2050 EV-weighted profile, and 95 of those schedules are time-varying (within-day spread of at least \$0.01/kWh). Repeating the calculation at every 2050 adoption scenario $S\in\{0.20,0.40,0.60,0.80,1.00\}$ leaves that sample, and the incentive counts, unchanged: 87 utilities favor maximum delay, 5 lie inside the $\pm\$0.01$/EV-weekday reporting band, and 3 favor minimum delay. The time-varying median remains $-0.168$/EV-weekday. $S$ rescales county EV totals and can reweight multi-county territories, but it does not change county EVI-Pro profiles or tariffs. The largest utility-level $|\Delta C(S)-\Delta C(1.00)|$ is $0.001$/EV-weekday, so the $S=1.00$ result is the result for every reviewed $S$.

