"""Curated corrections applied on top of the automated Level 2 merge.

Every entry here was checked against a primary source (utility tariff page or
regulator filing). Automated rules live in `consolidate_level2.py`; this file is
only for facts a parser cannot derive, such as which of several plans a utility
actually offers to new customers.
"""

from __future__ import annotations

from typing import Final

# USURDB and the screening workbook carry the corporate mailing address, which
# puts some operating companies in the wrong state for any state aggregation.
STUDY_STATE_OVERRIDES: Final[dict[int, dict[str, str]]] = {
    20404: {
        "study_state": "TX",
        "reason": "AEP Texas North serves the Texas Panhandle/West Texas; OK is the AEP corporate address.",
    },
    3278: {
        "study_state": "TX",
        "reason": "AEP Texas Central serves South Texas; OK is the AEP corporate address.",
    },
    733: {
        "study_state": "VA",
        "reason": "Appalachian Power serves VA and WV; OH is the AEP corporate address.",
    },
    12390: {
        "study_state": "PA",
        "reason": "Metropolitan Edison (Met-Ed) is a Pennsylvania FirstEnergy utility; OH is the corporate address.",
    },
    15263: {
        "study_state": "MD",
        "reason": "Potomac Edison's confirmed residential TOU is the Maryland offer. The retail footprint is Maryland and West Virginia, not Pennsylvania.",
    },
    22053: {
        "study_state": "KY",
        "reason": "Kentucky Power's residential tariffs are Kentucky tariffs; OH is the AEP corporate address.",
    },
}

# When a utility runs several residential TOU plans, name the one the study
# treats as representative so the plotted window is reproducible.
REPRESENTATIVE_PLAN: Final[dict[int, dict[str, str]]] = {
    16572: {
        "match": "E-28",
        "plan_label": "E-28 Residential Time-of-Day with Super Off-Peak",
        "reason": (
            "SRP offers E-21/E-22/E-26/E-28/E-29. E-26 (whole-home TOU) and E-29 (EV) are closed to new "
            "enrollment and retire after the November 2029 billing cycle, so E-28 is the representative "
            "plan open to new residential customers."
        ),
        "source": "https://www.srp.net/price-plans/residential-electric",
    },
}

# Entities that stay in the inventory but should not be read as an ordinary
# residential retail tariff.
ENTITY_CAVEATS: Final[dict[int, dict[str, str]]] = {
    7801: {
        "caveat": "legacy_entity",
        "note": "Gulf Power is a legacy entity folded into Florida Power & Light; its rates are now FPL rates.",
    },
    20169: {
        "caveat": "closed_pilot",
        "note": "Avista's residential TOU pilot is closed to new enrollment, so the window is not available to new customers.",
    },
    4110: {
        "caveat": "no_fixed_block",
        "note": "ComEd Hourly Pricing is real-time, not a fixed TOU block; any plotted block window is an approximation.",
    },
    3522: {
        "caveat": "small_pilot",
        "note": "Chugach's TOU pilot is capped at 500 residential members and opened to applications on 2026-10-01.",
    },
    1015: {
        "caveat": "optional_tou",
        "note": "Austin Energy's residential time-of-use rate is optional and Austin Energy may suspend it to additional customers.",
    },
    12293: {
        "caveat": "enrollment_unconfirmed",
        "note": "Memphis has a residential TOU schedule in USURDB, but current enrollment availability was not confirmed on a primary page.",
    },
    14232: {
        "caveat": "limited_pilot",
        "note": "Otter Tail's Minnesota residential TOD pilot is capped at 300 customers, applications are closed, and it runs December 2025 through December 2026.",
    },
    19791: {
        "caveat": "limited_pilot",
        "note": "VEC Service Classification 1.2 is optional and only for residential customers in an Energy Transformation Project.",
    },
    40228: {
        "caveat": "limited_availability",
        "note": "Rappahannock Schedule A-1-TOU is voluntary and limited by meter availability and local saturation.",
    },
    5487: {
        "caveat": "supply_pilot",
        "note": "Duquesne Light's residential time-of-use rate is a default-service supply pilot, not a distribution TOU rate.",
    },
    56697: {
        "caveat": "no_fixed_block",
        "note": "Ameren Illinois Power Smart Pricing and Hourly Supply Service are real-time hourly prices, not a fixed TOU block.",
    },
    6395: {
        "caveat": "demand_window_only",
        "note": "Flathead's residential energy rate is not time-of-use. A demand charge applies on weekday peaks, 7-10 am and 5-8 pm, effective June 1, 2026.",
    },
    13441: {
        "caveat": "rate_name_stale",
        "note": "The USURDB temporal rate is a legacy 3-phase schedule. NHEC's current residential products are whole-house TOD (7 am-11 pm weekdays) and a separate EV TOD (7 am-9 pm weekdays).",
    },
}

# Utilities whose archetype label should not be read as a retail residential
# tariff at all.
NON_RETAIL_UTILITIES: Final[dict[int, str]] = {
    49848: "Massachusetts Bay Transportation Authority is a transit agency, not a residential retail utility.",
}

# When the study utility row is missing from USURDB, borrow summer weekday $/kWh
# from the closest matched operating company. Document in delay-cost `price_basis`.
USURDB_PRICE_EIA_ALIAS: Final[dict[int, int]] = {
    7801: 6452,  # Gulf Power legacy entity; residential service is now FPL.
    3046: 5416,  # Duke Energy Progress is not in USURDB; Duke Carolinas is the proxy schedule.
}

# Spot-checks against official tariff pages. `status` is the confirmed TOU
# status; `peak_hours` is the confirmed summer weekday peak when stated.
SPOT_CHECKS: Final[dict[int, dict[str, object]]] = {
    803: {
        "utility": "Arizona Public Service",
        "status": "yes",
        "peak_hours": "16:00-19:00",
        "note": "Weekday on-peak 4-7 pm; the EV plan adds an 11 pm-5 am super off-peak period.",
        "source": "https://www.aps.com/en/Residential/Service-Plans",
    },
    14006: {
        "utility": "AEP Ohio (Ohio Power)",
        "status": "yes",
        "peak_hours": "14:00-18:00",
        "note": "Supply TOU is 2-6 pm in summer and 6-9 am in winter. Delivery-only USURDB records show 7 am-9 pm.",
        "source": "https://www.aepohio.com/account/bills/rates",
    },
    16868: {
        "utility": "Seattle City Light",
        "status": "yes",
        "peak_hours": "17:00-21:00",
        "note": "TOU rate launched May 2026; peak 5-9 pm Mon-Sat, off-peak midnight-6 am.",
        "source": "https://www.seattle.gov/city-light/residential-services/billing-information/rates",
    },
    3522: {
        "utility": "Chugach Electric Association",
        "status": "yes",
        "peak_hours": "09:00-21:00",
        "note": "Pilot peak 9 am-9 pm; capped at 500 residential members, applications opened 2026-10-01.",
        "source": "https://www.chugachelectric.com/my-home/rates-and-regulatory",
    },
    5701: {
        "utility": "El Paso Electric",
        "status": "yes",
        "peak_hours": "14:00-19:00",
        "note": (
            "Texas summer TOD on-peak is 2-7 pm. The 12:00-18:00 USURDB window comes from an older record; "
            "the 'RightTime began 2026-04-01' claim in the research text is unconfirmed because the July 2025 "
            "Texas tariff already had a 2 pm summer TOD period."
        ),
        "source": "https://www.epelectric.com/customers/rates-and-regulatory",
    },
    16572: {
        "utility": "Salt River Project",
        "status": "yes",
        "peak_hours": "18:00-21:00",
        "note": (
            "Plan-dependent: E-28 is 6-9 pm, E-26 is 2-8 pm summer (winter 5-9 am and 5-9 pm), E-29 (EV) is "
            "2-8 pm summer. E-26 and E-29 are closed to new enrollment. E-28 is used as representative."
        ),
        "source": "https://www.srp.net/price-plans/residential-electric",
    },
    1015: {
        "utility": "Austin Energy",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "14:00-20:00",
        "plan_label": "Residential Time-of-Use",
        "note": "FY2026 residential tariff offers optional TOU. Summer weekday on-peak is 2-8 pm; there is no on-peak outside summer.",
        "source": "https://austinenergy.com/-/media/project/websites/shared/pdfs/rates/tariff.pdf",
    },
    13337: {
        "utility": "Nebraska Public Power District",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "09:00-16:00",
        "plan_label": "RateWise Time-of-Use",
        "note": "NPPD offers optional RateWise residential TOU. The 2026 schedule graphic places summer weekday on-peak at 9 am-4 pm Central, with separate off-peak and super-off-peak blocks.",
        "source": "https://www.nppd.com/rates/for-your-home",
    },
    14232: {
        "utility": "Otter Tail Power",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "14:00-20:00",
        "plan_label": "Residential Time of Day Service-Pilot (Minnesota 9.04)",
        "note": "Minnesota summer weekday on-peak is 2-8 pm. The pilot is capped at 300 customers and applications are closed.",
        "source": "https://www.otpco.com/pricing/minnesota-pricing/rates-rules-and-regulations-mn/",
    },
    14715: {
        "utility": "PPL Electric Utilities",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "14:00-18:00",
        "plan_label": "Residential Time-of-Use",
        "note": "Residential TOU runs June 1, 2025 through May 31, 2029. Summer weekday on-peak is 2-6 pm; winter on-peak is 4-8 pm.",
        "source": "https://www.pplelectric.com/site/Ways-to-Save/Rates-and-Shopping/Time-of-Use-Plan",
    },
    15263: {
        "utility": "Potomac Edison",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "16:00-21:00",
        "plan_label": "Maryland Residential Time-of-Use",
        "note": "Maryland residential TOU on-peak is 4-9 pm in summer. Weekends are off-peak.",
        "source": "https://www.firstenergycorp.com/help/md-time-of-use-pricing.html",
    },
    19791: {
        "utility": "Vermont Electric Cooperative",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "17:00-21:00",
        "plan_label": "Service Classification 1.2 Residential Time-of-Use Pilot",
        "note": "Weekday on-peak is 5:01-9:00 pm and mid-peak is 7:01 am-5:00 pm. Limited to Energy Transformation Project participants.",
        "source": "https://vermontelectric.coop/client_media/files/VEC_tariff_effective_8_1_26.pdf",
    },
    40228: {
        "utility": "Rappahannock Electric Cooperative",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "15:00-19:00",
        "plan_label": "Schedule A-1-TOU",
        "note": "Summer weekday on-peak is 3-7 pm. Winter adds a 6-9 am peak and a 5-8 pm peak. Availability is limited.",
        "source": "https://myrec.coop/sites/default/files/documents/Electric%20Rates/Residential%20A-1-TOU%20Rate.pdf",
    },
    5487: {
        "utility": "Duquesne Light",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "15:00-21:00",
        "plan_label": "Time-of-Use Supply Rate Pilot",
        "note": "Default-service supply pilot peak is 3-9 pm weekdays, super off-peak 11 pm-6 am, through the current default service plan.",
        "source": "https://duquesnelight.com/energy-money-savings/home-energy-center/shift-and-save/time-of-use-supply-rate",
    },
    56697: {
        "utility": "Ameren Illinois",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "demand_dynamic_cpp",
        "plan_label": "Power Smart Pricing / Hourly Supply Service",
        "note": "Residential Power Smart Pricing uses day-ahead hourly MISO prices. There is no fixed peak block to plot.",
        "source": "https://www.ameren.com/bill/rates/power-smart-pricing/",
    },
    12390: {
        "utility": "Metropolitan Edison",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "14:00-21:00",
        "plan_label": "Pennsylvania Time-of-Use Pricing",
        "note": "FirstEnergy Pennsylvania TOU is year-round: on-peak 2-9 pm weekdays, super off-peak 11 pm-6 am. The USURDB 8 am-8 pm window is not this supply schedule.",
        "source": "https://www.firstenergycorp.com/help/pa-time-of-use-pricing.html",
    },
    13441: {
        "utility": "New Hampshire Electric Cooperative",
        "status": "yes",
        "overrides_adopted": True,
        "archetype": "whole_home_tou",
        "peak_hours": "07:00-23:00",
        "plan_label": "Whole-House Time of Day",
        "note": "Whole-house TOD on-peak is 7 am-11 pm weekdays. A separate EV TOD uses 7 am-9 pm. The plotted USURDB name is the legacy 3-phase rate with the same 7 am-11 pm window.",
        "source": "https://www.nhec.com/time-of-day-rates/",
    },
}
