"""Project paths and YAML config loaders."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent.parent


def _find_project_root(start: Path | None = None) -> Path:
    here = start or Path.cwd()
    for candidate in [here, *here.parents]:
        if (candidate / "config" / "methodology.yaml").exists():
            return candidate
    return PROJECT_ROOT


class Paths:
    def __init__(self, root: Path | None = None) -> None:
        self.root = _find_project_root(root)
        self.config_dir = self.root / "config"
        self.data_inputs = self.root / "data" / "inputs"
        self.data_outputs = self.root / "data" / "outputs"
        self.adoption_inputs = self.data_inputs / "adoption"
        self.geography_inputs = self.data_inputs / "geography"
        self.charging_inputs = self.data_inputs / "charging"
        self.library_dir = self.data_inputs / "evi_pro_library"
        self.adoption_forecast = (
            self.data_inputs / "adoption_forecast" / "tract_adoption_forecast.parquet"
        )
        self.mappings_dir = self.geography_inputs / "mappings"
        self.out_adoption = self.data_outputs / "adoption"
        self.out_geospatial = self.data_outputs / "geospatial"
        self.out_charging = self.data_outputs / "charging"
        self.out_county_profiles = self.out_charging / "county_profiles"
        self.out_substation_profiles = self.out_charging / "substation_profiles"
        self.out_metrics = self.data_outputs / "metrics"
        self.out_qa = self.data_outputs / "qa"
        self.out_figures = self.data_outputs / "figures"
        self.out_figures_images = self.out_figures / "images"
        self.out_figures_pdf = self.out_figures / "pdf"
        self.out_figures_svg = self.out_figures / "svg"
        self.out_figures_data = self.out_figures / "data"
        self.analysis = self.root / "analysis"
        self.analysis_tables = self.analysis / "tables"
        self.analysis_peak_hours = self.analysis / "peak_hours"
        self.analysis_tariffs = self.analysis / "tariffs"
        self.analysis_utility_type = self.analysis / "utility_type"

    def ensure_output_dirs(self) -> None:
        for d in (
            self.out_adoption,
            self.out_geospatial,
            self.out_county_profiles,
            self.out_substation_profiles,
            self.out_metrics,
            self.out_qa,
            self.out_figures,
            self.out_figures_images,
            self.out_figures_pdf,
            self.out_figures_svg,
            self.out_figures_data,
        ):
            d.mkdir(parents=True, exist_ok=True)


def load_yaml(path: Path) -> dict[str, Any]:
    with open(path) as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


def load_methodology(paths: Paths | None = None) -> dict[str, Any]:
    p = paths or Paths()
    return load_yaml(p.config_dir / "methodology.yaml")


def load_assumptions(paths: Paths | None = None) -> dict[str, Any]:
    p = paths or Paths()
    return load_yaml(p.config_dir / "assumptions.yaml")
