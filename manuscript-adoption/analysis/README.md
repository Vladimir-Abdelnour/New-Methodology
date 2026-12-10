# Analysis

`data/outputs/` is the manuscript output. It is the EAP rate with a free midpoint. History and tract features are unchanged. The rate in that forecast is the EAP guess, and the midpoint is fit inside 2025–2045.

| Path | What it is |
|---|---|
| `tables/` | Result tables for the manuscript forecast: calibration, national trajectories, milestones, income quintiles, dispersion |
| `tables/sensitivity/` | Gamma refits under alternate weights. Does not edit `config/methodology.yaml` |
| `curves/` | The comparison that is not the manuscript output |
| `curves/free_rate/` | Rate and midpoint both free. Forecast, annual file, result tables, and figures |
| `curves/checks/` | Both curves on the same panels, plus the edge pages |
| `curves/trials/` | Earlier fits, including the locked-midpoint pages |
| `curves/tract_search.parquet` | Both searches, one row per tract and scenario |
| `findings/curve_errors.md` | Historical error of the two searches |
| `archive/2026-11-21-fixed-midpoint-a5c3417/` | The locked-midpoint run. Do not overwrite it |

`scripts/run.py` still fits the locked midpoint in `src/evload/adoption/logistic.py`. Running it replaces `data/outputs/`.

```bash
python scripts/run_adoption_results.py
python scripts/plot_adoption_results.py
python scripts/run_adoption_sensitivity.py
python scripts/run_curve_search.py
python scripts/draw_curve_figures.py
python scripts/plot_curve_checks.py
```
