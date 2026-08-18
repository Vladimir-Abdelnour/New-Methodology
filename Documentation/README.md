# New Methodology — Documentation

Central documentation for the end-to-end EV adoption, charging load, and substation-impact pipeline.

All narrative docs live here. Module folders (`Adoption Model/`, `Charging Profiles/`, `Geospatial Assignment/`, `Merging/`) keep only short pointers back to this tree.

## Pipeline overview

```mermaid
flowchart LR
  A[1. Adoption Model] --> I[2. EVI-Pro Integrator]
  A --> B[2. Charging Profiles]
  C[3. Geospatial Assignment] --> D[4. Merging]
  I -.->|substation ΔEVs| E[EVI-Pro Lite / SPEECh]
  B --> D
  A -.->|trajectories / maps| D
```

| Stage | Folder | What it produces |
|-------|--------|------------------|
| 1 | [Adoption Model](01_adoption_model/overview.md) | Tract PF, historic EV, 2050 targets, logistic growth rates, adoption trajectories |
| 2a | [EVI Pro data input integrator](../EVI%20Pro%20data%20input%20integrator/README.md) | Block-downscaled EV counts aggregated by substation (ΔEVs) for EVI-Pro / SPEECh |
| 2b | [Charging Profiles](02_charging_profiles/overview.md) | Per-tract annual energy & peak load by scenario × charging profile (legacy ELaadNL path) |
| 3 | [Geospatial Assignment](03_geospatial_assignment/overview.md) | Territory Voronoi polygons + block→Voronoi mappings |
| 4 | [Merging](04_merging/overview.md) | Substation (Voronoi) loads, CUPI priority ranking, map outputs |

Cross-cutting terms: [Glossary](glossary.md) (fleet vs household, PF, CUPI, scenarios).

## Quick start (full chain)

1. **Adoption** — run historic → neighborhood → targets → PF fitting → MATLAB `fitting_R_all_scenarios.m` → plotting trajectories  
   See [01_adoption_model/overview.md](01_adoption_model/overview.md).
2. **EVI-Pro integrator** — downscale tract EVs to blocks, sum by substation (ΔEVs)  
   See [05_evi_pro_integrator/overview.md](05_evi_pro_integrator/overview.md).
3. **Charging (legacy)** — copy trajectories into Charging Profiles inputs, run `ev_load_analysis.py`  
   See [02_charging_profiles/overview.md](02_charging_profiles/overview.md).
4. **Geospatial** — `00` → `01` → `02` → `03` (optional `04` QA)  
   See [03_geospatial_assignment/overview.md](03_geospatial_assignment/overview.md).
5. **Merging** — allocate tract loads to Voronoi → priority analysis → GeoJSON / SHP / GDB  
   See [04_merging/overview.md](04_merging/overview.md).

Large geospatial and CSV inputs are kept local (see root `.gitignore`); they are not in the GitHub repo.

## Index by topic

### Adoption Model
- [Overview & workflow](01_adoption_model/overview.md)
- [Inputs catalog](01_adoption_model/inputs.md)
- [historic_adoption.py](01_adoption_model/historic_adoption.md)
- [neighboorhood_effect.py](01_adoption_model/neighborhood_effect.md)
- [target_adoption.py](01_adoption_model/target_adoption.md)
- [propensity_factor_fitting.py](01_adoption_model/propensity_factor_fitting.md)
- [fitting_R_all_scenarios.m](01_adoption_model/fitting_R_all_scenarios.md)
- [plotting.py](01_adoption_model/plotting.md)
- [export_ev_counts_geospatial.py](01_adoption_model/export_ev_counts_geospatial.md)

### EVI Pro data input integrator
- [Overview](05_evi_pro_integrator/overview.md)
- [aggregate_ev_by_substation.py](05_evi_pro_integrator/aggregate_ev_by_substation.md)

### Charging Profiles
- [Overview](02_charging_profiles/overview.md)
- [Inputs](02_charging_profiles/inputs.md)
- [ev_load_analysis.py](02_charging_profiles/ev_load_analysis.md)
- [create_daily_average_profiles.py](02_charging_profiles/create_daily_average_profiles.md)

### Geospatial Assignment
- [Overview & script order](03_geospatial_assignment/overview.md)
- [Inputs](03_geospatial_assignment/inputs.md)
- [QA / compare counts](03_geospatial_assignment/qa_and_exports.md)

### Merging
- [Overview](04_merging/overview.md)
- [Inputs](04_merging/inputs.md)
- [tract_to_voronoi_profiles.py](04_merging/tract_to_voronoi_profiles.md)
- [priority_substations_analysis.py](04_merging/priority_substations_analysis.md)
- [generate_extended_summary.py](04_merging/generate_extended_summary.md)
- [04_create_final_geojson.py](04_merging/create_final_geojson.md)
- [Export & diagnostics](04_merging/exports_and_diagnostics.md)
