"""Category-2 exploratory analyses on pipeline metrics."""

from evload.analysis.exploratory.peak_energy import peak_energy_section
from evload.analysis.exploratory.rank_stability import rank_stability_section
from evload.analysis.exploratory.separability import separability_section

__all__ = ["peak_energy_section", "rank_stability_section", "separability_section"]
