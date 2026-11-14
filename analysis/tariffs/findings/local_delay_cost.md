# Local summer-tariff cost of max_delay versus min_delay

Each utility is priced on its own summer weekday energy schedule, in $/kWh, and on its own modeled weekday charging profile.

$P_{u,s,t}$ is the EV-weighted average of the existing county EVI-Pro profiles in that utility's 2050 $S=1.00$ allocation. Unmanaged counties are `min_delay`. Managed counties are `max_delay`. With $\Delta t$ from `config/methodology.yaml`,

$$C_{u,s}=\sum_t p_{u,t} P_{u,s,t}\Delta t, \qquad \Delta C_u = C_{u,\mathrm{max}}-C_{u,\mathrm{min}}.$$

$\Delta C_u < -0.01$ $/EV-weekday means the local tariff makes local `max_delay` cheaper. $\Delta C_u > 0.01$ means it does not. The $0.01$ band is the reporting cutoff for no material incentive. Schedules whose within-day spread is under $0.01/kWh — the Level 2 flat-rate rule — all fall inside it (largest $|\Delta C_u|$ on those schedules: $0.0032$).

Median daily energy on the priced utilities is 10.553 kWh for `min_delay` and 10.563 kWh for `max_delay`. The largest absolute gap between those two daily energies is 0.0125 kWh. The smallest share of a priced utility's allocated EVs that had a county profile is 0.9994.

## Results

- Utilities: **215**
- Priced on a summer weekday $/kWh schedule: **185**
- Favors `max_delay`: **87**
- No material incentive: **95** (includes **90** schedules with spread under $0.01/kWh)
- Does not favor `max_delay`: **3**
- Among the **95** schedules with a within-day spread of at least $0.01/kWh: **87** favor `max_delay`, **5** are inside the band, and **3** price against `max_delay`. Median $\Delta C_u$ in that set: **-0.1677** $/EV-weekday.
- Share of 2050 $S=1.00$ allocation polygons on a priced utility: **0.912**
- Of those polygons, share on a utility that favors `max_delay`: **0.7192**

Utilities where `max_delay` is more expensive:

| Utility | Archetype | High-price hours | Spread ($/kWh) | ΔC ($/EV-weekday) |
|---|---|---|---:|---:|
| VERSANT POWER | whole_home_tou | 00:00–08:00; 21:00–24:00 | 0.104 | +0.186 |
| MIDDLE TENNESSEE E M C | whole_home_tou | 04:00–22:00 | 0.040 | +0.021 |
| OKLAHOMA ELECTRIC COOP INC | ev_specific_tou | 05:00–21:00 | 0.040 | +0.021 |

## Schedules left unpriced

**30** utilities are omitted from the dollar result (11 with a researched window but no USURDB summer $/kWh schedule; 12 with no hourly schedule or USURDB match; 7 with a tariff schedule but no 2050 S=1.00 allocation in the model). Dollar schedules may use a USURDB proxy (Gulf → FPL, Duke Progress → Duke Carolinas) or the USURDB temporal rate when the plotted research window disagrees. Alaska and Hawaii use the national EVI-Pro reference profile because county blends are not built for those states.

**11** of those rows keep an adopted hourly shape (often a researched peak and off-peak window) that no dollar schedule reproduces. The same inner product on that index is negative for **9** of them. That index is a timing sketch, so those values are omitted from the dollar figures.

Windows whose timing sketch prices against `max_delay`:

- NEBRASKA PUBLIC POWER DISTRICT: high-price hours 09:00–16:00 (index inner product +0.487, not dollars).
- THE TOLEDO EDISON CO: high-price hours 14:00–18:00 (index inner product +0.011, not dollars).

Figures (PNG only): `figures/local_delay_cost/local_delay_cost_histogram`, `local_delay_cost_outcomes`, `local_delay_cost_profiles`. Utility results: `tables/local_delay_cost.csv`.

