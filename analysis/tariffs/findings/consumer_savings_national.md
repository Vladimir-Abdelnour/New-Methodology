# Nationwide consumer savings from managed EV charging

Per-EV costs are the existing summer weekday inner product $C_{u,\min}-C_{u,\max}=-\Delta C_{u}$ on each utility's published USURDB schedule and its own 2050 weekday charging profiles (`findings/local_delay_cost.md`). Utility EV counts come from the national substation allocation (`analysis/tables/substation_energy_metrics.parquet`). Missing tariffs are omitted, not priced at zero. Three utilities whose tariffs make `max_delay` more expensive enter the sum as negative savings.

$$\mathrm{modeled}(\chi)=\chi\sum_{u\in\mathcal{P}} N_{u,y,S}\,(C_{u,\min}-C_{u,\max}).$$

Nationwide totals apply the EV-weighted mean among the 185 priced utilities to the remaining modeled fleet. That step is an extrapolation, not a tariff for every U.S. utility. Totals are **one summer weekday**. Winter and weekend prices are not used.

## 2050, $S=1.00$ (million USD per summer weekday)

| Managed fraction | Modeled, 185 utilities | Nationwide |
|---:|---:|---:|
| 0% | 0.00 | 0.00 |
| 25% | 21.22 | 22.31 |
| 50% | 42.43 | 44.63 |
| 75% | 63.65 | 66.94 |
| 100% | 84.86 | 89.25 |

- Priced EVs: **278.7 M** of **293.1 M** national (95.1%)
- EV-weighted mean: **$0.304 / EV-weekday**
- Utilities pricing against `max_delay`: Versant Power, Middle Tennessee EMC, Oklahoma Electric Cooperative (−$71,899 on the $\chi=1$ weekday total)

## Other years and adoption scenarios ($\chi=1$, nationwide, $M per summer weekday)

| Year | $S=20\%$ | $S=40\%$ | $S=60\%$ | $S=80\%$ | $S=100\%$ |
|---:|---:|---:|---:|---:|---:|
| 2030 | 4.09 | 6.42 | 8.21 | 9.48 | 9.97 |
| 2040 | 11.09 | 23.13 | 35.56 | 47.10 | 54.80 |
| 2050 | 17.86 | 38.09 | 58.72 | 77.46 | 89.25 |

Totals scale mainly with the EV population. The EV-weighted mean per vehicle shifts only slightly with $S$ because county mix inside a utility changes; incentive classes do not. See `tables/consumer_savings_by_scenario.csv`.

## Paragraph for §3.3

Under the $S=1.00$ adoption scenario in 2050, an *ex post* comparison of each utility's published summer weekday energy price on its unmanaged (`min_delay`) and managed (`max_delay`) weekday profiles implies an EV-weighted mean saving of $0.304 per EV-weekday among the 185 utilities with a dollar schedule. Those utilities account for 278.7 million of 293.1 million modeled U.S. EVs (95.1%). At full managed-charging participation ($\chi=1$), the priced fleet saves $84.9 million on a representative summer weekday; applying that priced-utility mean to the remaining 4.9% of the modeled fleet is an assumption, not a tariff for every U.S. utility, and raises the nationwide total to $89.3 million per summer weekday. Three utilities (Versant Power, Middle Tennessee EMC, and Oklahoma Electric Cooperative) make `max_delay` more expensive and reduce the $\chi=1$ priced total by $72 thousand; flat schedules contribute near zero. Savings scale linearly with $\chi$, so $\chi=0.50$ delivers $42.4 million modeled per weekday and $\chi=0$ delivers none. Winter and weekend prices are not in the delay-cost inventory, so these figures are not annual savings.

Tables: `consumer_savings_2050_S100_table.csv`, `consumer_savings_by_scenario.csv`, `consumer_savings_by_utility.csv`. Figure: `figures/local_delay_cost/consumer_savings_2050_S100.png`.

## Validation

- Study / priced / time-varying utilities: 215 / 185 / 95
- Median $\Delta C$ on the 95 time-varying utilities: -0.1677 $/EV-weekday
- $\chi=0$ savings are zero; unpriced rows have null dollar savings
- Unique Voronoi substations: 37,130
- Checks passed: True

