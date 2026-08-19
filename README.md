# EV substation loading model

Census-tract EV adoption, census-block assignment to substations, and 15-minute charging load for every adoption scenario $S$ and managed-charging participation $X$.

The reviewed methodology is the calculation source of truth. Implementation lives in `src/evload/`. How to run, equations, inputs, outputs, and QA identities are in [`docs/`](docs/README.md).

```bash
.venv/bin/python scripts/run.py --states VT
.venv/bin/python scripts/run.py
# same command again skips finished work; --force recomputes
```
