"""Manuscript-support tables derived from pipeline outputs."""

from evload.analysis.manuscript.coverage import write_coverage_flag
from evload.analysis.manuscript.distributions import write_distribution_tables
from evload.analysis.manuscript.early_adoption import write_early_adoption_tables
from evload.analysis.manuscript.peak_window import write_peak_window_tables
from evload.analysis.manuscript.threshold_crossing import write_threshold_summary
from evload.analysis.manuscript.utility_growth import write_utility_growth_table

__all__ = [
    "write_coverage_flag",
    "write_distribution_tables",
    "write_early_adoption_tables",
    "write_peak_window_tables",
    "write_threshold_summary",
    "write_utility_growth_table",
]
