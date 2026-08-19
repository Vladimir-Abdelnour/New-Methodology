"""Interpolation weights for clipped continuous EVI bins."""

from __future__ import annotations

import numpy as np


def clip_and_interpolate_weights(value: float, bins: list[float]) -> dict[float, float]:
    bins = sorted(float(b) for b in bins)
    clipped = float(np.clip(value, bins[0], bins[-1]))
    weights = {b: 0.0 for b in bins}
    if clipped <= bins[0]:
        weights[bins[0]] = 1.0
        return weights
    if clipped >= bins[-1]:
        weights[bins[-1]] = 1.0
        return weights
    for lo, hi in zip(bins[:-1], bins[1:]):
        if lo <= clipped <= hi:
            weights[lo] = (hi - clipped) / (hi - lo)
            weights[hi] = (clipped - lo) / (hi - lo)
            return weights
    return weights


def weight_column_name(bin_value: float) -> str:
    if bin_value < 0:
        return f"w_m{abs(int(bin_value))}"
    return f"w_{int(bin_value)}"
