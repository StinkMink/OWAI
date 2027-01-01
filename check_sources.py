#!/usr/bin/env python3
"""Compare recorded route and navmesh sources with current source data.

Run from the project folder:
    python3 check_sources.py
    python3 check_sources.py kingsrow runasapi
    python3 check_sources.py --json
    python3 check_sources.py --report dist/source_status.json

For GitHub source URLs, the check reads the recorded commit and the current
latest commit for the repository, then for the same file when the repository
head is newer. It reports OK, STALE, MISMATCH, ERROR, or LIVE. LIVE marks
pages that have no commit or version data to compare.

A full run writes dist/source_status.json for the GUI and web pages. Use
--no-report to skip it.

Needs internet access. Set GITHUB_TOKEN to raise the GitHub API rate limit.
Use --cache PATH to keep verified commit dates in a local JSON cache.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlparse
from urllib.request import Request, urlopen

from gen import MAP_SETTINGS, MAP_SETTINGS_SOURCE, load_navmeshes

GITHUB_API = "https://api.github.com"
USER_AGENT = "overwatch-human-ai source check"
OVERP_MAPS_URL = "https://raw.githubusercontent.com/Zezombye/overpy/master/src/data/maps.ts"
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
STATUS_ORDER = ("OK", "LIVE", "STALE", "MISMATCH", "ERROR")
BAD_STATUSES = ("ERROR", "MISMATCH", "STALE")
MODE_CODES = {"Capture the Flag": "ctf", "Team Deathmatch": "tdm"}


def parse_github_url(url: str):
    """Return (owner/repo, scope, sha, path) for a pinned GitHub URL."""
    parsed = urlparse(url)
    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        return None
    parts = [unquote(part) for part in parsed.path.strip("/").split("/") if part]
    if len(parts) < 4 or parts[2] not in ("blob", "tree"):
        return None
    owner, repo, kind, sha = parts[0], parts[1], parts[2], parts[3]
    if not SHA_RE.match(sha):
        return None
    path = "/".join(parts[4:]) if len(parts) > 4 else None
    if not path:
        scope = "repository"
    else:
        scope = ("file " if kind == "blob" else "directory ") + path
    return f"{owner}/{repo}", scope, sha, path


class GitHub:
    """Small cached GitHub API client."""

    def __init__(self, cache_path: str | None = None) -> None:
        self.token = os.environ.get("GITHUB_TOKEN", "").strip()
        self.commits = {}
        self.latest = {}
        self.cache_path = cache_path
        if cache_path:
            try:
                with open(cache_path, encoding="utf-8") as handle:
                    data = json.load(handle)
                commits = data.get("commits", {}) if isinstance(data, dict) else {}
                if isinstance(commits, dict):
                    for key, value in commits.items():
                        if (isinstance(value, list) and len(value) == 2
                                and all(isinstance(item, str) for item in value)):
                            self.commits[key] = tuple(value)
            except (OSError, json.JSONDecodeError):
                pass

    def _save_cache(self) -> None:
        if not self.cache_path:
            return
        directory = os.path.dirname(self.cache_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"version": 1, "commits": self.commits}, handle, indent=2)
            handle.write("\n")

    def _get(self, path: str):
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = Request(GITHUB_API + path, headers=headers)
        try:
            with urlopen(request, timeout=20) as response:
                try:
                    return json.load(response)
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    raise RuntimeError(f"GitHub API returned invalid JSON: {exc}") from exc
        except HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            if exc.code == 403 and "rate limit" in body.lower():
                raise RuntimeError(
                    "GitHub API rate limit reached; set GITHUB_TOKEN and try again"
                ) from exc
            raise RuntimeError(f"GitHub API HTTP {exc.code}: {body[:160]}") from exc
        except URLError as exc:
            raise RuntimeError(f"GitHub API request failed: {exc.reason}") from exc

    def commit(self, repo: str, sha: str) -> tuple[str, str]:
        key = f"{repo}@{sha}"
        if key not in self.commits:
            data = self._get(f"/repos/{repo}/commits/{sha}")
            self.commits[key] = parse_commit_data(data)
            self._save_cache()
        return self.commits[key]

    def latest_commit(self, repo: str, path: str | None) -> tuple[str, str]:
        key = (repo, path)
        if key not in self.latest:
            query = {"per_page": 1}
            if path:
                query["path"] = path
            data = self._get(f"/repos/{repo}/commits?{urlencode(query)}")
            if not isinstance(data, list):
                raise RuntimeError("GitHub API returned unexpected commit list")
            if not data:
                raise RuntimeError(f"no commits found for {repo} path {path!r}")
            self.latest[key] = parse_commit_data(data[0])
        return self.latest[key]


def parse_commit_data(data) -> tuple[str, str]:
    """Return (full sha, committer date) from one GitHub commit payload."""
    if not isinstance(data, dict):
        raise RuntimeError("GitHub API returned unexpected commit data")
    sha = data.get("sha")
    commit = data.get("commit")
    committer = commit.get("committer") if isinstance(commit, dict) else None
    date = committer.get("date") if isinstance(committer, dict) else None
    if not isinstance(sha, str) or not sha:
        raise RuntimeError("GitHub API commit data has no sha")
    if not isinstance(date, str) or len(date) < 10:
        raise RuntimeError("GitHub API commit data has no date")
    return sha, date[:10]


def fetch_text(url: str) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", "replace")
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {url}") from exc
    except URLError as exc:
        raise RuntimeError(f"request failed for {url}: {exc.reason}") from exc


def parse_overpy_maps(text: str) -> dict:
    """Read the map object between the begin-json and end-json markers."""
    start_marker = "//begin-json"
    end_marker = "//end-json"
    start = text.find(start_marker)
    end = text.find(end_marker, start + len(start_marker))
    if start < 0 or end < 0:
        raise RuntimeError("OverPy maps.ts has no JSON markers")
    raw = text[start + len(start_marker):end].strip()
    raw = re.sub(r",(\s*[}\]])", r"\1", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"OverPy maps.ts JSON is invalid: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("OverPy maps.ts JSON is not an object")
    return data


def compare_map_settings(overpy_maps: dict,
                         slugs=None) -> dict[str, list[str]]:
    """Return slug -> differences between MAP_SETTINGS and OverPy map data."""
    problems: dict[str, list[str]] = {}
    wanted = sorted(MAP_SETTINGS) if slugs is None else sorted(slugs)
    for slug in wanted:
        if slug not in MAP_SETTINGS:
            problems.setdefault(slug, []).append(
                f"{slug}: no MAP_SETTINGS entry")
            continue
        name, variant_id, mode = MAP_SETTINGS[slug]
        matches = [entry for entry in overpy_maps.values()
                   if isinstance(entry, dict)
                   and str(entry.get("en-US", "")).casefold() == name.casefold()]
        if len(matches) != 1:
            names = [entry.get("en-US") for entry in matches]
            problems.setdefault(slug, []).append(
                f"map name {name!r} matches {len(matches)} OverPy entries {names!r}")
            continue
        entry = matches[0]
        modes = [str(item).lower() for item in entry.get("gamemodes", [])
                 if isinstance(item, str)]
        mode_code = MODE_CODES.get(mode, mode.lower())
        if mode_code not in modes:
            problems.setdefault(slug, []).append(
                f"mode {mode!r} is not in OverPy gamemodes {modes!r}")
        variants = entry.get("variants")
        variants = variants if isinstance(variants, dict) else {}
        variant_ids = [str(value) for value in variants.values()]
        if variant_id is None:
            if variant_ids:
                problems.setdefault(slug, []).append(
                    f"expected no variant ID, but OverPy has {variants!r}")
        elif str(variant_id) not in variant_ids:
            problems.setdefault(slug, []).append(
                f"variant ID {variant_id!r} is not in OverPy variants {variants!r}")
    return problems


def live_status(url: str) -> tuple[str, str]:
    """Check a live page that has no commit or version data."""
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=20) as response:
            code = response.status
    except HTTPError as exc:
        code = exc.code
    except URLError as exc:
        return "ERROR", f"request failed: {exc.reason}"
    if code in (404, 429) or code >= 500:
        return "ERROR", f"HTTP {code}"
    if code == 403:
        return "LIVE", f"HTTP {code} (blocked to scripts); no version data to compare"
    return "LIVE", f"HTTP {code}; no version data to compare"


def check_entry(entry: dict, github: GitHub) -> tuple[str, str]:
    url = entry["url"]
    parsed = parse_github_url(url)
    if parsed is None:
        return live_status(url)
    repo, scope, sha, path = parsed
    short_sha = sha[:7].lower()
    version = entry.get("version", "")
    if short_sha not in version.lower():
        return ("MISMATCH",
                f"version {version!r} does not mention commit {short_sha}")
    try:
        full_sha, commit_date = github.commit(repo, sha)
        if entry.get("date") != commit_date:
            return ("MISMATCH",
                    f"recorded date {entry.get('date')} != commit date {commit_date}")
        head_sha, head_date = github.latest_commit(repo, None)
        if head_sha == full_sha:
            return ("OK",
                    f"commit {full_sha[:7]} dated {commit_date} matches; "
                    "repository head is the same commit")
        if path:
            latest_sha, latest_date = github.latest_commit(repo, path)
            latest_scope = scope
        else:
            latest_sha, latest_date = head_sha, head_date
            latest_scope = "repository"
    except RuntimeError as exc:
        return "ERROR", str(exc)
    if latest_date > commit_date:
        return ("STALE",
                f"current {latest_scope} commit {latest_sha[:7]} dated {latest_date} "
                f"is newer than recorded {full_sha[:7]} dated {commit_date}")
    if latest_date == commit_date and latest_sha != full_sha:
        return ("STALE",
                f"current {latest_scope} commit {latest_sha[:7]} dated {latest_date} "
                f"differs from recorded {full_sha[:7]} dated {commit_date}")
    return ("OK",
            f"commit {full_sha[:7]} dated {commit_date} matches; "
            f"latest {latest_scope} commit {latest_sha[:7]} dated {latest_date}")


def iter_entries(nav: dict):
    source = nav.get("navmeshSource")
    if isinstance(source, dict) and isinstance(source.get("url"), str):
        yield "navmesh", source
    route_targets = nav.get("routeTargets")
    if not isinstance(route_targets, dict):
        return
    for role, key in (("source", "sources"), ("checked", "checkedSources")):
        items = route_targets.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("url"), str):
                yield role, item


def check_settings(slug: str, github: GitHub,
                   settings_problems: dict[str, list[str]],
                   overpy_error: str | None) -> tuple[str, str]:
    """Combine the settings source check with the current OverPy comparison."""
    base_status, base_detail = check_entry(MAP_SETTINGS_SOURCE, github)
    problems = (settings_problems.get(slug, [])
                if slug in MAP_SETTINGS
                else [f"{slug}: no MAP_SETTINGS entry"])
    if base_status in ("ERROR", "MISMATCH"):
        return base_status, base_detail
    if overpy_error:
        return "ERROR", f"current OverPy map data read failed: {overpy_error}"
    if problems:
        detail = "; ".join(problems)
        if base_status != "OK":
            detail += f" ({base_detail})"
        return "MISMATCH", detail
    if base_status != "OK":
        return base_status, base_detail
    return "OK", base_detail + "; MAP_SETTINGS match current OverPy map data"


def map_status(entries: list[dict]) -> str:
    statuses = {entry["status"] for entry in entries}
    for status in BAD_STATUSES:
        if status in statuses:
            return status
    if "OK" in statuses:
        return "OK"
    return "LIVE" if "LIVE" in statuses else "OK"


def build_report(results: list[dict], counts: dict[str, int]) -> dict:
    maps = {}
    for row in results:
        maps.setdefault(row["slug"], []).append({
            "role": row["role"],
            "name": row.get("name", "?"),
            "url": row["url"],
            "status": row["status"],
            "detail": row["detail"],
        })
    report_maps = {}
    for slug, entries in maps.items():
        report_maps[slug] = {
            "status": map_status(entries),
            "entries": entries,
        }
    total = sum(counts.values())
    bad = sum(counts.get(status, 0) for status in BAD_STATUSES)
    return {
        "version": 1,
        "checked_at": datetime.datetime.now(datetime.timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total": total,
            "ok": counts.get("OK", 0),
            "live": counts.get("LIVE", 0),
            "stale": counts.get("STALE", 0),
            "mismatch": counts.get("MISMATCH", 0),
            "error": counts.get("ERROR", 0),
            "bad": bad,
        },
        "maps": report_maps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare recorded route and navmesh source metadata with current data.")
    parser.add_argument("maps", nargs="*",
                        help="navmesh slugs to check (default: all maps)")
    parser.add_argument("--json", action="store_true",
                        help="print the JSON report instead of text lines")
    parser.add_argument("--report", metavar="PATH", default=None,
                        help="write the JSON report to PATH (default: "
                             "dist/source_status.json for a full check)")
    parser.add_argument("--no-report", action="store_true",
                        help="do not write dist/source_status.json")
    parser.add_argument("--cache", metavar="PATH", default=None,
                        help="keep verified commit dates in this JSON file")
    args = parser.parse_args()

    navs = load_navmeshes()
    if not navs:
        print("No navmeshes found in navmeshes/.")
        return 1
    if args.maps:
        unknown = [slug for slug in args.maps if slug not in navs]
        if unknown:
            print("Unknown map slug(s): " + ", ".join(unknown))
            return 2
        selected = {slug: navs[slug] for slug in args.maps}
    else:
        selected = {slug: navs[slug] for slug in sorted(navs)}

    overpy_maps = None
    overpy_error = None
    try:
        overpy_maps = parse_overpy_maps(fetch_text(OVERP_MAPS_URL))
    except RuntimeError as exc:
        overpy_error = str(exc)
    settings_problems = (compare_map_settings(overpy_maps, selected.keys())
                         if overpy_maps is not None else {})

    github = GitHub(args.cache)
    results = []
    counts: dict[str, int] = {}
    for slug, nav in selected.items():
        entries = list(iter_entries(nav))
        if not entries and not args.json:
            print(f"{slug}: no source entries")
        for role, entry in entries:
            status, detail = check_entry(entry, github)
            counts[status] = counts.get(status, 0) + 1
            results.append({
                "slug": slug,
                "role": role,
                "name": entry.get("name", "?"),
                "url": entry["url"],
                "status": status,
                "detail": detail,
            })
            if not args.json:
                print(f"{slug} {role} {entry.get('name', '?')}: {status} - {detail}")

        status, detail = check_settings(slug, github, settings_problems,
                                        overpy_error)
        counts[status] = counts.get(status, 0) + 1
        results.append({
            "slug": slug,
            "role": "settings",
            "name": MAP_SETTINGS_SOURCE["name"],
            "url": MAP_SETTINGS_SOURCE["url"],
            "status": status,
            "detail": detail,
        })
        if not args.json:
            print(f"{slug} settings {MAP_SETTINGS_SOURCE['name']}: "
                  f"{status} - {detail}")

    report = build_report(results, counts)
    report_path = args.report
    if report_path is None and not args.maps and not args.no_report:
        report_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "dist", "source_status.json")
    if report_path:
        directory = os.path.dirname(report_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(report_path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        total = report["summary"]["total"]
        summary = ", ".join(f"{status} {counts[status]}"
                            for status in STATUS_ORDER if counts.get(status))
        print(f"SUMMARY: {total} entries checked" + (f": {summary}" if summary else ""))
        if report_path:
            print(f"Wrote {report_path}")
    return 1 if report["summary"]["bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
