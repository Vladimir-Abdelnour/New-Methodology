# Charging Profiles — Overview

Turn tract-level EV adoption trajectories into **annual energy (kWh)** and **peak demand (kW)** per tract, for each scenario × charging-behavior profile.

## Scripts

| Script | Role | Doc |
|--------|------|-----|
| `ev_load_analysis.py` | Scale yearly 15-min profiles by EV counts | [ev_load_analysis.md](ev_load_analysis.md) |
| `create_daily_average_profiles.py` | Collapse yearly profiles to a single average day (96 intervals) for comparison | [create_daily_average_profiles.md](create_daily_average_profiles.md) |

## Upstream / downstream

- **Upstream:** Adoption Model `outputs/adoption_trajectories_S*.csv` (or `outputs/adoption_trajectories/…`) copied into `Charging Profiles/inputs/Adoption Numbers/`.
- **Downstream:** Merging `inputs/tract_charging_profiles/ev_load_S*_*.csv`.

## Typical run

```bash
cd "Charging Profiles"
python ev_load_analysis.py
# optional diagnostics:
python create_daily_average_profiles.py
```

See [inputs.md](inputs.md) for file layouts and column expectations.
