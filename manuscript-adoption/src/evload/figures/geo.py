"""Census and Voronoi geometries plus Albers USA choropleth helpers."""

from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from evload.ids import ABBR_TO_STATE_FIPS, STATE_FIPS_TO_ABBR, STATE_FIPS_TO_NAME
from evload.paths import Paths
from evload.progress import log

# 2021 cartographic boundaries still use Connecticut's 8 counties / old tract GEOIDs,
# matching ACS adoption inputs. GENZ2022+ switched CT to planning-region GEOIDs.
CENSUS_YEAR = 2021
CENSUS_CB = f"https://www2.census.gov/geo/tiger/GENZ{CENSUS_YEAR}/shp"
TRACT_ZIP = f"cb_{CENSUS_YEAR}_us_tract_500k.zip"
COUNTY_ZIP = f"cb_{CENSUS_YEAR}_us_county_500k.zip"
STATE_ZIP = f"cb_{CENSUS_YEAR}_us_state_500k.zip"

CONUS_CRS = "EPSG:5070"
AK_CRS = "EPSG:3338"
HI_CRS = (
    "+proj=aea +lat_1=8 +lat_2=18 +lat_0=13 +lon_0=-157 +x_0=0 +y_0=0 "
    "+datum=NAD83 +units=m +no_defs"
)

TERRITORY_FIPS = {"60", "66", "69", "72", "78"}  # AS, GU, MP, PR, VI
AK_FIPS = "02"
HI_FIPS = "15"

USER_AGENT = "evload-publication-figures/1.0 (census-cartographic-boundaries)"


def _gpd():
    import geopandas as gpd

    return gpd


def _shapely_make_valid(geom):
    from shapely import make_valid

    return geom.map(lambda g: make_valid(g) if g is not None else g)


def boundary_dir(paths: Paths) -> Path:
    d = paths.geography_inputs / "boundaries"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cache_dir(paths: Paths) -> Path:
    d = paths.out_figures / "_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(f"  downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return dest


def _read_census_zip(zip_path: Path):
    gpd = _gpd()
    return gpd.read_file(f"zip://{zip_path}")


def _standardize_geoid(series: pd.Series, width: int) -> pd.Series:
    s = series.astype(str).str.replace(r"\.0$", "", regex=True)
    digits = s.str.replace(r"\D", "", regex=True)
    return digits.str[-width:].str.zfill(width)


def load_states(paths: Paths, force: bool = False):
    gpd = _gpd()
    cache = cache_dir(paths) / f"states_wgs84_cb{CENSUS_YEAR}.parquet"
    if cache.exists() and not force:
        return gpd.read_parquet(cache)
    z = _download(f"{CENSUS_CB}/{STATE_ZIP}", boundary_dir(paths) / STATE_ZIP)
    gdf = _read_census_zip(z)
    gdf["state_id"] = _standardize_geoid(gdf["GEOID"], 2)
    gdf["state_name"] = gdf["state_id"].map(STATE_FIPS_TO_NAME)
    gdf["STATE"] = gdf["state_id"].map(STATE_FIPS_TO_ABBR)
    gdf = gdf[~gdf["state_id"].isin(TERRITORY_FIPS)].copy()
    gdf = gdf[["state_id", "STATE", "state_name", "geometry"]].to_crs(4326)
    gdf.geometry = _shapely_make_valid(gdf.geometry)
    gdf.to_parquet(cache, index=False)
    return gdf


def load_counties(paths: Paths, force: bool = False):
    gpd = _gpd()
    cache = cache_dir(paths) / f"counties_wgs84_cb{CENSUS_YEAR}.parquet"
    if cache.exists() and not force:
        return gpd.read_parquet(cache)
    z = _download(f"{CENSUS_CB}/{COUNTY_ZIP}", boundary_dir(paths) / COUNTY_ZIP)
    gdf = _read_census_zip(z)
    gdf["county_id"] = _standardize_geoid(gdf["GEOID"], 5)
    gdf["state_id"] = gdf["county_id"].str[:2]
    gdf = gdf[~gdf["state_id"].isin(TERRITORY_FIPS)].copy()
    gdf = gdf[["county_id", "state_id", "geometry"]].to_crs(4326)
    gdf.geometry = _shapely_make_valid(gdf.geometry)
    gdf.geometry = gdf.geometry.simplify(0.005, preserve_topology=True)
    gdf.to_parquet(cache, index=False)
    return gdf


def load_tracts(paths: Paths, force: bool = False):
    gpd = _gpd()
    cache = cache_dir(paths) / f"tracts_wgs84_cb{CENSUS_YEAR}.parquet"
    if cache.exists() and not force:
        return gpd.read_parquet(cache)
    z = _download(f"{CENSUS_CB}/{TRACT_ZIP}", boundary_dir(paths) / TRACT_ZIP)
    gdf = _read_census_zip(z)
    gdf["tract_id"] = _standardize_geoid(gdf["GEOID"], 11)
    gdf["county_id"] = gdf["tract_id"].str[:5]
    gdf["state_id"] = gdf["tract_id"].str[:2]
    gdf = gdf[~gdf["state_id"].isin(TERRITORY_FIPS)].copy()
    gdf = gdf[["tract_id", "county_id", "state_id", "geometry"]].to_crs(4326)
    gdf.geometry = _shapely_make_valid(gdf.geometry)
    gdf.geometry = gdf.geometry.simplify(0.008, preserve_topology=True)
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notna()].copy()
    gdf.to_parquet(cache, index=False)
    log(f"  cached {len(gdf):,} census tract polygons")
    return gdf


def load_voronoi(paths: Paths, force: bool = False):
    gpd = _gpd()
    cache = cache_dir(paths) / "voronoi_simplified.parquet"
    if cache.exists() and not force:
        return gpd.read_parquet(cache)
    files = sorted((paths.geography_inputs / "voronoi").glob("*_voronoi.geojson"))
    if not files:
        raise FileNotFoundError(f"No Voronoi geojson in {paths.geography_inputs / 'voronoi'}")
    parts = []
    for i, f in enumerate(files, start=1):
        if i == 1 or i % 25 == 0 or i == len(files):
            log(f"  Voronoi {i}/{len(files)} {f.name}")
        gdf = gpd.read_file(f)
        if gdf.crs is None:
            gdf = gdf.set_crs(4326)
        else:
            gdf = gdf.to_crs(4326)
        keep = [c for c in ("Voronoi_ID", "STATE", "SERVICE", "geometry") if c in gdf.columns]
        gdf = gdf[keep].copy()
        if "Voronoi_ID" not in gdf.columns:
            continue
        gdf["Voronoi_ID"] = gdf["Voronoi_ID"].astype(str)
        if "STATE" in gdf.columns:
            gdf["STATE"] = gdf["STATE"].astype(str).str.upper()
        else:
            gdf["STATE"] = f.name[:2]
        if "SERVICE" in gdf.columns:
            gdf["SERVICE"] = gdf["SERVICE"].astype(str)
        gdf["state_id"] = gdf["STATE"].map(ABBR_TO_STATE_FIPS)
        gdf = gdf[gdf["state_id"].notna() & ~gdf["state_id"].isin(TERRITORY_FIPS)].copy()
        gdf = gdf.to_crs(4326)
        gdf.geometry = _shapely_make_valid(gdf.geometry)
        gdf.geometry = gdf.geometry.simplify(0.01, preserve_topology=True)
        gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notna()]
        parts.append(gdf[["Voronoi_ID", "STATE", "SERVICE", "state_id", "geometry"]])
    out = pd.concat(parts, ignore_index=True)
    out = gpd.GeoDataFrame(out, geometry="geometry", crs="EPSG:4326")
    out = out.drop_duplicates(["Voronoi_ID", "STATE"], keep="first")
    out.to_parquet(cache, index=False)
    log(f"  cached {len(out):,} substation Voronoi polygons")
    return out


@dataclass
class UsaLayers:
    join_cols: tuple[str, ...]
    unit_name: str
    conus: object
    ak: object
    hi: object
    state_conus: object
    state_ak: object
    state_hi: object

    @property
    def join_key(self) -> str:
        return self.join_cols[0]


def _split_by_region(gdf, state_col: str = "state_id"):
    ak = gdf[gdf[state_col] == AK_FIPS].copy()
    hi = gdf[gdf[state_col] == HI_FIPS].copy()
    conus = gdf[~gdf[state_col].isin({AK_FIPS, HI_FIPS})].copy()
    return conus, ak, hi


def prepare_layers(gdf, states, join_cols: str | tuple[str, ...], unit_name: str) -> UsaLayers:
    gpd = _gpd()
    if isinstance(join_cols, str):
        join_cols = (join_cols,)
    if gdf.crs is None:
        gdf = gdf.set_crs(4326)
    else:
        gdf = gdf.to_crs(4326)
    conus, ak, hi = _split_by_region(gdf)
    sc, sa, sh = _split_by_region(states)
    return UsaLayers(
        join_cols=tuple(join_cols),
        unit_name=unit_name,
        conus=gpd.GeoDataFrame(conus, geometry="geometry").to_crs(CONUS_CRS),
        ak=gpd.GeoDataFrame(ak, geometry="geometry").to_crs(AK_CRS) if len(ak) else ak,
        hi=gpd.GeoDataFrame(hi, geometry="geometry").to_crs(HI_CRS) if len(hi) else hi,
        state_conus=sc.to_crs(CONUS_CRS),
        state_ak=sa.to_crs(AK_CRS) if len(sa) else sa,
        state_hi=sh.to_crs(HI_CRS) if len(sh) else sh,
    )


def add_usa_panel(
    fig,
    spec,
    plt,
    *,
    alaska: bool = True,
    hawaii: bool = True,
    ak_box: list[float] | None = None,
    hi_box: list[float] | None = None,
    inset_fontsize: float = 6,
    labels_inside: bool = False,
    inset_frame: bool = True,
):
    """CONUS Albers panel with optional Alaska and Hawaii insets.

    Insets default to the six-year map layout. Pass ``alaska=False`` to leave
    that corner for the continental map.
    """
    from evload.figures.style import INSET_SPINE, OCEAN

    ax = fig.add_subplot(spec)
    ax.set_facecolor(OCEAN)
    ax.set_aspect("equal", adjustable="box")
    ax.set_axis_off()
    ax_ak = ax.inset_axes(ak_box or [0.00, 0.00, 0.28, 0.38]) if alaska else None
    default_hi = [0.30, 0.02, 0.20, 0.18] if alaska else [0.00, 0.00, 0.15, 0.16]
    ax_hi = ax.inset_axes(hi_box or default_hi) if hawaii else None
    for inset, label in ((ax_ak, "AK"), (ax_hi, "HI")):
        if inset is None:
            continue
        inset.set_facecolor(OCEAN)
        inset.set_aspect("equal")
        inset.set_xticks([])
        inset.set_yticks([])
        for spine in inset.spines.values():
            if inset_frame:
                spine.set_color(INSET_SPINE)
                spine.set_linewidth(0.4)
            else:
                spine.set_visible(False)
        if labels_inside:
            inset.text(
                0.04,
                0.96,
                label,
                transform=inset.transAxes,
                ha="left",
                va="top",
                fontsize=inset_fontsize,
                color="#222222",
                fontweight="bold",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.3, "alpha": 0.85},
                clip_on=True,
            )
        else:
            inset.set_title(label, fontsize=inset_fontsize, pad=1, color="#555555")
    return ax, ax_ak, ax_hi


def _focus_limits(gdf):
    """Drop the long island chains that flatten a small inset."""
    bounds = gdf.geometry.bounds
    x0 = float(bounds.minx.quantile(0.08))
    x1 = float(bounds.maxx.max())
    y0 = float(bounds.miny.quantile(0.02))
    y1 = float(bounds.maxy.quantile(0.99))
    pad_x = 0.03 * max(x1 - x0, 1.0)
    pad_y = 0.04 * max(y1 - y0, 1.0)
    return x0 - pad_x, x1 + pad_x, y0 - pad_y, y1 + pad_y


def _plot_layer(
    ax,
    gdf,
    column,
    cmap,
    norm,
    linewidth=0.0,
    *,
    edgecolor: str = "none",
    focus: bool = False,
    rasterized: bool = True,
):
    if gdf is None or len(gdf) == 0:
        ax.set_visible(False)
        return
    base = gdf.copy()
    colored = base[base[column].notna()] if column in base.columns else base.iloc[0:0]
    if len(colored):
        colored.plot(
            ax=ax,
            column=column,
            cmap=cmap,
            norm=norm,
            linewidth=linewidth,
            edgecolor=edgecolor,
            legend=False,
            rasterized=rasterized,
            missing_kwds=None,
        )
    ax.set_axis_off()
    try:
        if focus:
            x0, x1, y0, y1 = _focus_limits(base)
        else:
            minx, miny, maxx, maxy = base.total_bounds
            x0 = minx - 0.03 * (maxx - minx + 1.0)
            x1 = maxx + 0.03 * (maxx - minx + 1.0)
            y0 = miny - 0.03 * (maxy - miny + 1.0)
            y1 = maxy + 0.03 * (maxy - miny + 1.0)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
    except Exception:
        pass


def _plot_state_outlines(ax, states, linewidth=0.25):
    from evload.figures.style import STATE_OUTLINE

    if linewidth <= 0 or states is None or len(states) == 0:
        return
    states.boundary.plot(ax=ax, color=STATE_OUTLINE, linewidth=linewidth, zorder=3)


def draw_usa_choropleth(
    axes,
    layers: UsaLayers,
    values: pd.DataFrame,
    value_col: str,
    cmap,
    norm,
    *,
    show_ak: bool = True,
    show_hi: bool = True,
    value_agg: str = "sum",
    outline_width: float = 0.28,
    rasterized: bool = True,
    polygon_linewidth: float = 0.0,
    polygon_edgecolor: str = "none",
    inset_focus: bool = True,
):
    """Join values onto polygon layers and draw CONUS + insets.

    `values` must contain `layers.join_key` and `value_col`.
    Use ``value_agg='first'`` for precomputed ratios or categorical fields.
    """
    ax, ax_ak, ax_hi = axes
    keys = list(layers.join_cols)
    missing = [c for c in keys if c not in values.columns]
    if missing:
        raise KeyError(f"Value table missing join columns {missing}")
    work = values[keys + [value_col]].copy()
    if value_agg == "first":
        val = work.drop_duplicates(keys, keep="first")
    elif value_agg == "sum" and pd.api.types.is_numeric_dtype(work[value_col]):
        val = work.groupby(keys, as_index=False)[value_col].sum()
    else:
        val = work.drop_duplicates(keys, keep="first")

    def _join(gdf):
        if gdf is None or len(gdf) == 0:
            return gdf
        out = gdf.merge(val, on=keys, how="left")
        return out

    conus = _join(layers.conus)
    _plot_layer(
        ax,
        conus,
        value_col,
        cmap,
        norm,
        polygon_linewidth,
        edgecolor=polygon_edgecolor,
        rasterized=rasterized,
    )
    _plot_state_outlines(ax, layers.state_conus, linewidth=outline_width)

    if show_ak and ax_ak is not None and layers.ak is not None and len(layers.ak):
        ak = _join(layers.ak)
        _plot_layer(
            ax_ak,
            ak,
            value_col,
            cmap,
            norm,
            polygon_linewidth,
            edgecolor=polygon_edgecolor,
            focus=inset_focus,
            rasterized=rasterized,
        )
        ak_outline = outline_width if outline_width <= 0 else max(outline_width, 0.4)
        _plot_state_outlines(ax_ak, layers.state_ak, linewidth=ak_outline)
    elif ax_ak is not None:
        ax_ak.set_visible(False)

    if show_hi and ax_hi is not None and layers.hi is not None and len(layers.hi):
        hi = _join(layers.hi)
        _plot_layer(
            ax_hi,
            hi,
            value_col,
            cmap,
            norm,
            polygon_linewidth,
            edgecolor=polygon_edgecolor,
            focus=inset_focus,
            rasterized=rasterized,
        )
        hi_outline = outline_width if outline_width <= 0 else max(outline_width, 0.4)
        _plot_state_outlines(ax_hi, layers.state_hi, linewidth=hi_outline)
    elif ax_hi is not None:
        ax_hi.set_visible(False)

    n_poly = int(
        len(layers.conus)
        + (len(layers.ak) if layers.ak is not None else 0)
        + (len(layers.hi) if layers.hi is not None else 0)
    )
    n_join = int(len(val))
    n_hit = int(conus[value_col].notna().sum()) if conus is not None and len(conus) and value_col in conus.columns else 0
    return {"n_polygons": n_poly, "n_value_ids": n_join, "n_conus_colored": n_hit}


def layer_has_region(layers: UsaLayers, fips: str) -> bool:
    gdf = layers.ak if fips == AK_FIPS else layers.hi
    return gdf is not None and len(gdf) > 0


def region_has_values(layers: UsaLayers, values: pd.DataFrame, fips: str) -> bool:
    keys = list(layers.join_cols)
    if any(c not in values.columns for c in keys):
        return False
    gdf = layers.ak if fips == AK_FIPS else layers.hi
    if gdf is None or len(gdf) == 0:
        return False
    left = gdf[keys].astype(str).drop_duplicates()
    right = values[keys].astype(str).drop_duplicates()
    merged = left.merge(right, on=keys, how="inner")
    return len(merged) > 0


class GeoBundle:
    """Lazy-load and project census / Voronoi layers once per figure run."""

    def __init__(self, paths: Paths, force: bool = False):
        self.paths = paths
        self.force = force
        self._states = None
        self._tracts = None
        self._counties = None
        self._voronoi = None

    def states(self):
        if self._states is None:
            log("Figures: loading state polygons")
            self._states = load_states(self.paths, force=self.force)
        return self._states

    def tracts(self) -> UsaLayers:
        if self._tracts is None:
            log("Figures: loading census tract polygons (Albers)")
            gdf = load_tracts(self.paths, force=self.force)
            self._tracts = prepare_layers(gdf, self.states(), "tract_id", "Census tract")
        return self._tracts

    def counties(self) -> UsaLayers:
        if self._counties is None:
            log("Figures: loading county polygons (Albers)")
            gdf = load_counties(self.paths, force=self.force)
            self._counties = prepare_layers(gdf, self.states(), "county_id", "County")
        return self._counties

    def states_layer(self) -> UsaLayers:
        gdf = self.states()
        return prepare_layers(gdf, gdf, "state_id", "State")

    def voronoi(self) -> UsaLayers:
        if self._voronoi is None:
            log("Figures: loading substation Voronoi polygons (Albers)")
            gdf = load_voronoi(self.paths, force=self.force)
            # Join on Voronoi_ID only. Geometry STATE is the utility's home state;
            # metrics STATE is the census-block state. Cross-border cells must still color.
            self._voronoi = prepare_layers(gdf, self.states(), "Voronoi_ID", "Substation Voronoi polygon")
        return self._voronoi
