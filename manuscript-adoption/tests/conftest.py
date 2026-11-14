from __future__ import annotations

from pathlib import Path

import pytest

from evload.paths import Paths

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def project_root() -> Path:
    return ROOT


@pytest.fixture
def paths(project_root: Path) -> Paths:
    return Paths(project_root)


def has_library(p: Paths) -> bool:
    return (p.library_dir / "profiles.parquet").exists()


def has_vt_inputs(p: Paths) -> bool:
    return (p.adoption_inputs / "population_census_tract.csv").exists() and (
        p.adoption_inputs / "EV_counts_state.xlsx"
    ).exists()
