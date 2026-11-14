"""Level 2 tariff inventory for the 215 study utilities.

Downloads the approved OpenEI USURDB snapshot (if needed) and characterizes
current residential rates. This does not change charging profiles or scenarios.

A rate is time-of-use only when the weekday energy price changes by at least
$0.01/kWh inside a day. Seasonal flat rates and inclining-block rates are not
time-of-use. The system-peak window used for comparison is 12:00-20:00
(clock hours 12 through 19).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

from evload.paths import Paths

_paths = Paths()
RAW_PATH = _paths.analysis_tariffs / "raw" / "usurdb.json.gz"
TABLE_DIR = _paths.analysis_tariffs / "tables"
UTILITY_SOURCE = _paths.out_figures / "_cache" / "utility_names.parquet"
USURDB_URL = "https://apps.openei.org/USURDB/download/usurdb.json.gz"
AS_OF = datetime(2026, 10, 5, tzinfo=timezone.utc)
MATERIAL_SPREAD = 0.01
SUMMER_MONTHS = (5, 6, 7, 8)  # June-September
SYSTEM_PEAK_HOURS = tuple(range(12, 20))
OVERNIGHT_HOURS = tuple(range(0, 6))
FACING_SERVICE_TYPES = {"Bundled", "Delivery with Standard Offer"}

CLOSED_NAME = re.compile(
    r"\b(closed|frozen|legacy|superseded|obsolete|grandfathered)\b",
    re.IGNORECASE,
)
CLOSED_TEXT = re.compile(
    r"closed to new customers|no longer available|rate is frozen|schedule is closed|rate is closed",
    re.IGNORECASE,
)
EV_NAME = re.compile(
    r"electric\s+vehicle|\bplug[\s-]?in(?:\s+vehicle)?\b|\bpev\b|"
    r"\bev[\s-]?tou\b|\btou[\s-]?ev\b|\br[\s-]?tou[\s-]?ev\b|"
    r"\br-ev\b|\bev2\b|\bschedule\s+ev\b|\(\s*ev\s*\)|\bev\b",
    re.IGNORECASE,
)
EXPORT_NAME = re.compile(
    r"\bexport\b|customer generation|net metering|net billing|buy[\s-]?back|excess generation|feed[\s-]?in",
    re.IGNORECASE,
)
TOU_NAME = re.compile(
    r"time[\s-]?of[\s-]?use|\btime[\s-]?of[\s-]?day\b|\btou\b|\btod\b",
    re.IGNORECASE,
)
ASSISTANCE_NAME = re.compile(
    r"low[\s-]?income|\bcare\b|\bfera\b|medical|life support|hardship|assistance",
    re.IGNORECASE,
)


def download_usurdb(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    request = Request(USURDB_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=120) as response, path.open("wb") as handle:
        handle.write(response.read())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_date(value: object) -> datetime | None:
    """Parse a USURDB Mongo extended-JSON date. Pre-1970 placeholders are dropped."""
    if not isinstance(value, dict) or "$date" not in value:
        return None
    inner = value["$date"]
    if isinstance(inner, str):
        try:
            parsed = datetime.fromisoformat(inner.replace("Z", "+00:00"))
        except ValueError:
            return None
    elif isinstance(inner, dict) and "$numberLong" in inner:
        millis = int(inner["$numberLong"])
        if millis < 0:
            return None
        parsed = datetime.fromtimestamp(millis / 1000, tz=timezone.utc)
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    if parsed.year < 1971:
        return None
    return parsed


def rate_id(record: dict) -> str:
    raw = record.get("_id")
    if isinstance(raw, dict) and "$oid" in raw:
        return str(raw["$oid"])
    return str(raw or "")


def eia_id(record: dict) -> int | None:
    raw = record.get("eiaId")
    if raw is None or raw == "":
        return None
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def latest_revision(record: dict) -> datetime | None:
    dates = []
    for revision in record.get("revisions") or []:
        if isinstance(revision, dict):
            parsed = parse_date(revision.get("date"))
            if parsed is not None:
                dates.append(parsed)
    return max(dates) if dates else None


def period_tier_prices(record: dict) -> tuple[list[float | None], int, float]:
    """First-tier price of each energy period, plus tier count and max tier spread."""
    prices: list[float | None] = []
    max_tiers = 0
    max_tier_spread = 0.0
    for period in record.get("energyRateStrux") or []:
        tiers = period.get("energyRateTiers") if isinstance(period, dict) else None
        tier_prices: list[float] = []
        for tier in tiers or []:
            if not isinstance(tier, dict) or tier.get("rate") is None:
                continue
            tier_prices.append(float(tier["rate"]) + float(tier.get("adj") or 0.0))
        max_tiers = max(max_tiers, len(tier_prices))
        if len(tier_prices) >= 2:
            max_tier_spread = max(max_tier_spread, max(tier_prices) - min(tier_prices))
        prices.append(tier_prices[0] if tier_prices else None)
    return prices, max_tiers, max_tier_spread


def weekday_prices(record: dict, month: int, period_prices: list[float | None]) -> list[float] | None:
    schedule = record.get("energyWeekdaySched") or []
    if not isinstance(schedule, list) or month >= len(schedule):
        return None
    hours = schedule[month]
    if not isinstance(hours, list) or len(hours) != 24:
        return None
    prices: list[float] = []
    for period_index in hours:
        if not isinstance(period_index, int) or period_index < 0 or period_index >= len(period_prices):
            return None
        price = period_prices[period_index]
        if price is None:
            return None
        prices.append(price)
    fuel = record.get("fuelAdjustmentsMonthly")
    if isinstance(fuel, list) and month < len(fuel) and isinstance(fuel[month], (int, float)):
        adder = float(fuel[month])
        prices = [price + adder for price in prices]
    return prices


def max_within_day_spread(record: dict, period_prices: list[float | None]) -> float:
    best = 0.0
    for month in range(12):
        prices = weekday_prices(record, month, period_prices)
        if prices:
            best = max(best, max(prices) - min(prices))
    return best


def seasonal_spread(record: dict, period_prices: list[float | None]) -> float:
    month_prices: list[float] = []
    for month in range(12):
        prices = weekday_prices(record, month, period_prices)
        if not prices:
            continue
        if max(prices) - min(prices) >= MATERIAL_SPREAD:
            return 0.0
        month_prices.append(prices[0])
    if len(month_prices) < 2:
        return 0.0
    return max(month_prices) - min(month_prices)


def schedule_varies_within_day(schedule: object) -> bool:
    if not isinstance(schedule, list):
        return False
    for month in schedule:
        if isinstance(month, list) and len(set(month)) > 1:
            return True
    return False


def hour_ranges(hours: list[int]) -> str:
    if not hours:
        return ""
    ordered = sorted(set(hours))
    spans: list[tuple[int, int]] = []
    start = previous = ordered[0]
    for hour in ordered[1:]:
        if hour == previous + 1:
            previous = hour
            continue
        spans.append((start, previous + 1))
        start = previous = hour
    spans.append((start, previous + 1))
    parts = []
    for start_hour, end_hour in spans:
        end_label = "24:00" if end_hour >= 24 else f"{end_hour:02d}:00"
        parts.append(f"{start_hour:02d}:00-{end_label}")
    return "; ".join(parts)


def pick_summer_prices(
    record: dict, period_prices: list[float | None]
) -> tuple[int | None, list[float] | None]:
    profiles: dict[int, list[float]] = {}
    for month in SUMMER_MONTHS:
        prices = weekday_prices(record, month, period_prices)
        if prices:
            profiles[month] = prices
    if not profiles:
        return None, None

    def sort_key(month: int) -> tuple[float, int]:
        prices = profiles[month]
        july_preference = 1 if month == 6 else 0
        return (max(prices) - min(prices), july_preference)

    month = max(profiles, key=sort_key)
    return month, profiles[month]


def overlap_fields(prices: list[float] | None) -> dict[str, object]:
    empty = {
        "summer_high_hours": "",
        "summer_low_hours": "",
        "summer_high_price": None,
        "summer_low_price": None,
        "summer_spread": None,
        "n_high_price_hours": 0,
        "system_peak_hours_at_high_price": 0,
        "high_price_contained_in_12_20": False,
        "overlap_class": "no_signal",
        "overnight_cheaper_than_system_peak": False,
        "overnight_mean_price": None,
        "system_peak_mean_price": None,
    }
    if not prices:
        return empty
    high_price = max(prices)
    low_price = min(prices)
    spread = high_price - low_price
    overnight = [prices[hour] for hour in OVERNIGHT_HOURS]
    peak_window = [prices[hour] for hour in SYSTEM_PEAK_HOURS]
    empty.update(
        {
            "summer_high_price": round(high_price, 6),
            "summer_low_price": round(low_price, 6),
            "summer_spread": round(spread, 6),
            "overnight_mean_price": round(sum(overnight) / len(overnight), 6),
            "system_peak_mean_price": round(sum(peak_window) / len(peak_window), 6),
        }
    )
    if spread < MATERIAL_SPREAD:
        return empty
    high_hours = [hour for hour, price in enumerate(prices) if abs(price - high_price) < 1e-4]
    low_hours = [hour for hour, price in enumerate(prices) if abs(price - low_price) < 1e-4]
    in_peak = sum(1 for hour in high_hours if hour in SYSTEM_PEAK_HOURS)
    if in_peak == 0:
        overlap = "none"
    elif in_peak == len(SYSTEM_PEAK_HOURS):
        overlap = "full"
    else:
        overlap = "partial"
    contained = bool(high_hours) and all(hour in SYSTEM_PEAK_HOURS for hour in high_hours)
    empty.update(
        {
            "summer_high_hours": hour_ranges(high_hours),
            "summer_low_hours": hour_ranges(low_hours),
            "n_high_price_hours": len(high_hours),
            "system_peak_hours_at_high_price": in_peak,
            "high_price_contained_in_12_20": contained,
            "overlap_class": overlap,
            "overnight_cheaper_than_system_peak": (sum(overnight) / len(overnight)) + MATERIAL_SPREAD
            <= (sum(peak_window) / len(peak_window)),
        }
    )
    return empty


def structure_of(within_day_spread: float, tier_spread: float, season_spread: float, has_prices: bool) -> str:
    if not has_prices:
        return "unknown"
    if within_day_spread >= MATERIAL_SPREAD:
        return "tou"
    if tier_spread >= MATERIAL_SPREAD:
        return "tiered"
    if season_spread >= MATERIAL_SPREAD:
        return "seasonal"
    return "flat"


def is_closed(record: dict) -> bool:
    name = str(record.get("rateName") or "")
    description = str(record.get("description") or "")
    comments = str(record.get("basicComments") or "")
    return bool(CLOSED_NAME.search(name) or CLOSED_TEXT.search(f"{description}\n{comments}"))


def is_current(record: dict) -> bool:
    end = parse_date(record.get("endDate") or record.get("enddate"))
    start = parse_date(record.get("effectiveDate"))
    if end is not None and end < AS_OF:
        return False
    if start is not None and start > AS_OF:
        return False
    return True


def characterize_rate(record: dict, utility_name: str) -> dict:
    period_prices, n_tiers, tier_spread = period_tier_prices(record)
    within_day = max_within_day_spread(record, period_prices)
    season = seasonal_spread(record, period_prices)
    month, summer = pick_summer_prices(record, period_prices)
    window = overlap_fields(summer)
    name = str(record.get("rateName") or "")
    revision = latest_revision(record)
    effective = parse_date(record.get("effectiveDate"))
    end = parse_date(record.get("endDate") or record.get("enddate"))
    oid = rate_id(record)
    row = {
        "eia_id": eia_id(record),
        "utility_name": utility_name,
        "usurdb_utility_name": record.get("utilityName"),
        "rate_id": oid,
        "rate_name": name,
        "uri": f"https://apps.openei.org/USURDB/rate/view/{oid}" if oid else "",
        "service_type": record.get("serviceType"),
        "is_default": bool(record.get("is_default")),
        "approved": bool(record.get("approved")),
        "effective_date": effective.date().isoformat() if effective else "",
        "end_date": end.date().isoformat() if end else "",
        "latest_revision": revision.date().isoformat() if revision else "",
        "latest_revision_ts": revision.timestamp() if revision else 0.0,
        "offering_status": "closed_or_frozen" if is_closed(record) else "active",
        "structure": structure_of(within_day, tier_spread, season, bool(period_prices)),
        "ev_specific": bool(EV_NAME.search(name)),
        "export_or_generation": bool(EXPORT_NAME.search(name)),
        "tou_in_name": bool(TOU_NAME.search(name)),
        "assistance_rider": bool(ASSISTANCE_NAME.search(name)),
        "n_energy_tiers": n_tiers,
        "max_tier_spread": round(tier_spread, 6),
        "max_within_day_spread": round(within_day, 6),
        "has_demand_tou": schedule_varies_within_day(record.get("demandWeekdaySched")),
        "summer_month": {5: "June", 6: "July", 7: "August", 8: "September"}.get(month, ""),
        "source_reference": record.get("sourceReference") or "",
    }
    row.update(window)
    if summer:
        for hour, price in enumerate(summer):
            row[f"p_h{hour:02d}"] = round(price, 6)
    return row


def coverage_of(rows: list[dict]) -> tuple[list[dict], str]:
    if not rows:
        return [], ""
    if any(row["service_type"] in FACING_SERVICE_TYPES for row in rows):
        kept = [row for row in rows if row["service_type"] in FACING_SERVICE_TYPES]
        return kept, "customer_facing"
    if any(row["service_type"] == "Delivery" for row in rows):
        kept = [row for row in rows if row["service_type"] == "Delivery"]
        return kept, "delivery_only"
    return rows, "service_type_missing"


def choose_default(rows: list[dict]) -> dict | None:
    flagged = [row for row in rows if row["is_default"]]
    if not flagged:
        return None
    return max(flagged, key=lambda row: (row["latest_revision_ts"], row["rate_id"]))


def choose_temporal(rows: list[dict]) -> dict | None:
    candidates = [row for row in rows if row["structure"] == "tou"]
    if not candidates:
        return None
    non_assistance = [row for row in candidates if not row["assistance_rider"]]
    pool = non_assistance or candidates
    retail = [row for row in pool if not row["export_or_generation"]]
    pool = retail or pool

    def sort_key(row: dict) -> tuple:
        name = str(row["rate_name"]).lower()
        single_phase = "single phase" in name or "single-phase" in name
        three_phase = "three phase" in name or "3-phase" in name or "3 phase" in name
        return (
            1 if row["ev_specific"] and not row["export_or_generation"] else 0,
            1 if (row["summer_spread"] or 0) >= MATERIAL_SPREAD else 0,
            row["latest_revision"],
            1 if single_phase else 0,
            0 if three_phase else 1,
            1 if row["is_default"] else 0,
            row["latest_revision_ts"],
            row["rate_id"],
        )

    return max(pool, key=sort_key)


def copy_rate_fields(prefix: str, row: dict | None) -> dict[str, object]:
    fields = [
        "rate_name",
        "rate_id",
        "uri",
        "service_type",
        "structure",
        "latest_revision",
        "summer_month",
        "summer_high_hours",
        "summer_low_hours",
        "summer_high_price",
        "summer_low_price",
        "summer_spread",
        "n_high_price_hours",
        "system_peak_hours_at_high_price",
        "high_price_contained_in_12_20",
        "overlap_class",
        "overnight_cheaper_than_system_peak",
    ]
    out: dict[str, object] = {}
    for field in fields:
        out[f"{prefix}_{field}"] = None if row is None else row[field]
    return out


def utility_row(
    utility: pd.Series,
    rates: list[dict],
    any_sector: bool,
    any_residential: bool,
) -> dict:
    eia = int(utility["SERVICE"])
    name = str(utility["utility_name"])
    current = rates
    if not any_sector:
        status = "not_in_usurdb"
    elif not any_residential:
        status = "no_residential_rates"
    elif not current:
        status = "historical_residential_only"
    else:
        status = "matched"
    active = [row for row in current if row["offering_status"] == "active"]
    characterized, coverage = coverage_of(active)
    added_untyped_tou = False
    if characterized and not any(
        row["structure"] == "tou" and not row["export_or_generation"] for row in characterized
    ):
        kept_ids = {id(row) for row in characterized}
        untyped_tou = [
            row
            for row in active
            if id(row) not in kept_ids
            and not row["service_type"]
            and row["structure"] == "tou"
            and not row["export_or_generation"]
        ]
        if untyped_tou:
            characterized = characterized + untyped_tou
            added_untyped_tou = True
    default = choose_default(characterized)
    temporal = choose_temporal(characterized)
    tou_rows = [row for row in characterized if row["structure"] == "tou" and not row["export_or_generation"]]
    recent_tou = [
        row
        for row in tou_rows
        if row["latest_revision"] >= "2023-01-01" or row["effective_date"] >= "2023-01-01"
    ]
    distinct_shapes = {
        (
            row["summer_high_hours"],
            row["summer_low_hours"],
            row["summer_spread"],
        )
        for row in tou_rows
    }
    overlapping = [row for row in tou_rows if row["overlap_class"] in {"partial", "full"}]
    revisions = [row["latest_revision"] for row in characterized if row["latest_revision"]]
    usurdb_names = sorted({str(row["usurdb_utility_name"]) for row in current if row["usurdb_utility_name"]})
    notes: list[str] = []
    if status == "not_in_usurdb":
        notes.append("No USURDB records for this EIA id.")
    elif status == "no_residential_rates":
        notes.append("USURDB has this EIA id, but no residential rates.")
    elif status == "historical_residential_only":
        notes.append("Residential rates exist, but every one ended before 2026-10-05.")
    if coverage == "delivery_only":
        notes.append("Only delivery rates were found; the retail supply price is not included.")
    elif coverage == "service_type_missing":
        notes.append("Service type is blank in USURDB, so the customer-facing price may be incomplete.")
    if added_untyped_tou:
        notes.append("Customer-facing rates have no time-of-use price; a residential time-of-use rate with a blank service type was included.")
    if characterized and default is None:
        notes.append("USURDB does not flag a default residential rate.")
    if revisions and max(revisions) < "2020-01-01":
        notes.append("Every characterized rate was last revised before 2020.")

    row = {
        "eia_id": eia,
        "utility_name": name,
        "match_status": status,
        "usurdb_utility_names": " | ".join(usurdb_names),
        "price_coverage": coverage if characterized else "",
        "n_current_residential_rates": len(current),
        "n_closed_or_frozen": sum(1 for item in current if item["offering_status"] == "closed_or_frozen"),
        "n_characterized_rates": len(characterized),
        "n_tou_rates": len(tou_rows),
        "n_distinct_tou_shapes": len(distinct_shapes),
        "n_ev_rates": sum(
            1 for item in characterized if item["ev_specific"] and not item["export_or_generation"]
        ),
        "n_ev_tou_rates": sum(
            1
            for item in characterized
            if item["ev_specific"] and item["structure"] == "tou" and not item["export_or_generation"]
        ),
        "n_flat_rates": sum(1 for item in characterized if item["structure"] == "flat"),
        "n_tiered_rates": sum(1 for item in characterized if item["structure"] == "tiered"),
        "n_seasonal_rates": sum(1 for item in characterized if item["structure"] == "seasonal"),
        "has_tou": bool(tou_rows),
        "has_tou_revised_since_2023": bool(recent_tou),
        "has_ev_rate": any(item["ev_specific"] and not item["export_or_generation"] for item in characterized),
        "has_ev_tou": any(
            item["ev_specific"] and item["structure"] == "tou" and not item["export_or_generation"]
            for item in characterized
        ),
        "has_demand_tou": any(item["has_demand_tou"] for item in characterized),
        "any_tou_overlaps_12_20": bool(overlapping),
        "any_recent_tou_overlaps_12_20": any(row["overlap_class"] in {"partial", "full"} for row in recent_tou),
        "n_tou_rates_overlapping_12_20": len(overlapping),
        "newest_revision": max(revisions) if revisions else "",
        "notes": " ".join(notes),
    }
    row.update(copy_rate_fields("default", default))
    row.update(copy_rate_fields("temporal", temporal))
    if temporal is not None:
        if temporal["export_or_generation"]:
            row["temporal_rate_kind"] = "export"
        elif temporal["ev_specific"]:
            row["temporal_rate_kind"] = "ev"
        else:
            row["temporal_rate_kind"] = "tou"
        row["temporal_is_default"] = bool(temporal["is_default"])
    else:
        row["temporal_rate_kind"] = ""
        row["temporal_is_default"] = False
    return row


def headline(summary: pd.DataFrame) -> dict:
    matched = summary[summary["match_status"] == "matched"]
    tou = matched[matched["has_tou"]]
    overlapping = tou[tou["any_tou_overlaps_12_20"]]
    recent = matched[matched["newest_revision"] >= "2023-01-01"]
    return {
        "as_of": AS_OF.date().isoformat(),
        "n_utilities": int(len(summary)),
        "n_matched_current_residential": int(len(matched)),
        "n_not_in_usurdb": int((summary["match_status"] == "not_in_usurdb").sum()),
        "n_no_residential_rates": int((summary["match_status"] == "no_residential_rates").sum()),
        "n_historical_residential_only": int((summary["match_status"] == "historical_residential_only").sum()),
        "n_with_tou": int(len(tou)),
        "n_with_tou_revised_since_2023": int(matched["has_tou_revised_since_2023"].sum()),
        "n_with_ev_rate": int(matched["has_ev_rate"].sum()),
        "n_with_ev_tou": int(matched["has_ev_tou"].sum()),
        "n_tou_overlapping_12_20": int(len(overlapping)),
        "n_recent_tou_overlapping_12_20": int(matched["any_recent_tou_overlaps_12_20"].sum()),
        "n_default_is_tou": int((matched["default_structure"] == "tou").sum()),
        "n_temporal_overlap_partial": int((matched["temporal_overlap_class"] == "partial").sum()),
        "n_temporal_overlap_full": int((matched["temporal_overlap_class"] == "full").sum()),
        "n_temporal_overlap_none": int((matched["temporal_overlap_class"] == "none").sum()),
        "n_temporal_high_price_contained_in_12_20": int(matched["temporal_high_price_contained_in_12_20"].fillna(False).sum()),
        "n_temporal_overnight_cheaper": int(matched["temporal_overnight_cheaper_than_system_peak"].fillna(False).sum()),
        "n_delivery_only": int((matched["price_coverage"] == "delivery_only").sum()),
        "n_revised_since_2023": int(len(recent)),
        "material_spread_usd_per_kwh": MATERIAL_SPREAD,
        "system_peak_window": "12:00-20:00",
        "summer_months": "June-September",
    }


def main() -> None:
    if not RAW_PATH.exists():
        download_usurdb(RAW_PATH)
    utilities = pd.read_parquet(UTILITY_SOURCE)
    with gzip.open(RAW_PATH, "rt") as handle:
        raw_rates = json.load(handle)

    study_ids = {int(value) for value in utilities["SERVICE"]}
    names = dict(zip(utilities["SERVICE"].astype(int), utilities["utility_name"].astype(str)))
    any_sector: set[int] = set()
    any_residential: set[int] = set()
    characterized_rates: list[dict] = []
    for record in raw_rates:
        identifier = eia_id(record)
        if identifier not in study_ids:
            continue
        any_sector.add(identifier)
        if record.get("sector") != "Residential":
            continue
        any_residential.add(identifier)
        if not is_current(record):
            continue
        characterized_rates.append(characterize_rate(record, names[identifier]))

    by_utility: dict[int, list[dict]] = {identifier: [] for identifier in study_ids}
    for row in characterized_rates:
        by_utility[int(row["eia_id"])].append(row)

    summary_rows = [
        utility_row(
            utility,
            by_utility[int(utility["SERVICE"])],
            int(utility["SERVICE"]) in any_sector,
            int(utility["SERVICE"]) in any_residential,
        )
        for _, utility in utilities.iterrows()
    ]
    summary = pd.DataFrame(summary_rows).sort_values(["match_status", "utility_name"]).reset_index(drop=True)
    rates = pd.DataFrame(characterized_rates)
    if not rates.empty:
        rates = rates.sort_values(["utility_name", "offering_status", "rate_name"]).reset_index(drop=True)
        rates = rates.drop(columns=["latest_revision_ts"])

    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(TABLE_DIR / "utility_tariff_summary.csv", index=False)
    summary.to_parquet(TABLE_DIR / "utility_tariff_summary.parquet", index=False)
    rates.to_csv(TABLE_DIR / "residential_rates.csv", index=False)
    rates.to_parquet(TABLE_DIR / "residential_rates.parquet", index=False)

    counts = headline(summary)
    metadata = {
        "source": USURDB_URL,
        "source_sha256": sha256(RAW_PATH),
        "source_bytes": RAW_PATH.stat().st_size,
        "n_usurdb_rates": len(raw_rates),
        "definitions": {
            "tou": "Weekday energy price varies by at least $0.01/kWh within a day. Export and customer-generation rates are excluded from the TOU and EV flags.",
            "tiered": "Price varies by usage block, not by hour.",
            "seasonal": "Price varies by month, not within the day.",
            "system_peak_window": "12:00-20:00. overlap_class=full means every one of those eight hours is a maximum-price hour. high_price_contained_in_12_20 means every maximum-price hour falls inside that window.",
            "summer_low_hours": "Hours at the minimum weekday energy price in the summer month with the largest price spread, preferring July.",
            "temporal_rate": "Prefer a retail EV time-of-use rate, otherwise the most recently revised retail time-of-use rate. Single-phase is preferred over three-phase.",
            "closed_or_frozen": "Rate name or description says closed, frozen, legacy, superseded, obsolete, or grandfathered.",
        },
        "counts": counts,
    }
    (TABLE_DIR / "level2_summary.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
