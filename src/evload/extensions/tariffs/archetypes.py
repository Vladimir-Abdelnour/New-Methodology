"""Tariff archetypes for the 215 study utilities (Level 2 inventory).

Each utility gets exactly one primary archetype. Hourly heatmaps use only rows
where a within-day price signal exists on the plotted profile.
"""

from __future__ import annotations

import re
from typing import Final

import numpy as np
import pandas as pd

REL_HOUR_COLS: Final = [f"relative_h{hour:02d}" for hour in range(24)]
HOURLY_SIGNAL_SPREAD = 0.01

# `no_tou_found` means no TOU record was located, which is weaker than a
# confirmed `no`. Both keep a utility out of the TOU archetypes.
NON_TOU_STATUSES: Final = {"no", "no_tou_found", "not_applicable"}

ARCHETYPE_LABELS: Final = {
    "flat": "Flat / non-time-varying",
    "whole_home_tou": "Whole-home TOU",
    "ev_specific_tou": "EV-specific TOU",
    "demand_dynamic_cpp": "Demand / dynamic / CPP",
    "managed_charging_no_ev_tariff": "Managed-charging program (no EV tariff)",
    "unresolved": "Unresolved",
}

ARCHETYPE_ORDER: Final = [
    "flat",
    "whole_home_tou",
    "ev_specific_tou",
    "demand_dynamic_cpp",
    "managed_charging_no_ev_tariff",
    "unresolved",
]

MANAGED_PROGRAM = re.compile(
    r"managed\s+charg|smart\s+charg|load\s+manag|"
    r"behavioral\s+program|charge\s+program|"
    r"utility[\s-]run\s+.*charg|voluntary\s+load\s+shift",
    re.IGNORECASE,
)
CPP_DYNAMIC = re.compile(
    r"critical\s+peak|\bcpp\b|dynamic\s+pric|real[\s-]?time\s+pric|\brtp\b|"
    r"price\s+response|on[\s-]?peak\s+event|variable\s+peak\s+pricing",
    re.IGNORECASE,
)
EV_TARIFF_TEXT = re.compile(
    r"ev\s+(specific\s+)?rate|electric\s+vehicle\s+(rate|schedule|tariff)|"
    r"\bev[\s-]?tou\b|dedicated\s+ev",
    re.IGNORECASE,
)


def profile_spread(row: pd.Series) -> float | None:
    if any(pd.isna(row.get(col)) for col in REL_HOUR_COLS[:1]):
        return None
    values = row[REL_HOUR_COLS].to_numpy(dtype=float)
    return float(values.max() - values.min())


def has_hourly_price_signal(row: pd.Series) -> bool:
    spread = profile_spread(row)
    return spread is not None and spread >= HOURLY_SIGNAL_SPREAD


def _text_blob(*parts: object) -> str:
    return " ".join("" if part is None or (isinstance(part, float) and np.isnan(part)) else str(part) for part in parts)


def managed_program_hint(row: pd.Series, jurisdiction_text: str) -> bool:
    blob = _text_blob(
        row.get("research_timing"),
        row.get("research_ev"),
        row.get("plainrates_notes"),
        row.get("notes"),
        jurisdiction_text,
    )
    return bool(MANAGED_PROGRAM.search(blob))


def cpp_dynamic_hint(row: pd.Series, jurisdiction_text: str, rate_names: str) -> bool:
    blob = _text_blob(
        row.get("research_timing"),
        row.get("research_ev"),
        row.get("plainrates_notes"),
        jurisdiction_text,
        rate_names,
    )
    return bool(CPP_DYNAMIC.search(blob))


def ev_tariff_text_hint(row: pd.Series, jurisdiction_text: str) -> bool:
    blob = _text_blob(row.get("research_ev"), row.get("research_timing"), jurisdiction_text)
    return bool(EV_TARIFF_TEXT.search(blob))


def classify_row(
    row: pd.Series,
    *,
    jurisdiction_text: str = "",
    rate_names: str = "",
) -> tuple[str, str]:
    """Return (archetype_key, rationale)."""
    override = row.get("archetype_override")
    if isinstance(override, str) and override in ARCHETYPE_LABELS:
        return override, str(row.get("archetype_override_reason") or "Primary-source fact check")

    match_status = str(row.get("usurdb_match") or row.get("match_status") or "")
    adopted = str(row.get("adopted_tou") or "unknown")
    has_signal = has_hourly_price_signal(row)
    has_ev_tou = bool(row.get("usurdb_has_ev_tou") if "usurdb_has_ev_tou" in row else row.get("has_ev_tou"))
    has_ev_rate = bool(row.get("usurdb_has_ev_rate") if "usurdb_has_ev_rate" in row else row.get("has_ev_rate"))
    has_demand = bool(
        row.get("usurdb_has_demand_tou") if "usurdb_has_demand_tou" in row else row.get("has_demand_tou")
    )
    temporal_kind = str(row.get("temporal_rate_kind") or "")
    usurdb_tou = bool(row.get("usurdb_has_tou") if "usurdb_has_tou" in row else row.get("has_tou"))

    if match_status and match_status != "matched":
        return "unresolved", f"USURDB match_status={match_status}"

    if managed_program_hint(row, jurisdiction_text) and not has_ev_rate and not has_ev_tou:
        return "managed_charging_no_ev_tariff", "Research or notes cite a managed-charging program; no EV tariff in USURDB"

    if has_ev_tou or temporal_kind == "ev" or (adopted == "yes" and ev_tariff_text_hint(row, jurisdiction_text)):
        return "ev_specific_tou", "EV-specific time-varying rate in USURDB or verified research"

    if has_demand or cpp_dynamic_hint(row, jurisdiction_text, rate_names):
        return "demand_dynamic_cpp", "Demand charge varies by hour and/or CPP or dynamic pricing language"

    if adopted == "yes" or (usurdb_tou and adopted not in NON_TOU_STATUSES):
        return "whole_home_tou", "Residential TOU (whole-home) per adopted sources or USURDB"

    if adopted == "no_tou_found":
        return "flat", "No TOU rate found in USURDB and no independent confirmation; absence of evidence only"

    if adopted in NON_TOU_STATUSES:
        return "flat", f"Adopted classification: {adopted}"

    if usurdb_tou is False and adopted == "unknown" and not has_signal:
        return "flat", "No TOU in USURDB and no hourly price signal"

    if adopted == "unknown":
        return "unresolved", "TOU status unknown after source merge"

    return "flat", "Default non-TOU residential rate"


def assign_archetypes(
    consolidated: pd.DataFrame,
    summary: pd.DataFrame,
    rates: pd.DataFrame,
    jurisdictions: pd.DataFrame | None = None,
) -> pd.DataFrame:
    summary_cols = summary[
        [
            "eia_id",
            "has_ev_rate",
            "has_ev_tou",
            "has_demand_tou",
            "has_tou",
            "temporal_rate_kind",
            "temporal_overlap_class",
            "temporal_high_price_contained_in_12_20",
        ]
    ].rename(
        columns={
            "has_ev_rate": "usurdb_has_ev_rate",
            "has_ev_tou": "usurdb_has_ev_tou",
            "has_demand_tou": "usurdb_has_demand_tou",
            "has_tou": "usurdb_has_tou",
        }
    )
    frame = consolidated.merge(summary_cols, on="eia_id", how="left")
    if jurisdictions is not None and not jurisdictions.empty:
        selected = jurisdictions[jurisdictions["selected_for_utility"].fillna(False)]
        jtext = (
            selected.groupby("eia_id")
            .apply(lambda g: _text_blob(*g["timing"].tolist(), *g["notes"].tolist()), include_groups=False)
            .rename("jurisdiction_text")
        )
        frame = frame.merge(jtext, on="eia_id", how="left")
    else:
        frame["jurisdiction_text"] = ""

    rate_names = (
        rates.groupby("eia_id")["rate_name"]
        .apply(lambda values: " | ".join(str(value) for value in values.head(20)))
        .rename("usurdb_rate_names")
    )
    frame = frame.merge(rate_names, on="eia_id", how="left")
    frame["usurdb_rate_names"] = frame["usurdb_rate_names"].fillna("")

    archetypes: list[str] = []
    rationales: list[str] = []
    for _, row in frame.iterrows():
        key, why = classify_row(
            row,
            jurisdiction_text=str(row.get("jurisdiction_text") or ""),
            rate_names=str(row.get("usurdb_rate_names") or ""),
        )
        archetypes.append(key)
        rationales.append(why)

    frame["tariff_archetype"] = archetypes
    frame["tariff_archetype_label"] = frame["tariff_archetype"].map(ARCHETYPE_LABELS)
    frame["archetype_rationale"] = rationales
    frame["profile_spread"] = frame.apply(profile_spread, axis=1)
    frame["has_hourly_price_signal"] = frame.apply(has_hourly_price_signal, axis=1)
    frame["temporal_tariff_archetype"] = frame["tariff_archetype"].isin(
        {"whole_home_tou", "ev_specific_tou", "demand_dynamic_cpp"}
    )
    return frame


def archetype_summary(frame: pd.DataFrame) -> dict:
    counts = frame["tariff_archetype"].value_counts().reindex(ARCHETYPE_ORDER, fill_value=0).astype(int)
    labeled = {ARCHETYPE_LABELS[key]: int(counts[key]) for key in ARCHETYPE_ORDER}
    return {
        "n_utilities": int(len(frame)),
        "archetype_counts": {key: int(counts[key]) for key in ARCHETYPE_ORDER},
        "archetype_labels": labeled,
        "n_temporal_tariff_archetype": int(frame["temporal_tariff_archetype"].sum()),
        "n_with_hourly_price_signal": int(frame["has_hourly_price_signal"].sum()),
        "n_temporal_with_hourly_signal": int(
            frame[frame["temporal_tariff_archetype"] & frame["has_hourly_price_signal"]].shape[0]
        ),
        "hourly_signal_spread_threshold": HOURLY_SIGNAL_SPREAD,
    }
