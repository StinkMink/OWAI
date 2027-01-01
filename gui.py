#!/usr/bin/env python3
"""Small local GUI for building one Overwatch 2 Workshop script.

Run:
    python3 gui.py

The program starts a local web page and opens it in your browser. Pick a map
and a team size (5v5 or 6v6), then build and save the .txt file. The file
holds the full custom game code: map, mode, team limits, and Workshop rules.
No extra Python packages are needed.
"""

from __future__ import annotations

import argparse
import html
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from gen import (DEFAULT_MAP, TEAM_SIZES, check, estimate_workshop_elements,
                 generate, load_navmeshes, load_source_status, load_validation,
                 route_target_status, validate_navmesh)

MISSING_ROUTE_LABELS = {
    "payloadRoute": "payload route",
    "objectiveTargets": "objective targets",
}


def map_label(nav: dict) -> str:
    return nav.get("map") or nav.get("name") or ""


def route_warning(nav: dict) -> str:
    """Return a clear warning when a map has partial route data."""
    partial, missing = route_target_status(nav)
    if not partial:
        return ""
    names = [MISSING_ROUTE_LABELS.get(field, field) for field in missing]
    joined = " and ".join(names) or "some route targets"
    return ("Partial route data: no exact public source for " + joined +
            ". The script still works, but route checks cover only the "
            "targets that exist.")


def partial_map_labels(report: dict | None) -> list[str]:
    """Return sorted labels of maps marked partial in the report."""
    if not report or not isinstance(report.get("maps"), dict):
        return []
    labels = []
    for slug, entry in report["maps"].items():
        if not isinstance(entry, dict):
            continue
        data = entry.get("route_data")
        if isinstance(data, dict) and data.get("partial") is True:
            labels.append(entry.get("label") or slug)
    labels.sort(key=str.casefold)
    return labels


def partial_notice(report: dict | None) -> str:
    labels = partial_map_labels(report)
    if not labels:
        return ""
    count = len(labels)
    verb = "map has" if count == 1 else "maps have"
    return (f"{count} {verb} partial route data (missing exact public "
            f"source): " + ", ".join(labels) + ".")


def source_warning(slug: str, report: dict | None) -> str:
    """Return a warning when the latest source check failed for this map."""
    if not report or not isinstance(report.get("maps"), dict):
        return ""
    data = report["maps"].get(slug)
    if not isinstance(data, dict):
        return ""
    status = data.get("status")
    labels = {
        "STALE": "Source may be stale",
        "MISMATCH": "Source metadata mismatch",
        "ERROR": "Source check failed",
    }
    if status not in labels:
        return ""
    entries = data.get("entries") if isinstance(data.get("entries"), list) else []
    names = sorted({str(entry.get("name", "?")) for entry in entries
                    if isinstance(entry, dict) and entry.get("status") == status})
    detail = ": " + ", ".join(names) if names else ""
    return (f"{labels[status]}{detail}. Run python3 check_sources.py to refresh.")


def source_notice(report: dict | None) -> str:
    if not report or not isinstance(report.get("summary"), dict):
        return ""
    summary = report["summary"]
    date = str(report.get("checked_at", ""))[:10] or "unknown date"
    stale = int(summary.get("stale", 0))
    mismatch = int(summary.get("mismatch", 0))
    errors = int(summary.get("error", 0))
    if stale or mismatch or errors:
        mismatch_word = "mismatch" if mismatch == 1 else "mismatches"
        error_word = "error" if errors == 1 else "errors"
        return (f"Source check ({date}): {stale} stale, {mismatch} "
                f"{mismatch_word}, {errors} {error_word}.")
    ok = int(summary.get("ok", 0))
    live = int(summary.get("live", 0))
    page_word = "page" if live == 1 else "pages"
    return (f"Source check ({date}): all recorded sources current "
            f"({ok} OK, {live} live {page_word}).")


def sorted_maps(navs: dict) -> list[tuple[str, str]]:
    rows = [(slug, map_label(nav)) for slug, nav in navs.items()]
    rows.sort(key=lambda row: row[1].casefold())
    return rows


def buildable_navs(navs: dict, report: dict | None) -> dict:
    """Return only maps valid for both 5v5 and 6v6 in the report."""
    if not report or not isinstance(report.get("maps"), dict):
        return {}
    rows = {}
    for slug, nav in navs.items():
        entry = report["maps"].get(slug)
        sizes = entry.get("team_sizes") if isinstance(entry, dict) else None
        if not isinstance(sizes, dict):
            continue
        if all(isinstance(sizes.get(str(size)), dict)
               and sizes[str(size)].get("valid") is True
               for size in TEAM_SIZES):
            rows[slug] = nav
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
  .toggle { display: flex; align-items: center; gap: 10px; margin: 0 0 18px; color: #dbe4ef; font-size: 14px; cursor: pointer; }
  .toggle input { width: 18px; height: 18px; accent-color: var(--accent); }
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
  .warning {
    margin: 14px 0 0;
    padding: 12px 14px;
    border: 1px solid rgba(249, 158, 26, 0.4);
    border-radius: 10px;
    background: rgba(249, 158, 26, 0.1);
    color: #ffd79a;
    font-size: 14px;
  }
  #result h2 { margin: 0 0 6px; font-size: 23px; line-height: 1.2; letter-spacing: -0.01em; }
  .file { margin: 0 0 18px; color: var(--muted); font-size: 14px; overflow-wrap: anywhere; }
  .actions { display: flex; flex-wrap: wrap; gap: 10px; }
  .actions .btn { flex: 1 1 180px; }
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
  }
</style>
</head>
<body>
<main class="shell">
  <header class="hero">
    <p class="eyebrow"><span class="dot"></span>Overwatch 2 Workshop</p>
    <h1>Human AI <span>script builder</span></h1>
    <p class="lede">Pick a map and a team size. Build one .txt file with the map, mode, team limits, and Workshop code. Import the whole file into a new Custom Game with Settings &rarr; Import.</p>
  </header>

  <section class="panel" aria-label="Build a script">
    <form id="build-form">
      <div class="field">
        <label for="map">Map</label>
        <div class="select-wrap">
          <select id="map" name="map">__MAP_OPTIONS__</select>
        </div>
        <p class="hint">The file sets this map, its main mode, and the team limits.</p>
        <p id="map-warning" class="warning" role="status" hidden></p>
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

      <label class="toggle">
        <input type="checkbox" id="debug_spawn" name="debug_spawn">
        <span>Add spawn debug messages</span>
      </label>

      <label class="toggle">
        <input type="checkbox" id="debug_route" name="debug_route">
        <span>Add route target and nearest node debug check</span>
      </label>

      <button id="build" class="btn primary" type="submit">
        <span class="btn-label">Build and save .txt</span>
        <span class="spinner" aria-hidden="true"></span>
      </button>
      <p id="error" class="error" role="alert" hidden></p>
    </form>
  </section>

  <section id="result" class="panel" aria-live="polite" hidden>
    <p class="eyebrow small">Script ready</p>
    <h2 id="result-title"></h2>
    <p id="result-file" class="file"></p>
    <p id="result-warning" class="warning" role="status" hidden></p>
    <div class="actions">
      <a id="download" class="btn secondary" download>Save .txt again</a>
      <button id="copy" class="btn ghost" type="button">Copy code</button>
    </div>
    <p class="hint">In Overwatch, create a new Custom Game, open Settings, and use Import to paste the whole file. Start the game as host on Team 1. If the download did not start, click Save .txt again.</p>
  </section>

  <footer>
    __MAP_COUNT__ maps, 5v5 and 6v6. Runs offline. No extra packages.
    <p class="hint">__VALIDATION_STATUS__</p>
  </footer>
</main>

<script>
(function () {
  "use strict";

  var ROUTE_WARNINGS = __ROUTE_WARNINGS__;
  var form = document.getElementById("build-form");
  var mapSelect = document.getElementById("map");
  var mapWarningBox = document.getElementById("map-warning");
  var buildBtn = document.getElementById("build");
  var errorBox = document.getElementById("error");
  var warningBox = document.getElementById("result-warning");
  var result = document.getElementById("result");
  var downloadLink = document.getElementById("download");
  var copyBtn = document.getElementById("copy");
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

  function updateMapWarning() {
    var text = ROUTE_WARNINGS[mapSelect.value] || "";
    mapWarningBox.textContent = text;
    mapWarningBox.hidden = !text;
  }

  function fillResult(data) {
    var size = data.team_size;
    setText("result-title", data.map_label + " · " + size + "v" + size);
    var details = data.filename + " · " + data.chars.toLocaleString() + " characters · " + data.lines.toLocaleString() + " lines";
    if (typeof data.elements === "number") {
      details += " · " + data.elements.toLocaleString() + " estimated elements";
    }
    setText("result-file", details);
    if (data.warning) {
      warningBox.textContent = data.warning;
      warningBox.hidden = false;
    } else {
      warningBox.textContent = "";
      warningBox.hidden = true;
    }
  }

  function setDownload() {
    if (state.blobUrl) URL.revokeObjectURL(state.blobUrl);
    state.blobUrl = URL.createObjectURL(new Blob([state.code], { type: "text/plain;charset=utf-8" }));
    downloadLink.href = state.blobUrl;
    downloadLink.download = state.filename;
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (state.busy) return;
    errorBox.hidden = true;
    warningBox.hidden = true;
    result.hidden = true;
    setBusy(true);

    var teamSize = Number(new FormData(form).get("team_size"));
    var debugSpawn = document.getElementById("debug_spawn").checked;
    var debugRoute = document.getElementById("debug_route").checked;
    try {
      var response = await fetch("/api/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ map: mapSelect.value, team_size: teamSize, debug_spawn: debugSpawn, debug_route: debugRoute })
      });
      var data = await response.json().catch(function () { return null; });
      if (!response.ok || !data || !data.code) {
        throw new Error((data && data.error) || "The script could not be built.");
      }
      state.code = data.code;
      state.filename = data.filename;
      fillResult(data);
      setDownload();
      result.hidden = false;
      downloadLink.click();
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) {
      warningBox.hidden = true;
      showError(err && err.message ? err.message : "The script could not be built.");
    } finally {
      setBusy(false);
    }
  });

  form.addEventListener("change", function () {
    result.hidden = true;
    errorBox.hidden = true;
    warningBox.hidden = true;
    updateMapWarning();
  });
  updateMapWarning();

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


def finish_sentence(text: str) -> str:
    text = str(text).rstrip()
    return text if text.endswith((".", "!", "?")) else text + "."


def validation_status(report: dict | None,
                      source_report: dict | None = None) -> str:
    if not report:
        return "Validation report is not available. Run python3 gen.py --check."
    checked = sum(len(entry.get("team_sizes", {}))
                  for entry in report.get("maps", {}).values())
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    partial = partial_notice(report)
    partial_text = (" " + partial) if partial else ""
    source = source_notice(source_report)
    source_text = (" " + source) if source else ""
    if errors:
        count = len(errors)
        return (f"{checked} scripts checked; {count} "
                f"{'error' if count == 1 else 'errors'}, {len(warnings)} "
                f"{'warning' if len(warnings) == 1 else 'warnings'}. "
                f"First error: {finish_sentence(errors[0])}"
                + partial_text + source_text)
    if warnings:
        count = len(warnings)
        return (f"{checked} scripts checked; {count} "
                f"{'warning' if count == 1 else 'warnings'}. "
                f"First warning: {finish_sentence(warnings[0])}"
                + partial_text + source_text)
    return f"{checked} scripts checked; 0 warnings." + partial_text + source_text


def render_page(navs: dict, report: dict | None = None,
                source_report: dict | None = None) -> str:
    rows = sorted_maps(navs)
    options = []
    warnings = {}
    for slug, label in rows:
        selected = " selected" if slug == DEFAULT_MAP else ""
        partial, _missing = route_target_status(navs[slug])
        suffix = " (partial route data)" if partial else ""
        options.append(
            f'<option value="{html.escape(slug, quote=True)}"{selected}>'
            f"{html.escape(label + suffix)}</option>"
        )
        text = route_warning(navs[slug])
        src_text = source_warning(slug, source_report)
        if src_text:
            text = (text + " " + src_text).strip()
        if text:
            warnings[slug] = text
    warnings_json = json.dumps(warnings, ensure_ascii=False).replace("</", "<\\/")
    return (PAGE.replace("__MAP_OPTIONS__", "\n".join(options))
            .replace("__ROUTE_WARNINGS__", warnings_json)
            .replace("__MAP_COUNT__", str(len(rows)))
            .replace("__VALIDATION_STATUS__",
                     html.escape(validation_status(report, source_report))))


NAVS = load_navmeshes()
VALIDATION = load_validation()
SOURCE_STATUS = load_source_status()
MAPS = buildable_navs(NAVS, VALIDATION)
PAGE_HTML = render_page(MAPS, VALIDATION, SOURCE_STATUS)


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
        debug_spawn = data.get("debug_spawn", False)
        debug_route = data.get("debug_route", False)
        if not isinstance(slug, str) or slug not in MAPS:
            self._send_json(400, {"error": "Pick a map from the list."})
            return
        if type(bots) is not int or bots not in TEAM_SIZES:
            self._send_json(400, {"error": "Team size must be 5 or 6."})
            return
        if not isinstance(debug_spawn, bool) or not isinstance(debug_route, bool):
            self._send_json(400, {"error": "Debug option must be true or false."})
            return

        nav = MAPS[slug]
        code = generate(nav, bots, debug_spawn, debug_route)
        nerr, nwarn = validate_navmesh(slug, nav, code)
        errors = list(dict.fromkeys(list(nerr) + check(code, bots, nav)))
        if errors:
            self._send_json(500, {"error": "The script failed its checks: " + "; ".join(errors[:2])})
            return
        estimate = estimate_workshop_elements(code)
        warnings = list(dict.fromkeys(list(nwarn)))
        route_warn = route_warning(nav)
        if route_warn:
            warnings.append(route_warn)
        src_warn = source_warning(slug, SOURCE_STATUS)
        if src_warn:
            warnings.append(src_warn)
        label = map_label(nav)
        suffix = "_debug" if (debug_spawn or debug_route) else ""
        self._send_json(200, {
            "code": code,
            "filename": f"human_ai_{slug}_{bots}v{bots}{suffix}.txt",
            "map_label": label,
            "team_size": bots,
            "chars": len(code),
            "lines": code.count("\n"),
            "elements": estimate,
            "warning": "; ".join(warnings),
        })


def main() -> int:
    ap = argparse.ArgumentParser(description="Local GUI for building one Workshop script.")
    ap.add_argument("--port", type=int, default=0, help="port to listen on (default: any free port)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = ap.parse_args()

    if not NAVS:
        print("No navmeshes found in navmeshes/. Run this script from the project folder.")
        return 1
    if not MAPS:
        print("No valid map scripts found. Run python3 gen.py --check first.")
        return 1
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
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
