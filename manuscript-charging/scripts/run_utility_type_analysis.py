"""Utility ownership comparison for Section 3.4 (cooperative / IOU / municipal)."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from evload.extensions.utility_type.compute import (
    build_substation_metrics,
    build_summary,
    delay_by_ownership,
    load_national_service_map,
    load_polygon_peaks,
    managed_charging_vs_x0,
    voronoi_ownership_map,
)
from evload.extensions.utility_type.eia861 import build_crosswalk, load_eia861_frame
from evload.extensions.utility_type.plots import (
    figure_a_peak_distributions,
    figure_b_threshold_exceedance,
    figure_c_managed_charging,
    managed_response_similarity,
    write_cdf_figures,
)
from evload.extensions.utility_type.writeup import write_discussion, write_findings, write_section_draft
from evload.paths import Paths

OUT = ROOT / "analysis" / "utility_type"


def _load_polygons(paths: Paths):
    tariffs_appendix = paths.analysis_tariffs / "tables" / "consolidated_utility_tariffs.parquet"
    appendix = pd.read_parquet(tariffs_appendix)[["eia_id", "utility_name", "study_state"]]
    frame = load_eia861_frame(OUT / "raw", download=True)
    live = pd.read_parquet(paths.out_metrics / "substation_metrics.parquet")
    if int(live["Voronoi_ID"].nunique()) >= 37130 and "SERVICE" in live.columns:
        svc = live[["Voronoi_ID", "SERVICE", "STATE"]].drop_duplicates()
    else:
        svc = load_national_service_map(paths).assign(STATE="")
    crosswalk = build_crosswalk(appendix, frame, svc)
    polygons, source = load_polygon_peaks(paths, crosswalk)
    vmap = voronoi_ownership_map(svc, crosswalk)
    return live, crosswalk, polygons, vmap, source


def main() -> None:
    parser = argparse.ArgumentParser(description="Utility ownership comparison for Section 3.4")
    parser.add_argument("--cdfs-only", action="store_true", help="Regenerate ownership CDF figures only")
    parser.add_argument(
        "--figure-a-only",
        action="store_true",
        help="Regenerate Figure A (peak-distribution violins) only",
    )
    args = parser.parse_args()
    paths = Paths(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    metrics, crosswalk, polygons, vmap, source = _load_polygons(paths)
    if args.figure_a_only:
        print(f"peak source: {source}")
        print(f"unique Voronoi: {polygons['Voronoi_ID'].nunique():,}")
        path = figure_a_peak_distributions(polygons, fig_dir)
        print(f"wrote {path}")
        return
    if args.cdfs_only:
        print(f"peak source: {source}")
        print(f"unique Voronoi: {polygons['Voronoi_ID'].nunique():,}")
        wrote = write_cdf_figures(polygons, fig_dir)
        for path in wrote.values():
            print(f"wrote {path}")
        return

    crosswalk_out = OUT / "utility_ownership_crosswalk.csv"
    export_cols = [
        "eia_id",
        "utility_name",
        "study_state",
        "ownership_class",
        "eia_ownership",
        "eia_ownership_code",
        "modeled_states",
        "n_substations",
        "in_modeled_network",
        "eia_match_status",
        "eia_utility_name",
        "eia_data_year",
    ]
    crosswalk[export_cols].sort_values(["ownership_class", "utility_name"]).to_csv(crosswalk_out, index=False)

    metrics_long = build_substation_metrics(polygons, crosswalk)
    metrics_long.to_csv(OUT / "utility_type_substation_metrics.csv", index=False)
    metrics_long.to_csv(OUT / "utility_type_metrics.csv", index=False)

    managed = managed_charging_vs_x0(polygons)
    managed.to_csv(OUT / "utility_type_managed_charging.csv", index=False)
    delay = delay_by_ownership(polygons, vmap)
    delay.to_csv(OUT / "utility_type_threshold_delay.csv", index=False)
    summary = build_summary(metrics_long, managed, delay, crosswalk)
    summary.to_csv(OUT / "utility_type_summary.csv", index=False)

    figure_a_peak_distributions(polygons, fig_dir)
    figure_b_threshold_exceedance(metrics_long, fig_dir)
    write_cdf_figures(polygons, fig_dir)
    sim = managed_response_similarity(managed)
    fig_c = figure_c_managed_charging(managed, fig_dir)

    meta = {
        "n_appendix_utilities": int(len(crosswalk)),
        "n_modeled_utilities": int(crosswalk["in_modeled_network"].sum()),
        "n_substations_modeled": int(crosswalk["n_substations"].sum()),
        "ownership_counts_appendix": crosswalk["ownership_class"].value_counts().to_dict(),
        "utilities_zero_substations": crosswalk.loc[~crosswalk["in_modeled_network"], ["eia_id", "utility_name"]]
        .astype(str)
        .to_dict(orient="records"),
        "name_mismatches": crosswalk.loc[
            crosswalk["eia_match_status"] == "eia_id_name_mismatch",
            ["eia_id", "utility_name", "eia_utility_name"],
        ].astype(str).to_dict(orient="records"),
        "managed_response_similarity_2050_s100": sim,
        "figure_c_generated": fig_c is not None,
    }
    (OUT / "validation_meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    n_unmatched_subs = int((vmap["ownership_class"] == "unmatched").sum())
    write_findings(
        OUT / "utility_type_findings.md",
        crosswalk=crosswalk,
        metrics=metrics_long,
        managed=managed,
        delay=delay,
        figure_c_skipped=fig_c is None,
        sim=sim,
        n_unmatched_substations=n_unmatched_subs,
    )
    write_section_draft(OUT / "section_3_4_results_draft.md", metrics_long, sim)
    write_discussion(OUT / "section_3_4_discussion.md", metrics_long)

    zip_path = _write_results_zip()
    print(f"wrote {crosswalk_out}")
    print(f"wrote {OUT / 'utility_type_metrics.csv'}")
    print(f"wrote {OUT / 'utility_type_summary.csv'}")
    print(f"wrote figures under {fig_dir}")
    print(f"wrote {OUT / 'utility_type_findings.md'}")
    print(f"wrote {OUT / 'section_3_4_results_draft.md'}")
    print(f"wrote {zip_path}")


def _write_results_zip() -> Path:
    zip_path = OUT / "utility_type_section_3_4.zip"
    skip_suffixes = {".zip"}
    skip_names = {"utility_type_section_3_4.zip"}
    runner = ROOT / "scripts" / "run_utility_type_analysis.py"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if runner.exists():
            zf.write(runner, "scripts/run_utility_type_analysis.py")
        for path in sorted(OUT.rglob("*")):
            if not path.is_file():
                continue
            if path.name in skip_names or path.suffix in skip_suffixes:
                continue
            if "__pycache__" in path.parts:
                continue
            if path.parent.name == "raw" and path.suffix in {".zip", ".xlsx"}:
                continue
            zf.write(path, path.relative_to(OUT.parent))
    return zip_path


if __name__ == "__main__":
    main()
