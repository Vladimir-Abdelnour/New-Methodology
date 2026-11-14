# Manuscript 1 — EV adoption

Historical light-duty registrations, socioeconomic inputs, and census-tract EV forecasts through 2050 for five saturation scenarios (20%, 40%, 60%, 80%, 100%).

Charging, substations, and tariffs are Manuscript 2. This project does not build them. Its forecast file is Manuscript 2's input.

Reviewed equations: `docs/methodology.md` (Parts 1–4). Parameters: `config/methodology.yaml`. Code: `src/evload/`.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev,figures]"
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/make_figures.py --only 01 03 11
```

Place local inputs under `data/inputs/adoption/` (gitignored). A rerun skips finished work. `--force` recomputes.

The results package to build next is specified in `docs/results-plan.md`. Do not describe the historical fit as validation of 2050 outcomes.
