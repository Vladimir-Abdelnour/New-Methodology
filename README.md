# Two manuscripts

This repository holds two self-contained projects. The integrated study that produced them is on `methodology-rebuild` (pushed). Local inputs and pipeline outputs stay in that checkout; they are not copied into this worktree.

| Folder | Manuscript | What it estimates |
|---|---|---|
| `manuscript-adoption/` | 1 — EV adoption | Historical registrations, socioeconomic inputs, adoption model, annual tract EV counts through 2050 |
| `manuscript-charging/` | 2 — Charging and substation impacts | Block-to-substation assignment, charging profiles, managed charging, demand, energy, tariffs |

Manuscript 2 does not refit adoption. It reads `data/inputs/adoption_forecast/tract_adoption_forecast.parquet`, which is Manuscript 1's tract forecast.

Open either folder as its own workspace. Each has its own `src/evload`, `config/methodology.yaml`, `docs/`, `scripts/`, `tests/`, and `.cursor/rules`. Do not add a third pipeline at this repository root.

`map-viewer/` is a local browser for Manuscript 1. It draws the tract forecast and serves the results-section figures. It does not refit adoption.

```bash
cd map-viewer
../.venv/bin/python build_map_data.py
python3 serve.py
```

Manuscript 1 writes its forecast to `manuscript-adoption/data/outputs/adoption/`. That forecast is the EAP rate with a free midpoint. The other search and the check pages are `manuscript-adoption/analysis/curves/`. The `data/` and `analysis/` folders at this repository root are the older integrated run. Manuscript 2 still reads adoption through `manuscript-charging/data/inputs/adoption_forecast`, which points at the root `data/outputs/adoption`. That copy is not the current Manuscript 1 forecast.

```bash
cd manuscript-adoption
python -m venv .venv && .venv/bin/pip install -e ".[dev,figures]"
.venv/bin/python scripts/run.py --states VT

cd ../manuscript-charging
python -m venv .venv && .venv/bin/pip install -e ".[dev,figures]"
# place Manuscript 1's forecast at data/inputs/adoption_forecast/tract_adoption_forecast.parquet
.venv/bin/python scripts/run.py --states VT
```
