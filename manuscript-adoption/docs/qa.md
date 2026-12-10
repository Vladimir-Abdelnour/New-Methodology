# QA identities

Tests in `tests/test_qa_identities.py` must hold. Pipeline QA tables under `data/outputs/qa/` record the same checks on real geographies.

| # | Identity | Where |
|---|---|---|
| 1 | $R_i, r^{inc}, r^{edu}, r^{state} \in [0,1]$ | `tract_features.parquet` |
| 2 | Parent conservation $\sum_{i \in g} EV_{i,y} = EV_{g,y}$ | `historical_parent_conservation.parquet` |
| 3 | National S conservation $\sum_i V_i K_{i,S} = S \sum_i V_i$ | `national_scenario_conservation.parquet` |
| 4 | $\gamma_i^0 = 0.18 + (0.60 - 0.18) R_i$, $y_{half} = 2037.5$ | `logistic_fit.parquet` |
| 5 | DVMT adjacent-bin weights sum to 1 | `county_weight_sums.parquet` |
| 6 | Temperature adjacent-bin weights sum to 1 | same |
| 7 | County $\sum_\theta \omega_{c,\theta} = 1$ per strategy | same |
| 8 | Complete library: 336 `profile_id`, bins, U/M, 96 intervals | `library_verification.parquet` |
| 9 | Tract EV = sum of its block EVs | `tract_block_substation_conservation.parquet` |
| 10 | Substation EV = sum of county contributions | same |
| 11 | U and M county profiles both present | `county_profiles/` |
| 12 | Stored $X = 0$ equals unmanaged | `substation_profiles/` |
| 13 | Stored $X = 1$ equals managed | same |
| 14 | $L = EV_{sub} \cdot \ell$ | same |
| 15 | Annual energy uses $N_{wd} = 261$, $N_{we} = 104$, $\Delta t = 0.25$ h | `substation_metrics.parquet` |
| 16 | Explicit zero-padded IDs (tract 11, county 5, block 15) | `explicit_ids.parquet` |
| 17 | Reproducibility manifest written every full run | `reproducibility_manifest.json` |

Hard pipeline gates (abort the run) in `src/evload/qa/gates.py`:

- $R_i$, $K_{i,S}$, historical penetration, and forecast $f_{i,y,S}$ outside $[0,1]$
- duplicated tract-year or tract-scenario-year records
- parent conservation `failed_conservation`
- national scenario conservation miss
- incomplete EVI-Pro library or reversed U=`min_delay` / M=`max_delay` mapping

Historical source exceptions (recorded, not silent clips):

- STATE parent EV is the AFDC residual after ZIP/county allocation
- `source_exception_capacity` / `source_exception_parent_exceeds_fleet` when $EV_g >$ local fleet
- `source_exception_afdc_implausible` (scrambled AFDC Electric (EV) cells)
- `source_exception_zip_collapse` (failed ZIP extract)
- ZIP parent is one Atlas year-end BEV light-duty snapshot, not the sum of the monthly snapshots
- Tract-year diagnostics in `historical_penetration_qa.parquet` (YoY jumps, parent-geography discontinuities, repeated values)

The stored EVI-Pro library has identical `kw_per_ev` series for PHEV20 vs PHEV50 and BEV100 vs BEV250 (distinct `profile_id` / metadata; not a join bug). U/M, class, DVMT, temperature, and weekday/weekend differ. See `library_verification.parquet`.

Additional flagged (not hidden) limits:

- Education table has 854 counties (`r_edu_imputed`)
- nClimGrid / county profiles: no AK/HI (`missing_nclimgrid`)
- Atlas range mix imputed for most states (`imputed_range_mix`)
- Clipped DVMT (`clipped_dvmt`)
- Duplicate block assignments (`duplicate_assignments`)
- Empty GEOID mapping rows excluded from EV downscaling
- Logistic 2050 gap $K_{i,S} - f_{i,2050,S}$ is recorded; the run continues
- Failed parent geographies are explicit rows, never silent drops
