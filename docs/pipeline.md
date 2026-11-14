# Pipeline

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

1. EAPI + AFDC fleet allocation  
2. Historical ZIP/county/state downscaling  
3. $\alpha_S$ and $K_{i,S}$  
4. Logistic $\gamma_{i,S}$ and forecast EV counts  
5. Tract → block → substation allocation  
6. Verify copied EVI library (no API)  
7. County U/M profiles  
8. Substation profiles with **all five X series written**  
9. Metrics, deferral, aggregates  
10. Publication figures 1–15 (optional)  
11. Reproducibility manifest  

Config: `config/methodology.yaml` (S, X, years, $\gamma$, EAPI weights, $N_d$, $\Delta t$) and `config/assumptions.yaml` (copied EVI-Pro fixed params).

## Tests

```bash
pytest tests -q
```

`tests/test_qa_identities.py` covers the 17 identities with synthetic fixtures plus the copied library. `tests/test_e2e_vt.py` runs Vermont across 5 $S$ × 5 stored $X$.
