import { GROUPS } from "./catalog.js";

export function startFigures() {
  const list = document.getElementById("figure-list");
  const img = document.getElementById("figure-image");
  const stage = document.getElementById("figure-stage");
  const title = document.getElementById("figure-title");
  const note = document.getElementById("figure-note");
  const caption = document.getElementById("figure-caption");
  const dims = document.getElementById("figure-dims");
  const pdf = document.getElementById("pdf-link");
  let format = "svg";
  let zoom = 1;
  let current = GROUPS[0].figures[0];
  const buttons = new Map();

  for (const group of GROUPS) {
    const section = document.createElement("section");
    const heading = document.createElement("h2");
    heading.textContent = group.title;
    const items = document.createElement("ul");
    for (const figure of group.figures) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "figure-link";
      button.append(document.createTextNode(figure.title));
      const meta = document.createElement("span");
      meta.textContent = figure.note;
      button.append(meta);
      button.addEventListener("click", () => openFigure(figure));
      buttons.set(figure.id, button);
      item.append(button);
      items.append(item);
    }
    section.append(heading, items);
    list.append(section);
  }

  function fileUrl(kind) {
    const folder = kind === "png" ? "images" : kind;
    return `/figures/${folder}/${current.id}.${kind}`;
  }

  function applyWidth() {
    const fit = Math.max(stage.clientWidth, 1);
    img.style.width = `${Math.round(fit * zoom)}px`;
  }

  function openFigure(figure) {
    current = figure;
    zoom = 1;
    title.textContent = figure.title;
    note.textContent = figure.note;
    caption.textContent = figure.caption;
    img.alt = `${figure.title}. ${figure.caption}`;
    pdf.href = fileUrl("pdf");
    pdf.textContent = "PDF";
    dims.textContent = "Loading…";
    for (const [id, button] of buttons) {
      if (id === figure.id) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    }
    img.src = fileUrl(format);
    stage.scrollTop = 0;
    stage.scrollLeft = 0;
  }

  img.addEventListener("load", () => {
    if (img.naturalWidth > 0) {
      img.width = img.naturalWidth;
      img.height = img.naturalHeight;
      dims.textContent = `${img.naturalWidth.toLocaleString("en-US")} × ${img.naturalHeight.toLocaleString("en-US")} pixels · ${format.toUpperCase()}`;
    } else {
      dims.textContent = format.toUpperCase();
    }
    applyWidth();
  });
  img.addEventListener("error", () => {
    dims.textContent = "This file is not in the results folder.";
  });

  function setFormat(next) {
    format = next;
    document.getElementById("format-svg").setAttribute("aria-pressed", String(next === "svg"));
    document.getElementById("format-png").setAttribute("aria-pressed", String(next === "png"));
    dims.textContent = "Loading…";
    img.src = fileUrl(format);
  }

  document.getElementById("format-svg").addEventListener("click", () => setFormat("svg"));
  document.getElementById("format-png").addEventListener("click", () => setFormat("png"));
  document.getElementById("zoom-fit").addEventListener("click", () => {
    zoom = 1;
    applyWidth();
  });
  document.getElementById("zoom-in").addEventListener("click", () => zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 1.25));
  document.getElementById("zoom-out").addEventListener("click", () => zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 0.8));
  document.getElementById("zoom-full").addEventListener("click", () => {
    const natural = img.naturalWidth || stage.clientWidth;
    zoom = Math.min(12, Math.max(1, natural / Math.max(stage.clientWidth, 1)));
    applyWidth();
  });

  function zoomAt(localX, localY, factor) {
    const prev = zoom;
    const next = Math.min(12, Math.max(0.4, zoom * factor));
    if (next === prev) return;
    const ox = localX + stage.scrollLeft;
    const oy = localY + stage.scrollTop;
    zoom = next;
    applyWidth();
    const scale = next / prev;
    stage.scrollLeft = ox * scale - localX;
    stage.scrollTop = oy * scale - localY;
  }

  stage.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    const rect = stage.getBoundingClientRect();
    const factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
    zoomAt(event.clientX - rect.left, event.clientY - rect.top, factor);
  }, { passive: false });

  let drag = null;
  stage.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    drag = { x: event.clientX, y: event.clientY, left: stage.scrollLeft, top: stage.scrollTop };
    stage.setPointerCapture(event.pointerId);
    event.preventDefault();
  });
  stage.addEventListener("pointermove", (event) => {
    if (!drag) return;
    stage.scrollLeft = drag.left - (event.clientX - drag.x);
    stage.scrollTop = drag.top - (event.clientY - drag.y);
  });
  stage.addEventListener("pointerup", () => {
    drag = null;
  });
  stage.addEventListener("pointercancel", () => {
    drag = null;
  });

  window.addEventListener("keydown", (event) => {
    if (document.getElementById("panel-figures").hidden) return;
    if (event.target.closest("input, textarea")) return;
    if (event.key === "+" || event.key === "=") zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 1.25);
    else if (event.key === "-" || event.key === "_") zoomAt(stage.clientWidth / 2, stage.clientHeight / 2, 0.8);
    else return;
    event.preventDefault();
  });

  const resize = new ResizeObserver(() => {
    if (zoom === 1) applyWidth();
  });
  resize.observe(stage);
  openFigure(current);
}
