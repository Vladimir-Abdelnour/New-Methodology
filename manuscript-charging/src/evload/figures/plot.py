"""Figure entry point used by the pipeline. Plotting lives in `publication.py`."""

from __future__ import annotations

from evload.figures.publication import write_publication_figures
from evload.paths import Paths


def write_all_figures(paths: Paths | None = None) -> None:
    write_publication_figures(paths)


if __name__ == "__main__":
    write_all_figures()
