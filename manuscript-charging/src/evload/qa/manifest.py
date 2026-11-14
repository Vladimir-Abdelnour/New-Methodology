"""Reproducibility manifest written from the actual runtime state."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from evload.paths import Paths, load_assumptions, load_methodology
from evload.progress import log


def _git_info(root: Path) -> dict:
    info = {"branch": None, "commit": None, "dirty": None}
    try:
        info["branch"] = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
        info["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
        info["dirty"] = bool(dirty)
    except (OSError, subprocess.CalledProcessError):
        pass
    return info


def _file_hash(path: Path, max_bytes: int = 64_000_000) -> dict | None:
    if not path.exists() or not path.is_file():
        return None
    size = path.stat().st_size
    rec = {"filename": path.name, "bytes": int(size)}
    if size <= max_bytes:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        rec["sha256"] = h.hexdigest()
    else:
        rec["sha256"] = None
        rec["hash_skipped"] = f"file larger than {max_bytes} bytes"
    return rec


def _parquet_stats(path: Path) -> dict | None:
    rec = _file_hash(path)
    if rec is None:
        return None
    try:
        df = pd.read_parquet(path)
        rec["row_count"] = int(len(df))
        rec["columns"] = [str(c) for c in df.columns]
        rec["n_missing"] = int(df.isna().sum().sum())
    except Exception as exc:
        rec["read_error"] = str(exc)
    return rec


def _input_provenance(paths: Paths) -> list[dict]:
    catalog = [
        (paths.adoption_inputs / "population_census_tract.csv", "Census tract universe"),
        (paths.adoption_inputs / "household_income_census_tract.csv", "ACS income shares"),
        (paths.adoption_inputs / "education_level_count.csv", "ACS county education"),
        (paths.adoption_inputs / "ev_incentive_scores.xlsx", "State incentive scores"),
        (paths.adoption_inputs / "EV_counts_state.xlsx", "AFDC light-duty fleet by fuel"),
        (paths.adoption_inputs / "ZIP_tract_spatial_join.csv", "ZIP–tract spatial join"),
        (paths.charging_inputs / "county_dvmt.csv", "County DVMT bin weights"),
        (paths.charging_inputs / "county_temp.csv", "County temperature bin weights"),
        (paths.charging_inputs / "state_pev_type.csv", "State range-archetype mix"),
        (paths.charging_inputs / "national_class_dist.csv", "National class mix"),
        (paths.library_dir / "profiles.parquet", "EVI-Pro Lite basis library"),
        (paths.library_dir / "scenarios.csv", "EVI-Pro Lite scenario index"),
        (paths.adoption_forecast, "Manuscript 1 tract adoption forecast"),
    ]
    rows = []
    for path, source in catalog:
        rec = _file_hash(path)
        if rec is None:
            continue
        rec["source"] = source
        rec["path"] = str(path.relative_to(paths.root))
        if path.suffix == ".parquet":
            try:
                rec["row_count"] = int(len(pd.read_parquet(path)))
            except Exception:
                pass
        elif path.suffix == ".csv":
            try:
                rec["row_count"] = int(sum(1 for _ in open(path)) - 1)
            except Exception:
                pass
        rows.append(rec)
    return rows


def _output_stats(paths: Paths) -> list[dict]:
    files = [
        paths.out_adoption / "tract_features.parquet",
        paths.out_adoption / "historical_tract_adoption.parquet",
        paths.out_adoption / "tract_adoption_forecast.parquet",
        paths.out_geospatial / "substation_ev_allocation.parquet",
        paths.out_metrics / "substation_metrics.parquet",
        paths.out_metrics / "substation_deferral.parquet",
        paths.out_metrics / "aggregate_metrics.parquet",
        paths.out_qa / "historical_parent_conservation.parquet",
        paths.out_qa / "national_scenario_conservation.parquet",
        paths.out_qa / "library_verification.parquet",
        paths.out_qa / "historical_penetration_qa.parquet",
    ]
    out = []
    for path in files:
        rec = _parquet_stats(path)
        if rec:
            rec["path"] = str(path.relative_to(paths.root))
            out.append(rec)
    return out


def build_reproducibility_manifest(paths: Paths, extra: dict | None = None) -> dict:
    methodology = load_methodology(paths)
    eapi = methodology["eapi"]
    extra = extra or {}
    git = _git_info(paths.root)
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "run_id": extra.get("run_id") or extra.get("fingerprint"),
        "git": git,
        "python": sys.version.split()[0],
        "eapi_weights_resolved": {
            "w_inc": float(eapi["w_inc"]),
            "w_edu": float(eapi["w_edu"]),
            "w_state": float(eapi["w_state"]),
            "income_category_weights": dict(eapi.get("income_weights") or {}),
            "education_category_weights": dict(eapi.get("education_weights") or {}),
        },
        "methodology_configuration": {
            "w_inc": float(eapi["w_inc"]),
            "w_edu": float(eapi["w_edu"]),
            "w_state": float(eapi["w_state"]),
            "income_category_weights": dict(eapi.get("income_weights") or {}),
            "education_category_weights": dict(eapi.get("education_weights") or {}),
            "scenarios_S": list(methodology["scenarios"]),
            "smart_participation_X": list(methodology["smart_participation"]),
            "y_half": float(methodology["logistic"]["y_half"]),
            "gamma_min": float(methodology["logistic"]["gamma_min"]),
            "gamma_max": float(methodology["logistic"]["gamma_max"]),
            "forecast_years": list(methodology["forecast_years"]),
            "historic_years": list(methodology["historic_years"]),
            "energy": dict(methodology.get("energy") or {}),
            "parent_precedence": list(methodology.get("parent_precedence") or []),
            "fleet": dict(methodology.get("fleet") or {}),
        },
        "methodology": methodology,
        "assumptions": load_assumptions(paths),
        "geographic_coverage": extra.get("geographic_coverage") or {},
        "data_provenance": _input_provenance(paths),
        "major_outputs": _output_stats(paths),
    }
    for key in ("states", "forecast_years", "n_tracts", "n_substations", "fingerprint"):
        if key in extra:
            payload[key] = extra[key]
    payload.update({k: v for k, v in extra.items() if k not in payload})
    return payload


def write_reproducibility_manifest(
    paths: Paths,
    extra: dict | None = None,
    dest: Path | None = None,
) -> Path:
    payload = build_reproducibility_manifest(paths, extra=extra)
    paths.out_qa.mkdir(parents=True, exist_ok=True)
    dest = Path(dest) if dest is not None else paths.out_qa / "reproducibility_manifest.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, default=str))
    log(f"Reproducibility manifest: {dest}")
    w = payload["eapi_weights_resolved"]
    log(f"  resolved EAPI weights  w_inc={w['w_inc']}  w_edu={w['w_edu']}  w_state={w['w_state']}")
    return dest
