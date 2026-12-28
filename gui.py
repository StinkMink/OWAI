#!/usr/bin/env python3
"""Small local GUI for building one Overwatch 2 Workshop script.

Run:
    python3 gui.py

The program starts a local web page and opens it in your browser. Pick a map
and a team size (5v5 or 6v6), then build and save the .txt file. The file
holds the full Workshop code for that map and team size. No extra Python
packages are needed.
"""

from __future__ import annotations

import argparse
import html
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from gen import DEFAULT_MAP, TEAM_SIZES, check, generate, load_navmeshes

# The two Eichenwalde files use the same Workshop map name, so give them
# distinct labels in the list.
MAP_VARIANTS = {
    "eichenwalde_halloween": "Eichenwalde (Halloween)",
    "eichenwalde_rework_2026": "Eichenwalde (2026 rework)",
}


def map_label(slug: str, nav: dict) -> str:
    if slug in MAP_VARIANTS:
        return MAP_VARIANTS[slug]
    return nav.get("map") or nav.get("name") or slug


def sorted_maps(navs: dict) -> list[tuple[str, str]]:
    rows = [(slug, map_label(slug, nav)) for slug, nav in navs.items()]
    rows.sort(key=lambda row: row[1].casefold())
    return rows


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Human AI script builder</title>
<style>
  :root {
    --bg: #090d13;
    --panel: #111822;
    --panel-2: #0d131c;
    --line: #253244;
    --line-soft: #1b2635;
    --text: #f3f6fa;
    --muted: #93a1b5;
    --accent: #f99e1a;
    --accent-bright: #ffb84d;
    --accent-ink: #17120a;
    --ok: #5fd38d;
    --err: #ff7a7a;
  }
  * { box-sizing: border-box; }
  html { color-scheme: dark; }
  body {
    margin: 0;
    min-height: 100vh;
    background:
      radial-gradient(900px 500px at 8% -10%, rgba(249, 158, 26, 0.14), transparent 65%),
      radial-gradient(800px 500px at 100% 0%, rgba(63, 132, 255, 0.10), transparent 60%),
      var(--bg);
    color: var(--text);
    font-family: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }
  .shell {
    width: min(100% - 32px, 760px);
    margin: 0 auto;
    padding: 48px 0 32px;
  }
  .hero { margin-bottom: 24px; }
  .eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 12px;
    color: var(--accent-bright);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
  }
  .eyebrow.small { margin: 0 0 4px; font-size: 11px; }
  .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 0 4px rgba(249, 158, 26, 0.16);
  }
  h1 {
    margin: 0 0 10px;
    font-size: clamp(32px, 6vw, 46px);
    line-height: 1.05;
    letter-spacing: -0.02em;
  }
  h1 span { color: var(--accent); }
  .lede {
    margin: 0;
    max-width: 56ch;
    color: var(--muted);
    font-size: 16px;
  }
  .panel {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.025), transparent 45%), var(--panel);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 24px;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.28);
  }
  .panel + .panel { margin-top: 16px; }
  .field { margin: 0 0 18px; padding: 0; border: 0; }
  .field > label, .field > legend {
    display: block;
    margin: 0 0 8px;
    padding: 0;
    color: #dbe4ef;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .select-wrap { position: relative; }
  .select-wrap::after {
    content: "";
    position: absolute;
    right: 16px;
    top: 50%;
    width: 8px;
    height: 8px;
    border-right: 2px solid var(--muted);
    border-bottom: 2px solid var(--muted);
    transform: translateY(-70%) rotate(45deg);
    pointer-events: none;
  }
  select {
    width: 100%;
    appearance: none;
    padding: 13px 44px 13px 14px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: var(--panel-2);
    color: var(--text);
    font: inherit;
    font-size: 15px;
    cursor: pointer;
    outline: none;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
  }
  select:hover { border-color: #3a4c64; }
  select:focus-visible { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(249, 158, 26, 0.22); }
  .choices {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .choice { position: relative; cursor: pointer; }
  .choice input {
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }
  .choice-body {
    display: block;
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--panel-2);
    transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
  }
  .choice:hover .choice-body { border-color: #3a4c64; }
  .choice input:checked + .choice-body {
    border-color: var(--accent);
    background: linear-gradient(180deg, rgba(249, 158, 26, 0.16), rgba(249, 158, 26, 0.05));
    box-shadow: 0 0 0 3px rgba(249, 158, 26, 0.14);
  }
  .choice input:focus-visible + .choice-body { outline: 2px solid var(--accent-bright); outline-offset: 2px; }
  .choice-title { display: block; font-size: 20px; font-weight: 800; letter-spacing: -0.01em; }
  .choice-sub { display: block; margin-top: 2px; color: var(--muted); font-size: 13px; }
  .choice input:checked + .choice-body .choice-sub { color: #e8d3ae; }
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    min-height: 48px;
    padding: 12px 20px;
    border: 1px solid transparent;
    border-radius: 10px;
    font: inherit;
    font-size: 15px;
    font-weight: 700;
    text-decoration: none;
    cursor: pointer;
    transition: transform 0.12s ease, background 0.15s ease, border-color 0.15s ease;
  }
  .btn:active { transform: translateY(1px); }
  .btn:focus-visible { outline: 2px solid var(--accent-bright); outline-offset: 2px; }
  .btn.primary {
    width: 100%;
    background: linear-gradient(180deg, var(--accent-bright), var(--accent));
    color: var(--accent-ink);
    box-shadow: 0 10px 28px rgba(249, 158, 26, 0.22);
  }
  .btn.primary:hover { background: linear-gradient(180deg, #ffc468, #ffa82e); }
  .btn.primary:disabled { opacity: 0.72; cursor: progress; }
  .btn.secondary {
    background: rgba(249, 158, 26, 0.12);
    border-color: rgba(249, 158, 26, 0.5);
    color: var(--accent-bright);
  }
  .btn.secondary:hover { background: rgba(249, 158, 26, 0.2); }
  .btn.ghost {
    background: transparent;
    border-color: var(--line);
    color: var(--text);
  }
  .btn.ghost:hover { border-color: #3a4c64; background: rgba(255, 255, 255, 0.04); }
  .spinner {
    display: none;
    width: 16px;
    height: 16px;
    border: 2px solid rgba(23, 18, 10, 0.3);
    border-top-color: var(--accent-ink);
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
  }
  .btn.loading .spinner { display: inline-block; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .error {
    margin: 14px 0 0;
    padding: 12px 14px;
    border: 1px solid rgba(255, 122, 122, 0.35);
    border-radius: 10px;
    background: rgba(255, 122, 122, 0.09);
    color: #ffc2c2;
    font-size: 14px;
  }
  .result-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 18px;
  }
  .result-head h2 { margin: 0; font-size: 23px; line-height: 1.2; letter-spacing: -0.01em; }
  .badge {
    flex: none;
    padding: 5px 12px;
    border: 1px solid rgba(95, 211, 141, 0.35);
    border-radius: 999px;
    background: rgba(95, 211, 141, 0.1);
    color: var(--ok);
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.06em;
  }
  .stats {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1px;
    margin: 0 0 18px;
    overflow: hidden;
    border: 1px solid var(--line-soft);
    border-radius: 12px;
    background: var(--line-soft);
  }
  .stats div { padding: 12px 14px; background: var(--panel-2); }
  .stats dt {
    margin-bottom: 2px;
    color: var(--muted);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .stats dd { margin: 0; font-size: 14px; overflow-wrap: anywhere; }
  .actions { display: flex; flex-wrap: wrap; gap: 10px; }
  .actions .btn { flex: 1 1 180px; }
  .preview { margin-top: 16px; }
  .preview summary {
    color: var(--muted);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    user-select: none;
  }
  .preview summary:hover { color: var(--text); }
  .preview pre {
    max-height: 260px;
    margin: 10px 0 0;
    padding: 14px;
    overflow: auto;
    border: 1px solid var(--line-soft);
    border-radius: 10px;
    background: #070b10;
    color: #c8d4e3;
    font-family: "Cascadia Mono", Consolas, "SF Mono", monospace;
    font-size: 12px;
    line-height: 1.55;
    white-space: pre;
    tab-size: 2;
  }
  .hint { margin: 14px 0 0; color: var(--muted); font-size: 13px; }
  footer {
    margin-top: 22px;
    color: #6f7f94;
    font-size: 12px;
    text-align: center;
  }
  @media (max-width: 560px) {
    .shell { padding-top: 28px; }
    .panel { padding: 18px; }
    .choices { grid-template-columns: 1fr; }
    .stats { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>
<main class="shell">
  <header class="hero">
    <p class="eyebrow"><span class="dot"></span>Overwatch 2 Workshop</p>
    <h1>Human AI <span>script builder</span></h1>
    <p class="lede">Pick a map and a team size. Build one .txt file with all the Workshop code for that match.</p>
  </header>

  <section class="panel" aria-labelledby="builder-title">
    <h2 id="builder-title" hidden>Build a script</h2>
    <form id="build-form">
      <div class="field">
        <label for="map">Map</label>
        <div class="select-wrap">
          <select id="map" name="map">__MAP_OPTIONS__</select>
        </div>
      </div>

      <fieldset class="field">
        <legend>Team size</legend>
        <div class="choices">
          <label class="choice">
            <input type="radio" name="team_size" value="5" checked>
            <span class="choice-body">
              <span class="choice-title">5v5</span>
              <span class="choice-sub">You + 4 bots vs 5 bots</span>
            </span>
          </label>
          <label class="choice">
            <input type="radio" name="team_size" value="6">
            <span class="choice-body">
              <span class="choice-title">6v6</span>
              <span class="choice-sub">You + 5 bots vs 6 bots</span>
            </span>
          </label>
        </div>
      </fieldset>

      <button id="build" class="btn primary" type="submit">
        <span class="btn-label">Build and save .txt</span>
        <span class="spinner" aria-hidden="true"></span>
      </button>
      <p id="error" class="error" role="alert" hidden></p>
    </form>
  </section>

  <section id="result" class="panel result" aria-live="polite" hidden>
    <div class="result-head">
      <div>
        <p class="eyebrow small">Script ready</p>
        <h2 id="result-title"></h2>
      </div>
      <span id="result-badge" class="badge"></span>
    </div>
    <dl class="stats">
      <div><dt>File</dt><dd id="stat-file"></dd></div>
      <div><dt>Map</dt><dd id="stat-map"></dd></div>
      <div><dt>Bots</dt><dd id="stat-bots"></dd></div>
      <div><dt>Size</dt><dd id="stat-size"></dd></div>
    </dl>
    <div class="actions">
      <a id="download" class="btn secondary" download>Save .txt again</a>
      <button id="copy" class="btn ghost" type="button">Copy code</button>
    </div>
    <details class="preview">
      <summary>Preview code</summary>
      <pre id="code-preview"></pre>
    </details>
    <p class="hint">Paste the whole file into the Workshop editor. If the download did not start, click Save .txt again.</p>
  </section>

  <footer>43 maps, 5v5 and 6v6. Runs offline. No extra packages.</footer>
</main>

<script>
(function () {
  "use strict";

  var form = document.getElementById("build-form");
  var mapSelect = document.getElementById("map");
  var buildBtn = document.getElementById("build");
  var errorBox = document.getElementById("error");
  var result = document.getElementById("result");
  var downloadLink = document.getElementById("download");
  var copyBtn = document.getElementById("copy");
  var codePreview = document.getElementById("code-preview");
  var state = { code: "", filename: "", blobUrl: "", busy: false, copyTimer: 0 };

  function setText(id, value) {
    document.getElementById(id).textContent = value;
  }

  function setBusy(busy) {
    state.busy = busy;
    buildBtn.disabled = busy;
    buildBtn.classList.toggle("loading", busy);
    buildBtn.querySelector(".btn-label").textContent = busy ? "Building..." : "Build and save .txt";
  }

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function fillResult(data) {
    var size = data.team_size;
    setText("result-title", data.map_label + " \\u00b7 " + size + "v" + size);
    setText("result-badge", size + "v" + size);
    setText("stat-file", data.filename);
    setText("stat-map", data.map_label);
    setText("stat-bots", data.team1_bots + " + you vs " + data.team2_bots);
    setText("stat-size", data.chars.toLocaleString() + " characters \\u00b7 " + data.lines.toLocaleString() + " lines");
    codePreview.textContent = data.code;
  }

  function updateDownload() {
    if (state.blobUrl) URL.revokeObjectURL(state.blobUrl);
    var blob = new Blob([state.code], { type: "text/plain;charset=utf-8" });
    state.blobUrl = URL.createObjectURL(blob);
    downloadLink.href = state.blobUrl;
    downloadLink.download = state.filename;
  }

  function saveFile() {
    updateDownload();
    downloadLink.click();
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (state.busy) return;
    errorBox.hidden = true;
    result.hidden = true;
    setBusy(true);

    var teamSize = Number(new FormData(form).get("team_size"));
    try {
      var response = await fetch("/api/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ map: mapSelect.value, team_size: teamSize })
      });
      var data = await response.json().catch(function () { return null; });
      if (!response.ok || !data || !data.code) {
        throw new Error((data && data.error) || "The script could not be built.");
      }
      state.code = data.code;
      state.filename = data.filename;
      fillResult(data);
      result.hidden = false;
      saveFile();
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) {
      showError(err && err.message ? err.message : "The script could not be built.");
    } finally {
      setBusy(false);
    }
  });

  form.addEventListener("change", function () {
    if (!result.hidden) result.hidden = true;
  });

  downloadLink.addEventListener("click", function (event) {
    if (!state.code) {
      event.preventDefault();
      return;
    }
    updateDownload();
  });

  copyBtn.addEventListener("click", async function () {
    if (!state.code) return;
    var copied = false;
    try {
      await navigator.clipboard.writeText(state.code);
      copied = true;
    } catch (err) {
      var area = document.createElement("textarea");
      area.value = state.code;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { copied = document.execCommand("copy"); } catch (copyErr) { copied = false; }
      area.remove();
    }
    copyBtn.textContent = copied ? "Copied" : "Copy failed";
    window.clearTimeout(state.copyTimer);
    state.copyTimer = window.setTimeout(function () {
      copyBtn.textContent = "Copy code";
    }, 1800);
  });
})();
</script>
</body>
</html>
"""


def render_page(navs: dict) -> str:
    rows = sorted_maps(navs)
    options = []
    for slug, label in rows:
        selected = " selected" if slug == DEFAULT_MAP else ""
        options.append(
            f'<option value="{html.escape(slug, quote=True)}"{selected}>'
            f"{html.escape(label)}</option>"
        )
    return PAGE.replace("__MAP_OPTIONS__", "\n".join(options))


NAVS = load_navmeshes()
PAGE_HTML = render_page(NAVS)


class Handler(BaseHTTPRequestHandler):
    server_version = "HumanAIBuilder/1.0"

    def log_message(self, format: str, *args) -> None:
        pass

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        if self.path != "/api/build":
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > 10000:
            self._send_json(400, {"error": "The request is empty or too large."})
            return
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "The request is not valid JSON."})
            return
        if not isinstance(data, dict):
            self._send_json(400, {"error": "The request is not valid JSON."})
            return

        slug = data.get("map")
        bots = data.get("team_size")
        if slug not in NAVS:
            self._send_json(400, {"error": "Pick a map from the list."})
            return
        if bots not in TEAM_SIZES or isinstance(bots, bool):
            self._send_json(400, {"error": "Team size must be 5 or 6."})
            return

        nav = NAVS[slug]
        code = generate(nav, bots)
        errors = check(code, bots)
        if errors:
            self._send_json(500, {"error": "The script failed its checks: " + errors[0]})
            return
        label = map_label(slug, nav)
        self._send_json(200, {
            "code": code,
            "filename": f"human_ai_{slug}_{bots}v{bots}.txt",
            "map_label": label,
            "team_size": bots,
            "team1_bots": bots - 1,
            "team2_bots": bots,
            "chars": len(code),
            "lines": code.count("\n"),
        })


def main() -> int:
    ap = argparse.ArgumentParser(description="Local GUI for building one Workshop script.")
    ap.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=0, help="port to listen on (default: any free port)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = ap.parse_args()

    if not NAVS:
        print("No navmeshes found in navmeshes/. Run this script from the project folder.")
        return 1
    try:
        server = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as exc:
        print(f"Could not start the local server: {exc}")
        return 1

    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    print(f"Human AI script builder: {url}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
