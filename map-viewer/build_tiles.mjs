#!/usr/bin/env node
/**
 * Turn tracts.geojson into a MapLibre vector-tile pyramid.
 *
 * Tiles are written to data/tiles/{z}/{x}/{y}.pbf. The browser only fetches
 * the tiles in view, instead of parsing every tract on startup.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import geojsonvtImport from "geojson-vt";
import vtpbfImport from "vt-pbf";

const geojsonvt = geojsonvtImport.default ?? geojsonvtImport;
const vtpbf = vtpbfImport.default ?? vtpbfImport;

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const GEOJSON = path.join(ROOT, "data", "tracts.geojson");
const META = path.join(ROOT, "data", "meta.json");
const TILES = path.join(ROOT, "data", "tiles");
const MAX_ZOOM = 12;
const LAYER = "tracts";

function wrapGeometry(geometry) {
  const shiftRing = (ring) => {
    if (!ring?.length) return;
    let sum = 0;
    for (const pair of ring) sum += pair[0];
    const mean = sum / ring.length;
    const shift = mean < -180 ? 360 : mean > 180 ? -360 : 0;
    if (!shift) return;
    for (const pair of ring) pair[0] += shift;
  };
  if (geometry.type === "Polygon") {
    for (const ring of geometry.coordinates) shiftRing(ring);
  } else if (geometry.type === "MultiPolygon") {
    for (const polygon of geometry.coordinates) {
      for (const ring of polygon) shiftRing(ring);
    }
  }
}

function writeTile(z, x, y, buffer) {
  const folder = path.join(TILES, String(z), String(x));
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, `${y}.pbf`), buffer);
}

function main() {
  if (!fs.existsSync(GEOJSON)) {
    console.error("Missing data/tracts.geojson. Run build_map_data.py first.");
    process.exit(1);
  }
  console.time("load");
  const collection = JSON.parse(fs.readFileSync(GEOJSON, "utf8"));
  let wrapped = 0;
  for (const feature of collection.features) {
    const ring = feature.geometry.type === "MultiPolygon"
      ? feature.geometry.coordinates[0]?.[0]
      : feature.geometry.coordinates[0];
    const before = ring?.[0]?.[0];
    wrapGeometry(feature.geometry);
    if (ring?.[0]?.[0] !== before) wrapped += 1;
    feature.properties = { t: feature.id };
  }
  console.timeEnd("load");
  console.log(`features ${collection.features.length.toLocaleString("en-US")}, wrapped ${wrapped}`);

  console.time("index");
  const index = geojsonvt(collection, {
    maxZoom: MAX_ZOOM,
    indexMaxZoom: 5,
    indexMaxPoints: 0,
    tolerance: 1,
    extent: 4096,
    buffer: 64,
    lineMetrics: false,
    generateId: false,
  });
  console.timeEnd("index");

  fs.rmSync(TILES, { recursive: true, force: true });
  fs.mkdirSync(TILES, { recursive: true });

  let written = 0;
  let bytes = 0;
  const stack = [[0, 0, 0]];
  console.time("tiles");
  while (stack.length) {
    const [z, x, y] = stack.pop();
    const tile = index.getTile(z, x, y);
    if (!tile || !tile.features?.length) continue;
    const buffer = Buffer.from(vtpbf.fromGeojsonVt({ [LAYER]: tile }, { extent: 4096, version: 2 }));
    writeTile(z, x, y, buffer);
    written += 1;
    bytes += buffer.length;
    if (written % 2000 === 0) {
      console.log(`  ${written.toLocaleString("en-US")} tiles, ${(bytes / 1e6).toFixed(0)} MB`);
    }
    if (z < MAX_ZOOM) {
      const nextX = x * 2;
      const nextY = y * 2;
      stack.push([z + 1, nextX, nextY], [z + 1, nextX + 1, nextY], [z + 1, nextX, nextY + 1], [z + 1, nextX + 1, nextY + 1]);
    }
  }
  console.timeEnd("tiles");
  console.log(`wrote ${written.toLocaleString("en-US")} tiles, ${(bytes / 1e6).toFixed(1)} MB`);

  const meta = JSON.parse(fs.readFileSync(META, "utf8"));
  meta.tile_maxzoom = MAX_ZOOM;
  meta.tile_layer = LAYER;
  fs.writeFileSync(META, JSON.stringify(meta));
}

main();
