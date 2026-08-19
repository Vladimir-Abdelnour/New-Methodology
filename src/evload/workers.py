"""Memory-capped process pool size."""

from __future__ import annotations

import os

from evload.paths import Paths, load_methodology

_OVERRIDE: int | None = None
_RAM_OVERRIDE: float | None = None


def set_worker_override(n: int | None) -> None:
    global _OVERRIDE
    _OVERRIDE = n


def set_ram_budget_override(gb: float | None) -> None:
    global _RAM_OVERRIDE
    _RAM_OVERRIDE = None if gb is None else float(gb)


def effective_ram_budget_gb(paths: Paths | None = None, ram_budget_gb: float | None = None) -> float:
    if ram_budget_gb is not None:
        return float(ram_budget_gb)
    if _RAM_OVERRIDE is not None:
        return float(_RAM_OVERRIDE)
    try:
        cfg = load_methodology(paths or Paths()).get("compute", {}) or {}
    except Exception:
        cfg = {}
    return float(cfg.get("ram_budget_gb", 12.0))


def n_workers(paths: Paths | None = None, ram_budget_gb: float | None = None) -> int:
    """Workers so that workers × per_worker_gb stays at or under the RAM budget."""
    if _OVERRIDE is not None:
        return max(1, int(_OVERRIDE))
    cfg = {}
    try:
        cfg = load_methodology(paths or Paths()).get("compute", {}) or {}
    except Exception:
        cfg = {}
    budget = effective_ram_budget_gb(paths, ram_budget_gb)
    per = float(cfg.get("per_worker_gb", 1.5))
    # Parent holds allocation, county tables, and one profile chunk (~6 GB).
    reserve = float(cfg.get("parent_reserve_gb", 6.0))
    usable = max(per, budget - reserve)
    cpu = os.cpu_count() or 2
    by_ram = max(1, int(usable // per))
    n = min(cpu, by_ram)
    if cpu > 1:
        n = min(n, cpu - 1)
    return max(1, n)


def n_metrics_workers(paths: Paths | None = None, ram_budget_gb: float | None = None) -> int:
    """Fewer workers than logistic: each metrics parquet can expand to ~2.5 GB."""
    budget = effective_ram_budget_gb(paths, ram_budget_gb)
    per = 2.5
    reserve = 6.0
    cpu = os.cpu_count() or 2
    by_ram = max(1, int(max(per, budget - reserve) // per))
    n = min(cpu, by_ram)
    if cpu > 1:
        n = min(n, cpu - 1)
    return max(1, n)
