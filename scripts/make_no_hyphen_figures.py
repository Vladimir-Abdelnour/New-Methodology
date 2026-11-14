"""Write hyphen-corrected copies of the manuscript charts.

Publication files under data/outputs/figures/{images,pdf,svg} are left in place.
Corrected copies go to data/outputs/figures/no hyphen/.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from evload.analysis.manuscript.journal_revision import LEGACY_THRESHOLDS_MW, crossing_and_delay
from evload.extensions.utility_type.compute import (
    build_substation_metrics,
    load_national_service_map,
    load_polygon_peaks,
    managed_charging_vs_x0,
)
from evload.extensions.utility_type.eia861 import build_crosswalk, load_eia861_frame
from evload.extensions.utility_type.plots import (
    figure_a_peak_distributions,
    figure_b_threshold_exceedance,
    figure_c_managed_charging,
)
from evload.figures import data as D
from evload.figures.ferc714_peak_window import fig36_ferc714_peak_hour_heatmap
from evload.figures.journal_revision import deferral_heatmap, deferral_lines, load_factor_vs_x, peak_violin_panels
from evload.figures.results_revision import _peaks, fig29_annual_vs_peak_window
from evload.figures.publication import fig10a_participation, fig10c_participation_pct, fig21_best_x_comparison
from evload.figures.style import HIGH_ADOPTION, maybe_mpl
from evload.paths import Paths

DEST = ROOT / "data" / "outputs" / "figures" / "no hyphen"


def _redirect(paths: Paths) -> None:
    paths.out_figures = DEST
    paths.out_figures_images = DEST / "images"
    paths.out_figures_pdf = DEST / "pdf"
    paths.out_figures_svg = DEST / "svg"
    paths.out_figures_data = DEST / "data"
    for folder in (
        paths.out_figures_images,
        paths.out_figures_pdf,
        paths.out_figures_svg,
        paths.out_figures_data,
    ):
        folder.mkdir(parents=True, exist_ok=True)


def _energy_metrics(paths: Paths) -> pd.DataFrame:
    frame = pd.read_parquet(paths.analysis_tables / "substation_energy_metrics.parquet")
    frame = frame.copy()
    frame["STATE"] = ""
    frame["SERVICE"] = ""
    frame["peak_kw"] = frame["peak_mw"].astype(float) * 1e3
    return frame


def _metrics_from_energy(energy: pd.DataFrame):
    def metrics(paths, *, year=None, scenario=None, smart_pct=None, columns=None):
        del paths, columns
        out = energy
        if year is not None:
            years = [int(y) for y in year] if isinstance(year, (list, tuple)) else [int(year)]
            out = out[out["year"].isin(years)]
        if scenario is not None:
            out = out[np.isclose(out["scenario"].astype(float), float(scenario))]
        if smart_pct is not None:
            xs = [float(x) for x in smart_pct] if isinstance(smart_pct, (list, tuple)) else [float(smart_pct)]
            values = out["smart_pct"].to_numpy(dtype=float)
            mask = np.zeros(len(values), dtype=bool)
            for x in xs:
                mask |= np.isclose(values, x)
            out = out.loc[mask]
        return out.copy()

    return metrics


def _ownership(paths: Paths, service_data: Path):
    appendix = pd.read_parquet(paths.analysis_tariffs / "tables" / "consolidated_utility_tariffs.parquet")
    appendix = appendix[["eia_id", "utility_name", "study_state"]]
    frame = load_eia861_frame(paths.analysis_utility_type / "raw", download=False)
    live = pd.read_parquet(paths.out_metrics / "substation_metrics.parquet")
    saved = paths.out_figures_data
    paths.out_figures_data = service_data
    try:
        if int(live["Voronoi_ID"].nunique()) >= 37130 and "SERVICE" in live.columns:
            svc = live[["Voronoi_ID", "SERVICE", "STATE"]].drop_duplicates()
        else:
            svc = load_national_service_map(paths).assign(STATE="")
        crosswalk = build_crosswalk(appendix, frame, svc)
        polygons, _source = load_polygon_peaks(paths, crosswalk)
    finally:
        paths.out_figures_data = saved
    return polygons, build_substation_metrics(polygons, crosswalk), managed_charging_vs_x0(polygons)


def main() -> None:
    paths = Paths(ROOT)
    service_data = paths.out_figures_data
    _redirect(paths)
    plt = maybe_mpl()
    energy = _energy_metrics(paths)
    D.metrics = _metrics_from_energy(energy)

    print("Figure 11  peak violins")
    peaks = _peaks(paths)
    peak_violin_panels(paths, plt, peaks, log=True)
    peak_violin_panels(paths, plt, peaks, log=True, clean=True)

    print("Figure 13  annual peak vs peak-demand hours")
    fig29_annual_vs_peak_window(paths, plt)

    print("Figure 15  load factor")
    load_factor_vs_x(paths, plt, energy[np.isclose(energy["scenario"].astype(float), HIGH_ADOPTION)])

    print("Figure 18  managed charging participation")
    fig10a_participation(paths, plt)
    fig10c_participation_pct(paths, plt)
    fig21_best_x_comparison(paths, plt)

    print("Figures 20 companion  deferral threshold charts")
    part = energy[np.isclose(energy["scenario"].astype(float), HIGH_ADOPTION)][
        ["Voronoi_ID", "year", "smart_pct", "peak_mw"]
    ]
    _micro, summary = crossing_and_delay(part, thresholds=LEGACY_THRESHOLDS_MW, keep_micro=False)
    deferral_lines(paths, plt, summary)
    deferral_heatmap(paths, plt, summary, LEGACY_THRESHOLDS_MW)

    print("Appendix C.1  summer maximum demand hour")
    fig36_ferc714_peak_hour_heatmap(paths, plt)

    print("Figures 19 and 20  ownership")
    polygons, metrics_long, managed = _ownership(paths, service_data)
    figure_a_peak_distributions(polygons, DEST)
    figure_b_threshold_exceedance(metrics_long, DEST)
    figure_c_managed_charging(managed, DEST)
    print(f"Wrote {DEST}")


if __name__ == "__main__":
    main()
