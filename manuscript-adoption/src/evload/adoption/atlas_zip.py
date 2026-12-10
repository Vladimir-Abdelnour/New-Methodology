"""Year-end ZIP battery-electric counts from Atlas EV Hub DMV snapshots.

Each Atlas state file stacks every DMV snapshot. A ZIP total is the latest
snapshot dated in that calendar year, battery-electric light-duty vehicles
only, weighted by Vehicle Count. Snapshots are not added across months.
"""

from __future__ import annotations

import csv
import re
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from evload.ids import ABBR_TO_STATE_FIPS, STATE_FIPS_TO_NAME
from evload.progress import log

ATLAS_ZIP_URLS: dict[str, str] = {
    "CO": "https://www.atlasevhub.com/public/dmv/CO_EV_Registrations_10_2026.csv",
    "CT": "https://www.atlasevhub.com/public/dmv/CT_EV_Registrations_12.csv",
    "ME": "https://www.atlasevhub.com/public/dmv/ME_EV_Registrations_01.csv",
    "MN": "https://www.atlasevhub.com/public/dmv/MN_EV_Registrations_10_2026.csv",
    "NJ": "https://www.atlasevhub.com/public/dmv/NJ_EV_Registrations_12.csv",
    "NM": "https://www.atlasevhub.com/public/dmv/NM_EV_Registrations_07_2026.csv",
    "NY": "https://www.atlasevhub.com/public/dmv/NY_EV_Registrations_10_2026.csv",
    "NC": "https://www.atlasevhub.com/public/dmv/NC_EV_Registrations.csv",
    "OR": "https://www.atlasevhub.com/public/dmv/OR_EV_Registrations_02.csv",
    "TX": "https://www.atlasevhub.com/public/dmv/TX_EV_Registrations_10_2026.csv",
    "VT": "https://www.atlasevhub.com/public/dmv/VT_EV_Registrations_01.csv",
}

_SNAPSHOT_DATE = re.compile(r"\((\d{1,2})/(\d{1,2})/(20\d{2})\)")
_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
PANEL_NAME = "zip_bev_snapshot.parquet"


def atlas_zip_panel_path(adoption_inputs: Path) -> Path:
    return adoption_inputs / "atlas_zip_bev" / PANEL_NAME


def parse_snapshot_date(text: str) -> date | None:
    match = _SNAPSHOT_DATE.search(text or "")
    if match is None:
        return None
    month, day, year = (int(match.group(i)) for i in (1, 2, 3))
    try:
        return date(year, month, day)
    except ValueError:
        return None


def clean_zip(value: str) -> str | None:
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    if len(digits) == 4:
        digits = digits.zfill(5)
    if len(digits) != 5:
        return None
    return digits


def _snapshot_rank(snapshot_date: date, snapshot_id: str) -> tuple[date, int]:
    try:
        rank = int(str(snapshot_id).strip())
    except ValueError:
        rank = -1
    return snapshot_date, rank


def _column(fieldnames: list[str] | None, options: tuple[str, ...]) -> str:
    names = fieldnames or []
    found = next((name for name in options if name in names), None)
    if found is None:
        raise KeyError(f"missing one of {options}; columns are {names}")
    return found


def aggregate_atlas_csv(path: Path, source_abbr: str) -> tuple[pd.DataFrame, dict[str, int]]:
    """Keep the last DMV snapshot in each year and sum BEV light-duty Vehicle Count by ZIP."""
    source_state = STATE_FIPS_TO_NAME[ABBR_TO_STATE_FIPS[source_abbr]]
    counts: dict[tuple[date, str, str], int] = defaultdict(int)
    best: dict[int, tuple[date, int, str]] = {}
    stats = {
        "rows": 0,
        "kept_rows": 0,
        "dropped_not_bev": 0,
        "dropped_not_light": 0,
        "dropped_bad_zip": 0,
        "dropped_bad_date": 0,
        "dropped_bad_count": 0,
    }
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        drivetrain_col = _column(reader.fieldnames, ("Drivetrain Type", "Powertrain Type"))
        category_col = _column(reader.fieldnames, ("Vehicle GVWR Category", "Vehicle Category"))
        count_col = _column(reader.fieldnames, ("Vehicle Count",))
        zip_col = _column(reader.fieldnames, ("ZIP Code",))
        date_col = _column(reader.fieldnames, ("DMV Snapshot (Date)",))
        id_col = _column(reader.fieldnames, ("DMV Snapshot ID",))
        for row in reader:
            stats["rows"] += 1
            if (row.get(drivetrain_col) or "").strip() != "BEV":
                stats["dropped_not_bev"] += 1
                continue
            category = (row.get(category_col) or "").strip()
            if not category.startswith("Light-Duty"):
                stats["dropped_not_light"] += 1
                continue
            zip5 = clean_zip(row.get(zip_col) or "")
            if zip5 is None:
                stats["dropped_bad_zip"] += 1
                continue
            snapshot_date = parse_snapshot_date(row.get(date_col) or "")
            if snapshot_date is None:
                stats["dropped_bad_date"] += 1
                continue
            try:
                vehicles = int(float(row.get(count_col) or 0))
            except ValueError:
                stats["dropped_bad_count"] += 1
                continue
            if vehicles <= 0:
                stats["dropped_bad_count"] += 1
                continue
            snapshot_id = (row.get(id_col) or "").strip()
            rank = _snapshot_rank(snapshot_date, snapshot_id)
            year = snapshot_date.year
            previous = best.get(year)
            if previous is None or rank > (previous[0], previous[1]):
                best[year] = (snapshot_date, rank[1], snapshot_id)
            counts[(snapshot_date, snapshot_id, zip5)] += vehicles
            stats["kept_rows"] += 1
    records = []
    for year, (snapshot_date, _, snapshot_id) in best.items():
        for (row_date, row_id, zip5), vehicles in counts.items():
            if row_date == snapshot_date and row_id == snapshot_id:
                records.append(
                    {
                        "zip5": zip5,
                        "year": year,
                        "EV_parent": vehicles,
                        "source_state": source_state,
                        "snapshot_date": snapshot_date.isoformat(),
                        "snapshot_id": snapshot_id,
                    }
                )
    panel = pd.DataFrame.from_records(
        records,
        columns=["zip5", "year", "EV_parent", "source_state", "snapshot_date", "snapshot_id"],
    )
    if not panel.empty:
        panel = (
            panel.groupby(["zip5", "year", "source_state", "snapshot_date", "snapshot_id"], as_index=False)[
                "EV_parent"
            ].sum()
        )
    return panel, stats


def _stream_to_temp(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "text/csv,*/*"})
    with urllib.request.urlopen(request, timeout=180) as response, dest.open("wb") as handle:
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            handle.write(chunk)


def build_atlas_zip_panel(adoption_inputs: Path, urls: dict[str, str] | None = None) -> Path:
    """Download each ZIP-level Atlas file and write the year-end BEV panel."""
    urls = urls or ATLAS_ZIP_URLS
    out = atlas_zip_panel_path(adoption_inputs)
    raw_dir = out.parent / "raw"
    frames = []
    for abbr, url in urls.items():
        raw_path = raw_dir / f"{abbr}.csv"
        log(f"Atlas ZIP: downloading {abbr}")
        _stream_to_temp(url, raw_path)
        log(f"Atlas ZIP: aggregating {abbr} ({raw_path.stat().st_size / 1e6:.0f} MB)")
        panel, stats = aggregate_atlas_csv(raw_path, abbr)
        log(
            f"  {abbr} rows={stats['rows']:,} kept={stats['kept_rows']:,} "
            f"not_bev={stats['dropped_not_bev']:,} not_light={stats['dropped_not_light']:,} "
            f"zip_years={len(panel):,}"
        )
        frames.append(panel)
        raw_path.unlink(missing_ok=True)
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    out.parent.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(out, index=False)
    manifest = (
        combined.groupby(["source_state", "year", "snapshot_date"], as_index=False)
        .agg(n_zips=("zip5", "nunique"), ev_total=("EV_parent", "sum"))
        .sort_values(["source_state", "year"])
    )
    manifest.to_csv(out.with_name("snapshot_manifest.csv"), index=False)
    log(f"Atlas ZIP panel: {out} ({len(combined):,} ZIP-years)")
    return out
