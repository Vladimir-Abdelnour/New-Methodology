"""Merge the Level 2 tariff sources into one utility table.

Credibility, highest first:
1. Research rows marked Verified (official utility or regulator pages).
2. OpenEI USURDB summer weekday energy schedules.
3. Research rows marked Partial.
4. The plainrates screening workbook.

A lower-ranked source fills a field only when the higher-ranked source does not
already answer it. Hourly prices always come from USURDB when that schedule
exists. A research peak window is used for the chart only when USURDB has no
hourly price, or when a Verified window disagrees with USURDB — in that case
the Verified window is plotted and the disagreement is recorded.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

from evload.extensions.tariffs.archetypes import archetype_summary, assign_archetypes
from evload.extensions.tariffs.overrides import (
    ENTITY_CAVEATS,
    NON_RETAIL_UTILITIES,
    REPRESENTATIVE_PLAN,
    SPOT_CHECKS,
    STUDY_STATE_OVERRIDES,
)
from evload.paths import Paths

_tariffs = Paths().analysis_tariffs
RAW = _tariffs / "raw"
TABLES = _tariffs / "tables"
SCREENING = RAW / "Level_2_Tariff_Characterization_v1.xlsx"
REPORT_EXAMPLES = RAW / "deep-research-report.md"
REPORT_REMAINING = RAW / "deep-research-report-remaining-115.md"
USURDB_SUMMARY = TABLES / "utility_tariff_summary.parquet"
USURDB_RATES = TABLES / "residential_rates.parquet"
USURDB_HOURLY = TABLES / "utility_hourly_price_heatmap.parquet"

USURDB_BULK_URL = "https://apps.openei.org/USURDB/download/usurdb.json.gz"
URL_RE = re.compile(r"https?://[^\s\)\]`\"']+")
RANGE = re.compile(r"(\d{1,2}):(\d{2})\s*[–—-]\s*(\d{1,2}):(\d{2})")
BOLD = re.compile(r"\*\*")
CITE = re.compile(r"[\ue200-\ue201].*")
WINDOW_AGREEMENT_FLOOR = 0.6
STORAGE_RIDER = re.compile(
    r"thermal\s+storage|\bets\b|water\s*heat|space\s+heat|controlled\s+load|dual\s+fuel",
    re.IGNORECASE,
)


def clean(text: object) -> str:
    value = "" if text is None else str(text)
    value = BOLD.sub("", value)
    value = CITE.sub("", value)
    return re.sub(r"\s+", " ", value).strip()


def finding_of(text: str) -> tuple[str, str]:
    lowered = clean(text).lower()
    if "n/a" in lowered or lowered.startswith("not applicable"):
        status = "not_applicable"
    elif lowered.startswith("no") or "no tariff" in lowered:
        status = "no"
    elif "unknown" in lowered:
        status = "unknown"
    elif "yes" in lowered:
        status = "yes"
    else:
        status = "unknown"
    if "verified" in lowered or lowered == "high":
        confidence = "verified"
    elif "partial" in lowered or "medium" in lowered:
        confidence = "partial"
    else:
        confidence = "unresolved"
    return status, confidence


def rank_of(status: str, confidence: str, source: str) -> int:
    """Higher rank wins. A positive finding outranks a database that missed it."""
    if confidence == "verified" and status in {"yes", "no", "not_applicable"}:
        return 50
    if confidence == "partial" and status == "yes":
        return 40
    if source == "usurdb" and status == "yes":
        return 30
    if confidence == "partial" and status in {"no", "not_applicable"}:
        return 25
    if source == "usurdb" and status == "no":
        return 20
    if source == "plainrates" and status == "yes":
        return 15
    if source == "plainrates" and status == "no":
        return 10
    return 0


def hours_covered(start_h: int, start_m: int, end_h: int, end_m: int) -> list[int]:
    start = start_h % 24
    end = end_h % 24
    if end_m:
        end = (end + 1) % 24
    if start == end and start_m == 0 and end_m == 0:
        return []
    if end > start:
        return list(range(start, end))
    return list(range(start, 24)) + list(range(0, end))


def role_of(context: str) -> str:
    text = context.lower()
    if re.search(r"\b(super-off|super off|off-peak|off peak|lowest-price|lowest price)\b", text):
        return "off"
    if re.search(r"\b(shoulder|mid-peak|mid peak)\b", text) or re.search(r"\bmid\b", text):
        return "mid"
    if re.search(r"\b(on-peak|on peak|peak)\b", text):
        return "peak"
    if re.search(r"\boff\b", text) or any(token in text for token in ("overnight", "low-price", "discount")):
        return "off"
    return "unlabeled"


def summer_text(sentence: str) -> str:
    """Keep the summer clause when one sentence states more than one season."""
    lowered = sentence.lower()
    summer_at = re.search(r"(?<!non-)summer", lowered)
    summer_pos = summer_at.start() if summer_at else -1
    cut_points = [match.start() for match in re.finditer(r"winter|non-summer", lowered)]
    later_cut = [point for point in cut_points if summer_pos >= 0 and point > summer_pos]
    if summer_pos >= 0 and later_cut:
        return sentence[summer_pos : min(later_cut)]
    if summer_pos >= 0 and cut_points and min(cut_points) < summer_pos:
        return sentence[summer_pos:]
    if cut_points and summer_pos < 0:
        return ""
    if summer_pos > 0:
        return sentence[summer_pos:]
    return sentence


def labeled_ranges(sentence: str) -> list[tuple[re.Match, str]]:
    """Pair each clock range with the role in its own clause, not the previous range's label."""
    matches = list(RANGE.finditer(sentence))
    labeled: list[tuple[re.Match, str]] = []
    previous_role = "unlabeled"
    previous_end = 0
    for index, match in enumerate(matches):
        before = re.split(r"[,;]", sentence[previous_end : match.start()])[-1]
        after_end = matches[index + 1].start() if index + 1 < len(matches) else len(sentence)
        after = re.split(r"[,;]", sentence[match.end() : after_end])[0]
        role = role_of(before)
        if role == "unlabeled":
            role = role_of(after)
        if role == "unlabeled" and before.strip().lower() in {"and", "and,"}:
            role = previous_role
        labeled.append((match, role))
        previous_role = role
        previous_end = match.end()
    return labeled


def summer_windows(text: str) -> tuple[list[int], list[int], list[int]]:
    """Return summer peak, shoulder, and off-peak clock hours parsed from prose."""
    peak: set[int] = set()
    mid: set[int] = set()
    off: set[int] = set()
    for sentence in re.split(r";\s+|(?<![A-Z][a-z]{2})\.\s+", text):
        clause = summer_text(sentence)
        if not clause:
            continue
        for match, role in labeled_ranges(clause):
            if role == "unlabeled":
                continue
            covered = hours_covered(*(int(group) for group in match.groups()))
            if role == "peak":
                peak.update(covered)
            elif role == "mid":
                mid.update(covered)
            else:
                off.update(covered)
    if len(peak) >= 23:
        peak = set()
    off -= peak
    off -= mid
    mid -= peak
    return sorted(peak), sorted(mid), sorted(off)


def profile_from_windows(peak: list[int], mid: list[int], off: list[int]) -> np.ndarray | None:
    if not peak:
        return None
    values = np.zeros(24, dtype=float)
    for hour in off:
        values[hour] = 0.0
    for hour in mid:
        values[hour] = 0.5
    for hour in peak:
        values[hour] = 1.0
    if not off and not mid:
        for hour in range(24):
            if hour not in peak:
                values[hour] = 0.0
    return values


def hour_label(hours: list[int]) -> str:
    if not hours:
        return ""
    spans: list[tuple[int, int]] = []
    start = previous = hours[0]
    for hour in hours[1:]:
        if hour == previous + 1:
            previous = hour
            continue
        spans.append((start, previous + 1))
        start = previous = hour
    spans.append((start, previous + 1))
    return "; ".join(
        f"{start:02d}:00-{24 if end >= 24 else end:02d}:00" if end != 24 else f"{start:02d}:00-24:00"
        for start, end in spans
    )


def extract_urls(text: object) -> list[str]:
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return []
    return URL_RE.findall(str(text))


def join_urls(*parts: object) -> str:
    seen: list[str] = []
    for part in parts:
        for url in extract_urls(part):
            if url not in seen:
                seen.append(url)
    return " | ".join(seen)


def load_screening() -> pd.DataFrame:
    workbook = openpyxl.load_workbook(SCREENING, data_only=True)
    sheet = workbook["Utility Tariff Matrix"]
    rows = []
    for index, row in enumerate(sheet.iter_rows(values_only=True), 1):
        if index <= 4 or row[0] in (None, "EIA ID"):
            continue
        status = {"Yes": "yes", "No": "no"}.get(str(row[7]), "unknown")
        rows.append(
            {
                "eia_id": int(row[0]),
                "utility_name": row[1],
                "study_state": row[3],
                "plainrates_snapshot_match": row[5],
                "plainrates_source_utility": row[6],
                "plainrates_status": status,
                "plainrates_plan": row[11],
                "plainrates_peak_start": row[12],
                "plainrates_peak_end": row[13],
                "plainrates_overlap_12_20": row[14],
                "plainrates_url": row[15],
                "plainrates_notes": row[16],
            }
        )
    return pd.DataFrame(rows)


def load_checked_examples() -> pd.DataFrame:
    workbook = openpyxl.load_workbook(SCREENING, data_only=True)
    sheet = workbook["Checked Peak Windows"]
    rows = []
    for index, row in enumerate(sheet.iter_rows(values_only=True), 1):
        if index <= 4 or row[0] in (None, "EIA ID"):
            continue
        rows.append(
            {
                "eia_id": int(row[0]),
                "checked_utility_name": row[1],
                "checked_ev_specific": row[2],
                "checked_plan": row[3],
                "checked_peak_window": row[4],
                "checked_overlap_12_20": row[5],
                "checked_url": row[6],
                "checked_interpretation": row[7],
            }
        )
    return pd.DataFrame(rows)


def load_reference_sources() -> pd.DataFrame:
    workbook = openpyxl.load_workbook(SCREENING, data_only=True)
    sheet = workbook["Method & Sources"]
    rows = []
    for index, row in enumerate(sheet.iter_rows(values_only=True), 1):
        if index <= 3 or row[0] in (None, "Item"):
            continue
        rows.append(
            {
                "item": row[0],
                "definition": row[1],
                "why_it_matters": row[2],
                "source": row[3],
            }
        )
    return pd.DataFrame(rows)


def markdown_rows(path: Path) -> list[list[str]]:
    rows = []
    for line in path.read_text().splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        parts = [clean(part) for part in line.strip().strip("|").split("|")]
        if parts and parts[0].isdigit():
            rows.append(parts)
    return rows


def research_records() -> pd.DataFrame:
    records = []
    for parts in markdown_rows(REPORT_EXAMPLES):
        if len(parts) < 6:
            continue
        status, _ = finding_of(parts[2])
        confidence = "verified" if parts[5].lower().startswith("high") else "partial"
        if status == "unknown":
            confidence = "unresolved"
        peak, mid, off = summer_windows(parts[3])
        records.append(
            {
                "eia_id": int(parts[0]),
                "jurisdiction": parts[1],
                "research_status": status,
                "research_confidence": confidence,
                "research_timing": parts[3],
                "research_ev": parts[4],
                "research_source": "raw/deep-research-report.md",
                "research_notes": "",
                "research_urls": join_urls(parts[3], parts[4]),
                "peak_hours": peak,
                "mid_hours": mid,
                "off_hours": off,
            }
        )
    for parts in markdown_rows(REPORT_REMAINING):
        if len(parts) < 6:
            continue
        status, confidence = finding_of(parts[3])
        peak, mid, off = summer_windows(parts[4])
        records.append(
            {
                "eia_id": int(parts[1]),
                "jurisdiction": parts[2],
                "research_status": status,
                "research_confidence": confidence,
                "research_timing": parts[4],
                "research_ev": "",
                "research_source": "raw/deep-research-report-remaining-115.md",
                "research_notes": parts[5],
                "research_urls": join_urls(parts[4], parts[5]),
                "peak_hours": peak,
                "mid_hours": mid,
                "off_hours": off,
            }
        )
    return pd.DataFrame(records)


def prefer_research(group: pd.DataFrame, study_state: str) -> pd.Series | None:
    if group.empty:
        return None
    scored = group.copy()
    scored["rank"] = [
        rank_of(status, confidence, "research")
        for status, confidence in zip(scored["research_status"], scored["research_confidence"])
    ]
    scored["has_window"] = scored["peak_hours"].map(bool)
    state = str(study_state or "").lower()
    scored["state_match"] = scored["jurisdiction"].str.lower().str.contains(state, regex=False) if state else False
    scored = scored.sort_values(
        ["rank", "state_match", "has_window"],
        ascending=False,
    )
    return scored.iloc[0]


def usurdb_profile(hourly: pd.DataFrame, eia_id: int) -> np.ndarray | None:
    hit = hourly[hourly["eia_id"] == eia_id]
    if hit.empty:
        return None
    columns = [f"relative_h{hour:02d}" for hour in range(24)]
    return hit.iloc[0][columns].to_numpy(dtype=float)


def windows_disagree(research_peak: list[int], usurdb_relative: np.ndarray | None) -> bool:
    if not research_peak or usurdb_relative is None:
        return False
    if float(np.max(usurdb_relative) - np.min(usurdb_relative)) < 0.2:
        return True
    usurdb_peak = {hour for hour, value in enumerate(usurdb_relative) if value >= 0.85}
    if not usurdb_peak:
        return True
    overlap = len(usurdb_peak.intersection(research_peak)) / len(set(research_peak))
    return overlap < 0.5


def parse_hour_label(text: object) -> set[int]:
    """Inverse of `hour_label`: turn '16:00-23:00; 22:00-24:00' into clock hours."""
    hours: set[int] = set()
    for match in RANGE.finditer(str(text or "")):
        hours.update(hours_covered(*(int(group) for group in match.groups())))
    return hours


def window_agreement(candidate: set[int], target: set[int]) -> float:
    """Jaccard overlap between two sets of clock hours."""
    if not candidate or not target:
        return 0.0
    return len(candidate & target) / len(candidate | target)


def relative_from_prices(prices: np.ndarray) -> np.ndarray:
    low = float(np.min(prices))
    high = float(np.max(prices))
    if high - low < 1e-9:
        return np.full(24, 0.5)
    return (prices - low) / (high - low)


def rate_hourly_prices(rate: pd.Series) -> np.ndarray | None:
    columns = [f"p_h{hour:02d}" for hour in range(24)]
    if any(column not in rate.index or pd.isna(rate[column]) for column in columns):
        return None
    return rate[columns].to_numpy(dtype=float)


def eligible_tou_rates(rates: pd.DataFrame, eia_id: int) -> pd.DataFrame:
    """Retail residential TOU rates a typical customer could be served on."""
    subset = rates[(rates["eia_id"] == eia_id) & (rates["offering_status"] == "active")]
    subset = subset[subset["structure"] == "tou"]
    subset = subset[~subset["export_or_generation"].fillna(False)]
    subset = subset[~subset["assistance_rider"].fillna(False)]
    if subset.empty:
        return subset
    # Thermal-storage and controlled water-heater riders invert the usual
    # high/low labelling (cheap hours are the storage window), so they are not
    # representative of the whole-home schedule.
    not_storage = subset[~subset["rate_name"].astype(str).str.contains(STORAGE_RIDER, na=False)]
    return not_storage if not not_storage.empty else subset


def select_representative_rate(
    rates: pd.DataFrame,
    eia_id: int,
    research_peak: list[int],
) -> tuple[pd.Series | None, str]:
    """Pick one residential TOU schedule to plot, and say why it was picked."""
    candidates = eligible_tou_rates(rates, eia_id)
    if candidates.empty:
        return None, ""

    override = REPRESENTATIVE_PLAN.get(eia_id)
    if override:
        named = candidates[
            candidates["rate_name"].astype(str).str.contains(override["match"], case=False, na=False)
        ]
        if not named.empty:
            best = named.sort_values(["summer_spread", "latest_revision"], ascending=False).iloc[0]
            return best, "curated_representative_plan"

    scored = candidates.copy()
    target = set(research_peak)
    scored["window_agreement"] = [
        window_agreement(parse_hour_label(value), target) for value in scored["summer_high_hours"]
    ]
    scored = scored.sort_values(
        ["window_agreement", "summer_spread", "latest_revision"],
        ascending=False,
    )
    best = scored.iloc[0]
    if target and float(best["window_agreement"]) > 0.0:
        return best, "usurdb_rate_matching_research_window"
    return best, "usurdb_widest_spread_rate"


def profile_peak_hours(relative: np.ndarray | None) -> set[int]:
    if relative is None:
        return set()
    return {hour for hour, value in enumerate(relative) if value >= 0.85}


def profile_agreement(relative: np.ndarray | None, research_peak: list[int]) -> float:
    return window_agreement(profile_peak_hours(relative), set(research_peak))


def choose_profile(
    research: pd.Series | None,
    relative: np.ndarray | None,
    representative: pd.Series | None = None,
    representative_basis: str = "",
    target_peak: list[int] | None = None,
    authoritative: bool = False,
) -> tuple[np.ndarray | None, str]:
    usable = research is not None and research["research_status"] == "yes"
    peak = list(target_peak) if target_peak else (list(research["peak_hours"]) if usable else [])
    mid = list(research["mid_hours"]) if usable else []
    off = list(research["off_hours"]) if usable else []
    window = profile_from_windows(peak, mid, off)
    verified = research is not None and research["research_confidence"] == "verified" and window is not None

    representative_prices = None if representative is None else rate_hourly_prices(representative)
    representative_relative = (
        None if representative_prices is None else relative_from_prices(representative_prices)
    )

    # A primary-source window outranks a USURDB schedule that describes a
    # different plan, a delivery-only rate, or a flat default.
    if authoritative and peak:
        default_fit = profile_agreement(relative, peak)
        representative_fit = profile_agreement(representative_relative, peak)
        if (
            representative_relative is not None
            and representative_fit >= WINDOW_AGREEMENT_FLOOR
            and representative_fit >= default_fit
        ):
            return representative_relative, representative_basis or "primary_source_window"
        if relative is not None and default_fit >= WINDOW_AGREEMENT_FLOOR:
            return relative, "usurdb_hourly_price"
        if window is not None:
            return window, "primary_source_window"

    # A curated plan choice is a statement about which schedule the utility
    # actually offers, so it outranks whichever plan USURDB ranked first.
    if representative_relative is not None and representative_basis == "curated_representative_plan":
        return representative_relative, representative_basis

    # When research states a window, plot the residential schedule that best
    # reproduces it rather than whichever plan USURDB happened to rank first.
    if peak:
        default_fit = profile_agreement(relative, peak)
        representative_fit = profile_agreement(representative_relative, peak)
        if representative_relative is not None and representative_fit > default_fit:
            return representative_relative, representative_basis
        if verified and max(default_fit, representative_fit) < WINDOW_AGREEMENT_FLOOR:
            return window, "verified_research_window"

    if relative is not None:
        return relative, "usurdb_hourly_price"
    if representative_relative is not None:
        return representative_relative, representative_basis
    if window is not None:
        return window, "research_window"
    return None, ""


def evidence_basis(
    adopted_status: str,
    adopted_layer: str,
    research_status: object,
    plainrates_status: object,
) -> tuple[str, str]:
    """Describe what the adopted status actually rests on."""
    research = str(research_status or "")
    plainrates = str(plainrates_status or "")
    if adopted_layer == "research":
        return "primary_source_research", adopted_status
    if adopted_layer == "usurdb" and adopted_status == "yes":
        return "database_record_present", "yes"
    if adopted_layer == "usurdb" and adopted_status == "no":
        corroborated = research == "no" or plainrates == "no"
        if corroborated:
            return "database_absence_corroborated", "no"
        return "database_absence_only", "no_tou_found"
    if adopted_layer == "plainrates":
        return "screening_only", adopted_status
    return "unresolved", adopted_status


def append_source_log(
    rows: list[dict],
    *,
    eia_id: int,
    utility_name: str,
    layer: str,
    field: str,
    value: object,
    confidence: str,
    source_document: str,
    url: str = "",
    adopted: bool = False,
) -> None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return
    if isinstance(value, str) and not value.strip():
        return
    rows.append(
        {
            "eia_id": eia_id,
            "utility_name": utility_name,
            "layer": layer,
            "field": field,
            "value": value,
            "confidence": confidence,
            "source_document": source_document,
            "url": url,
            "used_for_adopted_decision": adopted,
        }
    )


def write_workbook(
    utilities: pd.DataFrame,
    jurisdictions: pd.DataFrame,
    source_log: pd.DataFrame,
    checked: pd.DataFrame,
    references: pd.DataFrame,
) -> None:
    workbook = openpyxl.Workbook()
    utility_sheet = workbook.active
    utility_sheet.title = "Utility"
    export_columns = [column for column in utilities.columns if not column.startswith("relative_h")]
    utility_sheet.append(export_columns)
    for _, row in utilities[export_columns].iterrows():
        utility_sheet.append([None if pd.isna(value) else value for value in row.tolist()])

    for title, frame in (
        ("Jurisdictions", jurisdictions),
        ("Source_Log", source_log),
        ("Checked_Examples", checked),
        ("Reference_Sources", references),
    ):
        sheet = workbook.create_sheet(title)
        if frame.empty:
            continue
        sheet.append(list(frame.columns))
        for _, row in frame.iterrows():
            sheet.append([None if pd.isna(value) else value for value in row.tolist()])

    raw_files = workbook.create_sheet("Raw_Files")
    raw_files.append(["path", "role"])
    for path, role in (
        ("raw/Level_2_Tariff_Characterization_v1.xlsx", "plainrates / URDB screening workbook"),
        ("raw/deep-research-report.md", "first 100 utilities — web research narrative"),
        ("raw/deep-research-report-remaining-115.md", "utilities 101–215 — web research narrative"),
        ("raw/usurdb.json.gz", "OpenEI approved USURDB bulk download"),
        ("tables/utility_tariff_summary.parquet", "automated USURDB characterization"),
        ("tables/residential_rates.parquet", "current residential USURDB rate rows"),
    ):
        raw_files.append([path, role])

    method = workbook.create_sheet("Method")
    method.append(["Rule", "Detail"])
    method.append(["1", "Verified research (official utility or regulator) outranks every other source."])
    method.append(["2", "USURDB hourly energy schedules outrank Partial research and the plainrates screen."])
    method.append(["3", "A source fills a field only when every higher-ranked source left that field unanswered."])
    method.append(["4", "The plotted 24-hour profile uses USURDB prices when they exist, unless a Verified window disagrees."])
    method.append(["5", "Unknown is never converted to a flat rate."])
    method.append(["6", "Source_Log lists every layer separately; adopted_tou reflects the winning layer only."])
    workbook.save(TABLES / "consolidated_utility_tariffs.xlsx")


def main() -> None:
    screening = load_screening()
    research = research_records()
    checked = load_checked_examples()
    references = load_reference_sources()
    checked_by_id = checked.set_index("eia_id") if not checked.empty else pd.DataFrame()
    summary = pd.read_parquet(USURDB_SUMMARY)
    hourly = pd.read_parquet(USURDB_HOURLY)
    rates = pd.read_parquet(USURDB_RATES)
    summary_by_id = summary.set_index("eia_id")

    utility_rows: list[dict] = []
    jurisdiction_rows: list[dict] = []
    source_log_rows: list[dict] = []

    for _, screen in screening.iterrows():
        eia_id = int(screen["eia_id"])
        utility_name = str(screen["utility_name"])
        group = research[research["eia_id"] == eia_id] if not research.empty else research
        chosen = prefer_research(group, str(screen["study_state"] or ""))
        usurdb = summary_by_id.loc[eia_id] if eia_id in summary_by_id.index else None
        relative = usurdb_profile(hourly, eia_id)
        research_peak = [] if chosen is None else list(chosen["peak_hours"])
        spot_check = SPOT_CHECKS.get(eia_id)
        # A primary-source spot-check is the best available target window.
        if spot_check and spot_check.get("peak_hours"):
            target_peak = sorted(parse_hour_label(spot_check["peak_hours"]))
        else:
            target_peak = research_peak
        representative, representative_basis = select_representative_rate(rates, eia_id, target_peak)
        profile, profile_source = choose_profile(
            chosen,
            relative,
            representative,
            representative_basis,
            target_peak,
            authoritative=bool(spot_check and spot_check.get("peak_hours")),
        )
        profile_spread = None
        if profile is not None:
            profile_spread = float(np.max(profile) - np.min(profile))
        window_fit = profile_agreement(profile, target_peak) if target_peak else None
        window_mismatch = bool(
            target_peak and profile is not None and window_fit < WINDOW_AGREEMENT_FLOOR
        )

        candidates = []
        if chosen is not None and chosen["research_status"] != "unknown":
            candidates.append(
                (
                    rank_of(chosen["research_status"], chosen["research_confidence"], "research"),
                    chosen["research_status"],
                    chosen["research_confidence"],
                    chosen["research_source"],
                    "research",
                )
            )
        if usurdb is not None and usurdb["match_status"] == "matched":
            usurdb_status = "yes" if bool(usurdb["has_tou"]) else "no"
            candidates.append(
                (rank_of(usurdb_status, "usurdb", "usurdb"), usurdb_status, "usurdb", "usurdb", "usurdb")
            )
        if screen["plainrates_status"] in {"yes", "no"}:
            candidates.append(
                (
                    rank_of(screen["plainrates_status"], "plainrates", "plainrates"),
                    screen["plainrates_status"],
                    "plainrates",
                    "raw/Level_2_Tariff_Characterization_v1.xlsx",
                    "plainrates",
                )
            )
        candidates.sort(reverse=True)
        if candidates:
            _, adopted_status, adopted_confidence, adopted_source, adopted_layer = candidates[0]
        else:
            adopted_status, adopted_confidence, adopted_source, adopted_layer = (
                "unknown",
                "unresolved",
                "",
                "",
            )

        basis, adopted_status = evidence_basis(
            adopted_status,
            adopted_layer,
            None if chosen is None else chosen["research_status"],
            screen["plainrates_status"],
        )
        if spot_check and spot_check.get("overrides_adopted"):
            adopted_status = str(spot_check["status"])
            adopted_confidence = "verified"
            adopted_layer = "fact_check"
            adopted_source = str(spot_check["source"])
            basis = "primary_source_fact_check"

        state_override = STUDY_STATE_OVERRIDES.get(eia_id)
        study_state = state_override["study_state"] if state_override else screen["study_state"]
        caveat = ENTITY_CAVEATS.get(eia_id)

        checked_row = checked_by_id.loc[eia_id] if eia_id in checked_by_id.index else None
        plainrates_url = clean(screen.get("plainrates_url", ""))
        usurdb_default_uri = clean(usurdb["default_uri"]) if usurdb is not None else ""
        usurdb_temporal_uri = clean(usurdb["temporal_uri"]) if usurdb is not None else ""
        research_urls = "" if chosen is None else str(chosen.get("research_urls", "") or "")
        checked_url = clean(checked_row["checked_url"]) if checked_row is not None else ""
        all_urls = join_urls(
            plainrates_url,
            usurdb_default_uri,
            usurdb_temporal_uri,
            research_urls,
            checked_url,
            USURDB_BULK_URL,
        )

        notes = []
        statuses = {item[1] for item in candidates}
        source_conflict = "yes" in statuses and "no" in statuses
        if source_conflict:
            notes.append(
                "Sources disagree on whether a residential time-of-use rate exists; the higher-ranked source is used."
            )
        if profile_source == "verified_research_window":
            notes.append(
                "Plotted hours follow the verified research window because it disagrees with, or is more specific than, the USURDB hourly vector."
            )
        if profile_source == "usurdb_rate_matching_research_window":
            notes.append(
                "USURDB lists several residential TOU plans; the plotted schedule is the one whose summer peak hours match the researched window."
            )
        if profile_source == "curated_representative_plan":
            notes.append(REPRESENTATIVE_PLAN[eia_id]["reason"])
        if basis == "database_absence_only":
            notes.append(
                "No time-of-use rate was found in USURDB and no independent check confirmed its absence, so this is 'no TOU found', not a verified 'no'."
            )
        if window_mismatch:
            notes.append(
                "The plotted hourly profile still disagrees with the researched peak window; treat the window as provisional."
            )
        if state_override:
            notes.append(state_override["reason"])
        if caveat:
            notes.append(caveat["note"])
        if eia_id in NON_RETAIL_UTILITIES:
            notes.append(NON_RETAIL_UTILITIES[eia_id])
        if spot_check:
            notes.append(f"Spot-checked against a primary source: {spot_check['note']}")

        record = {
            "eia_id": eia_id,
            "utility_name": utility_name,
            "study_state": study_state,
            "study_state_raw": screen["study_state"],
            "study_state_corrected": bool(state_override),
            "adopted_tou": adopted_status,
            "adopted_confidence": adopted_confidence,
            "adopted_source": adopted_source,
            "adopted_layer": adopted_layer,
            "evidence_basis": basis,
            "source_conflict": source_conflict,
            "needs_confirmation": bool(
                adopted_status == "yes" and adopted_confidence == "partial"
            ),
            "spot_checked": bool(spot_check),
            "spot_check_source": None if spot_check is None else spot_check["source"],
            "entity_caveat": None if caveat is None else caveat["caveat"],
            "is_retail_utility": eia_id not in NON_RETAIL_UTILITIES,
            "representative_plan": (
                spot_check.get("plan_label")
                if spot_check and spot_check.get("plan_label")
                else (None if representative is None else str(representative["rate_name"]))
            ),
            "archetype_override": None if spot_check is None else spot_check.get("archetype"),
            "archetype_override_reason": None if spot_check is None else spot_check.get("note"),
            "representative_plan_basis": representative_basis,
            "representative_plan_service_type": (
                None if representative is None else representative.get("service_type")
            ),
            "usurdb_price_coverage": None if usurdb is None else usurdb["price_coverage"],
            "profile_window_mismatch": window_mismatch,
            "profile_window_agreement": None if window_fit is None else round(float(window_fit), 3),
            "profile_source": profile_source,
            "profile_spread": profile_spread,
            "has_plotted_tou": bool(
                adopted_status == "yes" and profile_spread is not None and profile_spread >= 0.05
            ),
            "research_jurisdiction": None if chosen is None else chosen["jurisdiction"],
            "research_status": None if chosen is None else chosen["research_status"],
            "research_confidence": None if chosen is None else chosen["research_confidence"],
            "research_timing": None if chosen is None else chosen["research_timing"],
            "research_ev": None if chosen is None else chosen.get("research_ev") or None,
            "research_urls": research_urls,
            "research_peak_hours": "" if chosen is None else hour_label(list(chosen["peak_hours"])),
            "research_shoulder_hours": "" if chosen is None else hour_label(list(chosen["mid_hours"])),
            "research_offpeak_hours": "" if chosen is None else hour_label(list(chosen["off_hours"])),
            "usurdb_match": None if usurdb is None else usurdb["match_status"],
            "usurdb_has_tou": None if usurdb is None else bool(usurdb["has_tou"]),
            "usurdb_default_uri": usurdb_default_uri or None,
            "usurdb_temporal_uri": usurdb_temporal_uri or None,
            "usurdb_temporal_rate": None if usurdb is None else usurdb["temporal_rate_name"],
            "usurdb_high_hours": None if usurdb is None else usurdb["temporal_summer_high_hours"],
            "usurdb_low_hours": None if usurdb is None else usurdb["temporal_summer_low_hours"],
            "plainrates_status": screen["plainrates_status"],
            "plainrates_plan": screen["plainrates_plan"],
            "plainrates_url": plainrates_url or None,
            "plainrates_notes": clean(screen.get("plainrates_notes", "")) or None,
            "plainrates_peak_start": screen["plainrates_peak_start"],
            "plainrates_peak_end": screen["plainrates_peak_end"],
            "checked_plan": None if checked_row is None else checked_row["checked_plan"],
            "checked_peak_window": None if checked_row is None else checked_row["checked_peak_window"],
            "checked_url": checked_url or None,
            "all_source_urls": all_urls or None,
            "notes": " ".join(notes),
        }
        if profile is not None:
            for hour, value in enumerate(profile):
                record[f"relative_h{hour:02d}"] = round(float(value), 6)
            record["peak_hour"] = int(np.argmax(profile))

        append_source_log(
            source_log_rows,
            eia_id=eia_id,
            utility_name=utility_name,
            layer="plainrates",
            field="tou_status",
            value=screen["plainrates_status"],
            confidence="plainrates",
            source_document="raw/Level_2_Tariff_Characterization_v1.xlsx",
            url=plainrates_url,
            adopted=adopted_layer == "plainrates",
        )
        if usurdb is not None:
            append_source_log(
                source_log_rows,
                eia_id=eia_id,
                utility_name=utility_name,
                layer="usurdb",
                field="has_tou",
                value=bool(usurdb["has_tou"]),
                confidence="usurdb",
                source_document="tables/utility_tariff_summary.parquet",
                url=usurdb_temporal_uri or usurdb_default_uri,
                adopted=adopted_layer == "usurdb",
            )
            append_source_log(
                source_log_rows,
                eia_id=eia_id,
                utility_name=utility_name,
                layer="usurdb",
                field="default_uri",
                value=usurdb_default_uri,
                confidence="usurdb",
                source_document="tables/utility_tariff_summary.parquet",
                url=usurdb_default_uri,
            )
            append_source_log(
                source_log_rows,
                eia_id=eia_id,
                utility_name=utility_name,
                layer="usurdb",
                field="temporal_uri",
                value=usurdb_temporal_uri,
                confidence="usurdb",
                source_document="tables/utility_tariff_summary.parquet",
                url=usurdb_temporal_uri,
            )
        if checked_row is not None:
            append_source_log(
                source_log_rows,
                eia_id=eia_id,
                utility_name=utility_name,
                layer="checked_example",
                field="peak_window",
                value=checked_row["checked_peak_window"],
                confidence="manual_check",
                source_document="raw/Level_2_Tariff_Characterization_v1.xlsx (Checked Peak Windows)",
                url=checked_url,
            )
        if chosen is not None:
            append_source_log(
                source_log_rows,
                eia_id=eia_id,
                utility_name=utility_name,
                layer="research",
                field="tou_status",
                value=chosen["research_status"],
                confidence=chosen["research_confidence"],
                source_document=chosen["research_source"],
                url=research_urls,
                adopted=adopted_layer == "research",
            )

        utility_rows.append(record)
        for _, item in group.iterrows():
            jurisdiction_rows.append(
                {
                    "eia_id": eia_id,
                    "utility_name": utility_name,
                    "jurisdiction": item["jurisdiction"],
                    "status": item["research_status"],
                    "confidence": item["research_confidence"],
                    "timing": item["research_timing"],
                    "peak_hours": hour_label(list(item["peak_hours"])),
                    "shoulder_hours": hour_label(list(item["mid_hours"])),
                    "offpeak_hours": hour_label(list(item["off_hours"])),
                    "source": item["research_source"],
                    "source_urls": item.get("research_urls", ""),
                    "notes": item["research_notes"],
                    "selected_for_utility": chosen is not None
                    and item["jurisdiction"] == chosen["jurisdiction"]
                    and item["research_source"] == chosen["research_source"],
                }
            )

    utilities = pd.DataFrame(utility_rows)
    jurisdictions = pd.DataFrame(jurisdiction_rows)
    source_log = pd.DataFrame(source_log_rows)
    rates = pd.read_parquet(USURDB_RATES)
    utilities = assign_archetypes(utilities, summary, rates, jurisdictions)
    audit_path = RAW / "random_half_tariff_fact_check.xlsx"
    if audit_path.exists():
        audit = pd.read_excel(audit_path, sheet_name="Random Audit 108")
        audit = pd.DataFrame(
            {
                "eia_id": audit["EIA ID"].astype(int),
                "fact_check_status": audit["Audit status"],
                "fact_check_issue": audit["Issue type"],
                "fact_check_corrected_tou": audit["Corrected / qualified TOU"],
                "fact_check_note": audit["Audit note"],
                "fact_check_url": audit["Audit source URL"],
            }
        )
        utilities = utilities.merge(audit, on="eia_id", how="left")
    drop_internal = [
        col
        for col in utilities.columns
        if col in {"jurisdiction_text", "usurdb_rate_names", "archetype_override", "archetype_override_reason"}
    ]
    utilities = utilities.drop(columns=drop_internal, errors="ignore")
    TABLES.mkdir(parents=True, exist_ok=True)
    utilities.to_parquet(TABLES / "consolidated_utility_tariffs.parquet", index=False)
    utilities.to_csv(TABLES / "consolidated_utility_tariffs.csv", index=False)
    jurisdictions.to_csv(TABLES / "consolidated_jurisdictions.csv", index=False)
    source_log.to_csv(TABLES / "consolidated_source_log.csv", index=False)

    archetype_table = utilities[
        [
            "eia_id",
            "utility_name",
            "study_state",
            "tariff_archetype",
            "tariff_archetype_label",
            "archetype_rationale",
            "adopted_tou",
            "adopted_layer",
            "evidence_basis",
            "source_conflict",
            "needs_confirmation",
            "spot_checked",
            "entity_caveat",
            "is_retail_utility",
            "representative_plan",
            "representative_plan_basis",
            "profile_window_mismatch",
            "profile_window_agreement",
            "has_hourly_price_signal",
            "profile_spread",
            "temporal_tariff_archetype",
            "profile_source",
            "temporal_overlap_class",
            "temporal_high_price_contained_in_12_20",
        ]
    ].copy()
    archetype_table.to_parquet(TABLES / "tariff_archetypes.parquet", index=False)
    archetype_table.to_csv(TABLES / "tariff_archetypes.csv", index=False)
    (TABLES / "tariff_archetype_summary.json").write_text(
        json.dumps(archetype_summary(utilities), indent=2) + "\n"
    )

    write_workbook(utilities, jurisdictions, source_log, checked, references)

    counted = utilities["adopted_tou"].value_counts().to_dict()
    print(utilities["adopted_layer"].value_counts().to_string())
    print("status", counted)
    print("profiles", utilities["profile_source"].value_counts(dropna=False).to_string())
    print("source_log rows", len(source_log))
    print("archetypes", json.dumps(archetype_summary(utilities)["archetype_counts"], indent=2))


if __name__ == "__main__":
    main()
