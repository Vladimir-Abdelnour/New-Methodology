# Logistic search record

This is the decision record for the adoption-curve work through 2026-11-21. The fitter in `src/evload/adoption/logistic.py` and the midpoint in `config/methodology.yaml` are unchanged. As of 2026-11-22 the manuscript files in `data/outputs/` are the EAP-rate search with a free midpoint, not a refit from that fitter. The locked-midpoint forecast and figures remain in `analysis/archive/2026-11-21-fixed-midpoint-a5c3417/`. The free-rate search is `analysis/curves/free_rate/`.

The snapshot of the locked-midpoint run is gitignored. This document is not.

## What is still production

Manuscript 1 is `manuscript-adoption/`. Manuscript 2 is `manuscript-charging/`. Manuscript 2 reads its own adoption-forecast input. It was not rerun, and it must not be pointed at Manuscript 1 outputs unless that handoff is asked for. Do not recreate `src/`, `scripts/`, `config/`, `docs/`, or `tests/` at the split-repository root. Do not delete or retarget branch `methodology-rebuild`. Package name remains `evload`. Numbers load through `evload.paths`. Imports stay at the top of the module.

The logistic in production is

\[
f_{i,y,S}=\frac{K_{i,S}}{1+\exp[-\gamma_{i,S}(y-2037.5)]}.
\]

\(K_{i,S}=\min(1,\alpha_S R_i)\) is held fixed during the rate fit. \(\alpha_S\) is solved so the vehicle-stock-weighted mean of \(K\) equals the scenario \(S\). \(S\) is that saturation target, not realized 2050 penetration. Realized penetration is \(f(2050)\) and can be lower. The historical rate fit is not a validation of 2050.

\[
R_i=0.50\,r_i^{\mathrm{inc}}+0.25\,r_i^{\mathrm{edu}}+0.25\,r_i^{\mathrm{state}},
\qquad
\gamma_i^0=0.18+(0.60-0.18)R_i.
\]

\(\gamma_i^0\) initializes nonlinear least squares. The fitted rate stays inside \([0.18, 0.60]\). The midpoint does not move. Forecast years are 2025, 2030, 2035, 2040, 2045, and 2050. Historic years are 2010–2024.

Alphas, unchanged by the ZIP rebuild: S20 0.404, S40 0.809, S60 1.214, S80 1.689, S100 5.604.

A code bug was fixed before this exploration and remains fixed. `fit_gamma` had been searching on \([0.25\times 0.18,\ 4\times 0.60]=[0.045,\ 2.40]\). Those factors are not in the draft and not in the YAML. The bounds are now exactly \([\gamma_{\min},\gamma_{\max}]\), and the initial rate is clipped into that interval.

Do not change `config/methodology.yaml` as part of the two-search run. Do not draft the Discussion. Do not describe a close historical fit as evidence about 2050.

## The draft's three uses of the EAP

The article is the Word draft

`/Users/vabdelno/Library/CloudStorage/Dropbox-ASU/LEAPS/Publications/Journals/Substation Loading Article Drafts/Substation Loading 11-02-2026.docx`.

The EAP section says the index is used for three things:

1. Historic EV counts downscaled from the parent geography to the tract.
2. Future EV counts that approach the tract saturation fraction.
3. The parameterized growth rate, and the adoption curve between the historical counts and the future saturation fraction.

Equation 10 converts the tract EAP into the initial growth rate. An EAP of 0 receives the slowest allowed rate. An EAP of 1 receives the fastest. The draft then says Equation 10 is only the starting value. Equation 11 refits the rate to the tract's historical adoption with the saturation fraction held fixed and the inflection fixed halfway between 2025 and 2050, which is 2037.5. Figure 5 says the EAP rate informed the start, and the historical data plus the scenario target determined the finished rate.

That third use is the open question. The ceiling use is not. The next run exists so the historical error of "EAP rate, free midpoint" can be compared with the historical error of "free rate and free midpoint," without choosing a winner yet.

## Data correction that the curves depend on

The histories used below are the post-rebuild histories. The earlier curves were fit to a bad ZIP panel and should not be revived.

Atlas EV Hub (`https://www.atlasevhub.com/market-data/state-ev-registration-data/`) publishes one CSV per state. Each file stacks many DMV snapshots. Columns include State, ZIP Code, Drivetrain Type, Vehicle GVWR Category, Vehicle Count, DMV Snapshot ID, DMV Snapshot (Date), and a latest-snapshot flag. There is no "EV Count" column. An aggregation has to stay inside one snapshot and weight by Vehicle Count.

The local stacked year files had summed every snapshot in the calendar year, so the same vehicles were counted once per month. "State of Registration" in those local files was a scrambled label. Burlington VT ZIP 05401 was labeled CO while the count matched stacked Vermont snapshots.

The ZIP parent now in production is the last DMV snapshot whose date falls in that calendar year, ranked by date and then snapshot id. It keeps battery-electric vehicles only, and the category must start with "Light-Duty". Counts are summed by ZIP. `scripts/build_atlas_zip_snapshots.py` writes `data/inputs/adoption/atlas_zip_bev/zip_bev_snapshot.parquet`. Raw downloads are deleted after aggregation. The stacked files in `EV_counts_ZIP_code/` are not read. The run fingerprint includes a sha256 prefix of that parquet, so a rebuilt panel invalidates the adoption checkpoint.

Atlas ZIP files used: CO, CT, ME, MN, NJ, NM, NY, NC, OR, TX, VT. County-only Atlas states MT, TN, and VA were not ingested as ZIP. Washington and Wisconsin have local stacked files but are not on the current Atlas ZIP download list, so they have no ZIP parent and fall through to county or state. Texas is newly included.

AFDC `Electric (EV)` remains the state parent. It is BEV, light-duty, Experian, state-only, rounded to 100. Parent precedence remains ZIP, then county, then state. The state residual is the AFDC state electric total minus EVs already allocated through ZIP and county, clipped at zero. Tract stock is that year's AFDC state light-duty total allocated by \(R\) shares, not the ZIP's registered fleet. The capacity clip still exists. After the rebuild the maximum historical penetration is 0.665 and no tract is above 1.

The collapse screen is unchanged. A state-year ZIP extract is dropped when its total is under 20% of the previous year and the previous year is at least 500. Some Atlas years are genuinely thin or missing (Minnesota 2020, Oregon 2024, North Carolina 2022, Maine 2019). The stored previous total is the raw total even when the year is dropped, so the next non-collapsed year is kept.

The national refit after the rebuild used `scripts/run.py --force --workers 4 --ram-gb 12` from `manuscript-adoption`, with `PYTHONPATH=src` and permissions outside the sandbox. Inside the sandbox, `ProcessPoolExecutor` dies with `PermissionError` on `SC_SEM_NSEMS_MAX`. The successful run is fingerprint `a5c3417ac88e8d9d`. Adoption gates passed. `result_checks.json` has an empty problem list. Historical rows 845,409 (was 861,724). Forecast rows 2,561,850. Vehicle stock in 2050 sums to 371,309,937. Parent mix: state 508,303 tract-years, ZIP 175,348, county 161,758. The 315 `failed_no_parent` rows match the previous successful run. The adoption gate fails only on `failed_conservation`.

Spot checks of the rebuilt ZIP totals, BEV light-duty, last snapshot of the year: NY 10007 in 2019 is 143 (the stacked file had 12,241); NY 10538 in 2022 is 360 (was 6,769); NY 11369 in 2023 is 1,418 (was 73,220); CO 80249 in 2023 is 2,854 (was 78,749). The New York 2019 ZIP sum is 20,852 against an AFDC Electric total of 23,000. The panel has 61,525 ZIP-years, 2010–2026. Historic years used are 2010–2024.

On the refit S60 rates, the minimum is 0.1800, the maximum is 0.5996, and 4.3% of S60 tracts sit on the floor. Under the stacked ZIP history, 55,940 of 426,975 tract-scenario fits had been on the floor.

Sensitivity was refit after the rebuild. The old sensitivity file was deleted first so a skip by `case_id` could not keep pre-rebuild results. Cases are unchanged: base; income weights 0.25, 0.50, 0.75; education 0, 0.25, 0.50; incentive 0, 0.25, 0.50; midpoint 2032.5, 2037.5, 2042.5; rate pairs (0.12, 0.45), (0.18, 0.60), (0.24, 0.75). The numeric sensitivity summary was not restated. It lives in the archive at `tables/sensitivity/`.

`scripts/run_adoption_results.py` now rebuilds the annual tract file when it is missing or older than the forecast. That was required after the refit. Result figures 50–55 and publication figures 1, 2, 3, 4, 11, 12, 17, and 18 were redrawn from the fixed-midpoint forecast.

## Check-set of published curves

`scripts/plot_locked_midpoint_pages.py` draws the published S60 curve for 198 tracts, 52 states, 17 pages, 12 panels a page, vertical scale 0–100. Selection: five must-include tracts, then, in each state, the lowest published rate, the median rate, the highest rate, and the tract with the highest 2024 penetration. Those pages are the production model. They are not the exploratory fits.

Must-include tracts, and the rest of page 1:

| Panel | Tract | Parent | \(R\) | \(K\) at S60 | Published \(\gamma\) | 2024 penetration |
|---|---|---|---|---|---|---|
| 0 | NY `36061002100` | ZIP | 0.859 | 1.000 | 0.210 | 4.9% |
| 1 | NY `36119006900` | ZIP | 0.822 | 0.998 | 0.180 | 18.8% |
| 2 | NY `36119013104` | ZIP | 0.849 | 1.000 | 0.180 | 22.7% |
| 3 | CO `08014031403` | ZIP | 0.862 | 1.000 | 0.217 | 6.8% |
| 4 | NY `36061000900` | STATE | 0.845 | 1.000 | 0.180 | 15.1% |
| 5 | AL `01097003203` | ZIP | 0.281 | 0.341 | 0.333 | 0.4% |
| 6 | AL `01067030500` | STATE | 0.349 | 0.424 | 0.347 | 0.4% |
| 7 | AL `01101005411` | ZIP | 0.519 | 0.629 | 0.457 | about 0 |
| 8 | AL `01089010904` | STATE | 0.623 | 0.756 | 0.347 | 0.7% |
| 9 | AK `02020000801` | STATE | 0.395 | 0.480 | 0.321 | 0.6% |
| 10 | AK `02170000701` | STATE | 0.442 | 0.536 | 0.321 | 0.6% |
| 11 | AK `02020001702` | ZIP | 0.496 | 0.602 | 0.384 | about 0 |

Page 1 of the published set is `analysis/curves/trials/published_midpoint_locked/page_01.png`. Columns 2 and 3 of row 1 are tracts 69 and 131.04. They look wrong because the published curve sits near 8% in 2024 while the history is at 19% and 23%.

Why the published fit cannot follow them: the midpoint is locked at 2037.5, and for every year before the midpoint a larger rate makes \(f\) smaller. Passing through 23% in 2024 with \(K=1\) and that midpoint would need a rate near 0.09, which is outside [0.18, 0.60]. Every legal rate underpredicts 2021–2024, so the solver stops at 0.18. The status is "ok". The curve family cannot pass through those points. Tract 21 fits, because its 2024 history is 4.9% and the published rate is 0.210. Tract 69's published RMSE is about 0.043. Tract 131.04's is about 0.062. Their EAP guesses are about 0.53, and the published fit walked away from those guesses down to the floor.

Recent history that the later fits are matching:

- Tract 21: 2021 3.0%, 2022 4.6%, 2023 4.8%, 2024 4.9%.
- Tract 69: 2021 8.8%, 2022 12.2%, 2023 14.8%, 2024 18.8%.
- Tract 131.04: 2021 10.4%, 2022 14.1%, 2023 18.4%, 2024 22.7%.
- Broomfield: 2021 2.3%, 2022 3.5%, 2023 4.8%, 2024 6.8%.
- Tract 9 (`36061000900`): 2021 2.3%, 2022 7.0%, 2023 14.9%, 2024 15.1%. The jump then the stall is why a smooth logistic keeps about 1.7 points of error.
- The Alabama and Alaska page-1 tracts are at or under 0.7% in 2024.

## Exploration, in the order it was done

All of these fits hold \(K\) at the tract's S60 ceiling. None of them edit the production fitter. Figures are under `analysis/curves/trials/`. The current comparison, with both curves on each panel, is `analysis/curves/checks/`.

### 1. Fully free rate and fully free midpoint, history only

Bounds were only \(\gamma\in[0.001, 5]\) and midpoint \(\in[1990, 2200]\). No 2050 point.

- Tract 69: \(\gamma=0.328\), midpoint 2028.3, \(f(2024)=19.4\%\), RMSE 0.0048.
- Tract 131.04: \(\gamma=0.353\), midpoint 2027.3, \(f(2024)=23.6\%\), RMSE 0.0055.
- Tract 21 barely moves: \(\gamma=0.220\), midpoint 2036.8.
- Flat tracts push the midpoint out of the century. Alabama `01101005411`: \(\gamma=0.059\), midpoint 2132.7. Alaska `02020001702`: \(\gamma=0.131\), midpoint 2065.9.

Figure: `analysis/curves/trials/history_only_free_rate_and_midpoint.png`. Orange curve. The gray dashed curve is the published fit.

Decision: a fully free midpoint is identified when the history climbs, and it is not identified when the history is a string of zeros. Those zeros send the midpoint decades past 2050. This specification was not adopted.

### 2. Free midpoint, rate limited to [0.18, 0.60], history only

The two Westchester tracts are identical to the fully free fit, because 0.33 and 0.35 are inside the band. The rate limit was not what blocked them.

Flat tracts hit the floor:

- Alabama `01101005411`: \(\gamma=0.18\), midpoint 2058.4, \(f(2050)=11.4\%\) of vehicles, which is 18% of the 63% ceiling. Ninety percent of the ceiling would be in 2071.
- Alaska `02020001702`: \(\gamma=0.18\), midpoint 2053.9, \(f(2050)=19.9\%\) of vehicles, 33% of the 60% ceiling. Ninety percent of the ceiling would be in 2066.

A within-band alternative fits the zeros almost as well and does reach the ceiling. Alabama at \(\gamma=0.45\), midpoint 2036, has RMSE 0.00131 against the floor's 0.00093, and \(f(2050)=62.8\%\). Alaska at the same pair has RMSE 0.00199 against 0.00175, and \(f(2050)=60.1\%\). Nine years of history at 0.3% and 0.6% do not identify the midpoint.

Figure: `analysis/curves/trials/history_only_free_midpoint_rate_limited.png`. Green curve. The user said these look clean. That was not an instruction to replace the production fitter.

### 3. The rate band was kept

The question was whether 0.18–0.60 is a good band, because a vertical cliff and a horizontal line are both unwanted.

Time from 10% of \(K\) to 90% of \(K\) is about \(4.4/\gamma\) years. At 0.18 that is about 24 years, and the steepest year is about 5 percentage points when \(K=1\). At 0.60 it is about 7 years, and the steepest year is about 15 points. A line that is flat from 2010 to 2050 would need a rate near 0.11. A two-year cliff would need a rate near 2. The band avoids both.

The band is not why the flat-history panels missed the ceiling. The history-only optimizer walked to the slow edge because the zeros do not identify the midpoint. Lowering 0.18 would make that slow edge flatter. Decision: do not loosen the rate band in order to reach the ceiling.

### 4. Midpoint limited to [2025, 2045], rate limited, history only

The midpoint is bounded and not fixed. Westchester is unchanged, because those midpoints were already inside the window.

- Alabama `01101005411`: \(\gamma=0.291\), midpoint 2044.9, \(f(2050)=51.2\%\) against \(K=62.9\%\).
- Alaska `02020001702`: \(\gamma=0.251\), midpoint 2045.0, on the edge, \(f(2050)=46.8\%\) against \(K=60.2\%\).

Figure: `analysis/curves/trials/history_only_midpoint_2025_to_2045.png`. The shaded band is 2025–2045. The late-edge midpoint is as close to the ceiling as this history-only objective will go, and it still falls short. That shortfall is what the user flagged on the lower panels of the right-hand column.

### 5. The same bounds, plus a 2050 observation equal to \(K\)

The user said those tracts still miss the 2050 goal and that the construction should be corrected. The correction, still exploratory, adds one observation: year 2050, penetration \(=K\), with the same weight as each historical year.

Equal weight on that single point matters. When the curve is far below \(K\), the 2050 residual dominates a string of zeros. A fast rise after 2024 can still sit on the zeros.

Results:

- Alabama `01101005411`: \(\gamma=0.530\), midpoint 2035.9, historical RMSE 0.0011, \(f(2024)=0.1\%\), \(f(2050)\) equals \(K\).
- Alaska `02020001702`: \(\gamma=0.457\), midpoint 2035.4, RMSE 0.0020, \(f(2024)=0.3\%\), \(f(2050)\) equals \(K\).
- Tract 21 moves to \(\gamma=0.283\), midpoint 2033.6, \(f(2024)=6.3\%\) against a history of 4.9%, \(f(2050)=99\%\).
- Tracts 69 and 131.04 stay at 0.328 and 0.353, midpoints 2028.3 and 2027.3, and already reach \(K\).

Figure: `analysis/curves/trials/both_free_with_2050_ceiling.png`. This is the specification the later comparisons inherit: \(K\) fixed, rate inside [0.18, 0.60], midpoint inside [2025, 2045], residual = historical penetration plus one point at 2050 equal to \(K\).

### 6. Starting the search at 0.40 or at the EAP rate

One thousand S60 tracts, seed `np.random.default_rng(1000)`, at least two historical years. Both searches use the section 5 objective. The midpoint starts at 2035. One search starts at rate 0.40. The other starts at \(\gamma^0\).

They finish in the same place. Every tract has \(|\Delta\gamma|<0.01\) and \(|\Delta\text{midpoint}|<0.5\) year. The largest rate gap is 0.0028. The largest midpoint gap is 0.017 year. Median historical RMSE is 0.00074 either way. 962 of the 1,000 tracts are within 2 percentage points of \(K\) in 2050 either way. The EAP guesses in the sample run from 0.266 to 0.540, mean 0.380. The finished rates have mean 0.422, median 0.430, minimum 0.184, maximum 0.600.

Files: `analysis/curves/trials/starting_rate_0.40_vs_eap_rate.csv` and `.png`.

Decision from that test: once the objective includes the history and the 2050 ceiling, and the midpoint is bounded, the starting rate does not change the finished curve. Using the EAP rate only as the first number handed to the solver does not put the EAP into the result.

### 7. The finished rate does not follow the EAP

On the same 1,000 tracts the correlation between \(R\) and the finished rate is \(-0.34\).

| EAP fifth | Median \(R\) | EAP rate | Finished rate | Median midpoint | Median \(K\) |
|---|---|---|---|---|---|
| Lowest | 0.315 | 0.312 | 0.456 | 2033.9 | 0.382 |
| Second | 0.399 | 0.347 | 0.436 | 2033.8 | 0.484 |
| Middle | 0.465 | 0.375 | 0.414 | 2033.6 | 0.564 |
| Fourth | 0.545 | 0.409 | 0.409 | 2033.7 | 0.661 |
| Highest | 0.661 | 0.458 | 0.398 | 2033.7 | 0.802 |

The median absolute gap between the finished rate and the EAP rate is 0.099. Ten percent of tracts finish within 0.02 of the guess. Sixty-four percent finish faster than the guess. Half a percent sit under 0.19, and 5.2% sit over 0.59.

High-EAP tracts already have more of their adoption in the history, so the climb that remains, with 2050 pinned to a high ceiling, is the slower one. Low-EAP tracts are still near zero, and pinning 2050 to their lower ceiling makes the joint search pick a faster rate. The article's rate guess points the other way.

### 8. Keep the EAP rate unless the history earns a different one

This was a demonstration on the twelve page-1 tracts, not a national rule and not a decision.

Two searches, same objective as section 5:

- Orange. \(\gamma\) locked at \(\gamma^0\). Only the midpoint moves, inside [2025, 2045], starting at 2035.
- Green. Both \(\gamma\) and the midpoint move. The green search in the figure was started at rate 0.40 and midpoint 2035. The 1,000-tract test says starting at \(\gamma^0\) finishes in the same place.

The comparison error is the historical root-mean-square error. The 2050 point is in the search and is left out of this error, so a curve is not rewarded for hitting the ceiling if it misses the registrations. The figure replaces the EAP rate when the green error is lower by at least 1 percentage point of penetration. That threshold was chosen so the two Westchester climbs replace the guess and the flat tracts do not. It is a display rule. It is not the decision of which curve to use.

| Tract | Decision at 1 point | EAP \(\gamma\) | EAP midpoint | EAP historical RMSE | Joint \(\gamma\) | Joint midpoint | Joint historical RMSE | EAP \(f(2024)\) | Joint \(f(2024)\) | History 2024 |
|---|---|---|---|---|---|---|---|---|---|---|
| `36061002100` | keep | 0.541 | 2028.8 | 0.0132 | 0.283 | 2033.6 | 0.0064 | 6.9% | 6.3% | 4.9% |
| `36119006900` | replace | 0.525 | 2026.4 | 0.0198 | 0.328 | 2028.3 | 0.0048 | 22.4% | 19.4% | 18.8% |
| `36119013104` | replace | 0.536 | 2025.9 | 0.0217 | 0.353 | 2027.3 | 0.0055 | 26.9% | 23.6% | 22.7% |
| `08014031403` | keep | 0.542 | 2028.6 | 0.0043 | 0.390 | 2030.7 | 0.0012 | 7.6% | 6.9% | 6.8% |
| `36061000900` | keep | 0.535 | 2026.9 | 0.0170 | 0.530 | 2027.0 | 0.0170 | 17.2% | 17.2% | 15.1% |
| `01097003203` | keep | 0.298 | 2037.0 | 0.0017 | 0.538 | 2032.0 | 0.0003 | 0.7% | 0.5% | 0.4% |
| `01067030500` | keep | 0.327 | 2036.9 | 0.0012 | 0.461 | 2034.0 | 0.0002 | 0.6% | 0.4% | 0.4% |
| `01101005411` | keep | 0.398 | 2037.1 | 0.0015 | 0.530 | 2035.9 | 0.0011 | 0.3% | 0.1% | 0 |
| `01089010904` | keep | 0.441 | 2034.4 | 0.0002 | 0.461 | 2033.9 | 0.0003 | 0.8% | 0.8% | 0.7% |
| `02020000801` | keep | 0.346 | 2036.0 | 0.0006 | 0.417 | 2034.2 | 0.0005 | 0.7% | 0.7% | 0.6% |
| `02170000701` | keep | 0.366 | 2035.6 | 0.0005 | 0.417 | 2034.2 | 0.0006 | 0.8% | 0.8% | 0.6% |
| `02020001702` | keep | 0.388 | 2036.6 | 0.0020 | 0.457 | 2035.4 | 0.0020 | 0.5% | 0.3% | 0 |

Figure: `analysis/curves/trials/keep_eap_rate_unless_history_improves.png`. Table: `keep_eap_rate_unless_history_improves.csv` in the same folder.

The arithmetic behind the two replacements and the keeps:

Tract 69. Locking \(\gamma=0.53\) puts the midpoint at 2026.4 and \(f(2024)=22.4\%\), against 18.8%. The steepest year of a logistic is \(K\gamma/4\), about 13 points in one year. The registrations gain about 3 points a year. Freeing the rate gives \(\gamma=0.33\), midpoint 2028.3, steepest year about 8 points, \(f(2024)=19.4\%\). The historical error falls from 2.0 points to 0.5. From 2028 to 2050 the exponent is about 7, so the curve still meets the ceiling. Tract 131.04 is the same pattern: the locked rate is pushed against the early edge of the window and still overshoots 2024 (26.9% against 22.7%). The joint rate 0.35 at midpoint 2027.3 passes through 23.6%.

Tract 21. The joint search does fit better, 1.3 points down to 0.6, which is a gain of 0.7. Under the 1-point display rule the EAP rate stays. The gain is real and smaller than the Westchester gains.

Tract 9. Both searches land on \(\gamma=0.53\) and a midpoint of 2027. The series jumps and then stalls, and a logistic with one slope cannot follow both. The error stays 1.7 points. The EAP guess and the history want the same rate.

The Alabama and Alaska tracts. Both a slow EAP rate with a midpoint near 2036–2037 and a faster rate with an earlier midpoint are under 1% through 2024, and both are pulled onto \(K\) by 2050. For Alabama `01097003203`, \(\gamma=0.30\) and midpoint 2037 gives \(f(2024)\approx 0.7\%\) and \(f(2050)\approx 0.33\) against \(K=0.34\). The joint search prefers \(\gamma=0.54\) and midpoint 2032, and the historical error only moves from 0.2 points to 0.0. The zeros cannot see the climb that happens after 2024. That is why the EAP rate survives there, and why a national comparison has to report the error rather than assume the joint search is better.

One historical level cannot pin both parameters. Moving the midpoint later lowers \(f\) in every earlier year. Raising the rate does the same while the year is still before the midpoint. A climbing series can tell those apart. A series near zero cannot.

## Decisions that are still open

- Whether the national model keeps the EAP rate everywhere, uses the joint rate everywhere, or keeps the EAP rate only where the historical errors are close.
- What "close" means. One percentage point was a page-1 display rule. It is not a chosen threshold.
- Whether the midpoint window, the 2050 observation, and either search replace the production fitter. They have not.
- Whether the 2050 observation should have the same weight as one historical year. That is what every exploratory fit with a target used. A different weight would be a new specification.
- County Atlas files for Montana, Tennessee, and Virginia were not rebuilt. Washington and Wisconsin still have no ZIP parent.
- Sensitivity numbers after the rebuild were not summarized for the writing.
- No commit was requested for this exploration.

## Method the national comparison must run

Read \(R_i\), \(K_{i,S}\), and the scenario from the live `tract_adoption_forecast.parquet`. Read historical penetration from the live `historical_tract_adoption.parquet`. Do not refit \(\alpha_S\), the EAP, or the fleet. Do not overwrite those files or the archive.

For every tract and every scenario \(S\) in the YAML:

\[
f(y)=\frac{K}{1+\exp[-\gamma(y-y_{\mathrm{half}})]},
\qquad
\gamma^0=\gamma_{\min}+(\gamma_{\max}-\gamma_{\min})R.
\]

\(\gamma_{\min}\) and \(\gamma_{\max}\) come from `config/methodology.yaml` (0.18 and 0.60). The midpoint window is 2025 to 2045. It is an exploration bound. Do not write it into `methodology.yaml`.

Both searches minimize

\[
\sum_{y\in\mathrm{history}}\bigl(f(y)-p_y\bigr)^2+\bigl(f(2050)-K\bigr)^2.
\]

- Joint search. Free parameters \(\gamma\in[\gamma_{\min},\gamma_{\max}]\) and \(y_{\mathrm{half}}\in[2025, 2045]\). Start at \(\gamma^0\) and midpoint 2035.
- Midpoint-only search. \(\gamma\) locked at \(\gamma^0\). Free parameter \(y_{\mathrm{half}}\in[2025, 2045]\). Start at 2035.

Tracts with fewer than two historical years are recorded as insufficient history and are not given a fitted curve.

The reported error of each search is the historical root-mean-square error, with the 2050 point left out. Also report \(f(2024)\), \(f(2030)\), \(f(2040)\), \(f(2050)\), the rate, and the midpoint, for both searches, and the differences. Add the drop in historical RMSE (midpoint-only minus joint) so a later threshold can be applied without refitting. Do not choose a threshold. Do not write a "selected" curve. Do not change `logistic.py` or the YAML.

Before trusting the national file, the twelve page-1 tracts at S60 must match the table in section 8 within 0.01 on each rate and 0.5 year on each midpoint. The figure's joint search was started at 0.40 rather than at \(\gamma^0\). The 1,000-tract test says those starts agree inside that tolerance.

Write the tract-scenario table under `analysis/curves/`. Write the error summary under `analysis/findings/curve_errors.md`. A national run needs `ProcessPoolExecutor` outside the sandbox (`PermissionError: SC_SEM_NSEMS_MAX` otherwise). The venv is `/Users/vabdelno/Developer/New Methodology/.venv`, Python 3.11. Run from `manuscript-adoption` with `PYTHONPATH=src`. Workers 4, and the same 12 GB budget the adoption run used.

The summary to bring back is the error of the two searches: the distribution of both historical RMSE values, the distribution of their difference, the share of tract-scenarios where the joint search lowers the error by at least 1 percentage point, the share where the two rates differ by more than 0.05, and the same shares at S60 alone. Also the absolute gap between the two curves at 2024, 2030, 2040, and 2050. S60 is the scenario the figures used. The file itself covers every scenario, because \(K\) changes the fit and \(\gamma^0\) does not.
