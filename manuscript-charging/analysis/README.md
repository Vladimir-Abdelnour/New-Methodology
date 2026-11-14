# Analysis (post-pipeline)

Derived follow-up work on pipeline outputs. Does **not** change adoption/charging math. Peak-window hours (`peak_window` in `config/methodology.yaml`) are used only for post-pipeline Eq. 29. Results-revision figures 23–31 are publication plots of those outputs.

## Layout

| Path | Role |
|---|---|
| `findings/exploratory.md` | Category-2 exploratory findings (peak vs energy, rank stability, S/X separability) |
| `findings/results_distributions.md` | Locked-universe CDF / violin / $X=0.50$ deferral numbers for Results |
| `findings/peak_window_deferral.md` | Peak-period Eq. 29 (12:00–8:00 p.m., $X=0$ vs $X=1.00$) |
| `tables/` | Manuscript-support parquets, journal-revision stats, and `coverage_flag.json` |
| `peak_hours/` | FERC-714 / EIA-930 summer peak-hour validation cache and script |
| `tariffs/` | Tariff extension outputs (`tables/`, `figures/`, `findings/`, `raw/`) |
| `utility_type/` | Section 3.4 ownership outputs (`figures/`, `raw/`, writeups) |
| `archive/` | Archived manifests and logs (local only, gitignored) |

Publication figures live only in `data/outputs/figures/` (`images/` + `data/`). Do not mirror them under `analysis/figures/`.

Extension **code** lives in `src/evload/extensions/` (`tariffs/`, `utility_type/`). Run via `scripts/run_tariffs_*.py` and `scripts/run_utility_type_analysis.py`.

## Commands

```bash
.venv/bin/python scripts/run_analysis.py              # both exploratory + manuscript tables
.venv/bin/python scripts/run_analysis.py --exploratory
.venv/bin/python scripts/run_analysis.py --manuscript
.venv/bin/python scripts/make_figures.py --only 23 24 25 26 27 28 29 30 31
```

Modules live under `src/evload/analysis/` (`exploratory/` and `manuscript/`).
