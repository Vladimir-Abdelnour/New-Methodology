#!/usr/bin/env python3
"""Serve the tract map and the results-section figures on localhost."""

from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA = ROOT / "data"
FIGURES = (
    ROOT.parent
    / "manuscript-adoption"
    / "data"
    / "outputs"
    / "figures"
    / "results_eap_rate_free_midpoint"
)

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".geojson": "application/geo+json",
    ".bin": "application/octet-stream",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".pdf": "application/pdf",
    ".pbf": "application/vnd.mapbox-vector-tile",
}
FIGURE_DIRS = {
    "svg": ("svg", "image/svg+xml"),
    "images": ("images", "image/png"),
    "pdf": ("pdf", "application/pdf"),
}


def _under(root: Path, relative: str) -> Path | None:
    if not relative or relative.startswith("/") or any(part == ".." for part in relative.split("/")):
        return None
    path = (root / relative).resolve()
    root_resolved = root.resolve()
    if path != root_resolved and root_resolved not in path.parents:
        return None
    if path.is_file():
        return path
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        path = unquote(urlparse(self.path).path)
        try:
            self._route(path)
        except BrokenPipeError:
            return

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s\n" % (fmt % args))

    def _route(self, path: str) -> None:
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path in ("/", "/index.html"):
            self._send(WEB / "index.html", TYPES[".html"], "no-cache")
            return
        if path.startswith("/figures/"):
            parts = path.split("/")
            if len(parts) != 4:
                self.send_error(404)
                return
            kind, filename = parts[2], parts[3]
            spec = FIGURE_DIRS.get(kind)
            if spec is None or filename != Path(filename).name or "." not in filename:
                self.send_error(404)
                return
            folder, media = spec
            self._send(FIGURES / folder / filename, media, "public, max-age=3600")
            return
        if path.startswith("/data/"):
            file_path = _under(DATA, path[len("/data/"):])
            if file_path is None:
                self.send_error(404)
                return
            media = TYPES.get(file_path.suffix.lower())
            if media is None:
                self.send_error(404)
                return
            self._send(file_path, media, "no-cache")
            return
        relative = path[1:] if path.startswith("/") else path
        file_path = _under(WEB, relative)
        if file_path is None:
            self.send_error(404)
            return
        media = TYPES.get(file_path.suffix.lower())
        if media is None:
            self.send_error(404)
            return
        self._send(file_path, media, "no-cache")

    def _send(self, file_path: Path, media: str, cache: str) -> None:
        if not file_path.is_file():
            self.send_error(404)
            return
        length = file_path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", media)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        with file_path.open("rb") as handle:
            while True:
                chunk = handle.read(1024 * 256)
                if not chunk:
                    break
                self.wfile.write(chunk)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the tract adoption map and results figures.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not (DATA / "tiles" / "0" / "0" / "0.pbf").is_file():
        print("Map tiles are missing. Build them first:", file=sys.stderr)
        print("  ../.venv/bin/python build_map_data.py", file=sys.stderr)
        print("  npm install && node build_tiles.mjs", file=sys.stderr)
    if not FIGURES.is_dir():
        print(f"Figures folder is missing: {FIGURES}", file=sys.stderr)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        raise SystemExit(f"Could not listen on 127.0.0.1:{args.port} ({exc})") from exc
    print(f"Serving http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
