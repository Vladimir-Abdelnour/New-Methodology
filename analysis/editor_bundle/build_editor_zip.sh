#!/usr/bin/env bash
# Build analysis/editor_manuscript_data.zip for editor/coauthor handoff.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BUNDLE="$ROOT/analysis/editor_bundle"
OUT="$ROOT/analysis/editor_manuscript_data.zip"
STAGE="$BUNDLE/_stage"
rm -rf "$STAGE"
mkdir -p "$STAGE"/{tables,tariffs,findings,peak_timing,figures/data,figures/images,geography,metrics}

cp "$BUNDLE/EDITOR_DATA_README.md" "$STAGE/"
cp "$ROOT/analysis/findings/journal_revision.md" "$STAGE/findings/"
cp "$ROOT/analysis/tables/coverage_flag.json" "$STAGE/tables/"
cp "$ROOT/analysis/tables/energy_throughput_summary.csv" "$STAGE/tables/"
cp "$ROOT/analysis/tables/energy_vs_x0_substation_pct.csv" "$STAGE/tables/"
cp "$ROOT/analysis/tariffs/tables/local_delay_cost.csv" "$STAGE/tariffs/"
cp "$ROOT/analysis/tariffs/tables/local_delay_cost_summary.json" "$STAGE/tariffs/"
cp "$ROOT/analysis/tariffs/findings/local_delay_cost.md" "$STAGE/tariffs/"
cp "$ROOT/analysis/tables/managed_profile_peak_time_stats.json" "$STAGE/peak_timing/"
cp "$ROOT/data/outputs/figures/data/figure_27_normalized_charging_profiles.parquet" "$STAGE/figures/data/"
cp "$ROOT/data/outputs/figures/data/figure_37_energy_distribution.parquet" "$STAGE/figures/data/"
cp "$ROOT/data/outputs/figures/data/figure_40_energy_throughput_map.parquet" "$STAGE/figures/data/"
cp "$ROOT/data/outputs/figures/images/figure_39_load_factor_vs_x.png" "$STAGE/figures/images/"
cp "$ROOT/data/outputs/figures/images/figure_40_energy_throughput_map.png" "$STAGE/figures/images/"
cp "$ROOT/data/outputs/figures/_cache/voronoi_simplified.parquet" "$STAGE/geography/"
cp "$ROOT/analysis/tables/substation_energy_metrics.parquet" "$STAGE/metrics/"

rm -f "$OUT"
(cd "$STAGE" && zip -r -q "$OUT" .)
rm -rf "$STAGE"
echo "Wrote $OUT ($(du -h "$OUT" | cut -f1))"
