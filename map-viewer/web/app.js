import { startMap } from "./map.js";
import { startFigures } from "./figures.js";

const tabs = [
  { name: "map", hash: "#map", tab: document.getElementById("tab-map"), panel: document.getElementById("panel-map") },
  { name: "figures", hash: "#figures", tab: document.getElementById("tab-figures"), panel: document.getElementById("panel-figures") },
];

let mapApi = null;
let figuresStarted = false;

function show(name) {
  for (const item of tabs) {
    const selected = item.name === name;
    item.tab.setAttribute("aria-selected", String(selected));
    item.tab.tabIndex = selected ? 0 : -1;
    item.panel.hidden = !selected;
  }
  if (name === "map") mapApi?.resize();
  else mapApi?.stopPlay();
  if (name === "figures" && !figuresStarted) {
    figuresStarted = true;
    startFigures();
  }
}

for (const item of tabs) {
  item.tab.addEventListener("click", () => {
    show(item.name);
    history.replaceState(null, "", item.hash);
  });
}

document.querySelector("[role='tablist']").addEventListener("keydown", (event) => {
  if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
  const index = tabs.findIndex((item) => item.tab.getAttribute("aria-selected") === "true");
  const next = event.key === "ArrowRight" ? (index + 1) % tabs.length : (index - 1 + tabs.length) % tabs.length;
  tabs[next].tab.focus();
  show(tabs[next].name);
  history.replaceState(null, "", tabs[next].hash);
  event.preventDefault();
});

async function fetchBuffer(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} returned ${response.status}`);
  return response.arrayBuffer();
}

async function boot() {
  const status = document.getElementById("map-status");
  try {
    const metaResponse = await fetch("/data/meta.json?v=tiles");
    if (!metaResponse.ok) {
      throw new Error("Map data is not built. In the map-viewer folder, run ../.venv/bin/python build_map_data.py");
    }
    const meta = await metaResponse.json();
    status.textContent = "Loading adoption values…";
    const [valuesBuffer, ids, bbox] = await Promise.all([
      fetchBuffer("/data/values.bin"),
      fetchBuffer("/data/ids.bin"),
      fetchBuffer("/data/bbox.bin"),
    ]);
    status.textContent = "Drawing tracts…";
    mapApi = await startMap({ meta, valuesBuffer, ids, bbox });
    document.getElementById("find-status").textContent = `Loaded ${meta.tract_count.toLocaleString("en-US")} tracts.`;
  } catch (error) {
    status.hidden = false;
    status.textContent = error instanceof Error ? error.message : "The map could not be loaded.";
  }
}

if (location.hash === "#figures") show("figures");
boot();
