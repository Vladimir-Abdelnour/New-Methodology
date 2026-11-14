# Pipeline

Charging and substations only. Place Manuscript 1's forecast at `data/inputs/adoption_forecast/tract_adoption_forecast.parquet` before running.

```bash
.venv/bin/python scripts/run.py --states VT
```

Stages: read the forecast, block-to-substation assignment, county and substation profiles, metrics. The run does not fit adoption. `--years` filters years already present in the forecast.

# Pipeline (shared notes below)

## Install

```bash
pip install -e ".[dev,figures]"
```

Python 3.10+. Core dependencies: numpy, pandas, pyarrow, scipy, pyyaml, openpyxl. Figures extra: matplotlib, geopandas, pyogrio.

## Run

From the repository root:

```bash
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/run.py --states VT CO VA
.venv/bin/python scripts/run.py
```

Stages print to the terminal with timestamps. A rerun with the same states/years/config **skips** finished stages and finished state profile files. `--force` recomputes everything.

Workers default to what fits in **12 GB RAM** (`config/methodology.yaml` `compute.ram_budget_gb`). Override with `--workers N` or `--ram-gb 12`.

`--states` is two-letter USPS codes (`VT`, `CO`). Omit it for CONUS. There is no `--states all`. `--years` keeps a subset of forecast years after the logistic step. `--no-figures` skips plotting.

At the end of every completed pipeline run, two archives are written under `data/outputs/`:

- `outputs_data.zip` — adoption, geospatial, charging, metrics, qa, and figure parquet sidecars
- `outputs_images.zip` — publication PNGs (plus figure README / FIGURES.md when present)

Equivalent API:

```python
from evload.pipeline import run_pipeline
run_pipeline(states=["VT"], figures=False, forecast_years=[2050])
```

## Stage order

1. Read Manuscript 1 `tract_adoption_forecast.parquet`
2. Tract → block → substation allocation
3. Verify the EVI library (no API)
4. County U/M profiles
5. Substation profiles with **all five X series written**
6. Metrics, deferral, aggregates
7. Charging publication figures (optional)
8. Reproducibility manifest and output archives

Config: `config/methodology.yaml` (`X`, energy calendar, peak window; `S` and forecast years must match the forecast file) and `config/assumptions.yaml`.

## Tests

```bash
pytest tests -q -m "not slow"
```

`tests/test_e2e_vt.py` is marked slow and runs only when the Vermont adoption forecast and charging inputs are present.
