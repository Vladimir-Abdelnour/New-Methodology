"""Distribution, deferral, and energy-throughput summaries for the journal revision.

Reads existing substation metrics. Does not recompute adoption or charging profiles.
One substation is one Voronoi polygon: state slices are summed before any statistic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from evload.analysis.voronoi import aggregate_voronoi_peaks
from evload.figures.style import FORECAST_YEARS, SCENARIOS, SMART_X

HIGH_ADOPTION = 1.00
X_UNMANAGED = 0.0
HOURS_PER_YEAR = 8760.0
LEGACY_THRESHOLDS_MW = (1.0, 2.5, 5.0, 10.0, 25.0)
UNCHANGED_PCT = 1.0
HORIZON_YEAR = 2050


def polygon_metrics(m: pd.DataFrame) -> pd.DataFrame:
    """One row per Voronoi polygon × scenario × year × X."""
    out = aggregate_voronoi_peaks(
        m,
        value_cols=("peak_kw", "annual_kwh", "EV_count"),
        group_cols=("Voronoi_ID", "scenario", "year", "smart_pct"),
    )
    out["peak_mw"] = out["peak_kw"] / 1e3
    out["energy_mwh"] = out["annual_kwh"] / 1e3
    out["energy_gwh"] = out["annual_kwh"] / 1e6
    peak = out["peak_kw"].to_numpy(dtype=float)
    energy = out["annual_kwh"].to_numpy(dtype=float)
    lf = np.full(len(out), np.nan, dtype=float)
    ok = np.isfinite(peak) & np.isfinite(energy) & (peak > 0)
    lf[ok] = energy[ok] / (HOURS_PER_YEAR * peak[ok])
    out["load_factor"] = lf
    return out


def distribution_summary(peaks: pd.DataFrame) -> pd.DataFrame:
    """n, median, upper quantiles, and maximum for every year × X. Zeros are kept."""
    rows = []
    for x in SMART_X:
        part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(x))]
        for year in FORECAST_YEARS:
            vals = part.loc[part["year"] == int(year), "peak_mw"].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            rows.append(
                {
                    "scenario": float(HIGH_ADOPTION),
                    "year": int(year),
                    "smart_pct": float(x),
                    "n_substations": int(vals.size),
                    "n_zero": int(np.sum(vals == 0)),
                    "n_positive": int(np.sum(vals > 0)),
                    "median_mw": float(np.median(vals)) if vals.size else np.nan,
                    "p75_mw": float(np.percentile(vals, 75)) if vals.size else np.nan,
                    "p90_mw": float(np.percentile(vals, 90)) if vals.size else np.nan,
                    "p95_mw": float(np.percentile(vals, 95)) if vals.size else np.nan,
                    "p99_mw": float(np.percentile(vals, 99)) if vals.size else np.nan,
                    "maximum_mw": float(np.max(vals)) if vals.size else np.nan,
                    "minimum_mw": float(np.min(vals)) if vals.size else np.nan,
                }
            )
    return pd.DataFrame(rows)


def year_threshold_stats(peaks: pd.DataFrame, *, smart_pct: float = X_UNMANAGED) -> pd.DataFrame:
    """Quantiles and legacy exceedance shares for unmanaged charging. No pre-filtering."""
    part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(smart_pct))]
    rows = []
    for year in FORECAST_YEARS:
        vals = part.loc[part["year"] == int(year), "peak_mw"].to_numpy(dtype=float)
        vals = vals[np.isfinite(vals)]
        n = int(vals.size)
        rec = {
            "scenario": float(HIGH_ADOPTION),
            "smart_pct": float(smart_pct),
            "year": int(year),
            "n_substations": n,
            "median_mw": float(np.median(vals)) if n else np.nan,
            "p75_mw": float(np.percentile(vals, 75)) if n else np.nan,
            "p90_mw": float(np.percentile(vals, 90)) if n else np.nan,
            "p95_mw": float(np.percentile(vals, 95)) if n else np.nan,
            "p99_mw": float(np.percentile(vals, 99)) if n else np.nan,
            "maximum_mw": float(np.max(vals)) if n else np.nan,
        }
        for thr in LEGACY_THRESHOLDS_MW:
            key = f"share_exceeding_{thr:g}mw".replace(".", "p")
            rec[key] = float(np.mean(vals > thr)) if n else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)


def _first_index(above: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    has = above.any(axis=1)
    first = above.argmax(axis=1)
    return has, first


def crossing_and_delay(
    peaks: pd.DataFrame,
    *,
    thresholds: tuple[float, ...] = LEGACY_THRESHOLDS_MW,
    managed: tuple[float, ...] = (0.25, 0.50, 0.75, 1.00),
    keep_micro: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """First year at or above each MW threshold, and delay relative to X = 0.

    A substation that never crosses under either case is not a delay.
    If it crosses under X = 0 but not under managed charging by 2050, the delay
    is right-censored. The lower bound is 2050 minus the unmanaged crossing
    year, and is 0 when the unmanaged crossing is in 2050 itself (the horizon
    cannot confirm a 5-year delay). Censored rows do not receive an imputed delay.
    """
    years = [int(y) for y in FORECAST_YEARS]
    year_arr = np.asarray(years, dtype=float)
    ids = pd.Index(sorted(peaks["Voronoi_ID"].unique()))
    n_modeled = int(len(ids))
    wide = {}
    for x in (X_UNMANAGED, *managed):
        part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(x))]
        pivot = part.pivot_table(index="Voronoi_ID", columns="year", values="peak_mw", aggfunc="sum")
        pivot = pivot.reindex(index=ids, columns=years)
        wide[float(x)] = pivot.to_numpy(dtype=float)

    micro_rows = []
    summary_rows = []
    base = wide[X_UNMANAGED]
    for thr in thresholds:
        above_u = np.isfinite(base) & (base >= float(thr))
        has_u, idx_u = _first_index(above_u)
        year_u = np.where(has_u, year_arr[idx_u], np.nan)
        for x in managed:
            above_m = np.isfinite(wide[float(x)]) & (wide[float(x)] >= float(thr))
            has_m, idx_m = _first_index(above_m)
            year_m = np.where(has_m, year_arr[idx_m], np.nan)
            both = has_u & has_m
            avoided = has_u & ~has_m
            never = ~has_u & ~has_m
            managed_only = ~has_u & has_m
            observed = np.where(both, year_m - year_u, np.nan)
            lower = np.full(n_modeled, np.nan)
            lower[avoided] = np.maximum(float(HORIZON_YEAR) - year_u[avoided], 0.0)
            ge5 = (both & (observed >= 5.0)) | (avoided & (lower >= 5.0))
            ge10 = (both & (observed >= 10.0)) | (avoided & (lower >= 10.0))
            common = observed[both]
            summary_rows.append(
                {
                    "scenario": float(HIGH_ADOPTION),
                    "threshold_mw": float(thr),
                    "smart_pct": float(x),
                    "n_modeled": n_modeled,
                    "n_unmanaged_crossers": int(has_u.sum()),
                    "n_managed_crossers": int(has_m.sum()),
                    "n_common_crossers": int(both.sum()),
                    "n_never_either": int(never.sum()),
                    "n_managed_only": int(managed_only.sum()),
                    "n_avoided_by_2050": int(avoided.sum()),
                    "n_delayed_ge_5": int(ge5.sum()),
                    "n_delayed_ge_10": int(ge10.sum()),
                    "share_delayed_ge_5": float(ge5.mean()),
                    "share_delayed_ge_10": float(ge10.mean()),
                    "share_avoided_by_2050": float(avoided.mean()),
                    "median_delay_common_years": float(np.median(common)) if common.size else np.nan,
                    "p25_delay_common_years": float(np.percentile(common, 25)) if common.size else np.nan,
                    "p75_delay_common_years": float(np.percentile(common, 75)) if common.size else np.nan,
                }
            )
            if keep_micro:
                micro_rows.append(
                    pd.DataFrame(
                        {
                            "Voronoi_ID": ids.to_numpy(),
                            "scenario": float(HIGH_ADOPTION),
                            "threshold_mw": float(thr),
                            "smart_pct": float(x),
                            "year_unmanaged": year_u,
                            "year_managed": year_m,
                            "delay_years": observed,
                            "delay_lower_bound_years": lower,
                            "avoided_by_2050": avoided,
                            "delayed_ge_5": ge5,
                            "delayed_ge_10": ge10,
                            "never_either": never,
                        }
                    )
                )
    micro = pd.concat(micro_rows, ignore_index=True) if micro_rows else pd.DataFrame()
    return micro, pd.DataFrame(summary_rows)


def peak_response_vs_unmanaged(peaks: pd.DataFrame, *, year: int | None = None) -> pd.DataFrame:
    """Substation percent change in annual peak relative to X = 0."""
    keys = ["Voronoi_ID", "year"]
    base = peaks[np.isclose(peaks["smart_pct"].astype(float), X_UNMANAGED)][keys + ["peak_mw"]].rename(
        columns={"peak_mw": "peak_unmanaged_mw"}
    )
    rows = []
    for x in SMART_X:
        if abs(float(x)) < 1e-12:
            continue
        cur = peaks[np.isclose(peaks["smart_pct"].astype(float), float(x))][keys + ["peak_mw"]].rename(
            columns={"peak_mw": "peak_managed_mw"}
        )
        d = base.merge(cur, on=keys, how="inner")
        if year is not None:
            d = d[d["year"] == int(year)]
        for yr, g in d.groupby("year"):
            u = g["peak_unmanaged_mw"].to_numpy(dtype=float)
            m = g["peak_managed_mw"].to_numpy(dtype=float)
            pct = np.full(u.shape, np.nan)
            ok = np.isfinite(u) & np.isfinite(m) & (u > 0)
            pct[ok] = 100.0 * (m[ok] - u[ok]) / u[ok]
            finite = pct[np.isfinite(pct)]
            rows.append(
                {
                    "scenario": float(HIGH_ADOPTION),
                    "year": int(yr),
                    "smart_pct": float(x),
                    "n_substations": int(len(g)),
                    "n_with_positive_unmanaged": int(ok.sum()),
                    "median_pct_change": float(np.median(finite)) if finite.size else np.nan,
                    "p25_pct_change": float(np.percentile(finite, 25)) if finite.size else np.nan,
                    "p75_pct_change": float(np.percentile(finite, 75)) if finite.size else np.nan,
                    "p90_pct_change": float(np.percentile(finite, 90)) if finite.size else np.nan,
                    "p95_pct_change": float(np.percentile(finite, 95)) if finite.size else np.nan,
                    "share_lower": float(np.mean(finite < -UNCHANGED_PCT)) if finite.size else np.nan,
                    "share_higher": float(np.mean(finite > UNCHANGED_PCT)) if finite.size else np.nan,
                    "share_unchanged_within_1pct": float(np.mean(np.abs(finite) <= UNCHANGED_PCT)) if finite.size else np.nan,
                }
            )
    return pd.DataFrame(rows)


def energy_summary(metrics: pd.DataFrame) -> pd.DataFrame:
    """National and substation energy, peak, and load-factor summaries."""
    rows = []
    scenarios = sorted(float(s) for s in metrics["scenario"].unique())
    xs = sorted(float(x) for x in metrics["smart_pct"].unique())
    years = sorted(int(y) for y in metrics["year"].unique())
    for s in scenarios:
        for x in xs:
            for year in years:
                g = metrics[
                    np.isclose(metrics["scenario"].astype(float), s)
                    & np.isclose(metrics["smart_pct"].astype(float), x)
                    & (metrics["year"] == year)
                ]
                energy_gwh = g["energy_gwh"].to_numpy(dtype=float)
                peak = g["peak_mw"].to_numpy(dtype=float)
                lf = g["load_factor"].to_numpy(dtype=float)
                energy_ok = energy_gwh[np.isfinite(energy_gwh)]
                peak_ok = peak[np.isfinite(peak)]
                lf_ok = lf[np.isfinite(lf)]
                rows.append(
                    {
                        "scenario": s,
                        "year": year,
                        "smart_pct": x,
                        "n_substations": int(len(g)),
                        "national_twh": float(np.nansum(g["annual_kwh"].to_numpy(dtype=float)) / 1e9),
                        "mean_gwh": float(np.mean(energy_ok)) if energy_ok.size else np.nan,
                        "median_gwh": float(np.median(energy_ok)) if energy_ok.size else np.nan,
                        "p75_gwh": float(np.percentile(energy_ok, 75)) if energy_ok.size else np.nan,
                        "p90_gwh": float(np.percentile(energy_ok, 90)) if energy_ok.size else np.nan,
                        "p95_gwh": float(np.percentile(energy_ok, 95)) if energy_ok.size else np.nan,
                        "p99_gwh": float(np.percentile(energy_ok, 99)) if energy_ok.size else np.nan,
                        "maximum_gwh": float(np.max(energy_ok)) if energy_ok.size else np.nan,
                        "median_peak_mw": float(np.median(peak_ok)) if peak_ok.size else np.nan,
                        "median_load_factor": float(np.median(lf_ok)) if lf_ok.size else np.nan,
                        "p25_load_factor": float(np.percentile(lf_ok, 25)) if lf_ok.size else np.nan,
                        "p75_load_factor": float(np.percentile(lf_ok, 75)) if lf_ok.size else np.nan,
                        "n_load_factor": int(lf_ok.size),
                        "n_load_factor_above_1": int(np.sum(lf_ok > 1.0 + 1e-6)),
                        "n_load_factor_negative": int(np.sum(lf_ok < -1e-9)),
                    }
                )
    out = pd.DataFrame(rows)
    base = out[np.isclose(out["smart_pct"], X_UNMANAGED)][
        ["scenario", "year", "national_twh"]
    ].rename(columns={"national_twh": "national_twh_x0"})
    out = out.merge(base, on=["scenario", "year"], how="left")
    out["pct_national_energy_vs_x0"] = np.where(
        out["national_twh_x0"] > 0,
        100.0 * (out["national_twh"] - out["national_twh_x0"]) / out["national_twh_x0"],
        np.nan,
    )
    return out


def substation_energy_change(metrics: pd.DataFrame) -> pd.DataFrame:
    """Distribution of substation percent energy differences versus X = 0."""
    keys = ["Voronoi_ID", "scenario", "year"]
    base = metrics[np.isclose(metrics["smart_pct"].astype(float), X_UNMANAGED)][keys + ["annual_kwh"]].rename(
        columns={"annual_kwh": "kwh_x0"}
    )
    rows = []
    xs = sorted(float(x) for x in metrics["smart_pct"].unique() if abs(float(x)) > 1e-12)
    for x in xs:
        cur = metrics[np.isclose(metrics["smart_pct"].astype(float), x)][keys + ["annual_kwh"]].rename(
            columns={"annual_kwh": "kwh_x"}
        )
        d = base.merge(cur, on=keys, how="inner")
        for (s, year), g in d.groupby(["scenario", "year"]):
            u = g["kwh_x0"].to_numpy(dtype=float)
            m = g["kwh_x"].to_numpy(dtype=float)
            pct = np.full(u.shape, np.nan)
            ok = np.isfinite(u) & np.isfinite(m) & (u > 0)
            pct[ok] = 100.0 * (m[ok] - u[ok]) / u[ok]
            finite = pct[np.isfinite(pct)]
            abs_kwh = np.abs(m - u)
            abs_kwh = abs_kwh[np.isfinite(abs_kwh)]
            rows.append(
                {
                    "scenario": float(s),
                    "year": int(year),
                    "smart_pct": float(x),
                    "n_compared": int(ok.sum()),
                    "median_pct": float(np.median(finite)) if finite.size else np.nan,
                    "p05_pct": float(np.percentile(finite, 5)) if finite.size else np.nan,
                    "p95_pct": float(np.percentile(finite, 95)) if finite.size else np.nan,
                    "max_abs_pct": float(np.max(np.abs(finite))) if finite.size else np.nan,
                    "median_abs_kwh": float(np.median(abs_kwh)) if abs_kwh.size else np.nan,
                    "max_abs_kwh": float(np.max(abs_kwh)) if abs_kwh.size else np.nan,
                }
            )
    return pd.DataFrame(rows)


def correlations(metrics: pd.DataFrame, *, scenario: float, years: tuple[int, ...], smart_pcts: tuple[float, ...]) -> pd.DataFrame:
    rows = []
    for year in years:
        for x in smart_pcts:
            g = metrics[
                np.isclose(metrics["scenario"].astype(float), float(scenario))
                & (metrics["year"] == int(year))
                & np.isclose(metrics["smart_pct"].astype(float), float(x))
            ]
            e = g["energy_gwh"].to_numpy(dtype=float)
            p = g["peak_mw"].to_numpy(dtype=float)
            ok = np.isfinite(e) & np.isfinite(p) & (e > 0) & (p > 0)
            if int(ok.sum()) < 3:
                pearson = spearman = pearson_log = np.nan
                n = int(ok.sum())
            else:
                pearson = float(stats.pearsonr(e[ok], p[ok]).statistic)
                spearman = float(stats.spearmanr(e[ok], p[ok]).statistic)
                pearson_log = float(stats.pearsonr(np.log(e[ok]), np.log(p[ok])).statistic)
                n = int(ok.sum())
            rows.append(
                {
                    "scenario": float(scenario),
                    "year": int(year),
                    "smart_pct": float(x),
                    "n_positive": n,
                    "n_excluded_nonpositive": int((~ok).sum()),
                    "pearson_r": pearson,
                    "spearman_rho": spearman,
                    "pearson_log": pearson_log,
                }
            )
    return pd.DataFrame(rows)


def assert_same_population(peaks: pd.DataFrame) -> int:
    """Raise if a year or X is missing or the substation set changes."""
    n = None
    ids = None
    for year in FORECAST_YEARS:
        for x in SMART_X:
            part = peaks[(peaks["year"] == int(year)) & np.isclose(peaks["smart_pct"].astype(float), float(x))]
            if part.empty:
                raise ValueError(f"No substations for year {year}, X = {x}")
            got = set(part["Voronoi_ID"])
            if n is None:
                n = len(got)
                ids = got
            elif got != ids:
                raise ValueError(f"Substation population changed at year {year}, X = {x}")
    if 2045 not in set(int(y) for y in peaks["year"].unique()):
        raise ValueError("2045 is missing")
    return int(n)


def scenarios_present(metrics: pd.DataFrame) -> list[float]:
    found = sorted(float(s) for s in metrics["scenario"].unique())
    expected = [float(s) for s in SCENARIOS]
    missing = [s for s in expected if not any(np.isclose(s, f) for f in found)]
    if missing:
        raise ValueError(f"Adoption scenarios missing from metrics: {missing}")
    return found
