# Current Residential TOU and EV Tariff Verification for the Remaining Appendix B Utilities

## Executive summary

I completed the research pass against the **115 remaining Appendix B utility IDs**, treating “remaining” as **Appendix B rows 101–215** because the prior 100-utility research artifact itself was not available in the active session. Appendix B is the source of the EIA-ID-to-utility mapping used here. fileciteturn0file0L1687-L1709

Because several Appendix entities serve more than one state, the 115 utility IDs expand to **129 utility-jurisdiction rows**. The final research classification is:

| Research result | Utility-jurisdiction rows |
|---|---:|
| **Yes — residential TOU/time-varying or EV-specific tariff identified** | **53** |
| **No / N/A — no residential TOU identified, or entity is not the applicable retail energy utility** | **23** |
| **Unknown — insufficient evidence to responsibly say Yes or No** | **53** |
| **Total** | **129** |

The confidence assessment is deliberately stricter than the Yes/No classification:

| Confidence | Utility-jurisdiction rows | Meaning |
|---|---:|---|
| **Verified** | **31** | Current primary utility/state/PUC evidence established the material rate structure and timing or established that the entity is not applicable. |
| **Partial** | **46** | Rate existence is credible, but one or more requested details—usually the current tariff PDF, exact clock periods, effective date, or jurisdiction applicability—still needs archival confirmation. |
| **Unresolved** | **52** | I could not responsibly determine current residential tariff status from the material surfaced. |

At the **115-utility level**, 29 utilities are fully Verified across the researched jurisdiction row(s), 38 are Partial, and 48 still have at least one Unresolved jurisdiction.

The most important result for your paper is already quite clear. **Actual utility time-varying rates frequently place their expensive period inside or substantially overlapping your independently defined 12:00–20:00 summer peak-demand window.** Examples include Toledo Edison at 14:00–18:00, United Illuminating at 12:00–20:00, Alabama Power at 13:00–19:00 in summer, Dominion Virginia at 15:00–18:00 in summer, Tucson Electric Power at 15:00–19:00 in summer, Georgia Power at 14:00–19:00 in summer, and El Paso Electric Texas at 14:00–19:00 in summer. citeturn22search4turn4search12turn6search2turn7search5turn12search2turn20search6turn21search0

That matters because it gives you a much cleaner Level-2 argument than “tariffs are omitted”: **the tariff characterization independently demonstrates that many real retail rate structures provide an economic signal to move charging away from substantially the same afternoon/evening interval that your grid-data analysis identifies as system-critical.** It does not mean `max_delay` is tariff optimization; it means the direction of your managed-charging scenario is empirically aligned with a substantial class of real tariff signals.

The complete working files are:

**[Download the full Excel workbook](sandbox:/mnt/data/AppendixB_Remaining_115_Residential_Tariff_Verification_2026-10-05.xlsx)**

**[Download the full CSV](sandbox:/mnt/data/AppendixB_Remaining_115_Residential_Tariff_Verification_2026-10-05.csv)**

The Excel file contains the full 129-row utility-jurisdiction table, source registry, unresolved-only sheet, utility rollup, methods, effective-date notes, EV eligibility, explicit timing where recovered, and recommended closure action.

## Scope and research method

The classification uses a hierarchy rather than treating a search-engine result as equivalent to a filed tariff.

**Primary evidence** was preferred: utility rate schedules, current tariff pages, PUC/state tariff information, utility program pages tied directly to a rate, and utility-linked current URDB records. For example, FirstEnergy's current Ohio page explicitly states that Toledo Edison residential customers with eligible smart meters can enroll in its PUCO-approved Time-of-Day Option and gives the three time periods directly. citeturn22search4 Chugach's utility site directly identifies its current TOU pilot and its 09:00–21:00/21:00–09:00 split. citeturn18search14turn18search10 Central New Mexico Electric gives its summer and winter periods directly on its electric-rate page. citeturn16search0

**Secondary evidence**—primarily WattBuy, URDB, and commercial/current rate aggregators—was retained when it added information or when a primary tariff page could not be fully parsed. It is flagged as Partial rather than silently elevated to primary-source status. Central Maine Power is a good example of the preferred cross-check: current CMP material establishes its optional technology/rate offerings while a current URDB record points back to CMP's A-TOU tariff. citeturn16search9turn17search13

**“No” is not inferred merely from a failed search.** A utility is classified Unknown when absence cannot be demonstrated. This is why there are still 53 Unknown rows: a small municipal or cooperative utility with a poorly indexed tariff book should not be coded “flat rate” simply because Google did not surface a TOU page.

**Texas distribution utilities are treated differently.** AEP Texas, Oncor, and CenterPoint are transmission/distribution utilities in competitive retail territory. A time-varying *energy* price generally belongs to the customer's Retail Electric Provider rather than the TDU. AEP Texas's current rate material, for example, is a transmission/distribution tariff rather than a bundled retail energy tariff. citeturn17search15 Counting that as “AEP Texas has no tariff signal” would therefore be analytically misleading.

**Wholesale-only and non-retail entities are not forced into the residential-tariff denominator.** Deseret Generation & Transmission, East Kentucky Power, and the Massachusetts Bay Transportation Authority are examples where a direct residential retail tariff is not the appropriate object of analysis.

All “current” classifications are as of **October 5, 2026**. Where a future tariff change was identified, it was not substituted for the presently effective schedule. For example, West Penn Power's present Pennsylvania TOU schedule remains the 14:00–21:00 weekday peak / 23:00–06:00 super-off-peak structure; a proposed 2027 modification is separately noted rather than back-applied to 2026. citeturn9search1turn9search2turn9search3

## Detailed tariff verification table

The table below is the report-level version. The workbook contains additional fields for evidence notes, obstacles, URLs, aliases, and recommended next actions.

| App. | EIA ID | Utility / jurisdiction | Finding | Current tariff structure and timing | Traceability |
|---:|---:|---|---|---|---|
| 101 | 17698 | SWEPCO — Arkansas | **Yes / Partial** | Optional residential TOU. Summer July–September weekdays approximately **13:01–19:00 on-peak**; all other hours off-peak. AMI and voluntary enrollment reported. | Current secondary verification; primary tariff should be archived. citeturn0search0turn0search10 |
| 101 | 17698 | SWEPCO — Louisiana | **Yes / Partial** | Residential TOU pilot plus PEV Rider. May–Oct super-on-peak **15:00–19:00**; 23:00–05:00 off-peak. Winter TOU also retains 23:00–05:00 off-peak. PEV rider specifically rewards overnight charging. | LPSC docket/rate evidence independently corroborated. citeturn0search0turn0search10 |
| 101 | 17698 | SWEPCO — Texas | **Unknown / Unresolved** | No utility-specific residential EV/TOU energy tariff was conclusively established. Texas retail-supplier structure must be separated from distribution service. | Check SWEPCO Texas tariff plus REP market separately. citeturn0search0 |
| 102 | 17718 | Southwestern Public Service / Xcel — Texas | **Yes / Partial** | IV-3 residential TOU. Summer Jun–Sep weekdays approximately **13:00–19:00 peak**; 19:00–13:00 next day and weekends off-peak. | Current 2026 rate cross-check. citeturn0search12 |
| 102 | 17718 | Southwestern Public Service / Xcel — New Mexico | **Unknown / Unresolved** | Current NM residential TOU/EV schedule not conclusively recovered. | Inspect Xcel NM tariff book/NMPRC. |
| 103 | 17874 | City of St. George — Utah | **Unknown / Unresolved** | Current 2026 utility material was found, but no residential TOU/EV tariff could be verified. | `https://apps.sgcityutah.gov/inserts/` citeturn22search9 |
| 104 | 18085 | South Central Power — Ohio | **No / Verified** | Current residential schedule effective **April 1, 2026**; no residential TOU/EV schedule identified in the reviewed current tariff index. | Primary utility schedule. citeturn0search11 |
| 105 | 18206 | Strawberry Electric Service District — Utah | **Unknown / Unresolved** | No current residential TOU/EV rate could be conclusively established. | Inspect current district rate ordinance/tariff. |
| 106 | 18454 | Tampa Electric — Florida | **Yes / Partial** | **Energy Planner** residential time-varying pricing. Uses high/medium/low price periods and can incorporate eligible Level-2 EV charging control; exact 2026 clock table still needs tariff archival. | Utility Energy Planner/current-rate material. citeturn1search1turn1search3 |
| 107 | 18643 | Tennessee Valley Electric Cooperative — Tennessee | **Unknown / Unresolved** | Official rate page found, but indexed material was insufficient to establish current residential TOU/EV status. | `https://www.tvec.com/rates-charges.html` citeturn22search10turn22search11 |
| 108 | 18805 | Town of Thatcher — Arizona | **No / Partial** | Current town/local information and secondary cross-check indicate fixed residential pricing; no TOU/EV tariff identified. | Secondary/local-rate evidence. citeturn1search15turn1search0 |
| 109 | 1892 | Bluebonnet Electric Cooperative — Texas | **No / Verified** | Current residential structure uses wholesale-power/service components without a residential clock-based TOU rate; secondary source agrees. | `https://wattbuy.com/en/utility/texas/bluebonnet-electric-coop-inc/` citeturn2search12turn2search8turn2search10 |
| 110 | 18997 | Toledo Edison — Ohio | **Yes / Verified** | FirstEnergy **Time-of-Day Option (Residential), Rider GEN**. Midday peak **14:00–18:00**, shoulder 06:00–14:00 and 18:00–20:00 weekdays, all remaining hours off-peak. Smart meter and utility generation supply required. | `https://www.firstenergycorp.com/help/smart-meters/oh-smartmeter/time-varying-rate-option.html` citeturn22search4 |
| 111 | 19108 | Tideland EMC — North Carolina | **Yes / Verified** | Residential TOU Rates 2/4 effective **Apr. 1, 2026**. Winter Oct. 16–Apr. 15 peak **06:00–08:00**; summer Apr. 16–Oct. 15 peak **15:00–18:00**; other hours off-peak. | Official current utility material. citeturn2search0turn2search4turn2search9 |
| 112 | 19131 | Trinity Public Utilities District — California | **Unknown / Unresolved** | No current residential TOU/EV schedule conclusively recovered. | Inspect current Trinity PUD rate book/board-approved schedules. |
| 113 | 19156 | Powder River Energy — Wyoming | **Yes / Partial** | Utility currently lists Residential Time-of-Use and Time-of-Day options. Secondary schedule indicates Jun–Sep **10:00–21:00 on / 21:00–10:00 off**; winter includes daytime and overnight off-peak blocks. | Tariff existence primary; exact hours require PDF confirmation. citeturn3search0turn3search1turn3search15 |
| 114 | 19158 | Tri-County Electric Cooperative — Missouri | **No / Partial** | Reviewed utility tariff material identifies a TOU irrigation rate but not a comparable residential TOU rate; standard residential/general service remains separate. | Primary utility member documents. citeturn3search6 |
| 115 | 19390 | UGI Utilities — Pennsylvania | **Unknown / Unresolved** | Current residential TOU/EV option not conclusively recovered. | Inspect UGI/PA PUC tariff leaves. |
| 116 | 19436 | Ameren Missouri / Union Electric — Missouri | **Yes / Verified** | Multiple residential time-varying choices. **Overnight Savers** gives low-price **22:00–06:00**; **Smart Saver** has highest-price **15:00–19:00**, shoulder 06:00–15:00/19:00–22:00 and low 22:00–06:00. | Utility rate-options page plus current schedule cross-check. citeturn4search2turn4search1turn4search8 |
| 117 | 19497 | United Illuminating — Connecticut | **Yes / Verified** | **Rate RT Residential Time-of-Day**: **12:00–20:00 weekdays peak**, 20:00–12:00 weekdays plus weekends off-peak. | `https://wattbuy.com/en/utility/connecticut/united-illuminating-company/` plus UI primary pricing evidence. citeturn4search12turn4search3 |
| 118 | 19499 | United Power — Colorado | **Yes / Verified** | RTD1/RDP1. **17:00–21:00 Mon–Sat peak**; 21:00–17:00 and Sundays/holidays off-peak. Separate Simple Saver managed-EV program encourages charging outside 17:00–21:00. Effective Jan. 1, 2026. | `https://wattbuy.com/en/utility/colorado/united-power-inc/` citeturn4search0turn4search5 |
| 119 | 195 | Alabama Power — Alabama | **Yes / Verified** | **Time Advantage**: summer Jun–Sep weekdays **13:00–19:00 peak**; winter Nov–Mar weekdays **05:00–09:00 peak**; Apr/May/Oct, weekends and applicable holidays economy/off-peak. | Utility rate material. citeturn6search2turn6search5 |
| 120 | 19545 | Black Hills Power / Black Hills Energy — South Dakota | **Unknown / Unresolved** | Current residential TOU/EV tariff and exact legacy-entity jurisdiction mapping not conclusively resolved. | Check SD PUC/Black Hills tariff book. |
| 120 | 19545 | Black Hills Power / Black Hills Energy — Wyoming | **Unknown / Unresolved** | Retail footprint and current tariff applicability require jurisdictional confirmation. | Check WY PSC/Black Hills rate book. |
| 120 | 19545 | Black Hills Power / Black Hills Energy — Montana | **Unknown / Unresolved** | Retail footprint/current rate applicability requires confirmation. | Check MT PSC/Black Hills rate book. |
| 121 | 19547 | Hawaiian Electric — Hawaii | **Yes / Partial** | Current TOU-R/ARD evidence; current secondary schedule has **17:00–21:00 peak**, lowest-price approximately **09:00–17:00**, remaining hours intermediate. URDB record effective Mar. 1, 2026. Residential EV customers can qualify for TOU treatment. | Current utility/URDB evidence. citeturn5search7turn5search11turn5search9turn5search0 |
| 122 | 19579 | Upshur Rural Electric Cooperative — Texas | **Unknown / Unresolved** | No current residential TOU/EV tariff conclusively recovered. | Inspect cooperative rate schedules directly. |
| 123 | 19791 | Vermont Electric Cooperative — Vermont | **No tariff TOU / Verified** | Current tariff reviewed without residential TOU. **EV Flexible Load** exists separately and schedules charging away from roughly **17:00–22:00 weekdays**; it is a managed-charging program, not a TOU tariff. | Utility tariff/program evidence. citeturn7search0turn7search14 |
| 124 | 19840 | Valley Electric Association — Nevada | **No / Verified** | Utility states it currently has one residential rate regardless of time; no residential EV-specific tariff identified. | `https://wattbuy.com/en/electricity-rates/nevada/` plus utility FAQ. citeturn7search4turn7search7 |
| 125 | 19876 | Dominion Energy Virginia — Virginia | **Yes / Verified** | **Off-Peak Plan**. Summer May–Sep weekdays **15:00–18:00 on-peak**, 00:00–05:00 super-off. Winter Oct–Apr peaks **06:00–09:00 and 17:00–20:00**, 00:00–05:00 super-off. | `https://wattbuy.com/en/utility/virginia/dominion-energy/` plus Dominion primary schedule. citeturn7search5turn7search9 |
| 126 | 19898 | Volunteer Electric Cooperative — Tennessee | **Unknown / Unresolved** | No current residential TOU/EV tariff conclusively recovered. | Inspect VEC/TVA local-distributor rate schedules. |
| 127 | 2010 | Bountiful City — Utah | **No / Partial** | Secondary current data show fixed residential/net-metering rates; no residential TOU/EV option identified. | Secondary verification. citeturn8search7 |
| 128 | 20130 | Warren RECC — Kentucky | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check Warren RECC/EKPC and Kentucky PSC schedules. |
| 129 | 20169 | Avista — Washington | **Yes / Partial** | Residential TOU pilot Schedules 07/08 existed; pilot reportedly **closed to new enrollment May 31, 2025**. Washington Smart Charging EV program exists separately. Current treatment of enrolled pilot customers needs final tariff confirmation. | Current program/rate evidence. citeturn8search13 |
| 129 | 20169 | Avista — Idaho | **No / Partial** | Current Idaho Schedule 1 materials did not expose a residential TOU option. | Utility Idaho rate material. citeturn8search1turn8search8 |
| 130 | 20228 | Weakley County Municipal Electric System — Tennessee | **Unknown / Unresolved** | Utility identified, but current residential rate schedule was not sufficiently accessible/indexed. | Request current tariff from utility/TVA distributor. |
| 131 | 20332 | Wells Rural Electric — Nevada | **No / Partial** | Official rate list shows **Rate 0001 General Service Residential**; no TOU/EV schedule found. | `https://coopdocs.wrec.coop/rates_list.php` citeturn9search4turn9search7 |
| 131 | 20332 | Wells Rural Electric — Utah | **No / Partial** | Same cooperative rate list applies to Utah members; no residential TOU/EV schedule identified. | `https://coopdocs.wrec.coop/rates_list.php` citeturn9search4turn9search7 |
| 132 | 20387 | West Penn Power — Pennsylvania | **Yes / Verified** | Current PA TOU: **14:00–21:00 weekdays on-peak**, **23:00–06:00 daily super-off-peak**, remaining hours off-peak. Optional for eligible smart-metered utility-supply customers. | `https://www.firstenergycorp.com/help/pa-time-of-use-pricing.html` citeturn9search1turn9search2turn9search3 |
| 133 | 20404 | AEP Texas North — Texas | **N/A at TDU level / Verified** | AEP Texas provides transmission/distribution, not the competitive retail energy price. TOU/EV energy signals are REP-dependent. | `https://www.aeptexas.com/company/about/rates/` citeturn17search15 |
| 134 | 20455 | Eversource / Western Massachusetts Electric — Massachusetts | **Yes / Partial** | Current secondary EV-rate evidence indicates an EV/time-varying structure with approximately **13:00–21:00 weekday peak** and overnight/daytime off-peak; primary tariff leaf still needs archival confirmation. | `https://www.eversource.com/residential/account-billing/manage-bill/about-your-bill/rates-tariffs/electric-delivery-rates/ema` citeturn10search2turn10search13 |
| 135 | 20476 | Western Cooperative Electric — Kansas | **No / Partial** | Current tariff index effective Jan. 1, 2026 lists residential schedules but no residential TOU/EV rate. | `https://westerncoop.com/rate-tariffs` citeturn10search4 |
| 136 | 20574 | White River Valley Electric Cooperative — Missouri | **Unknown / Unresolved** | “Peak alert” program was found, but a peak alert is not evidence of a tariff. | Confirm against tariff/rate book. citeturn10search10 |
| 137 | 20847 | We Energies — Wisconsin | **Yes / Verified** | **Rg2 Residential TOU**. Customer selects weekday 12-hour peak block: **07–19, 08–20, 09–21, or 10–22**; nights, weekends and qualifying holidays off-peak. | `https://www.we-energies.com/services/time-of-use-wi` citeturn11search1turn11search8 |
| 138 | 20856 | Wisconsin Power & Light / Alliant — Wisconsin | **Yes / Verified** | RG-5 Nights & Weekends and RD-1 Peak Nights & Weekends. Lower price after **19:00**, deepest overnight period approximately **23:00–06:00**; RD-1 demand window **10:00–20:00 weekdays**. EV smart-hours program also available. | `https://www.alliantenergy.com/ways-to-save/residential-rate-options/wisconsin` citeturn11search3turn11search0turn11search4turn11search5 |
| 139 | 21075 | Y-W Electric — Colorado | **No / Partial** | Current residential calculator exposes seasonal/demand components but no clock-based residential TOU schedule. | Primary utility calculator checked. citeturn11search12 |
| 140 | 21533 | City of Minneapolis — Kansas | **Unknown / Unresolved** | Current municipal residential TOU/EV tariff not conclusively recovered. | Obtain current city electric rate ordinance. |
| 141 | 22053 | Kentucky Power — Kentucky | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively established. | Check Kentucky Power/AEP tariff and Kentucky PSC leaves. |
| 142 | 24211 | Tucson Electric Power — Arizona | **Yes / Verified** | Residential TOU: summer May–Sep weekdays **15:00–19:00 peak**; winter Oct–Apr weekdays **06:00–09:00 and 18:00–21:00 peak**; other hours/weekends/major holidays off-peak. | `https://www.tep.com/time-of-use/` citeturn12search2turn12search4turn12search1 |
| 143 | 24590 | Unitil Energy Systems — New Hampshire | **Yes / Verified** | Whole-house TOU and EV TOU. Weekdays: mid 06:00–15:00, **peak 15:00–20:00**, off-peak 20:00–06:00; weekends/holidays off-peak. EV TOU has dedicated-meter requirements unless using applicable whole-house TOU. | `https://unitil.com/time-of-use` citeturn13search0turn13search1turn13search2 |
| 144 | 2548 | Burlington Electric — Vermont | **Yes / Verified** | FY27 RT TOU effective Oct. 1, 2026. Summer Jun–Sep weekdays **12:01–18:00 peak**; winter Dec–Mar weekdays **06:01–22:00 peak**; shoulder months off-peak. EV charging credit/flexible load targets **22:00–12:00** charging. | `https://www.burlingtonelectric.com/rates/`; `https://www.burlingtonelectric.com/evrate/` citeturn12search0turn12search3 |
| 145 | 26510 | Liberty / Granite State Electric — New Hampshire | **Yes / Partial** | **D-10 Optional Peak Load Pricing** identified; exact current clock periods need primary tariff extraction. | Liberty rate-case evidence + WattBuy corroboration. citeturn15search14turn13search9 |
| 146 | 26939 | Red River Valley Cooperative Power — Minnesota | **Yes / Partial** | Current **Residential Off-Peak** controlled-load rate effective Jan. 1, 2026. Exact control hours not exposed on public rate page; this is controlled/off-peak service rather than necessarily a simple fixed TOU tariff. | `https://www.rrvcoop.com/billing-information/rates` citeturn13search13 |
| 147 | 27238 | Southwest Electric Cooperative — Missouri | **Yes / Partial** | Utility announced a new residential TOU structure for 2026, with higher afternoon pricing and lower evening/early-morning/overnight pricing; exact clock boundaries require final tariff sheet. Utility explicitly references overnight EV charging. | `https://www.sweci.com/news/southwestern-restructures-rates-offers-members-new-ways-save-2026`; `https://southwestelectric.coop/residential-rates/` citeturn15search13turn15search1 |
| 148 | 3046 | Duke Energy Progress — North Carolina | **Yes / Partial** | R-TOU and EV-related TOU schedules. Current NC evidence: summer May–Sep peak **18:00–21:00**, super-off **01:00–06:00**; winter peak **06:00–09:00** with super-off blocks. EV-specific example provides **23:00–05:00** low-price charging. | `https://apps.openei.org/USURDB/rate/view/69cd65b7a31f9248970fb3bd` citeturn15search0turn15search2turn15search4turn15search7 |
| 148 | 3046 | Duke Energy Progress — South Carolina | **Yes / Partial** | Residential TOU/EV tariffs exist in the broader Duke Progress structure, but the exact SC tariff code/periods require jurisdiction-specific archival verification. | Duke/URDB cross-check. citeturn15search4turn15search7 |
| 149 | 3249 | Central Hudson — New York | **Yes / Partial** | EV-specific residential TOU identified; current rate-plan phase effective Jul. 1, 2026. Exact EV tariff clock periods still need PSC tariff-leaf extraction. | `https://www.cenhud.com/en/account-resources/rates/rate-plan/`; `https://energysage.wattbuy.com/en/utility/new-york/central-hudson/` citeturn14search5 |
| 150 | 3265 | Cleco Power — Louisiana | **Yes / Partial** | WattBuy/current secondary data identify residential **TOUCH** TOU offering; exact current periods and primary LPSC tariff need confirmation. | `https://wattbuy.com/en/utility/louisiana/cleco/` |
| 151 | 3266 | Central Maine Power — Maine | **Yes / Verified** | **A-TOU**: **17:00–21:00 weekdays peak**, 21:00–17:00 weekdays plus weekends/holidays off-peak. Current URDB record effective Jan. 1, 2026. Separate Electric Technology Rate targets customers with EVs/heat pumps. | `https://www.cmpco.com/w/cmp-seeks-to-extend-savings-choices-for-customers-using-heat-pumps-and-evs`; `https://apps.openei.org/USURDB/rate/view/6993c8de530d515912068248` citeturn16search9turn17search12turn17search13turn17search0turn17search1 |
| 152 | 3273 | Central New Mexico Electric Cooperative — New Mexico | **Yes / Verified** | **Rate 25 TOU**. Winter Oct–Mar peak **06:30–09:00 and 16:30–22:30**; summer Apr–Sep peak **16:30–22:30**. Corresponding overnight/daytime periods off-peak. | `https://cnmec.org/electric-rates` citeturn16search0 |
| 153 | 3278 | AEP Texas Central — Texas | **N/A at TDU level / Verified** | Current AEP Texas transmission/distribution tariffs; retail customer energy TOU is REP-dependent. | `https://www.aeptexas.com/company/about/rates/` citeturn17search15 |
| 154 | 3522 | Chugach Electric Association — Alaska | **Yes / Verified** | Current Residential TOU Pilot: **09:00–21:00 on-peak, 21:00–09:00 off-peak**. Current 2026 application/enrollment process. | `https://www.chugachelectric.com/energy-solutions/time-of-use` citeturn18search14turn18search10turn18search12turn18search13 |
| 155 | 3542 | Duke Energy Ohio — Ohio | **Unknown / Unresolved** | Current residential TOU/EV schedule not conclusively established. | Check Duke Ohio tariff book/PUCO approved time-varying schedules. |
| 156 | 40228 | Rappahannock Electric Cooperative — Virginia | **Unknown / Unresolved** | “Beat the Peak” material around roughly 15:00–18:00 was located, but that is a demand-management program, not enough to establish a retail TOU tariff. | Verify tariff separately. citeturn18search1 |
| 157 | 40230 | Deseret Generation & Transmission Cooperative | **N/A / Partial** | Wholesale G&T cooperative rather than direct residential retailer. Residential price signals belong to member distribution utilities. | Map modeled territory to member cooperative rather than assigning one Deseret residential tariff. |
| 158 | 4110 | Commonwealth Edison — Illinois | **Yes, hourly / Verified** | **ComEd Hourly Pricing** is residential time-varying pricing tied to hourly market prices; it has no fixed daily peak/off-peak block. | `https://hourlypricing.comed.com/faqs/` citeturn18search11turn18search0turn18search5 |
| 159 | 4117 | Community Electric Cooperative — Virginia | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current rate schedule from cooperative/SCC. |
| 160 | 4176 | Connecticut Light & Power / Eversource — Connecticut | **Yes / Verified** | **Rate 7 Residential Time-of-Day**: **12:00–20:00 weekdays peak**, 20:00–12:00 plus weekends off-peak. | `https://www.energizect.com/rate-board-residential-standard-service-generation-rates` citeturn10search9 |
| 161 | 4226 | Consolidated Edison — New York | **Unknown / Unresolved** | Con Edison is known to have time-varying/EV programs, but the exact current tariff leaf, effective period, and applicability were not established well enough in this pass to enter a defensible row. | Check Con Edison PSC No. 10 tariff and current SmartCharge/TOU offerings. |
| 162 | 4254 | Consumers Energy — Michigan | **Yes / Verified** | **Nighttime Savers**: **14:00–19:00 weekday peak**, 23:00–06:00 super-off-peak, weekends super-off. **Smart Hours** also uses 14:00–19:00 weekday peak with seasonal prices. | `https://www.consumersenergy.com/residential/account-and-billing/rates/electric-rates-and-programs/rate-plan-options/nighttime-savers` citeturn19search6turn19search10 |
| 163 | 4362 | Corn Belt Energy — Illinois | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative rate schedules directly. |
| 164 | 44372 | Oncor — Texas | **N/A at TDU level / Partial** | Oncor is the TDU; customer energy-price TOU/free-night/EV products are generally REP products rather than an Oncor bundled residential-energy tariff. | Treat as retailer-dependent for tariff analysis. |
| 165 | 4671 | Custer Public Power District — Nebraska | **Unknown / Unresolved** | Current residential TOU/EV schedule not conclusively recovered. | Obtain current PPD rate schedules. |
| 166 | 4922 | Dayton Power & Light / AES Ohio — Ohio | **Unknown / Unresolved** | Current AES Ohio residential time-varying/EV tariff not conclusively recovered. | Check current AES Ohio tariff/PUCO. |
| 167 | 49848 | Massachusetts Bay Transportation Authority — Massachusetts | **N/A / Verified** | MBTA is not a retail residential electric utility; no residential tariff should be assigned. | Exclude from residential-tariff denominator. |
| 168 | 5027 | Delmarva Power — Delaware | **Unknown / Partial** | Utility material discusses **EV-only TOU and Whole-Home TOU** with a proposed **14:00–20:00 peak**, but 2026 program material indicates regulatory review/paused program status; active approved enrollment could not be confirmed as of Oct. 5. | `https://homeenergysavings.delmarva.com/energywiserewards/de/residential/overview` citeturn19search3 |
| 168 | 5027 | Delmarva Power — Maryland | **Yes / Partial** | Current secondary data identify Residential TOU Pilot / EV-related TOU offering; exact hours require MD PSC tariff. | `https://energysage.wattbuy.com/en/utility/maryland/delmarva-power-and-light/` |
| 169 | 5070 | Delaware Electric Cooperative — Delaware | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check DEC rate schedules/board-approved tariffs. |
| 170 | 5086 | Delta-Montrose Electric Association — Colorado | **Unknown / Unresolved** | Current residential TOU/EV schedule not conclusively verified. | Check DMEA current rates and EV program terms. |
| 171 | 5109 | DTE Electric — Michigan | **Yes / Partial** | Current rate databases identify residential Time-of-Day and EV-specific options; exact current clock periods need primary DTE tariff archival. | `https://wattbuy.com/en/utility/michigan/dte-electric/?uc=1` |
| 172 | 5326 | Douglas County PUD — Washington | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current PUD electric rate schedule. |
| 173 | 5399 | Duck River EMC — Tennessee | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Inspect DREMC/TVA distributor rate schedules. |
| 174 | 5416 | Duke Energy Carolinas — North Carolina | **Yes / Partial** | Residential TOU and discount-charging-period options are independently corroborated, including EV-friendly time differentiation; exact current NC tariff code/hours should be archived. | `https://wattbuy.com/en/electricity-rates/north-carolina/durham/` |
| 174 | 5416 | Duke Energy Carolinas — South Carolina | **Yes / Partial** | Residential TOU offerings identified; jurisdiction-specific periods and effective dates require the SC tariff sheet. | Duke/Genability/WattBuy cross-check; primary SC tariff still needed. |
| 175 | 5487 | Duquesne Light — Pennsylvania | **No / Partial** | Current WattBuy public rate table shows fixed residential rates and no identified residential TOU/EV tariff. | `https://chime.wattbuy.com/en/utility/pennsylvania/duquesne/` |
| 176 | 54913 | NSTAR / Eversource Eastern Massachusetts — Massachusetts | **Yes / Partial** | Current secondary EV-rate evidence indicates approximately **13:00–21:00 weekday peak** and off-peak outside that interval; exact primary tariff leaf still needs archival confirmation. | Eversource current rate material plus secondary EV-rate source. citeturn10search13turn10search2 |
| 177 | 5580 | East Kentucky Power Cooperative — Kentucky | **N/A / Partial** | Wholesale G&T cooperative. Residential tariffs are established by member distribution cooperatives. | Do not assign one EKPC retail tariff; map member cooperative. |
| 178 | 55937 | Entergy Texas — Texas | **Yes / Partial** | Current WattBuy data identify a residential TOU option; exact periods/current PUCT tariff not captured. | `https://energysage.wattbuy.com/en/utility/texas/entergy-texas/` |
| 179 | 5609 | Eastern Maine Electric Cooperative — Maine | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative tariff/rate book. |
| 180 | 56146 | Black Hills Colorado Electric — Colorado | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively verified. | Check Black Hills/Colorado PUC rate schedules. |
| 181 | 56697 | Ameren Illinois — Illinois | **Unknown / Unresolved** | WattBuy's fixed-rate listing is insufficient to rule out a separate hourly/dynamic program; conflicting/incomplete evidence remains. | Specifically verify current **Power Smart Pricing** / ICC tariff before classification. |
| 182 | 5701 | El Paso Electric — Texas | **Yes / Verified** | **RightTime** began Apr. 1, 2026: summer Jun–Sep weekdays **14:00–19:00 on-peak**, all other summer hours off; Oct–May lower flat time period. Whole-house EV Rider provides overnight credit **00:00–08:00**. | `https://www.epelectric.com/tx-res-tod-en`; `https://www.epelectric.com/texas-ev-es/residential-1` citeturn21search0turn21search12 |
| 182 | 5701 | El Paso Electric — New Mexico | **Yes / Verified** | Experimental EV Charging **Rate 42** plus EV Rider. Jun–Sep weekdays **15:00–19:00 MDT on-peak**; other hours off-peak; EV rider discounts **00:00–08:00** charging. | `https://www.epelectric.com/customer-service/rates-and-regulations/residential/new-mexico-rate-tariffs`; `https://www.epelectric.com/new-mexico-ev/residential/residential-faq` citeturn21search11turn21search15 |
| 183 | 5905 | Excelsior EMC — Georgia | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain cooperative rate schedules. |
| 184 | 6022 | Eugene / EWEB — Oregon | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively established. | Check EWEB residential pricing/EV pilot schedules. |
| 185 | 6395 | Flathead Electric Cooperative — Montana | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative rate book/program pages. |
| 186 | 6452 | Florida Power & Light — Florida | **Yes / Partial** | Official FPL page confirms current residential **Time-of-Use** pricing; exact 2026 seasonal clock table was not fully captured. EV/EVolution offerings are separately identified. | `https://www.fpl.com/rates/time-of-use.html`; `https://wattbuy.com/en/utility/florida/fpl/?uc=1` citeturn19search11 |
| 187 | 6455 | Duke Energy Florida — Florida | **Yes / Partial** | Current secondary rate evidence identifies residential TOU plus EV-related offering; exact current hours require FPSC/Duke tariff extraction. | `https://wattbuy.com/en/utility/florida/duke-energy/?uc=1` citeturn20search2turn20search3 |
| 188 | 6641 | 4-County Electric Power Association — Mississippi | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current association rate schedules. |
| 189 | 7140 | Georgia Power — Georgia | **Yes / Verified** | Current residential TOU options: summer Jun–Sep weekdays **14:00–19:00 on-peak**. Overnight Advantage adds **23:00–07:00 super-off-peak**. Weekends/qualifying holidays off-peak. | `https://www.georgiapower.com/residential/rate-plans.html` citeturn20search6turn20search10 |
| 190 | 727 | Appalachian Electric Cooperative — Tennessee | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative/TVA distributor schedules. |
| 191 | 733 | Appalachian Power — Virginia | **Unknown / Unresolved** | Current VA residential TOU/EV tariff not conclusively established in this pass. | Check Appalachian Power Virginia tariff/SCC. |
| 191 | 733 | Appalachian Power — West Virginia | **Unknown / Unresolved** | Current WV residential TOU/EV tariff not conclusively established. | Check Appalachian Power WV tariff/PSC. |
| 192 | 7353 | Golden Valley Electric Association — Alaska | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Inspect GVEA rate schedules/programs. |
| 193 | 7548 | Grays Harbor County PUD — Washington | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain PUD rate schedule. |
| 194 | 7601 | Green Mountain Power — Vermont | **Yes / Partial** | Current secondary rate evidence identifies residential TOU and EV-specific offering; exact periods need GMP/Vermont PUC tariff archival. | `https://wattbuy.com/en/utility/vermont/green-mountain-power/` |
| 195 | 7801 | Gulf Power — Florida | **Yes via successor FPL / Partial** | Gulf Power is a legacy entity now within FPL; current tariff characterization should use the applicable FPL tariff rather than a separate 2026 Gulf Power tariff. | `https://www.fpl.com/rates/time-of-use.html` citeturn19search11 |
| 196 | 803 | Arizona Public Service — Arizona | **Yes / Partial** | Current secondary data identify APS residential TOU with representative **16:00–19:00** peak and an EV overnight option approximately **23:00–05:00**. Primary 2026 tariff should be archived before publication. | `https://wattbuy.com/en/utility/arizona/arizona-public-service/` |
| 197 | 814 | Entergy Arkansas — Arkansas | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check Entergy Arkansas/PSC tariff book. |
| 198 | 817 | Arkansas Valley Electric Cooperative — Arkansas | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current cooperative rate schedules. |
| 199 | 828 | City of Arlington — Minnesota | **Unknown / Unresolved** | Current municipal TOU/EV tariff not conclusively recovered. | Obtain city electric-rate ordinance. |
| 200 | 84 | A&N Electric Cooperative — Virginia | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative tariff and Virginia SCC filings. |
| 201 | 8896 | City of Houston — Missouri | **Unknown / Unresolved** | Current municipal residential TOU/EV tariff not conclusively recovered. | Obtain municipal rate ordinance. |
| 202 | 8901 | CenterPoint Energy Houston Electric — Texas | **N/A at TDU level / Partial** | CenterPoint is the delivery utility; customer time-varying energy pricing is generally supplied by a competitive REP. | Separate TDU delivery from REP tariff analysis. |
| 203 | 9191 | Idaho Power — Idaho | **Yes / Verified** | Schedule 5 TOU pilot beginning Jan. 1, 2026. Summer Jun–Sep Mon–Sat: **19:00–23:00 peak**, 15:00–19:00 mid, 23:00–15:00 off. Non-summer peaks **06:00–09:00 and 17:00–20:00**. | `https://www.idahopower.com/accounts-service/understand-your-bill/pricing/idaho-pricing/time-use-plan/` citeturn21search7 |
| 203 | 9191 | Idaho Power — Oregon | **Yes / Verified** | Summer Jun–Sep Mon–Sat **19:00–23:00 peak**; non-summer Oct–May **06:00–09:00 and 17:00–20:00 peak**; Sundays/holidays off-peak. | `https://www.idahopower.com/accounts-service/understand-your-bill/pricing/oregon-pricing/oregon-time-use-plan/` citeturn21search2 |
| 204 | 9216 | Imperial Irrigation District — California | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check IID residential rate schedules/EV rate programs. |
| 205 | 9273 | Indianapolis Power & Light / AES Indiana — Indiana | **No / Partial** | Current WattBuy table shows fixed residential pricing and no identified TOU/EV tariff. Primary IURC/AES tariff should be checked before publication-level “No.” | `https://wattbuy.com/en/electricity-rates/indiana/indianapolis/` |
| 206 | 9324 | Indiana Michigan Power — Indiana | **Unknown / Unresolved** | Current Indiana residential TOU/EV tariff not conclusively verified. | Check AEP/I&M Indiana tariff and IURC. |
| 206 | 9324 | Indiana Michigan Power — Michigan | **Unknown / Unresolved** | Current Michigan residential TOU/EV tariff not conclusively verified. | Check AEP/I&M Michigan tariff and MPSC. |
| 207 | 9336 | CORE Electric Cooperative — Colorado | **Yes / Partial** | Official 2026 rate index lists **Optional Residential Service Time-of-Use Energy (AT)** effective Jan. 1, 2026. Exact clock periods still need extraction from AT tariff. | `https://core.coop/my-cooperative/rates-and-regulations/rate-schedules/` citeturn10search7 |
| 208 | 9417 | Interstate Power & Light / Alliant — Iowa | **Yes / Partial** | Current secondary data identify Residential Time-of-Day / optional demand rate. Exact Iowa clock periods need primary tariff. | `https://wattbuy.com/en/electricity-rates/iowa/` citeturn11search16 |
| 209 | 9616 | Beaches Energy Services — Florida | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current municipal utility rate schedule. |
| 210 | 963 | Atlantic City Electric — New Jersey | **No / Partial** | Current WattBuy table shows fixed residential rates and no identified TOU/EV tariff; NJBPU/ACE primary tariff still required to convert this to Verified No. | `https://wattbuy.com/en/utility/new-jersey/atlantic-city-electric-company/` |
| 211 | 9699 | Jemez Mountains Electric Cooperative — New Mexico | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Check cooperative/NMPRC rate schedules. |
| 212 | 9726 | Jersey Central Power & Light — New Jersey | **Yes / Partial** | Current secondary data identify a residential time-of-use/heating option; EV-specific treatment and exact periods require JCP&L/NJBPU tariff. | `https://wattbuy.com/en/electricity-rates/new-jersey/` |
| 213 | 16604 | CPS Energy / City of San Antonio — Texas | **No / Partial** | Current WattBuy table does not identify a residential TOU tariff. Managed-EV programs, if present, should be distinguished from a retail TOU tariff. | `https://wattbuy.com/en/utility/texas/cps-energy/` |
| 214 | 17899 | City of St. Paul — Nebraska | **Unknown / Unresolved** | Current municipal residential TOU/EV tariff not conclusively recovered. | Obtain current municipal utility rate ordinance. |
| 215 | 15698 | Raton Public Service — New Mexico | **Unknown / Unresolved** | Current residential TOU/EV tariff not conclusively recovered. | Obtain current Raton tariff/rate schedule and NM regulatory documentation. |

## Unresolved cases and what is required to close them

The **52 Unresolved jurisdiction rows should not be coded “No TOU.”** Doing so would bias the national characterization toward flat-rate service simply because smaller cooperative and municipal tariff books are harder to index.

There are four main obstacle classes.

| Obstacle | Utilities principally affected | Closure action |
|---|---|---|
| **Municipal/cooperative tariff book not well indexed** | St. George, Strawberry, Tennessee Valley EC, Trinity PUD, Upshur, Volunteer EC, Warren RECC, Weakley County, City of Minneapolis KS, Community Electric, Custer PPD, Delaware EC, DMEA, Douglas PUD, Duck River EMC, Eastern Maine EC, Excelsior EMC, EWEB, Flathead EC, 4-County EPA, Appalachian EC, Golden Valley, Grays Harbor PUD, Entergy Arkansas, Arkansas Valley EC, Arlington MN, A&N EC, Houston MO, IID, Beaches Energy, Jemez Mountains, St. Paul NE, Raton | Go directly to board-approved rate sheets, municipal ordinances, or call/email tariff administration. Search `TOU`, `TOD`, `time of use`, `off peak`, `controlled load`, `EV`, `electric vehicle`, and `residential`. |
| **State-regulated IOU tariff leaf not recovered in this pass** | Duke Energy Ohio, Con Edison, Kentucky Power, AES Ohio, Appalachian Power VA/WV, Indiana Michigan Power IN/MI | Use the appropriate commission e-tariff system rather than the general utility marketing site; capture the actual schedule/leaf and effective date. |
| **Commercial structure makes one utility-level tariff ambiguous** | SWEPCO Texas; potentially some other Texas territories | Distinguish TDU from retail supplier. Do not attribute REP time-varying energy products to the distribution company. |
| **Conflicting/incomplete evidence** | Ameren Illinois, White River Valley EC, Rappahannock EC, Black Hills Power jurisdictions | Resolve the specific ambiguity: hourly program vs. fixed-rate aggregator listing; peak-alert program vs. tariff; or legacy service-territory mapping. |

A few unresolved cases deserve particular attention before you freeze the manuscript.

**Ameren Illinois should be manually checked first.** The WattBuy-style fixed-rate view is not sufficient to establish that there is no residential time-varying option because Illinois utilities have historically supported hourly pricing programs. Until the current tariff/program is reconciled, `Unknown` is scientifically safer than `No`.

**Con Edison should also be closed manually rather than left unresolved in the final dataset.** It is a large utility and a high-EV-adoption service territory; the problem here is not a lack of plausible time-varying charging programs but that I did not recover a sufficiently precise current PSC tariff leaf and schedule in this pass.

**The two Appalachian Power jurisdictions and Indiana Michigan Power jurisdictions deserve separate tariff records.** AEP operating companies can share branding while the actual approved tariffs, seasons, and enrollment rules differ by state, so copying one state's schedule to the other would be inappropriate.

**The small municipal/cooperative Unknowns are less consequential nationally but still matter methodologically.** The defensible paper approach is to retain them as `Unknown / not verified` and report tariff-data coverage, rather than infer flat rates.

## What these results mean for the paper

The tariff work is actually strengthening the argument you were making before Nate's comment rather than overturning it.

Your manuscript already defines the system-critical summer period independently as **12:00–20:00 local time**, based on federal and empirical load evidence, and explicitly says EVI-Pro `max_delay` is a latest-feasible-start strategy rather than a tariff optimizer. That conceptual separation is important. fileciteturn0file0

Now the tariff table gives you a third empirical layer:

\[
\text{Observed grid peak hours}
\rightarrow
\text{actual retail price signals}
\rightarrow
\text{modeled delayed-charging response}
\]

The tariff evidence shows several distinct real-world designs:

**Afternoon/evening TOU.** Toledo Edison charges most during 14:00–18:00; United Illuminating/Eversource Connecticut use 12:00–20:00; TEP uses 15:00–19:00 in summer; Georgia Power uses 14:00–19:00; Dominion Virginia uses 15:00–18:00; and El Paso Electric Texas uses 14:00–19:00. These are strikingly aligned with the period your independent load analysis identifies as system-critical. citeturn22search4turn4search12turn10search9turn12search2turn20search6turn7search5turn21search0

**Explicit overnight EV incentives.** El Paso Electric discounts whole-house EV charging from 00:00–08:00; Burlington's EV arrangement targets charging broadly from 22:00 through midday; Ameren Missouri's Overnight Savers makes 22:00–06:00 the cheap period; Wisconsin Power & Light has a deep overnight price period; and Georgia Power's Overnight Advantage uses an approximately 23:00–07:00 super-off-peak interval. citeturn21search12turn12search3turn4search1turn11search3turn20search6

**Not all time-varying tariffs mean “charge at midnight.”** Idaho Power's summer peak is unusually late at 19:00–23:00, Chugach defines 09:00–21:00 as its high-price interval, and ComEd uses hourly market prices rather than a fixed TOU block. citeturn21search7turn18search14turn18search11 This heterogeneity is exactly why I would **not** claim that a single EVI-Pro `max_delay` curve represents the literal response to every U.S. tariff.

That leads to what I think is the most defensible Level-2 wording for the paper:

> **Residential tariff structures were characterized for the modeled utility territories to assess whether prevailing retail price signals are temporally aligned with the managed-charging behavior evaluated in EVI-Pro Lite. Tariffs were not used as EVI-Pro inputs and no tariff-specific behavioral elasticity was assumed. Instead, the tariff review provides an independent empirical characterization of whether utilities encourage load shifting away from the 12:00–20:00 summer peak-demand interval defined from observed system data.**

Then make the limitation explicit:

> **Because residential rate offerings vary by jurisdiction, enrollment status, customer eligibility, metering configuration, and retail market structure, tariff availability should not be interpreted as the fraction of EV owners who will adopt delayed charging. The managed-charging fraction \(X\) therefore remains a scenario parameter rather than a tariff-derived participation estimate.**

And the most useful quantitative Level-2 outputs from the finished 215-utility dataset should be:

1. **Share of modeled utilities/jurisdictions with a verified current residential time-varying or EV-specific tariff.**
2. **Share whose summer high-price period overlaps the study's 12:00–20:00 peak window.**
3. **Distribution of high-price start/end times** among the tariffs where an explicit schedule is available.
4. **Share offering an explicitly overnight EV/off-peak incentive.**
5. A separate **unknown/unverified coverage share**, so the paper never treats unavailable tariff data as evidence of a flat rate.

Those statistics let you answer Nate directly without converting the paper into a customer-choice or tariff-optimization paper.

## Downloadable research files

The Excel workbook is the main deliverable because it preserves substantially more information than can be comfortably represented in the report table. It contains a full `Tariff Verification` sheet, an `Unresolved` sheet, a utility-level rollup, source registry with clickable URLs, summary statistics, and the methodology/classification rules.

**[Download the Excel tariff-verification workbook](sandbox:/mnt/data/AppendixB_Remaining_115_Residential_Tariff_Verification_2026-10-05.xlsx)**

**[Download the CSV tariff-verification table](sandbox:/mnt/data/AppendixB_Remaining_115_Residential_Tariff_Verification_2026-10-05.csv)**

The most important qualification is that this completes the **research pass over all 115 Appendix IDs**, not that all 115 have been conclusively verified. The evidence currently supports **31 Verified, 46 Partial, and 52 Unresolved utility-jurisdiction rows**. The workbook intentionally preserves that distinction so the remaining gaps can be closed without introducing false “No tariff” classifications.