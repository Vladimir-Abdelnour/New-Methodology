"""Assign tariff archetypes and refresh consolidated tables."""

from __future__ import annotations

import json

import pandas as pd

from evload.extensions.tariffs.archetypes import assign_archetypes, archetype_summary
from evload.paths import Paths

TABLES = Paths().analysis_tariffs / "tables"


def main() -> None:
    consolidated = pd.read_parquet(TABLES / "consolidated_utility_tariffs.parquet")
    summary = pd.read_parquet(TABLES / "utility_tariff_summary.parquet")
    rates = pd.read_parquet(TABLES / "residential_rates.parquet")
    jurisdictions_path = TABLES / "consolidated_jurisdictions.csv"
    jurisdictions = pd.read_csv(jurisdictions_path) if jurisdictions_path.exists() else None

    enriched = assign_archetypes( consolidated, summary, rates, jurisdictions)
    drop_cols = [col for col in enriched.columns if col in {"jurisdiction_text", "usurdb_rate_names"}]
    export = enriched.drop(columns=drop_cols, errors="ignore")

    TABLES.mkdir(parents=True, exist_ok=True)
    export.to_parquet(TABLES / "consolidated_utility_tariffs.parquet", index=False)
    export_cols = [column for column in export.columns if not column.startswith("relative_h")]
    export[export_cols].to_csv(TABLES / "consolidated_utility_tariffs.csv", index=False)

    archetype_table = export[
        [
            "eia_id",
            "utility_name",
            "study_state",
            "tariff_archetype",
            "tariff_archetype_label",
            "archetype_rationale",
            "adopted_tou",
            "adopted_layer",
            "has_hourly_price_signal",
            "profile_spread",
            "temporal_tariff_archetype",
            "profile_source",
            "temporal_overlap_class",
            "temporal_high_price_contained_in_12_20",
        ]
    ].copy()
    archetype_table.to_parquet(TABLES / "tariff_archetypes.parquet", index=False)
    archetype_table.to_csv(TABLES / "tariff_archetypes.csv", index=False)

    summary_json = archetype_summary(export)
    (TABLES / "tariff_archetype_summary.json").write_text(json.dumps(summary_json, indent=2) + "\n")
    print(json.dumps(summary_json, indent=2))


if __name__ == "__main__":
    main()
