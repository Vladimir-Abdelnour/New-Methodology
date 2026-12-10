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

The forecast in `data/outputs/` is the EAP rate with a free midpoint. The fitter in `src/evload/adoption/logistic.py` still locks the midpoint at 2037.5, so `scripts/run.py` would replace that forecast. The locked-midpoint run is `analysis/archive/2026-11-21-fixed-midpoint-a5c3417/`. The other search, with both the rate and the midpoint free, is `analysis/curves/free_rate/`.

The results package to build next is specified in `docs/results-plan.md`. Do not describe the historical fit as validation of 2050 outcomes.
