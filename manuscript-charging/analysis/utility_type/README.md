# Utility ownership comparison (Section 3.4)

Reproducible cooperative / IOU / municipal comparison for the national substation-loading model.

Implementation: `src/evload/extensions/utility_type/`. Outputs stay in this directory.

## Regenerate

```bash
.venv/bin/python scripts/run_utility_type_analysis.py
```

Requires:

- `data/outputs/metrics/substation_metrics.parquet` (national run)
- `analysis/tariffs/tables/consolidated_utility_tariffs.parquet` (Appendix B, 215 EIA IDs)
- EIA Form 861 Frame files (auto-downloaded to `raw/f8612024.zip` and `raw/f8612023.zip` for IDs missing from the latest Frame)

## Outputs

| File | Description |
|------|-------------|
| `utility_ownership_crosswalk.csv` | EIA ID, names, ownership class, modeled states, substation counts |
| `utility_type_metrics.csv` | Full grid: ownership × S × X × year (alias of `utility_type_substation_metrics.csv`) |
| `utility_type_summary.csv` | Manuscript-focused aggregates |
| `utility_type_findings.md` | Quantitative findings and answers to the five Section 3.4 questions |
| `section_3_4_results_draft.md` | ~280-word Results draft plus figure captions |
| `section_3_4_discussion.md` | Short Discussion paragraph |
| `utility_type_section_3_4.zip` | Review bundle (tables, figures, scripts, writeups) |
| `figures/figure_A_*.png` (also `pdf/`, `svg/`) | Peak distributions by ownership |
| `figures/figure_B_threshold_exceedance_*.png` | Discrete threshold exceedance (2050, S=1, X=0) |
| `figures/figure_B_peak_cdf_by_ownership.*` | Empirical CDF companion to Figure B (2050, S=1, X=0) |
| `figures/figure_B_peak_ccdf_by_ownership.*` | Complementary CDF (continuous version of the bars) |
| `figures/figure_B_peak_cdf_by_year.*` | CDF panels by forecast year (S=1, X=0) |
| `figures/figure_B_peak_cdf_by_scenario.*` | CDF panels by adoption S (2050, X=0) |
| `figures/figure_B_peak_cdf_by_x.*` | CDF panels by managed-charging X (2050, S=1) |
| `figures/*_linear.*` | Linear-scale companions (0–80 MW) of the CDF/CCDF figures |
| `figures/data/*.parquet` | Plotted values for each figure |
| `validation_meta.json` | Coverage, name mismatches, exclusions |

Plotting code: `plots.py`. Metrics: `compute.py`. EIA join: `eia861.py`.

## Prior work

No cooperative/IOU/municipal figures were found in versioned `data/outputs/figures/` or `analysis/` (see `analysis/editor_bundle/EDITOR_DATA_README.md`). This folder is the first checked-in reproduction.
