# Glossary

| Symbol | Meaning |
|---|---|
| $i$ | Census tract (11-digit GEOID) |
| $k$ | Census block (15-digit GEOID) |
| $c$ | County (5-digit FIPS) |
| $g(i)$ | Parent geography of tract $i$ (ZIP, county, or state) |
| $R_i$ | EV Adoption Potential Index (EAPI) |
| $r_i^{inc}$, $r_i^{edu}$, $r_i^{state}$ | Income, education, and incentive indices |
| $V_{i,y}$ | Light-duty vehicle stock at tract $i$ in year $y$ |
| $EV_{i,y}$ | Historic EV count (downscaled) |
| $S$ | National 2050 EV share of the light-duty fleet: $\{0.20, 0.40, 0.60, 0.80, 1.00\}$ |
| $K_{i,S}$ | 2050 saturation fraction, $\min(1, \alpha_S R_i)$ |
| $\alpha_S$ | Scenario scalar solving the national stock identity |
| $y_{half}$ | Logistic midpoint year, 2037.5 |
| $\gamma_i^0$ | Initial logistic slope, ${0.18 + (0.60 - 0.18) R_i}$ |
| $\gamma_{i,S}$ | Fitted logistic slope (NLS; $K_{i,S}$ held fixed) |
| $f_{i,y,S}$ | Penetration trajectory |
| $X$ | Managed-charging participation: $\{0, 0.25, 0.50, 0.75, 1.00\}$ |
| $\ell^\sigma$ | Per-EV load (kW/EV), $\sigma \in \{U, M\}$ |
| $\ell^X$ | Mix $(1 - X)\ell^U + X\ell^M$ |
| $L^X$ | Substation incremental EV load $EV_{sub}\, \ell^X$ (kW) |
| $\Delta P$, $\Delta E$ | Peak kW and annual kWh of incremental EV load (all 96 intervals) |
| $\mathcal{T}_{\mathrm{peak}}$ | Summer peak-demand hours, 12:00–8:00 p.m. local (`peak_window` in YAML) |
| $\Delta P^{\mathrm{peak},X}$ | Max incremental EV kW inside $\mathcal{T}_{\mathrm{peak}}$ |
| $\Delta P_{\mathrm{deferral}}^{\mathrm{peak}}$ | Peak-period Eq. 29: $\Delta P^{\mathrm{peak},0} - \Delta P^{\mathrm{peak},1}$ |
| Voronoi_ID | Substation service-area identifier from the block mapping |
| SERVICE | Utility / retail-service identifier on the mapping |
| U / M | Unmanaged = `min_delay`; managed = `max_delay` |

Geographic IDs are always zero-padded strings: tract 11, county 5, state 2, ZIP 5, block 15.
