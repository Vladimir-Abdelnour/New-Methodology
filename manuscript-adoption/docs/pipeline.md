# Pipeline

Adoption only. From this directory:

```bash
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/make_figures.py --only 01 03 11
```

Stages: EAPI and fleet, historical downscaling, scenario saturation `K`, logistic forecast. A rerun skips finished work. `--force` recomputes. `--no-figures` skips the adoption figure set (figures 1–4, 11, 12, 17, 18).

The forecast written to `data/outputs/adoption/tract_adoption_forecast.parquet` is the input Manuscript 2 reads. This pipeline does not build substation profiles or zip a charging archive.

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

`--states` is two-letter USPS codes (`VT`, `CO`). Omit it for CONUS. There is no `--states all`. `--years` keeps a subset of forecast years after the logistic step. `--no-figures` skips the adoption figures.

This run writes parquet under `data/outputs/adoption/` and `data/outputs/qa/`. It does not write `outputs_data.zip`.

Equivalent API:

```python
from evload.pipeline import run_pipeline
run_pipeline(states=["VT"], figures=False, forecast_years=[2050])
```

## Stage order

1. EAPI + AFDC fleet allocation
2. Historical ZIP/county/state downscaling
3. $\alpha_S$ and $K_{i,S}$
4. Logistic $\gamma_{i,S}$ and forecast EV counts
5. Adoption figures (optional) and the reproducibility manifest

Config: `config/methodology.yaml` (S, years, $\gamma$, EAPI weights, fleet years) and `config/assumptions.yaml`.

## Tests

```bash
pytest tests -q
```

`tests/test_qa_identities.py` covers the adoption identities. Historical allocation has its own test module.
