# EIA-930 + PUDL/FERC-714 peak-hour analysis

This script is designed to test the exact methodological claim needed for the EV-charging paper:

> What share of U.S. system/planning-area summer peaks occur during late-afternoon and early-evening hours in local time?

## Sources
- EIA Form 930 hourly balancing-authority operations, using PUDL's cleaned `out_eia930__hourly_operations` table.
- FERC Form 714 hourly planning-area demand, using PUDL's cleaned `out_ferc714__hourly_planning_area_demand` table.

## Key outputs
1. Seven organized markets (CAISO, ERCOT, MISO, PJM, NYISO, ISO-NE, SPP): summer annual peak-hour distribution, 2019-2025.
2. Seven organized markets: average normalized summer weekday load shape.
3. All FERC-714 planning areas: summer annual peak-hour distribution.
4. FERC-714 planning areas split by local timezone.
5. Summary shares for candidate peak windows:
   - 12:00-20:00
   - 15:00-20:00
   - 16:00-21:00

## Run
```bash
cd analysis/peak_hours
../../.venv/bin/python peak_analysis_eia930_pudl.py
```

Outputs follow the repo publication layout under `peak_analysis_outputs/`:
- `images/` — PNG at 300 dpi
- `pdf/`, `svg/` — vector exports
- `data/` — plotted-value parquets
- CSV summaries at the output root

Styling uses `evload.figures.style` (Okabe–Ito palette, shared typography, no top/right spines, light grid).

## Important interpretation
- The analysis intentionally focuses on **summer annual peaks**, not every seasonal peak. Winter-peaking systems can have morning peaks.
- FERC-714 is the stronger national-geographic test because the PUDL table includes a timezone for each planning-area respondent.
- MISO spans multiple clock zones; the seven-market EIA-930 chart uses Central Time as a practical BA-level convention. Do not use that one choice as the national proof. Use FERC-714's respondent-level local-time result as the main validation.
