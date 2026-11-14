# Reuse manifest

What this repo copies versus what it recomputes. Copied assets are used as-is; EV counts, profiles, and metrics are not taken from the old pipeline.

## Copied (not regenerated)

| Asset | Source | Destination |
|---|---|---|
| EVI-Pro Lite basis library (`profiles.parquet`, `scenarios.csv`, 336 checkpoint parquets) | `/Users/vabdelno/Developer/EVI PRO /OutputData/profile_library/` (EVI-Pro Lite) | `data/inputs/evi_pro_library/` |
| Processed charging tables (`county_dvmt.csv`, `county_temp.csv`, `state_pev_*.csv`, `national_class_dist.csv`) | EVI-Pro Lite `InputData/processed/` | `data/inputs/charging/` |
| EVI-Pro fixed assumptions | EVI-Pro Lite `assumptions.yaml` | `config/assumptions.yaml` |
| Adoption inputs (ACS income/education, AFDC fleet, ZIP/county EV counts, incentive scores, ZIP–tract join) | former `Adoption Model/inputs/` | `data/inputs/adoption/` |
| Block → Voronoi mappings, HIFLD, Voronoi polygons | former `Geospatial Assignment/` / `Merging/` (`docs-pre-rebuild`) | `data/inputs/geography/` |
| Frozen substation universe | Mapping resolver + LV cleaning (`MAX_VOLT ≤ 230` kV, co-located SUBSTATION twin collapse; `scripts/build_prebuilt_substations.py`) | `data/inputs/geography/prebuilt_substations.parquet` |

The basis library is **336/336 complete**. Unmanaged = `min_delay`, managed = `max_delay`. Stored weekday `kw_per_ev` series for PHEV20 vs PHEV50 and BEV100 vs BEV250 are numerically identical (distinct `profile_id` metadata; checkpoint files are not byte-identical). Class, strategy, DVMT, temperature, and weekday/weekend differ. Do not call the EVI-Pro Lite API unless a required `(DVMT, temp, type, class, strategy)` tuple is absent.

## Recomputed every run

- Tract EAPI $R_i$ (new 5-bin income, county education, existing incentive scores; **no neighborhood factor**)
- Tract vehicle stock $V_{i,y}$ from AFDC state totals × $R_i$ shares
- Historical tract EV downscaling
- $\alpha_S$, $K_{i,S}$, logistic $\gamma_{i,S}$, forecast EV counts
- Block and substation EV allocation (prebuilt mappings and the frozen `(SERVICE, Voronoi_ID)` list; `ev_count` / `delta_evs` from the old run are **not** reused)
- County and substation U/M profiles and the **full stored $X$ series** for every forecast year
- Metrics, deferral, aggregates, QA, figures

## Explicitly not copied

- 5 GB census-block centroids
- 19 GB EVI PRO raw Atlas / nClimGrid extracts
- Old ELaadNL xlsx charging profiles
- Old `ev_load_S*_*.csv`
- Old block-level EV count files (EV numbers only)

## Known data limits (flag, do not hide)

- Education: 854 counties
- Income bins are percentages
- No nClimGrid for AK/HI
- Atlas range mix: most states `imputed=True`
- No tract B08201; $V_i$ is AFDC × $R_i$ shares
- Empty GEOID mapping rows excluded from EV downscaling
