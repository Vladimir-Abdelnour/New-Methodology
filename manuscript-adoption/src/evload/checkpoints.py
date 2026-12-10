"""Skip completed pipeline stages when the run fingerprint is unchanged."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from evload.paths import Paths, load_methodology
from evload.progress import log


def _atlas_zip_token(paths: Paths) -> str:
    path = paths.adoption_inputs / "atlas_zip_bev" / "zip_bev_snapshot.parquet"
    if not path.exists():
        return "missing"
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


def run_fingerprint(paths: Paths, states: list[str] | None, forecast_years: list[int] | None) -> str:
    methodology = load_methodology(paths)
    payload = {
        "states": list(states) if states else "ALL",
        "forecast_years": list(forecast_years) if forecast_years else list(methodology["forecast_years"]),
        "methodology": methodology,
        "atlas_zip_bev": _atlas_zip_token(paths),
    }
    blob = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def checkpoint_path(paths: Paths) -> Path:
    return paths.out_qa / "checkpoints.json"


def load_checkpoint(paths: Paths) -> dict[str, Any]:
    p = checkpoint_path(paths)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def save_checkpoint(paths: Paths, data: dict[str, Any]) -> None:
    paths.out_qa.mkdir(parents=True, exist_ok=True)
    data = {**data, "updated_utc": datetime.now(timezone.utc).isoformat()}
    checkpoint_path(paths).write_text(json.dumps(data, indent=2, default=str))


def mark_stage(paths: Paths, fingerprint: str, stage: str, extra: dict | None = None) -> None:
    data = load_checkpoint(paths)
    if data.get("fingerprint") != fingerprint:
        data = {"fingerprint": fingerprint, "stages": {}}
    stages = data.setdefault("stages", {})
    stages[stage] = {"complete": True, **(extra or {})}
    data["fingerprint"] = fingerprint
    save_checkpoint(paths, data)


def stage_complete(paths: Paths, fingerprint: str, stage: str, required: list[Path]) -> bool:
    data = load_checkpoint(paths)
    if data.get("fingerprint") != fingerprint:
        return False
    info = (data.get("stages") or {}).get(stage) or {}
    if not info.get("complete"):
        return False
    return all(p.exists() and p.stat().st_size > 0 for p in required)


def atomic_to_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)


def scenario_labels(methodology: dict | None = None) -> list[str]:
    methodology = methodology or load_methodology()
    return [f"S{int(round(float(s) * 100))}" for s in methodology["scenarios"]]


def state_profile_files(paths: Paths, state: str, labels: list[str] | None = None) -> list[Path]:
    labels = labels or scenario_labels()
    return [paths.out_substation_profiles / lab / f"{state}.parquet" for lab in labels]


def state_profiles_complete(paths: Paths, state: str, labels: list[str] | None = None) -> bool:
    files = state_profile_files(paths, state, labels)
    return all(p.exists() and p.stat().st_size > 0 for p in files)


def log_skip(stage: str) -> None:
    log(f"{stage}: skip (already complete for this run; pass --force to recompute)")
