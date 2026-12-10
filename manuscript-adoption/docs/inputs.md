# markdown mathInputs

All runtime inputs sit under `data/inputs/`. Large CSVs and GeoJSON are gitignored; the EVI-Pro Lite basis library is versioned.

## `data/inputs/adoption/`


| File                                         | Role                                                 |
| -------------------------------------------- | ---------------------------------------------------- |
| `population_census_tract.csv`                | Tract universe (GEOID, county, state)                |
| `household_income_census_tract.csv`          | ACS income **percent** bins for $r^{inc}$            |
| `education_level_count.csv`                  | County 25+ education (854 counties; impute the rest) |
| `ev_incentive_scores.xlsx`                   | State incentive Score / 100                          |
| `EV_counts_state.xlsx`                       | AFDC light-duty fleet by fuel, sheets 2016–2024      |
| `atlas_zip_bev/zip_bev_snapshot.parquet`     | Year-end Atlas BEV light-duty counts by ZIP          |
| `EV_counts_ZIP_code/`                        | Unused stacked ZIP extracts; not read by the pipeline |
| `EV_counts_county/`                          | Historic county EV counts (subset of states)         |
| `ZIP_tract_spatial_join.csv`                 | Modal ZIP per tract                                  |
| `EV_counts_ZIP_code/abnormal_zip_codes.xlsx` | ZIPs excluded from the join                          |
| `coordinate_census_tract.csv`                | Tract lat/lon for figures only                       |
| `all_geocodes.xlsx`                          | Auxiliary geography names                            |




## `data/inputs/geography/`


| Path                                   | Role                                     |
| -------------------------------------- | ---------------------------------------- |
| `mappings/{ST}_mapping.csv`            | Block GEOID → Voronoi_ID, STATE, SERVICE (prebuilt; not regenerated) |
| `prebuilt_substations.parquet`         | Frozen LV loading universe — built by `scripts/build_prebuilt_substations.py` from the mapping resolver, then `MAX_VOLT ≤ 230` kV and co-located SUBSTATION twin collapse |
| `prebuilt_substations.json`            | Metadata for the frozen universe (counts, rules) |
| `voronoi/`                             | Voronoi polygons (gitignored binaries)   |
| `cleaned_substations_parallel.geojson` | HIFLD substations (gitignored)           |
| `Retail_Service_Territories.geojson`   | Utility territories (gitignored)         |




## `data/inputs/charging/`

Copied from the EVI-Pro Lite processed tables. `county_fips` is stored as an integer on disk and zero-padded to 5 digits on load.markdown math


| File                      | Role                                                                                  |
| ------------------------- | ------------------------------------------------------------------------------------- |
| `county_dvmt.csv`         | County DVMT, clipped value, adjacent-bin weights                                      |
| `county_temp.csv`         | County temperature and bin weights (no AK/HI)                                         |
| `state_pev_type.csv`      | Four-archetype mix; `imputed` flag                                                    |
| `state_pev_dist.csv`      | BEV/PHEV stock shares                                                                 |
| `national_class_dist.csv` | $q_{\mathrm{SUV}\mid\mathrm{BEV}} = 0.53$, $q_{\mathrm{SUV}\mid\mathrm{PHEV}} = 0.83$ |




## `data/inputs/evi_pro_library/`

Copied in full from the EVI-Pro Lite `OutputData/profile_library/`:

- `profiles.parquet` — 64,512 rows = 336 × 2 day types × 96 intervals, kW/EV
- `scenarios.csv` — 336 scenario rows
- `profiles/*.parquet` — 336 checkpoint files

Fixed national assumptions (HA75, MostL2, Home80, fleet 50,000) are in `config/assumptions.yaml`.

## Not used

- Tract ACS B08201 (vehicle availability)
- ELaadNL xlsx profiles
- Old `ev_load_S*_*.csv`
- Old block EV-count files
- 5 GB block centroids, 19 GB Atlas/nClimGrid raw extracts

