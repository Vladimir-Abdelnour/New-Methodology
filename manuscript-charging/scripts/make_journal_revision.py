"""Build the journal-revision figures and tables from existing metrics.

Does not recompute adoption or 15-minute charging profiles.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from evload.analysis.manuscript.distributions import polygon_peaks
from evload.analysis.manuscript.journal_revision import (
    HIGH_ADOPTION,
    LEGACY_THRESHOLDS_MW,
    X_UNMANAGED,
    assert_same_population,
    correlations,
    crossing_and_delay,
    distribution_summary,
    energy_summary,
    peak_response_vs_unmanaged,
    polygon_metrics,
    scenarios_present,
    substation_energy_change,
    year_threshold_stats,
)
from evload.figures import data as D
from evload.figures.geo import GeoBundle
from evload.figures.journal_revision import (
    deferral_heatmap,
    deferral_lines,
    energy_distribution,
    energy_map,
    load_factor_vs_x,
    peak_cdf_panels,
    peak_percentile_bars,
    peak_violin_panels,
    peak_vs_energy,
    unmanaged_peak_maps,
    unmanaged_peak_maps_three_year,
    unmanaged_year_cdf,
)
from evload.figures.style import FORECAST_YEARS, SMART_X, maybe_mpl, ratio_sensitive_peak_norm
from evload.paths import Paths
from evload.progress import log


def _continuous_thresholds(peaks: pd.DataFrame) -> tuple[float, ...]:
    pos = peaks.loc[peaks["peak_mw"] > 0, "peak_mw"]
    hi = min(float(np.quantile(pos, 0.995)), 80.0)
    grid = np.geomspace(0.25, max(hi, 1.0), 36)
    merged = np.unique(np.concatenate([grid, np.asarray(LEGACY_THRESHOLDS_MW, dtype=float)]))
    return tuple(float(v) for v in merged)


def main() -> None:
    paths = Paths(ROOT)
    paths.ensure_output_dirs()
    tables = paths.analysis_tables
    tables.mkdir(parents=True, exist_ok=True)
    plt = maybe_mpl()

    log("Journal revision: load high-adoption peaks")
    energy_path = paths.analysis_tables / "substation_energy_metrics.parquet"
    if energy_path.exists():
        em = pd.read_parquet(
            energy_path,
            columns=["Voronoi_ID", "scenario", "year", "smart_pct", "peak_mw"],
        )
        peaks = em[np.isclose(em["scenario"].astype(float), HIGH_ADOPTION)].copy()
        peaks["scenario"] = float(HIGH_ADOPTION)
    else:
        raw = D.metrics(paths, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X), year=list(FORECAST_YEARS))
        peaks = polygon_peaks(raw)
    n = assert_same_population(peaks)
    log(f"  {n:,} substations × {len(FORECAST_YEARS)} years × {len(SMART_X)} managed-charging fractions")

    dist = distribution_summary(peaks)
    dist_path = tables / "peak_distribution_summary_S100.csv"
    dist.to_csv(dist_path, index=False)
    year_stats = year_threshold_stats(peaks)
    year_path = tables / "peak_year_x0_quantile_thresholds_S100.csv"
    year_stats.to_csv(year_path, index=False)

    log("Journal revision: 2050 percentile bars")
    peak_percentile_bars(paths, plt, peaks)

    log("Journal revision: distribution figures")
    peak_violin_panels(paths, plt, peaks, log=True)
    peak_violin_panels(paths, plt, peaks, log=True, clean=True)
    peak_violin_panels(paths, plt, peaks, log=False)
    peak_cdf_panels(paths, plt, peaks, log=True)
    peak_cdf_panels(paths, plt, peaks, log=False)
    unmanaged_year_cdf(paths, plt, peaks, log=True, complementary=False)
    unmanaged_year_cdf(paths, plt, peaks, log=False, complementary=False)
    unmanaged_year_cdf(paths, plt, peaks, log=True, complementary=True)
    unmanaged_year_cdf(paths, plt, peaks, log=False, complementary=True)

    log("Journal revision: threshold delay")
    micro, discrete = crossing_and_delay(peaks, thresholds=LEGACY_THRESHOLDS_MW, keep_micro=True)
    micro_path = tables / "deferral_all_x_crossings_S100.csv"
    micro.to_csv(micro_path, index=False)
    _, continuous = crossing_and_delay(peaks, thresholds=_continuous_thresholds(peaks), keep_micro=False)
    discrete_path = tables / "deferral_all_x_summary_S100.csv"
    discrete.to_csv(discrete_path, index=False)
    continuous.to_csv(tables / "deferral_all_x_continuous_S100.csv", index=False)
    response = peak_response_vs_unmanaged(peaks)
    response_path = tables / "deferral_peak_response_vs_x0_S100.csv"
    response.to_csv(response_path, index=False)
    deferral_lines(paths, plt, continuous)
    deferral_heatmap(paths, plt, discrete, LEGACY_THRESHOLDS_MW)

    log("Journal revision: energy throughput from stored annual_kwh")
    full = pd.read_parquet(
        paths.out_metrics / "substation_metrics.parquet",
        columns=["Voronoi_ID", "scenario", "year", "smart_pct", "peak_kw", "annual_kwh", "EV_count"],
    )
    full = full[full["year"].isin(list(FORECAST_YEARS))]
    scenarios_present(full)
    metrics = polygon_metrics(full)
    del full
    metrics_path = tables / "substation_energy_metrics.parquet"
    metrics.to_parquet(metrics_path, index=False)
    summary = energy_summary(metrics)
    energy_path = tables / "energy_throughput_summary.csv"
    summary.to_csv(energy_path, index=False)
    change = substation_energy_change(metrics)
    change_path = tables / "energy_vs_x0_substation_pct.csv"
    change.to_csv(change_path, index=False)
    corr = correlations(metrics, scenario=HIGH_ADOPTION, years=FORECAST_YEARS, smart_pcts=SMART_X)
    corr_path = tables / "energy_peak_correlations_S100.csv"
    corr.to_csv(corr_path, index=False)

    log("Journal revision: energy figures")
    energy_distribution(paths, plt, metrics)
    peak_vs_energy(paths, plt, metrics)
    load_factor_vs_x(paths, plt, metrics)

    log("Journal revision: maps")
    both = D.metrics(paths, scenario=HIGH_ADOPTION, smart_pct=[0.0, 1.0], year=list(FORECAST_YEARS), columns=["Voronoi_ID", "year", "smart_pct", "peak_kw"])
    both = both.copy()
    both["peak_mw"] = both["peak_kw"] / 1e3
    shared_vals = both["peak_mw"].to_numpy(dtype=float)
    shared_vals = shared_vals[np.isfinite(shared_vals) & (shared_vals > 0)]
    shared_norm = ratio_sensitive_peak_norm(shared_vals, typical_ratio=1.166)
    unmanaged = both[np.isclose(both["smart_pct"].astype(float), X_UNMANAGED)]
    geo = GeoBundle(paths)
    map_meta = unmanaged_peak_maps(paths, geo, plt, unmanaged, norm=shared_norm)
    unmanaged_peak_maps_three_year(paths, geo, plt, unmanaged)
    energy_map(paths, geo, plt, metrics)

    stats = {
        "n_substations": n,
        "years": list(FORECAST_YEARS),
        "smart_pct": list(SMART_X),
        "n_zero_per_slice": int(dist["n_zero"].iloc[0]),
        "distribution": dist.to_dict(orient="records"),
        "year_x0": year_stats.to_dict(orient="records"),
        "deferral_discrete": discrete.to_dict(orient="records"),
        "peak_response_2050": response[response["year"] == 2050].to_dict(orient="records"),
        "energy_s100": summary[np.isclose(summary["scenario"], HIGH_ADOPTION)].to_dict(orient="records"),
        "energy_change_s100": change[np.isclose(change["scenario"], HIGH_ADOPTION)].to_dict(orient="records"),
        "correlations_s100": corr.to_dict(orient="records"),
        "map_color_vmin_mw": map_meta["color_vmin_mw"],
        "map_color_vmax_mw": map_meta["color_vmax_mw"],
        "map_color_scale": map_meta["color_scale"],
        "outputs": {
            "distribution_csv": str(dist_path),
            "year_threshold_csv": str(year_path),
            "deferral_summary_csv": str(discrete_path),
            "deferral_micro_csv": str(micro_path),
            "peak_response_csv": str(response_path),
            "energy_summary_csv": str(energy_path),
            "energy_change_csv": str(change_path),
            "correlation_csv": str(corr_path),
            "energy_metrics_parquet": str(metrics_path),
        },
    }
    stats_path = tables / "journal_revision_stats.json"
    stats_path.write_text(json.dumps(stats, indent=2))
    log(f"Journal revision: stats {stats_path}")


if __name__ == "__main__":
    main()
