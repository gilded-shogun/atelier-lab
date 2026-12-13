"""Wrap the WebAssembly binary and browser UI into one offline HTML file."""

import base64
import json
from pathlib import Path

root = Path(__file__).parent
web = root / "web"


def encoded(name):
    return base64.b64encode((web / name).read_bytes()).decode()


def read(name):
    return (web / name).read_text("utf-8-sig")


data = dict(
    wasm=encoded("noctis.wasm"),
    worker=read("worker.js"),
    shots=["data:image/png;base64," + encoded(f"s{i}.png") for i in range(4)],
)
html = read("index.html").replace(
    '<link rel="stylesheet" href="style.css">',
    "<style>" + read("style.css") + "</style>",
)
html = html.replace(
    '<script src="studio.js"></script>',
    "<script>window.offlineData="
    + json.dumps(data)
    + ";\n"
    + read("studio.js")
    + "</script>",
)
(root / "NOCTIS.html").write_text(html, encoding="utf8")
