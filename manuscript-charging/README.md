# Manuscript 2 — Charging and substation impacts

Geographic assignment of tract EV counts to substations, 15-minute charging profiles, managed-charging participation, electrical demand, energy throughput, and tariffs.

This project does not fit adoption. Put Manuscript 1's `tract_adoption_forecast.parquet` at:

`data/inputs/adoption_forecast/tract_adoption_forecast.parquet`

Equations for assignment and charging: `docs/methodology.md` from Part 5 onward. Parameters for `X`, the energy calendar, and the peak window: `config/methodology.yaml`. Code: `src/evload/`.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev,figures]"
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/make_figures.py --only 06 10a 15
```

`scenarios` and `forecast_years` in this YAML must match the forecast file. They are not re-solved here.
