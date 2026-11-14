# EV substation loading model

Census-tract EV adoption, census-block assignment to substations, and 15-minute charging load for every adoption scenario $S$ and managed-charging participation $X$.

The reviewed methodology is the calculation source of truth. Implementation lives in `src/evload/`. How to run, equations, inputs, outputs, and QA identities are in [`docs/`](docs/README.md).

```bash
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/run.py
# same command again skips finished work; --force recomputes
.venv/bin/python scripts/make_figures.py
```

## Layout

| Path | Role |
|---|---|
| `src/evload/` | Pipeline package |
| `scripts/` | Entrypoints (`run.py`, `make_figures.py`, analysis) |
| `config/` | Methodology YAML |
| `data/inputs/`, `data/outputs/` | Local data (mostly gitignored) |
| `data/outputs/figures/` | Versioned publication figures + catalog README |
| `analysis/` | Post-pipeline outputs (`tables/`, `findings/`, extension data); code in `src/evload/extensions/` |
| `tests/` | Unit + optional slow one-state e2e |
| `docs/` | Reviewed methodology, I/O, QA |

Leftover empty module folders at the repo root (if present) are not part of the rebuild; do not extend them.
