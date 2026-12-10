/** MapLibre choropleth. Tract polygons stay solid when zoomed; a year or scenario change recolors them. */

import { AttributionControl, Map as MapLibreMap, Marker } from "./vendor/maplibre-gl.mjs";

const BASEMAPS = {
  paper: null,
  light: {
    tiles: ["https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png"],
    attribution: "© OpenStreetMap © CARTO",
    opacity: 0.92,
    line: "#5c564c",
  },
  streets: {
    tiles: ["https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png"],
    attribution: "© OpenStreetMap © CARTO",
    opacity: 0.9,
    line: "#4a453c",
  },
  terrain: {
    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"],
    attribution: "© Esri",
    opacity: 0.86,
    line: "#3d3830",
    maxzoom: 19,
  },
  dark: {
    tiles: ["https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png"],
    attribution: "© OpenStreetMap © CARTO",
    opacity: 0.84,
    line: "#f4f0e7",
  },
  satellite: {
    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
    attribution: "© Esri",
    opacity: 0.76,
    line: "#ffffff",
    maxzoom: 19,
  },
};

const NODATA_FALLBACK = [230, 230, 230];

function parseValues(buffer, meta) {
  const view = new DataView(buffer);
  const magic = String.fromCharCode(...new Uint8Array(buffer, 0, 4));
  if (magic !== "EVVL") throw new Error("values.bin is not an adoption table");
  const tractCount = view.getUint32(8, true);
  const scenarioCount = view.getUint32(12, true);
  const yearCount = view.getUint32(16, true);
  if (tractCount !== meta.tract_count || scenarioCount !== meta.scenarios.length || yearCount !== meta.years.length) {
    throw new Error("values.bin does not match meta.json");
  }
  const cells = tractCount * scenarioCount * yearCount;
  const base = 20;
  const bytes = cells * 4;
  if (buffer.byteLength !== base + bytes * 3) throw new Error("values.bin length does not match its header");
  return {
    penetration: new Float32Array(buffer, base, cells),
    ev: new Float32Array(buffer, base + bytes, cells),
    stock: new Float32Array(buffer, base + bytes * 2, cells),
    stride: scenarioCount * yearCount,
  };
}

function formatInt(value) {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);
}

function formatPct(fraction) {
  return new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(fraction);
}

function tractLabel(id) {
  return `${id.slice(0, 2)} ${id.slice(2, 5)} ${id.slice(5)}`;
}

function asIndex(feature) {
  const id = feature?.id;
  const index = typeof id === "number" ? id : Number(id);
  return Number.isInteger(index) && index >= 0 ? index : -1;
}

export function startMap(payload) {
  const { meta, valuesBuffer, ids, bbox } = payload;
  if (!meta.tile_maxzoom) {
    throw new Error("Map tiles are not built. In the map-viewer folder, run: npm install && node build_tiles.mjs");
  }
  const stage = document.querySelector(".map-stage");
  const status = document.getElementById("map-status");
  const controls = document.getElementById("map-controls");
  const readout = document.getElementById("readout");
  const legend = document.getElementById("legend");
  const values = parseValues(valuesBuffer, meta);
  if (ids.byteLength !== meta.tract_count * 11) throw new Error("ids.bin length does not match the tract count");
  if (bbox.byteLength !== meta.tract_count * 16) throw new Error("bbox.bin length does not match the tract count");
  const idBytes = new Uint8Array(ids);
  const boxes = new Float32Array(bbox);
  const nodata = meta.nodata || NODATA_FALLBACK;
  const statesByFips = new Map(meta.states.map((state) => [state.fips, state]));

  let metric = "penetration";
  let scenario = meta.default_scenario;
  let year = meta.default_year;
  let showBorders = document.getElementById("borders").checked;
  let hoverIndex = -1;
  let pinned = -1;
  let readoutOpen = false;
  let timer = 0;
  let sourceReady = false;
  let basemapName = "paper";

  const container = document.getElementById("map");
  if (!(container instanceof HTMLElement)) throw new Error("Map container is missing.");
  status.textContent = "Starting the map…";
  const map = new MapLibreMap({
    container,
    style: {
      version: 8,
      sources: {},
      layers: [{ id: "background", type: "background", paint: { "background-color": "#ffffff" } }],
    },
    center: [-97.5, 39.2],
    zoom: 3.4,
    attributionControl: false,
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    renderWorldCopies: false,
    fadeDuration: 0,
    maxPitch: 0,
    minZoom: 2,
    maxZoom: 16,
    projection: "mercator",
  });
  map.addControl(new AttributionControl({
    compact: true,
    customAttribution: "US Census Bureau 2021 cartographic boundaries",
  }), "bottom-right");
  map.touchZoomRotate.disableRotation();
  const marker = new Marker({ color: "#8C1D40" });
  const chip = document.getElementById("selection-chip");
  const chipOpen = document.getElementById("chip-open");

  function countT(value) {
    const scale = meta.count_scale;
    if (!Number.isFinite(value) || value <= 0) return 0;
    if (scale.kind === "log") {
      const t = (Math.log(value) - Math.log(scale.vmin)) / (Math.log(scale.vmax) - Math.log(scale.vmin));
      return Math.min(1, Math.max(0, t));
    }
    return Math.min(1, Math.sqrt(Math.max(0, value) / scale.vmax));
  }

  function colorExpression() {
    const lut = metric === "penetration" ? meta.penetration_lut : meta.count_lut;
    const [nr, ng, nb] = nodata;
    const stops = ["interpolate", ["linear"], ["coalesce", ["feature-state", "c"], -1], -1, `rgb(${nr}, ${ng}, ${nb})`];
    for (let i = 0; i <= 256; i += 16) {
      const index = Math.min(255, i);
      const [r, g, b] = lut[index];
      stops.push(index / 255, `rgb(${r}, ${g}, ${b})`);
    }
    return stops;
  }

  function normalized(series, index, base) {
    const value = series[index * values.stride + base];
    if (metric === "penetration") {
      return Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : -1;
    }
    return Number.isFinite(value) ? countT(value) : -1;
  }

  function paintColors() {
    if (!sourceReady) return;
    const base = scenario * meta.years.length + year;
    const series = metric === "penetration" ? values.penetration : values.ev;
    const target = { source: "tracts", sourceLayer: "tracts", id: 0 };
    for (let i = 0; i < meta.tract_count; i += 1) {
      target.id = i;
      map.style.setFeatureState(target, { c: normalized(series, i, base) });
    }
    map.triggerRepaint();
  }

  function cell(array, tract) {
    return array[tract * values.stride + scenario * meta.years.length + year];
  }

  function idAt(index) {
    let text = "";
    const start = index * 11;
    for (let k = 0; k < 11; k += 1) text += String.fromCharCode(idBytes[start + k]);
    return text;
  }

  function setOutline(layer, index) {
    if (!map.getLayer(layer)) return;
    map.setFilter(layer, ["==", ["id"], index]);
  }

  function placeMarker(index) {
    if (index < 0) {
      marker.remove();
      return;
    }
    const offset = index * 4;
    const lon = (boxes[offset] + boxes[offset + 2]) / 2;
    const lat = (boxes[offset + 1] + boxes[offset + 3]) / 2;
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) return;
    marker.setLngLat([lon, lat]).addTo(map);
  }

  function paintSelection() {
    const selected = pinned;
    const hover = hoverIndex >= 0 && hoverIndex !== pinned ? hoverIndex : -1;
    setOutline("tract-hover-halo", hover);
    setOutline("tract-hover", hover);
    setOutline("tract-selected-halo", selected);
    setOutline("tract-selected", selected);
    placeMarker(selected);
    if (selected < 0) {
      readoutOpen = false;
      readout.hidden = true;
      chip.hidden = true;
      return;
    }
    const id = idAt(selected);
    const state = statesByFips.get(id.slice(0, 2));
    const label = `${tractLabel(id)} · ${state ? state.name : id.slice(0, 2)}`;
    chipOpen.textContent = label;
    chip.hidden = readoutOpen;
    readout.hidden = !readoutOpen;
  }

  function chooseTract(index) {
    pinned = index;
    hoverIndex = index;
    if (index >= 0) readoutOpen = true;
    showTract(index);
    paintSelection();
  }

  function closeReadout() {
    readoutOpen = false;
    paintSelection();
  }

  function clearSelection() {
    pinned = -1;
    showTract(hoverIndex);
    paintSelection();
  }

  function showTract(index) {
    const title = document.getElementById("readout-title");
    const kicker = document.getElementById("readout-kicker");
    const pen = document.getElementById("readout-pen");
    const ev = document.getElementById("readout-ev");
    const stock = document.getElementById("readout-stock");
    const unpin = document.getElementById("unpin");
    kicker.textContent = "Selected tract";
    unpin.hidden = pinned < 0;
    if (index < 0) {
      title.textContent = pinned >= 0 ? title.textContent : "No tract selected";
      if (pinned < 0) {
        pen.textContent = "—";
        ev.textContent = "—";
        stock.textContent = "—";
      }
      return;
    }
    const id = idAt(index);
    const state = statesByFips.get(id.slice(0, 2));
    title.textContent = tractLabel(id);
    pen.textContent = Number.isFinite(cell(values.penetration, index)) ? formatPct(cell(values.penetration, index)) : "—";
    ev.textContent = Number.isFinite(cell(values.ev, index)) ? formatInt(cell(values.ev, index)) : "—";
    stock.textContent = Number.isFinite(cell(values.stock, index)) ? formatInt(cell(values.stock, index)) : "—";
    kicker.textContent = `Selected tract · ${state ? state.name : id.slice(0, 2)}`;
  }

  function updateNational() {
    let evSum = 0;
    let stockSum = 0;
    const base = scenario * meta.years.length + year;
    for (let i = 0; i < meta.tract_count; i += 1) {
      const ev = values.ev[i * values.stride + base];
      const stock = values.stock[i * values.stride + base];
      if (Number.isFinite(ev)) evSum += ev;
      if (Number.isFinite(stock)) stockSum += stock;
    }
    const share = stockSum > 0 ? evSum / stockSum : Number.NaN;
    const millions = evSum >= 1e6 ? `${(evSum / 1e6).toFixed(1)} million` : formatInt(evSum);
    const shareText = Number.isFinite(share) ? formatPct(share) : "—";
    document.getElementById("readout-national").textContent =
      `On this map, ${meta.scenario_labels[scenario]} in ${meta.years[year]}: ${millions} EVs, ${shareText} of light-duty stock.`;
  }

  function updateLegend() {
    const label = document.getElementById("legend-label");
    const bar = document.getElementById("legend-bar");
    const ticks = document.getElementById("legend-ticks");
    const lut = metric === "penetration" ? meta.penetration_lut : meta.count_lut;
    const stops = [];
    for (let i = 0; i < 256; i += 16) {
      const [r, g, b] = lut[i];
      stops.push(`rgb(${r}, ${g}, ${b}) ${(i / 255) * 100}%`);
    }
    bar.style.background = `linear-gradient(to right, ${stops.join(", ")})`;
    ticks.replaceChildren();
    if (metric === "penetration") {
      label.textContent = meta.penetration_label;
      for (const tick of [0, 20, 40, 60, 80, 100]) {
        const span = document.createElement("span");
        span.style.position = "absolute";
        span.style.left = `${tick}%`;
        span.style.transform = tick === 0 ? "none" : tick === 100 ? "translateX(-100%)" : "translateX(-50%)";
        span.textContent = `${tick}%`;
        ticks.append(span);
      }
    } else {
      label.textContent = meta.count_scale.label;
      const scale = meta.count_scale;
      scale.ticks.forEach((tick, index) => {
        const t = countT(tick);
        const span = document.createElement("span");
        span.style.position = "absolute";
        span.style.left = `${t * 100}%`;
        const atStart = index === 0 || t < 0.04;
        const atEnd = t > 0.96;
        span.style.transform = atStart ? "none" : atEnd ? "translateX(-100%)" : "translateX(-50%)";
        span.textContent = formatInt(tick);
        ticks.append(span);
      });
    }
  }

  function updateScale() {
    const canvas = map.getCanvas();
    const bounds = map.getBounds();
    const midLat = (bounds.getNorth() + bounds.getSouth()) / 2;
    const widthKm = Math.abs(bounds.getEast() - bounds.getWest()) * 111.32 * Math.cos((midLat * Math.PI) / 180);
    if (!Number.isFinite(widthKm) || widthKm <= 0) return;
    const target = widthKm * 0.22;
    const pow = 10 ** Math.floor(Math.log10(target));
    let nice = pow;
    for (const mult of [1, 2, 5, 10]) {
      if (mult * pow <= target * 1.2) nice = mult * pow;
    }
    const px = (nice / widthKm) * canvas.clientWidth;
    document.getElementById("scale-bar").style.width = `${Math.max(24, px)}px`;
    document.getElementById("scale-label").textContent = nice >= 1 ? `${formatInt(nice)} km` : `${nice.toFixed(1)} km`;
  }

  function fit(box, padding = 36, maxZoom = 12) {
    map.fitBounds([[box[0], box[1]], [box[2], box[3]]], { padding, duration: 450, maxZoom });
  }

  function applySelection() {
    if (map.getLayer("tracts")) map.setPaintProperty("tracts", "fill-color", colorExpression());
    paintColors();
    updateLegend();
    updateNational();
    if (pinned >= 0) showTract(pinned);
    document.getElementById("year-value").textContent = String(meta.years[year]);
    document.getElementById("year-slider").value = String(year);
    document.querySelectorAll("[data-scenario]").forEach((button) => {
      button.setAttribute("aria-pressed", String(Number(button.dataset.scenario) === scenario));
    });
    document.querySelectorAll("[data-year]").forEach((button) => {
      button.setAttribute("aria-pressed", String(Number(button.dataset.year) === year));
    });
  }

  const scenarioGroup = document.getElementById("scenario-group");
  meta.scenario_labels.forEach((label, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.scenario = String(index);
    button.setAttribute("aria-label", `Scenario ${label}`);
    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.background = meta.scenario_colors[index];
    swatch.setAttribute("aria-hidden", "true");
    button.append(swatch, document.createTextNode(label));
    button.addEventListener("click", () => {
      scenario = index;
      applySelection();
    });
    scenarioGroup.append(button);
  });

  const yearGroup = document.getElementById("year-group");
  const slider = document.getElementById("year-slider");
  slider.max = String(meta.years.length - 1);
  meta.years.forEach((value, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.year = String(index);
    button.textContent = String(value);
    button.addEventListener("click", () => {
      year = index;
      applySelection();
    });
    yearGroup.append(button);
  });
  slider.addEventListener("input", () => {
    year = Number(slider.value);
    applySelection();
  });

  document.getElementById("metric-pen").addEventListener("click", () => {
    metric = "penetration";
    document.getElementById("metric-pen").setAttribute("aria-pressed", "true");
    document.getElementById("metric-count").setAttribute("aria-pressed", "false");
    applySelection();
  });
  document.getElementById("metric-count").addEventListener("click", () => {
    metric = "count";
    document.getElementById("metric-pen").setAttribute("aria-pressed", "false");
    document.getElementById("metric-count").setAttribute("aria-pressed", "true");
    applySelection();
  });
  document.getElementById("borders").addEventListener("change", (event) => {
    showBorders = event.target.checked;
    if (map.getLayer("states")) {
      map.setLayoutProperty("states", "visibility", showBorders ? "visible" : "none");
    }
  });
  document.getElementById("fit-conus").addEventListener("click", () => fit(meta.conus_bbox, 28, 6));
  document.getElementById("fit-usa").addEventListener("click", () => {
    const box = meta.usa_bbox.slice();
    if (box[0] < -179) box[0] = -168;
    fit(box, 28, 5);
  });
  document.getElementById("basemap-group").addEventListener("click", (event) => {
    const button = event.target.closest("[data-basemap]");
    if (!button) return;
    setBasemap(button.dataset.basemap);
  });

  const play = document.getElementById("play");
  function stopPlay() {
    if (timer) window.clearInterval(timer);
    timer = 0;
    play.textContent = "Play years";
    play.setAttribute("aria-pressed", "false");
  }
  play.addEventListener("click", () => {
    if (timer) {
      stopPlay();
      return;
    }
    play.textContent = "Pause";
    play.setAttribute("aria-pressed", "true");
    timer = window.setInterval(() => {
      year = (year + 1) % meta.years.length;
      applySelection();
    }, 800);
  });

  document.getElementById("find-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = document.getElementById("find").value.trim().toLowerCase();
    const note = document.getElementById("find-status");
    const state = meta.states.find((item) => {
      return item.name.toLowerCase() === query || item.abbr.toLowerCase() === query || item.fips === query;
    });
    if (state) {
      fit(state.bbox, 40, 9);
      note.textContent = state.name;
      return;
    }
    const digits = query.replace(/\D/g, "");
    if (digits.length < 2 || digits.length > 11) {
      note.textContent = "Enter a state name or at least two GEOID digits.";
      return;
    }
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    let matches = 0;
    let only = -1;
    for (let i = 0; i < meta.tract_count; i += 1) {
      let same = true;
      for (let k = 0; k < digits.length; k += 1) {
        if (idBytes[i * 11 + k] !== digits.charCodeAt(k)) {
          same = false;
          break;
        }
      }
      if (!same) continue;
      matches += 1;
      only = i;
      const offset = i * 4;
      minX = Math.min(minX, boxes[offset]);
      minY = Math.min(minY, boxes[offset + 1]);
      maxX = Math.max(maxX, boxes[offset + 2]);
      maxY = Math.max(maxY, boxes[offset + 3]);
    }
    if (!matches || !Number.isFinite(minX)) {
      note.textContent = "No tract matches.";
      return;
    }
    fit([minX, minY, maxX, maxY], digits.length >= 11 ? 140 : 48, digits.length >= 11 ? 13 : 11);
    if (matches === 1) {
      chooseTract(only);
      note.textContent = tractLabel(idAt(only));
    } else {
      note.textContent = `${formatInt(matches)} tracts`;
    }
  });

  document.getElementById("unpin").addEventListener("click", clearSelection);
  document.getElementById("close-readout").addEventListener("click", closeReadout);
  chipOpen.addEventListener("click", () => {
    if (pinned < 0) return;
    readoutOpen = true;
    paintSelection();
  });
  document.getElementById("chip-clear").addEventListener("click", clearSelection);
  window.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !readoutOpen) return;
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
    closeReadout();
  });

  document.getElementById("about-copy").textContent =
    `${meta.tract_count.toLocaleString("en-US")} census tracts from the ${meta.boundary}, served as vector tiles. ` +
    "Click a tract to select it. The outline and marker stay if you close the details. " +
    "Switching scenario or year recolors the tracts. Penetration uses the same yellow–orange–red scale as the results figures, fixed from 0 to 100 percent. " +
    "EV counts use the same blue scale and the same shared range as those maps. " +
    `${meta.forecast_tracts_without_polygon.toLocaleString("en-US")} forecast tracts have no polygon in this boundary file, so they are omitted.`;

  function outlineLayer(id, color, width) {
    return {
      id,
      type: "line",
      source: "tracts",
      "source-layer": "tracts",
      filter: ["==", ["id"], -1],
      paint: {
        "line-color": color,
        "line-width": ["interpolate", ["linear"], ["zoom"], 3, width, 8, width + 1.6, 13, width + 3.2],
      },
    };
  }

  function setBasemap(name) {
    if (!BASEMAPS[name] && name !== "paper") return;
    basemapName = name;
    document.querySelectorAll("[data-basemap]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.basemap === name));
    });
    if (!map.getLayer("tracts")) return;
    if (map.getLayer("basemap")) map.removeLayer("basemap");
    if (map.getSource("basemap")) map.removeSource("basemap");
    const spec = BASEMAPS[name];
    if (!spec) {
      map.setPaintProperty("tracts", "fill-opacity", 1);
      if (map.getLayer("states")) map.setPaintProperty("states", "line-color", "#5c564c");
      return;
    }
    map.addSource("basemap", {
      type: "raster",
      tiles: spec.tiles,
      tileSize: 256,
      maxzoom: spec.maxzoom || 20,
      attribution: spec.attribution,
    });
    map.addLayer({ id: "basemap", type: "raster", source: "basemap" }, "tracts");
    map.setPaintProperty("tracts", "fill-opacity", spec.opacity);
    if (map.getLayer("states")) map.setPaintProperty("states", "line-color", spec.line);
  }

  map.on("error", (event) => {
    const message = event.error?.message || "";
    if (!message || /not found|ajaxerror|404/i.test(message)) return;
    status.dataset.mapError = message;
  });

  map.on("load", () => {
    try {
    status.textContent = "Coloring tracts…";
    const conus = meta.conus_bbox;
    if (!document.getElementById("panel-map").hidden) {
      map.fitBounds([[conus[0], conus[1]], [conus[2], conus[3]]], { padding: 24, duration: 0 });
    }
    map.addSource("tracts", {
      type: "vector",
      tiles: ["/data/tiles/{z}/{x}/{y}.pbf"],
      minzoom: 0,
      maxzoom: meta.tile_maxzoom,
      promoteId: "t",
    });
    map.addLayer({
      id: "tracts",
      type: "fill",
      source: "tracts",
      "source-layer": "tracts",
      paint: {
        "fill-color": colorExpression(),
        "fill-antialias": false,
        "fill-opacity": 1,
      },
    });
    map.addSource("states", {
      type: "geojson",
      data: "/data/states.geojson",
      tolerance: 0,
      buffer: 64,
      maxzoom: 10,
    });
    map.addLayer({
      id: "states",
      type: "line",
      source: "states",
      layout: { visibility: showBorders ? "visible" : "none" },
      paint: {
        "line-color": "#5c564c",
        "line-opacity": 0.55,
        "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.6, 8, 1.25],
      },
    });
    map.addLayer(outlineLayer("tract-hover-halo", "#ffffff", 2.4));
    map.addLayer(outlineLayer("tract-hover", "#1c1915", 1.1));
    map.addLayer(outlineLayer("tract-selected-halo", "#ffffff", 4.2));
    map.addLayer(outlineLayer("tract-selected", "#8C1D40", 2.2));
    map.on("mousemove", "tracts", (event) => {
      map.getCanvas().style.cursor = "pointer";
      const index = asIndex(event.features?.[0]);
      if (index === hoverIndex) return;
      hoverIndex = index;
      paintSelection();
    });
    map.on("mouseleave", "tracts", () => {
      map.getCanvas().style.cursor = "";
      if (hoverIndex < 0) return;
      hoverIndex = -1;
      paintSelection();
    });
    map.on("click", "tracts", (event) => {
      const index = asIndex(event.features?.[0]);
      if (index < 0) return;
      chooseTract(index);
    });
    map.on("move", updateScale);
    sourceReady = true;
    applySelection();
    controls.hidden = false;
    legend.hidden = false;
    readout.hidden = true;
    chip.hidden = true;
    } catch (error) {
      status.hidden = false;
      status.textContent = error instanceof Error ? error.message : "The map failed to draw.";
      console.error(error);
    }
  });

  const resize = () => map.resize();
  const observer = new ResizeObserver(() => resize());
  observer.observe(stage);

  return new Promise((resolve) => {
    let settled = false;
    const finish = () => {
      if (settled || !sourceReady) return;
      settled = true;
      status.hidden = true;
      updateScale();
      resolve({ resize, stopPlay });
    };
    map.on("idle", finish);
    map.on("error", (event) => {
      const message = event.error?.message || "The map failed to draw.";
      if (/not found|ajaxerror|404/i.test(message)) return;
      console.error(event.error || event);
      if (!status.hidden) status.textContent = message;
    });
  });
}
