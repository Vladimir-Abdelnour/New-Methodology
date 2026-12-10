# Tract adoption map

Local browser for Manuscript 1. The Map tab draws every census tract from the adoption forecast. The Figures tab serves the results-section SVG, 600 dpi PNG, and PDF files from disk. Nothing here refits the model.

The map is MapLibre. Tract polygons come from the Census 2021 cartographic boundaries, filled solid so they stay intact when you zoom. Changing scenario or year recolors those polygons.

Tract polygons are served as vector tiles, so the browser fetches the area on screen instead of every tract at once. Pick a tract and it is outlined and marked. The details card on the right can be closed; the selection stays on the map. Paper, Light, Streets, Terrain, Dark, and Satellite are the base maps.

```bash
cd map-viewer
../.venv/bin/python build_map_data.py
npm install
node build_tiles.mjs
python3 serve.py
```

Open http://127.0.0.1:8765/

`build_map_data.py` reads:

- `manuscript-adoption/data/outputs/adoption/tract_adoption_forecast.parquet`
- the Census 2021 tract shapefile, downloaded to `map-viewer/.cache/` on the first build (`cb_2021_us_tract_500k.zip`)
- `manuscript-adoption/data/outputs/figures/_cache/states_wgs84_cb2021.parquet`

Generated files go in `map-viewer/data/` and are gitignored. MapLibre GL JS 6.19.0 (BSD-3-Clause) is vendored in `web/vendor/`.

The figure files stay in `manuscript-adoption/data/outputs/figures/results_eap_rate_free_midpoint/`. The server reads them from there. SVG stays sharp as you zoom. PNG is the 600 dpi raster. Pinch or ctrl-scroll zooms a figure; a plain trackpad scroll pans it.
