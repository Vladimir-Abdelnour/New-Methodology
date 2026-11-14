# Residential Tariff Verification for Appendix B Utilities

## Executive summary

I completed a traceable tariff-screening dataset for **100 unique utilities from the 215-utility Appendix B study universe**, expanding multi-jurisdiction cases into **103 tariff-jurisdiction/rate-zone rows** where a single EIA utility cannot defensibly be represented by one tariff record.

The resulting utility-level classification is:

| Verification result | Utilities | Interpretation |
|---|---:|---|
| **Yes** | **74** | Positive evidence of a current residential TOU tariff, EV-specific rate, or still-operative legacy residential TOU tariff |
| **No** | **3** | Current official evidence was sufficiently strong to conclude that no residential TOU/EV-specific tariff was identified |
| **Unknown** | **23** | Evidence was insufficient to establish either presence or absence |
| **Total** | **100** | Unique Appendix B utilities assessed |
| **EV-specific field = Yes** | **27** | A distinct EV rate, EV meter option, tariff rider, or closely tariff-like EV pricing program was positively identified |

The most important methodological choice is that **absence from WattBuy or another secondary database is not treated as evidence that a utility has no TOU tariff**. A secondary-source positive can establish provisional presence, but a negative classification requires stronger official evidence. This is why the final dataset contains only three `No` classifications and 23 `Unknown`s rather than converting missing database entries into false negatives.

The research also confirms that Nate's concern cannot be reduced to a single national "TOU schedule." Verified utilities use materially different timing structures. Portland General Electric currently uses a weekday **17:00–21:00** peak and **21:00–07:00** off-peak interval; Seattle City Light uses **17:00–21:00 Monday–Saturday** with **00:00–06:00** off-peak; Public Service Company of Oklahoma uses a summer weekday **14:00–19:00** peak; and AEP Ohio uses **14:00–18:00 in summer but 06:00–09:00 in winter**. citeturn10search2turn11search0turn11search6turn17search2

That heterogeneity is actually useful for your paper. It supports a Level-2 treatment in which tariffs are characterized as **real-world temporal incentives** rather than used to replace the EVI-Pro charging model. In the verified examples, many summer on-peak periods overlap substantially with your independently established 12:00–20:00 high-demand window, but not identically—for example, Imperial Irrigation District uses **16:00–21:00**, while Con Edison has materially broader TOU treatment and distinct EV-related metering arrangements. citeturn19search0turn14search11

### Downloadable research files

[Download the Excel workbook](sandbox:/mnt/data/Residential_Tariff_Verification_100_Utilities_2026-10-05.xlsx)

[Download the CSV](sandbox:/mnt/data/Residential_Tariff_Verification_100_Utilities_2026-10-05.csv)

The Excel workbook contains separate sheets for **Detailed Verification, Utility Summary, Coverage Summary, Conflicts, Source Log, and Methods**. The CSV contains the complete 103-row jurisdiction-level table.

## Scope and verification method

The starting population is the Appendix B utility list supplied with the manuscript. The research sample contains 100 unique EIA utility IDs. Where an EIA reporting entity spans materially different tariff jurisdictions, the dataset preserves the EIA ID but creates separate tariff-jurisdiction rows rather than pretending that one corporate rate applies everywhere.

That distinction matters in practice. Appalachian Power, for example, has separately identifiable Virginia and West Virginia EV pricing arrangements; Indiana Michigan Power's publicly verified PEV tariff material applies specifically to Michigan, so the Indiana jurisdiction is retained separately as unresolved; and Versant Power's Maine service is divided into Bangor Hydro and Maine Public District rate territories. citeturn20search13turn20search14turn19search7turn9search2

### Evidence hierarchy

The research applied the following hierarchy:

**Official utility tariff/rate page or regulator material → official program page → public WattBuy tariff record → other current secondary tariff reconstruction.**

Genability was not used as a systematic source because its live tariff catalog requires authenticated access. That omission is recorded rather than silently substituting Genability-like information from another source.

The classification rules are intentionally asymmetric:

- **Yes** requires positive evidence that a residential TOU or EV-specific pricing arrangement exists. A current official source is preferred, but a traceable positive WattBuy record is retained at lower confidence when primary documentation was not captured.
- **No** requires strong current official evidence. Failure to find a tariff in a database is never by itself classified as `No`.
- **Unknown** means exactly that: this research did not obtain sufficient evidence to establish the answer. It does not imply a flat residential rate.

For tariff schedules, hours are recorded in **local clock time**. Seasonal distinctions, weekdays, weekends, holidays, and enrollment restrictions are retained when the source makes them explicit. When an official page confirmed a tariff but did not expose its hourly schedule in machine-readable webpage text, the workbook leaves the detailed interval blank or qualifies the confidence rather than guessing.

Every source field in the output carries a **capture date of October 5, 2026**. Explicit effective dates are recorded separately when published by the utility or regulator; otherwise the workbook says that the record was current as captured rather than manufacturing an effective date.

```mermaid
flowchart LR
    A[Appendix B utility and EIA ID] --> B[Identify tariff jurisdiction]
    B --> C[Search official utility or regulator source]
    C --> D{Current residential TOU or EV rate positively identified?}
    D -->|Yes| E[Record tariff code, dates, periods, enrollment status]
    D -->|No or unclear| F[Cross-check WattBuy and other public tariff sources]
    F --> G{Positive secondary evidence?}
    G -->|Yes| H[Classify Yes with lower confidence]
    G -->|No or missing| I[Retain Unknown]
    C --> J{Official evidence clearly establishes absence?}
    J -->|Yes| K[Classify No]
    E --> L[Check jurisdiction and lifecycle]
    H --> L
    K --> L
    L --> M[Log conflicts and source URLs]
```

This conservative workflow is important for municipal utilities and cooperatives because many have minimal public tariff indexing. It also prevents a common research error: treating "not found in URDB/WattBuy" as synonymous with "flat rate."

## Detailed verification findings

The attached table should be treated as the authoritative detailed output rather than reproducing all 103 rows in the report. The examples below illustrate the range of findings and the level of detail available.

| EIA ID | Utility / jurisdiction | TOU or EV tariff | Representative timing | EV-specific? | Confidence |
|---:|---|---|---|---|---|
| 803 | Arizona Public Service, AZ | **Yes** | Residential TOU 16:00–19:00 weekdays; EV plan includes 23:00–05:00 overnight period | **Yes** | High |
| 16572 | Salt River Project, AZ | **Yes** | Current general TOU 18:00–21:00; legacy EV plan uses overnight super-off-peak | **Yes, legacy** | High |
| 24211 | Tucson Electric Power, AZ | **Yes** | Summer 15:00–19:00; winter 06:00–09:00 and 18:00–21:00 weekdays | Not independently established | High |
| 15248 | Portland General Electric, OR | **Yes** | Peak 17:00–21:00 weekdays; off-peak 21:00–07:00 plus weekends/holidays | No distinct EV tariff verified | High |
| 16868 | Seattle City Light, WA | **Yes** | Peak 17:00–21:00 Mon–Sat; off-peak 00:00–06:00 | No distinct EV tariff verified | High |
| 14006 | AEP Ohio, OH | **Yes** | Summer 14:00–18:00; winter 06:00–09:00 | No distinct EV tariff verified | High |
| 15473 | PNM, NM | **Yes** | General TOU plus Whole Home EV pilot; EV discount period 22:00–05:00 | **Yes** | High |
| 24590 | Unitil, NH | **Yes** | Mid-peak 06:00–15:00; on-peak 15:00–20:00; off-peak 20:00–06:00 | **Yes** | High |
| 2548 | Burlington Electric, VT | **Yes** | General TOU seasonal; EV charging-credit window extends through overnight/off-peak hours | **Yes** | High |
| 733 | Appalachian Power, VA/WV | **Yes** | Virginia Smart TOU plus separately verified overnight EV tariff treatment in VA/WV | **Yes** | High |
| 1015 | Austin Energy, TX | **No** | Standard residential tariff is not TOU; EV program is managed charging rather than a tariff | No | High |
| 5416 | Duke Energy Carolinas, NC | **Unknown** | Current official material found, but an open residential TOU schedule was not conclusively established | Unknown | Low–Medium |

APS's official residential materials directly identify its current TOU offerings and the EV Overnight plan, while the EV structure provides a specifically discounted overnight charging period. TEP likewise publishes geographically applicable summer and winter TOU windows rather than one year-round peak interval. citeturn0search2turn0search12turn0search10

PNM provides a particularly useful example for your paper because the official rate catalog contains residential TOU pricing while its EV material separately identifies a **Whole Home EV** pilot with a discounted **22:00–05:00** interval. That cleanly illustrates the distinction between a general residential TOU tariff and an EV-targeted rate design. citeturn13search1turn13search3turn13search11

Unitil similarly publishes both whole-house and EV-specific TOU structures, with the current New Hampshire framework dividing weekdays into **06:00–15:00 mid-peak, 15:00–20:00 on-peak, and 20:00–06:00 off-peak**, while weekends and designated holidays are off-peak. citeturn15search0turn15search1turn15search2

BGE is another direct EV-specific example: its official EV material describes a separately metered residential vehicle-charging TOU option that allows the rest of the residence to remain on the ordinary household rate. The exact current hourly periods were not reliably exposed in the captured webpage text, so the workbook records presence at high confidence but does not fabricate an hourly schedule. citeturn8search6

Burlington Electric's current tariff information is especially timely: its FY2027 rates apply to bills rendered on or after **October 1, 2026**, and its residential time-of-use structure coexists with an EV charging credit/rate mechanism intended to shift charging into designated hours. citeturn17search0turn17search1

### What the distribution means for the paper

A strong pattern emerges from the high-confidence examples: **late-afternoon and early-evening summer price signals are common, but there is substantial variation in start time, end time, winter treatment, and overnight incentives**. PGE uses 17:00–21:00; Seattle uses 17:00–21:00 but applies peak pricing Monday through Saturday; PSO uses 14:00–19:00 during its summer season; and AEP Ohio shifts its relevant high-price period from afternoon in summer to morning in winter. citeturn10search2turn11search0turn11search6turn17search2

That finding supports, rather than undermines, your existing peak-period analysis. **As an inference from the verified schedules**, many tariffs provide a price signal that overlaps at least part of your 12:00–20:00 summer system-peak window, but the tariff structures are too heterogeneous to justify assuming that every utility induces the same delayed-charging profile. The most defensible Level-2 use is therefore to quantify **presence and temporal alignment**, not to claim that `max_delay` is literally caused by a particular TOU schedule. citeturn10search2turn11search6turn17search2turn19search0

There is also clear evidence that "EV rate exists" must be separated from "EV charging management exists." Austin Energy is the clearest example from this pass: its current official residential rate structure does not establish a residential TOU tariff, while its EV offerings include managed-charging mechanisms. Conflating those would incorrectly turn a control program into a retail tariff. citeturn1search2turn1search18

## Conflicts, lifecycle issues, and limitations

The workbook contains a dedicated `Conflicts` sheet because several cases demonstrate why secondary databases cannot simply be accepted without reconciliation.

**Austin Energy — resolved.** The earlier screening suggested tariff ambiguity, while the WattBuy result indicated fixed residential pricing. The current official Austin material supports the latter interpretation: ordinary residential electricity pricing is not a residential TOU tariff, and EV Power Partner is a managed-charging program rather than a time-varying retail rate. Austin is therefore classified `No` for current residential TOU/EV-specific tariff presence under the definition used here. citeturn1search2turn1search18

**Rhode Island Energy — resolved in favor of the official source.** Third-party material had created ambiguity around residential Schedule A-16. The current official tariff catalog identifies A-16 as basic residential service rather than a residential TOU schedule, so the dataset uses the official result. citeturn6search3turn6search5

**Cleco and PPL — unresolved primary-source conflicts.** The earlier source set and the current public WattBuy screening disagree about residential TOU availability. Positive secondary evidence is preserved rather than discarded, but these rows remain candidates for direct tariff/commission-document reconciliation before a publication statistic is calculated solely from high-confidence records. The exact conflicting evidence and URLs are retained in the workbook's `Conflicts` and `Source Log` sheets.

**Salt River Project — tariff lifecycle matters.** SRP's legacy residential EV price plan continues to matter for existing enrolled customers but is no longer open to new enrollment; SRP simultaneously has currently available general residential time-based pricing. Therefore, a binary "EV tariff yes/no" field alone would lose important information. The workbook separately records tariff presence and enrollment status. citeturn0search0turn0search5

**Maui Electric/Hawaiian Electric — another lifecycle case.** Hawaiian Electric closed Shift and Save to new enrollment while allowing existing participants to remain, and the Maui-specific EV schedule was terminated effective in 2026. The detailed row therefore distinguishes an operative legacy TOU arrangement from the absence of a currently open EV-specific rate. citeturn4search0turn4search13

**Jurisdiction mismatches require attention.** Appendix B is an EIA-entity list, not a tariff-jurisdiction database. Appalachian Power requires separate Virginia and West Virginia treatment; Indiana Michigan Power's verified PEV tariffs in this pass were Michigan-specific; and the JCP&L Appendix record carries a state field that should not be used as the tariff jurisdiction without correction. The workbook preserves the original Appendix state for traceability and provides a distinct `Tariff_Jurisdiction` field wherever the distinction has been resolved. citeturn20search13turn20search14turn19search7

The principal remaining limitation is that **74 `Yes` does not mean 74 utilities have been independently confirmed from official tariff PDFs**. Some of those positive findings rely on public WattBuy evidence and are intentionally assigned lower confidence. The result should therefore be described as **74 utilities with positive evidence**, not "74 officially verified utilities," unless the manuscript statistic is restricted to the high-confidence subset.

Similarly, `Unknown` should never be reported as "flat rate." For example, the research found current Duke Energy Carolinas and Duke Energy Progress material but did not obtain a sufficiently clear current open residential TOU tariff schedule from the accessible official sources, so both are retained as unresolved rather than forced into `No`. citeturn20search0turn20search6

A few utility schedules are published principally in tariff PDFs or graphical rate cards rather than as accessible webpage text. Where those detailed hours were not directly verifiable in this pass, the Excel cells are intentionally blank or qualified. That makes the dataset less complete than a hand-transcribed tariff docket, but substantially more defensible than filling gaps by inference.

## Deliverable structure and how to use it

The Excel workbook is designed so that the evidence can be audited row by row rather than treated as a black-box classification.

[Download the detailed Excel workbook](sandbox:/mnt/data/Residential_Tariff_Verification_100_Utilities_2026-10-05.xlsx)

[Download the machine-readable CSV](sandbox:/mnt/data/Residential_Tariff_Verification_100_Utilities_2026-10-05.csv)

The main `Detailed Verification` sheet contains:

| Field | Purpose |
|---|---|
| `EIA_ID` | Links directly back to Appendix B |
| `Utility_Name` | Study utility name |
| `Appendix_B_State` | Preserves the original manuscript state field |
| `Tariff_Jurisdiction` | Actual rate jurisdiction used in verification |
| `Rate_Zone` | Separate district or tariff area where needed |
| `Residential_TOU_or_EV_Tariff` | Yes / No / Unknown |
| `Tariff_Name_or_Code` | Current or relevant schedule name/code |
| `Effective_Date_or_Period` | Effective date, current period, or lifecycle qualifier |
| `Seasonal_Weekday_Peak_Windows` | On-peak interval(s) in local time |
| `Off_Peak_Windows` | Off-peak/super-off-peak interval(s) |
| `EV_Specific_Rate_Exists` | Separate EV-pricing indicator |
| `Enrollment_Status` | Open, legacy/existing-only, pilot, or unknown |
| `Primary_Official_Source_URL` | Utility/PUC/regulator source |
| `Secondary_Source_URL` | WattBuy or other secondary source |
| `Source_Capture_Date` | October 5, 2026 for this research pass |
| `Confidence` | Evidence-strength assessment |
| `Verification_Notes` | Ambiguities, jurisdiction issues, and caveats |

The separate `Source Log` makes source auditing easier because URLs are broken out rather than buried solely in long cells. `Conflicts` isolates contradictory evidence. `Methods` preserves the classification rules so that the next tranche of utilities can be processed consistently rather than redefining "TOU exists" midway through the dataset.

For the manuscript, I would **not** collapse this immediately to a simple yes/no tariff dummy. A more informative publication-facing table would distinguish at least:

**Open residential TOU**, **open EV-specific rate**, **legacy/closed TOU or EV rate**, **no verified time-varying residential tariff**, and **unknown**.

That is especially important because tariff availability and enrollment availability are not synonymous. Hawaiian Electric and SRP demonstrate this directly, while utilities such as Unitil and PNM demonstrate the opposite case—actively identifiable EV-oriented time-varying pricing. citeturn4search0turn0search0turn15search2turn13search11

## Recommendations for completing the national tariff layer

- **Finish the unresolved utilities before calculating a headline national percentage.** The next priority should be the 23 `Unknown` utilities and the lower-confidence positive rows, especially utilities where current official pages were found but the actual tariff schedule was not captured. This is much more valuable than re-checking already high-confidence cases such as APS, PGE, Seattle City Light, Unitil, PNM, or AEP Ohio. citeturn0search12turn10search2turn11search0turn15search2turn13search11turn17search2

- **Process the remaining 115 Appendix B utilities with the same asymmetric rule.** A positive current secondary tariff record can be retained as provisional `Yes`, but an apparent absence should stay `Unknown` until an official tariff catalog, commission filing, or sufficiently comprehensive utility rate page establishes otherwise. This will prevent the national result from being biased downward simply because small cooperatives and municipal utilities are poorly represented in commercial databases.

- **Use the tariff data to measure temporal alignment, not to retrofit tariffs into EVI-Pro.** Once the full table is mature, the most defensible Level-2 statistic is the share of utilities—and, ideally, population or EV-load-weighted share of service territories—whose summer residential on-peak period overlaps your independently defined **12:00–20:00** system-peak window. The verified examples already show substantial but nonuniform overlap: PGE 17:00–21:00, Seattle 17:00–21:00, PSO 14:00–19:00, AEP Ohio 14:00–18:00 in summer, and IID 16:00–21:00. citeturn10search2turn11search0turn11search6turn17search2turn19search0

That framing would let the paper make a much stronger claim without implying something EVI-Pro does not do: **actual U.S. residential rate structures commonly provide temporal incentives that overlap the hours independently identified as summer system-peak hours, while the diversity of rate windows supports treating managed charging as a behavioral sensitivity rather than assuming one universal tariff-driven charging schedule.** This is an inference from the verified tariff sample and should be tested quantitatively after the remaining utility records are completed.