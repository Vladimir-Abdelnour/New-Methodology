# Inputs — EVI Pro data input integrator

The script auto-discovers inputs from this folder or from sibling module paths (in order).

## Required inputs

### 1. Adoption trajectories

**Preferred location:** `adoption_trajectories/adoption_trajectories_S*.csv`

**Fallback paths (checked automatically):**

- `../Merging/inputs/adoption_trajectories/`
- `../Adoption Model/outputs/adoption_trajectories/`
- `../Charging Profiles/inputs/Adoption Numbers/`

**Required columns:**

- `tract_id` — 11-digit census tract GEOID (zero-padded string)
- `EV_2025`, `EV_2030`, …, `EV_2050` — tract EV counts by forecast year

### 2. Block → Voronoi mappings

**Preferred location:** `mappings/{STATE}_mapping.csv`

**Fallback paths:**

- `../Merging/inputs/mappings/`
- `../Geospatial Assignment/outputs/mappings/`

**Required columns:**

| Column | Description |
|--------|-------------|
| `GEOID` | 15-digit census block identifier |
| `Voronoi_ID` | Substation / Voronoi cell ID |
| `SERVICE` | Utility service territory ID |
| `STATE` | Two-letter state abbreviation |

Rows with empty `GEOID` (substation-only mapping entries) are excluded from block downscaling.

## Local setup

Copy or symlink upstream outputs into this folder, or rely on automatic discovery:

```bash
mkdir -p inputs/adoption_trajectories inputs/mappings
ln -s "../../Merging/inputs/adoption_trajectories/"* inputs/adoption_trajectories/
ln -s "../../Merging/inputs/mappings/"* inputs/mappings/
```

Large CSV inputs are gitignored; only this README is versioned.
