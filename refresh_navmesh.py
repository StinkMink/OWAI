#!/usr/bin/env python3
"""Preview and apply pathGraphs release updates to navmeshes/*.json.

Run from the project folder:
    python3 refresh_navmesh.py                    # preview latest main against local files
    python3 refresh_navmesh.py --ref 34c2225      # preview a commit, tag, or branch
    python3 refresh_navmesh.py --source ../pathGraphs
    python3 refresh_navmesh.py kingsrow --apply   # update selected maps after review

The helper parses pathGraphs Workshop node and neighbor arrays, removes isolated
nodes, adds the same short gap bridges as ``gen.py --fix-nav``, rebuilds spawn
door candidates from graph leaves, and compares the result with each local
navmesh. It prints node, edge, door, and source metadata changes per map. It
writes no files unless ``--apply`` is given. Before an apply, every changed
navmesh must pass ``gen.validate_navmesh``; invalid updates are not written.

For ``--source DIR``, the helper reads a local pathGraphs checkout. It uses Git
metadata when available; otherwise pass ``--version`` and ``--date``.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import math
import os
import re
import subprocess
import sys
from urllib.parse import quote, unquote, urlparse

import gen
from check_sources import GitHub, fetch_text

REPO = "WallerTrevor/pathGraphs"
DEFAULT_REF = "main"
NODE_MATCH_MOVE = 1.0  # meters: unmatched old/new nodes closer than this are moved nodes
DETAIL_LIMIT = 20      # change lines shown per category unless --full is set
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
VECTOR_RE = re.compile(
    rf"Vector\(\s*({NUMBER})\s*,\s*({NUMBER})\s*,\s*({NUMBER})\s*\)"
)
NEIGHBOR_RE = re.compile(r"Array\(\s*(-?\d+)\s*,\s*Empty Array\s*\)")
ROW_RE = re.compile(
    r"Array\(\s*(?:Array\(\s*-?\d+\s*,\s*Empty Array\s*\)\s*,?\s*)*\)"
)


def _array_body(clean: str, name: str) -> str:
    marker = re.search(rf"global\.pfLoadedMap_{name}\s*=\s*Array\(", clean)
    if not marker:
        raise ValueError(f"global.pfLoadedMap_{name} = Array(...) not found")
    start = marker.end()
    depth = 1
    for i in range(start, len(clean)):
        ch = clean[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return clean[start:i]
    raise ValueError(f"unclosed global.pfLoadedMap_{name} array")


def _matching_paren(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("unclosed Array(...) in pathGraphs neighbors")


def parse_pathgraphs(text: str) -> tuple[list[list[float]], list[list[int]]]:
    """Parse a pathGraphs Workshop file into nodes and adjacency lists."""
    clean = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    nodes_body = _array_body(clean, "nodes")
    nodes = [[float(x), float(y), float(z)]
             for x, y, z in VECTOR_RE.findall(nodes_body)]
    if not nodes:
        raise ValueError("pathGraphs file has no node vectors")
    adj_body = _array_body(clean, "neighbors")
    adj = []
    pos = 0
    while True:
        match = re.search(r"Array\s*\(", adj_body[pos:])
        if not match:
            break
        start = pos + match.start()
        end = _matching_paren(adj_body, start + adj_body[start:].find("("))
        row_text = adj_body[start:end + 1]
        if not ROW_RE.fullmatch(row_text):
            raise ValueError(f"unexpected neighbor row: {row_text[:80]!r}")
        row = []
        for raw_value in NEIGHBOR_RE.findall(row_text):
            value = int(raw_value)
            if value == -1:
                continue  # pathGraphs placeholder for an unused neighbor slot
            if value < 0:
                raise ValueError(f"bad neighbor value {value} in row {len(adj)}")
            row.append(value)
        adj.append(row)
        pos = end + 1
    if len(adj) != len(nodes):
        raise ValueError(
            f"node count {len(nodes)} does not match adjacency rows {len(adj)}")
    for i, row in enumerate(adj):
        seen = set()
        for j in row:
            if not (0 <= j < len(nodes)) or j == i:
                raise ValueError(f"bad neighbor edge {i}->{j}")
            if j in seen:
                raise ValueError(f"duplicate neighbor edge {i}->{j}")
            seen.add(j)
            if i not in adj[j]:
                raise ValueError(f"asymmetric neighbor edge {i}->{j} is missing")
    return nodes, adj


def clean_graph(nodes, adj, bridge_max: float = gen.NAV_BRIDGE_MAX):
    """Remove isolated nodes and add short bridge edges like --fix-nav.

    Returns (clean_nodes, clean_adj, removed_isolated, bridge_edges), where
    removed_isolated is a list of (source_index, position) and bridge_edges is
    a list of (new_i, new_j, distance).
    """
    work_adj = [list(row) for row in adj]
    gap_edges = gen.nav_gap_edges(nodes, work_adj, bridge_max)
    for i, j, _distance in gap_edges:
        if j not in work_adj[i]:
            work_adj[i].append(j)
        if i not in work_adj[j]:
            work_adj[j].append(i)
    # Remove only single stray nodes that remain outside bridge range. Nodes
    # within bridge distance become part of a larger part and are kept.
    components = gen.nav_components(work_adj)
    remove = {comp[0] for comp in components if len(comp) == 1}
    keep = [i for i in range(len(nodes)) if i not in remove]
    removed = [(i, list(nodes[i])) for i in sorted(remove)]
    old_to_new = {old: new for new, old in enumerate(keep)}
    clean_nodes = [list(nodes[old]) for old in keep]
    clean_adj = [
        [old_to_new[j] for j in work_adj[old] if j in old_to_new]
        for old in keep
    ]
    bridge_edges = [
        (old_to_new[i], old_to_new[j], distance)
        for i, j, distance in gap_edges
        if i in old_to_new and j in old_to_new
    ]
    return clean_nodes, clean_adj, removed, bridge_edges


def _pos_key(pos) -> tuple[float, float, float]:
    return tuple(round(float(value), 2) for value in pos[:3])


def match_nodes(old_nodes, new_nodes):
    """Match old nodes to new nodes by exact position, then nearby movement."""
    old_by_key = {}
    for i, pos in enumerate(old_nodes):
        old_by_key.setdefault(_pos_key(pos), []).append(i)
    new_by_key = {}
    for i, pos in enumerate(new_nodes):
        new_by_key.setdefault(_pos_key(pos), []).append(i)
    old_to_new = {}
    new_to_old = {}
    for key, old_indexes in old_by_key.items():
        for old_i, new_i in zip(old_indexes, new_by_key.get(key, [])):
            old_to_new[old_i] = new_i
            new_to_old[new_i] = old_i
    remaining_old = [i for i in range(len(old_nodes)) if i not in old_to_new]
    remaining_new = [i for i in range(len(new_nodes)) if i not in new_to_old]
    candidates = []
    for old_i in remaining_old:
        for new_i in remaining_new:
            distance = math.dist(old_nodes[old_i], new_nodes[new_i])
            if distance <= NODE_MATCH_MOVE:
                candidates.append((distance, old_i, new_i))
    candidates.sort()
    moved = []
    for distance, old_i, new_i in candidates:
        if old_i in old_to_new or new_i in new_to_old:
            continue
        old_to_new[old_i] = new_i
        new_to_old[new_i] = old_i
        moved.append((old_i, new_i, distance))
    return {
        "old_to_new": old_to_new,
        "new_to_old": new_to_old,
        "moved": moved,
        "added": [i for i in range(len(new_nodes)) if i not in new_to_old],
        "removed": [i for i in range(len(old_nodes)) if i not in old_to_new],
    }


def _old_doors_by_new_node(old_nav, old_to_new):
    result = {}
    raw_doors = old_nav.get("spawnDoors", [])
    if not isinstance(raw_doors, list):
        return result
    for door in raw_doors:
        if (not isinstance(door, (list, tuple)) or len(door) not in (4, 5)
                or isinstance(door[3], bool) or not isinstance(door[3], int)):
            continue
        new_i = old_to_new.get(door[3])
        if new_i is None:
            continue
        label = door[4] if len(door) == 5 else "both"
        if label not in gen.SPAWN_DOOR_TEAMS:
            label = "both"
        result[new_i] = (label, list(door[:3]), door[3])
    return result


def build_doors(old_nav, new_nodes, new_adj, old_to_new):
    """Rebuild spawn doors from graph leaf nodes, preserving old labels."""
    old_doors = _old_doors_by_new_node(old_nav, old_to_new)
    components = gen.nav_components(new_adj)
    comp_of = {}
    for ci, comp in enumerate(components):
        for node_i in comp:
            comp_of[node_i] = ci
    old_doors_by_comp = {}
    for node_i, (label, _pos, _old_i) in old_doors.items():
        old_doors_by_comp.setdefault(comp_of[node_i], []).append(
            (node_i, label, new_nodes[node_i]))
    doors = []
    for node_i, row in enumerate(new_adj):
        if len(row) != 1:
            continue
        pos = [float(value) for value in new_nodes[node_i][:3]]
        if node_i in old_doors:
            label = old_doors[node_i][0]
        elif old_doors_by_comp.get(comp_of[node_i]):
            candidates = old_doors_by_comp[comp_of[node_i]]
            nearest = min(
                candidates,
                key=lambda item: math.dist(new_nodes[node_i], item[2]))
            label = nearest[1]
        else:
            label = "both"
        doors.append([pos[0], pos[1], pos[2], node_i, label])
    return doors


def source_filename(nav: dict) -> str:
    """Return the pathGraphs file name recorded in navmeshSource, or name."""
    source = nav.get("navmeshSource")
    if isinstance(source, dict) and isinstance(source.get("url"), str):
        parts = [unquote(part) for part in urlparse(source["url"]).path.split("/")
                 if part]
        if len(parts) >= 5 and parts[2] in ("blob", "tree"):
            return "/".join(parts[4:])
    return str(nav.get("name") or nav.get("slug") or "")


def _candidate_filenames(nav: dict) -> list[str]:
    names = [source_filename(nav), str(nav.get("name") or ""),
             str(nav.get("slug") or "")]
    out = []
    for name in names:
        if name and name not in out:
            out.append(name)
    return out


def read_local_source(directory: str, nav: dict) -> tuple[str, str]:
    """Read one pathGraphs file from a local checkout directory."""
    candidates = _candidate_filenames(nav)
    for name in candidates:
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as handle:
                return name, handle.read()
    raise FileNotFoundError(
        f"no pathGraphs file in {directory} for {nav.get('slug')!r}; "
        f"tried: {', '.join(candidates)}")


def fetch_remote_source(sha: str, nav: dict) -> tuple[str, str]:
    """Read one pathGraphs file at a pinned commit from GitHub raw."""
    candidates = _candidate_filenames(nav)
    errors = []
    for name in candidates:
        url = f"https://raw.githubusercontent.com/{REPO}/{sha}/{quote(name)}"
        try:
            return name, fetch_text(url)
        except RuntimeError as exc:
            errors.append(str(exc))
    raise RuntimeError(
        f"could not read pathGraphs file for {nav.get('slug')!r}: "
        + "; ".join(errors))


def build_source_meta(ref: str, sha: str, date: str, filename: str) -> dict:
    """Build exact navmeshSource metadata for a remote pathGraphs commit."""
    short = sha[:7]
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", ref):
        version = short
    else:
        version = f"{ref}@{short}"
    return {
        "name": REPO,
        "url": f"https://github.com/{REPO}/blob/{sha}/{quote(filename)}",
        "date": date,
        "version": version,
    }


def _git_output(directory: str, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", directory, *args],
            check=True, capture_output=True, text=True)
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def resolve_local_meta(directory: str, version: str | None,
                       date: str | None) -> tuple[str | None, str, str]:
    """Return (sha, version, date) for a local pathGraphs checkout."""
    sha = _git_output(directory, "rev-parse", "HEAD")
    git_date = None
    branch = None
    if sha:
        raw_date = _git_output(directory, "show", "-s", "--format=%cs", "HEAD")
        if raw_date:
            try:
                datetime.date.fromisoformat(raw_date)
                git_date = raw_date
            except ValueError:
                git_date = None
        branch = _git_output(directory, "symbolic-ref", "--short", "HEAD")
    actual_date = date or git_date
    if not actual_date:
        raise RuntimeError(
            "local source needs Git commit date or --date YYYY-MM-DD")
    try:
        datetime.date.fromisoformat(actual_date)
    except ValueError as exc:
        raise RuntimeError("date must be YYYY-MM-DD") from exc
    if version:
        actual_version = version
    elif sha:
        actual_version = f"{branch or 'source'}@{sha[:7]}"
    else:
        raise RuntimeError(
            "local source is not a Git checkout; pass --version")
    return sha, actual_version, actual_date


def make_target_nav(old_nav: dict, source_text: str,
                    source_meta: dict) -> tuple[dict, dict]:
    """Parse source text and build the proposed navmesh and diff context."""
    source_nodes, source_adj = parse_pathgraphs(source_text)
    nodes, adj, isolated, bridge_edges = clean_graph(source_nodes, source_adj)
    match = match_nodes(old_nav.get("nodes", []), nodes)
    doors = build_doors(old_nav, nodes, adj, match["old_to_new"])
    target = copy.deepcopy(old_nav)
    target["nodes"] = nodes
    target["adj"] = adj
    target["spawnDoors"] = doors
    target["navmeshSource"] = copy.deepcopy(source_meta)
    context = {
        "match": match,
        "isolated": isolated,
        "bridge_edges": bridge_edges,
    }
    return target, context


def diff_navmesh(old_nav: dict, target_nav: dict,
                 context: dict) -> dict:
    """Build a structured changelog between an old and proposed navmesh."""
    match = context["match"]
    old_to_new = match["old_to_new"]
    old_nodes = old_nav.get("nodes", [])
    old_adj = old_nav.get("adj", [])
    old_doors_raw = old_nav.get("spawnDoors", [])
    new_nodes = target_nav.get("nodes", [])
    new_adj = target_nav.get("adj", [])
    new_doors = target_nav.get("spawnDoors", [])

    added_nodes = [(i, new_nodes[i]) for i in match["added"]]
    removed_nodes = [(i, old_nodes[i]) for i in match["removed"]]
    moved_nodes = [(old_i, new_i, distance, old_nodes[old_i], new_nodes[new_i])
                   for old_i, new_i, distance in match["moved"]]

    old_mapped_edges = {}
    for i, row in enumerate(old_adj):
        new_i = old_to_new.get(i)
        if new_i is None:
            continue
        for j in row:
            if i >= j:
                continue
            new_j = old_to_new.get(j)
            if new_j is None:
                continue
            key = tuple(sorted((new_i, new_j)))
            old_mapped_edges[key] = (i, j)
    new_edges = set()
    for i, row in enumerate(new_adj):
        for j in row:
            if i < j:
                new_edges.add((i, j))
    added_edges = sorted(new_edges - set(old_mapped_edges))
    removed_edges = [old_mapped_edges[key]
                     for key in sorted(set(old_mapped_edges) - new_edges)]
    bridge = {tuple(sorted((i, j))): distance
              for i, j, distance in context["bridge_edges"]}

    old_doors = _old_doors_by_new_node(old_nav, old_to_new)
    new_doors_by_node = {}
    for door in new_doors:
        if (isinstance(door, (list, tuple)) and len(door) >= 4
                and isinstance(door[3], int) and not isinstance(door[3], bool)):
            new_doors_by_node[door[3]] = door
    matched_door_nodes = set()
    added_doors = []
    removed_doors = []
    moved_doors = []
    relabelled_doors = []
    for old_door in old_doors_raw:
        if (not isinstance(old_door, (list, tuple)) or len(old_door) not in (4, 5)
                or isinstance(old_door[3], bool)
                or not isinstance(old_door[3], int)):
            continue
        new_i = old_to_new.get(old_door[3])
        if new_i is None or new_i not in new_doors_by_node:
            removed_doors.append(list(old_door))
            continue
        new_door = new_doors_by_node[new_i]
        matched_door_nodes.add(new_i)
        old_label = old_door[4] if len(old_door) == 5 else "both"
        if _pos_key(old_door[:3]) != _pos_key(new_door[:3]):
            moved_doors.append((old_door[3], new_i, list(new_door[:3]),
                                new_door[4], old_door[:3]))
        if old_label != new_door[4]:
            relabelled_doors.append((old_door[3], new_i, old_label, new_door[4]))
    for node_i, door in sorted(new_doors_by_node.items()):
        if node_i not in matched_door_nodes:
            added_doors.append(list(door))

    old_meta = old_nav.get("navmeshSource")
    old_meta = old_meta if isinstance(old_meta, dict) else {}
    new_meta = target_nav.get("navmeshSource")
    new_meta = new_meta if isinstance(new_meta, dict) else {}
    meta_fields = [field for field in ("name", "url", "date", "version")
                   if old_meta.get(field) != new_meta.get(field)]

    changed = bool(added_nodes or removed_nodes or moved_nodes
                   or added_edges or removed_edges or added_doors
                   or removed_doors or moved_doors or relabelled_doors
                   or meta_fields)
    return {
        "changed": changed,
        "nodes": {"added": added_nodes, "removed": removed_nodes,
                  "moved": moved_nodes},
        "edges": {"added": added_edges, "removed": removed_edges,
                  "bridge": bridge},
        "doors": {"added": added_doors, "removed": removed_doors,
                  "moved": moved_doors, "relabelled": relabelled_doors},
        "metadata": {"old": old_meta, "new": new_meta, "fields": meta_fields},
        "isolated": context.get("isolated", []),
    }


def validate_proposed(slug: str, nav: dict) -> tuple[list[str], list[str]]:
    code = gen.generate(nav, gen.TEAM_SIZES[0])
    errors, warnings = gen.validate_navmesh(slug, nav, code)
    return errors, warnings


def _fmt_pos(pos) -> str:
    return "(" + ", ".join(f"{float(v):.2f}" for v in pos[:3]) + ")"


def print_diff(slug: str, diff: dict, limit: int | None,
               fallback_isolated: list | None = None) -> None:
    nodes = diff["nodes"]
    edges = diff["edges"]
    doors = diff["doors"]
    meta = diff["metadata"]
    node_text = (f"nodes +{len(nodes['added'])} -{len(nodes['removed'])} "
                 f"~{len(nodes['moved'])}")
    edge_text = (f"edges +{len(edges['added'])} -{len(edges['removed'])}")
    door_text = (f"doors +{len(doors['added'])} -{len(doors['removed'])} "
                 f"~{len(doors['moved'])} / relabel {len(doors['relabelled'])}")
    meta_text = f"source {', '.join(meta['fields'])} changed" if meta["fields"] else ""
    header = f"{slug}: {node_text}; {edge_text}; {door_text}"
    if meta_text:
        header += f"; {meta_text}"
    print(header)

    def limit_lines(items, label):
        if limit is not None and len(items) > limit:
            shown = items[:limit]
            extra = len(items) - limit
        else:
            shown = items
            extra = 0
        for item in shown:
            print("  " + item)
        if extra:
            print(f"  ... {extra} more {label} change(s) (use --full)")

    node_lines = []
    for i, pos in nodes["removed"]:
        node_lines.append(f"node - {i} {_fmt_pos(pos)}")
    for i, pos in nodes["added"]:
        node_lines.append(f"node + {i} {_fmt_pos(pos)}")
    for old_i, new_i, distance, old_pos, new_pos in nodes["moved"]:
        node_lines.append(
            f"node ~ {old_i}->{new_i} moved {distance:.2f} m: "
            f"{_fmt_pos(old_pos)} -> {_fmt_pos(new_pos)}")
    limit_lines(node_lines, "node")

    edge_lines = []
    for old_i, old_j in edges["removed"]:
        edge_lines.append(f"edge - {old_i}-{old_j} (old)")
    for i, j in edges["added"]:
        if (i, j) in edges["bridge"]:
            edge_lines.append(
                f"edge + {i}-{j} (gap bridge {edges['bridge'][(i, j)]:.1f} m)")
        else:
            edge_lines.append(f"edge + {i}-{j}")
    limit_lines(edge_lines, "edge")

    door_lines = []
    for door in doors["removed"]:
        label = door[4] if len(door) == 5 else "both"
        door_lines.append(
            f"door - node {door[3]} {_fmt_pos(door[:3])} team {label}")
    for door in doors["added"]:
        label = door[4] if len(door) == 5 else "both"
        door_lines.append(
            f"door + node {door[3]} {_fmt_pos(door[:3])} team {label}")
    for old_i, new_i, pos, label, _old_pos in doors["moved"]:
        door_lines.append(
            f"door ~ node {old_i}->{new_i} {_fmt_pos(pos)} team {label}")
    for old_i, new_i, old_label, new_label in doors["relabelled"]:
        door_lines.append(
            f"door label ~ node {old_i}->{new_i} {old_label} -> {new_label}")
    limit_lines(door_lines, "door")

    if meta["fields"]:
        old_meta = meta["old"]
        new_meta = meta["new"]
        for field in meta["fields"]:
            print(f"  source {field}: {old_meta.get(field)!r} -> "
                  f"{new_meta.get(field)!r}")
    isolated = diff.get("isolated") or fallback_isolated or []
    if isolated:
        print(f"  source cleanup: ignored {len(isolated)} isolated node(s)")


def refresh(slugs: list[str] | None = None, source_dir: str | None = None,
            ref: str | None = None, apply: bool = False,
            full: bool = False, nav_dir: str = gen.NAV_DIR,
            version: str | None = None, date: str | None = None,
            source_texts: dict[str, str] | None = None,
            source_meta: dict[str, dict] | None = None) -> int:
    """Preview or apply navmesh changes. Returns process exit code."""
    navs = {}
    if not os.path.isdir(nav_dir):
        print(f"Navmesh folder not found: {nav_dir}")
        return 1
    for fn in sorted(os.listdir(nav_dir)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(nav_dir, fn), encoding="utf-8") as handle:
            nav = json.load(handle)
        navs[nav.get("slug", fn[:-5])] = nav
    wanted = list(slugs) if slugs else list(navs)
    unknown = [slug for slug in wanted if slug not in navs]
    if unknown:
        print("Navmesh not found: " + ", ".join(unknown))
        print("Available:", ", ".join(sorted(navs)))
        return 1
    wanted = [slug for slug in sorted(navs) if slug in set(wanted)]

    sha = None
    local_version = None
    local_date = None
    resolved_ref = ref or DEFAULT_REF
    github = None
    if source_texts is None:
        if source_dir is not None:
            sha, local_version, local_date = resolve_local_meta(
                source_dir, version, date)
            if sha:
                print(f"Source: local {source_dir} @ {local_version} "
                      f"({local_date}, {sha[:7]})")
            else:
                print(f"Source: local {source_dir} @ {local_version} "
                      f"({local_date})")
        else:
            github = GitHub()
            try:
                sha, remote_date = github.commit(REPO, resolved_ref)
            except RuntimeError as exc:
                print(f"Source read failed: {exc}")
                return 1
            print(f"Source: {REPO} {resolved_ref} @ {sha[:7]} ({remote_date})")

    changes = []
    invalid = []
    for slug in wanted:
        old_nav = navs[slug]
        if source_texts is not None:
            source_text = source_texts[slug]
            meta = (source_meta or {})[slug]
        elif source_dir is not None:
            try:
                filename, source_text = read_local_source(source_dir, old_nav)
            except (OSError, ValueError) as exc:
                print(f"{slug}: ERROR: {exc}")
                invalid.append(slug)
                continue
            if sha:
                url = f"https://github.com/{REPO}/blob/{sha}/{quote(filename)}"
            else:
                url = f"https://github.com/{REPO}/blob/main/{quote(filename)}"
            meta = {"name": REPO, "url": url, "date": local_date,
                    "version": local_version}
        else:
            try:
                filename, source_text = fetch_remote_source(sha, old_nav)
            except (OSError, ValueError, RuntimeError) as exc:
                print(f"{slug}: ERROR: {exc}")
                invalid.append(slug)
                continue
            meta = build_source_meta(resolved_ref, sha, remote_date, filename)
        try:
            target, context = make_target_nav(old_nav, source_text, meta)
        except ValueError as exc:
            print(f"{slug}: ERROR: {exc}")
            invalid.append(slug)
            continue
        diff = diff_navmesh(old_nav, target, context)
        if not diff["changed"]:
            continue
        errors, warnings = validate_proposed(slug, target)
        print_diff(slug, diff, None if full else DETAIL_LIMIT,
                   context.get("isolated"))
        for warning in warnings:
            print(f"  warning: {warning}")
        for error in errors:
            print(f"  validation error: {error}")
        if errors:
            invalid.append(slug)
        changes.append((slug, old_nav, target, errors, warnings))

    if not changes:
        if invalid:
            print("REFRESH FAILED: source maps could not be read")
            return 1
        print("No navmesh changes.")
        return 0
    print(f"Summary: {len(changes)} map(s) changed, "
          f"{len(invalid)} with errors.")
    if invalid:
        if apply:
            print("Not writing: fix validation errors before applying.")
            return 1
        print("Preview found errors; an apply would be refused.")
        return 1
    if not apply:
        print("Preview only. Run again with --apply to write changes.")
        return 0
    for slug, _old_nav, target, _errors, _warnings in changes:
        path = os.path.join(nav_dir, f"{slug}.json")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(target, handle, separators=(",", ":"))
    print(f"Wrote {len(changes)} navmesh file(s). "
          "Run python3 gen.py --check to regenerate dist/.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare a pathGraphs release with local navmeshes.")
    parser.add_argument("maps", nargs="*",
                        help="navmesh slugs to refresh (default: all maps)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--ref", default=None,
                       help="pathGraphs branch, tag, or commit "
                            f"(default: {DEFAULT_REF})")
    group.add_argument("--source", metavar="DIR", default=None,
                       help="local pathGraphs checkout directory")
    parser.add_argument("--apply", action="store_true",
                        help="write changed navmeshes/*.json files")
    parser.add_argument("--full", action="store_true",
                        help="show every node, edge, and door change line")
    parser.add_argument("--version", default=None,
                        help="source version for a local checkout without Git")
    parser.add_argument("--date", default=None,
                        help="source date YYYY-MM-DD for a local checkout")
    args = parser.parse_args()
    if (args.version or args.date) and not args.source:
        parser.error("--version and --date need --source DIR")
    return refresh(args.maps, source_dir=args.source, ref=args.ref,
                   apply=args.apply, full=args.full,
                   version=args.version, date=args.date)


if __name__ == "__main__":
    sys.exit(main())
