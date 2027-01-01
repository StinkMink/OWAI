# Navmesh source

These waypoint graphs come from the community project
[WallerTrevor/pathGraphs](https://github.com/WallerTrevor/pathGraphs)
(Overwatch Workshop pathfinding data, January 2026). Each file records the
exact source in `navmeshSource` (`name`, `url`, `date`, `version`).

Each JSON file has the same fields:

- `name`: source map name
- `map`: Workshop `Map(...)` enum name used in the `Current Map` check
  (`null` means no check)
- `slug`: output file name in `dist/maps/`
- `nodes`: list of `[x, y, z]` waypoint positions
- `adj`: for each node, the list of connected node indexes
- `navmeshSource`: source for the nodes and edges. It has `name`, `url`,
  `date`, and `version`.
- `spawnDoors`: list of `[x, y, z, node, team]` spawn-door waypoints used by
  the offline route audit. The position is the graph endpoint just outside a
  spawn room, `node` is its linked leaf node index, and `team` is `team1`,
  `team2`, or `both`. The runtime uses the spawn-room exit logic below, not
  these points.
- `routeTargets`: real in-game offline route targets. `kind` is `objective`,
  `payload`, `payload+objective`, or `none`; `objectiveTargets` lists
  `[x, y, z]` objective points and `payloadRoute` lists ordered `[x, y, z]`
  payload route points. `source` names the exact public map or Workshop data
  used. Team Deathmatch uses kind `none` with both lists empty.
  `missingPublicSource` lists fields with no exact public source; no nearby
  position is used in its place.

Some route-target source values are centers of objective volumes, not floor
positions. The OWBastion `controlCenterPosition` values for Busan and Oasis are
objective-volume centers; the target y is snapped to the floor nav node
(Busan target 1 uses y 10.0, Oasis target 0 uses y 7.54). Numbani objective
target 0 now uses the floor y value (0.07) instead of the OWTools objective
box center.

The source README says spawn rooms and some payload doorways are not in the
graphs. Control maps include all sub-maps in one graph, so some graphs have
more than one connected part. The source JSON keeps the `spawnDoors` audit
metadata described above; the generated `Navmesh` rule stores the graph node
nearest each team's live spawn point in `Global.spawnPos`, as described below.

## Refreshing from a new pathGraphs release

Use `refresh_navmesh.py` from the project folder to compare a release with the
local JSON files before changing anything:

```
python3 refresh_navmesh.py                    # preview latest main
python3 refresh_navmesh.py --ref <ref>        # preview a branch, tag, or commit
python3 refresh_navmesh.py --source ../pathGraphs
python3 refresh_navmesh.py kingsrow --apply   # write selected maps
```

The helper reads the Workshop node and neighbor arrays, ignores `Array(-1,
Empty Array)` placeholders, bridges disconnected parts within `NAV_BRIDGE_MAX`
(the same rule as `gen.py --fix-nav`), and removes single stray nodes that stay
outside bridge range. It rebuilds `spawnDoors` from graph leaves: existing door
labels are kept when the linked node still matches by position, new doors use
the nearest existing door label in their graph part, and a part with no old
door uses `both`. The preview lists node additions, removals, and small moves,
edge additions and removals with bridge edges marked, door additions, removals,
moves, and label changes, plus `navmeshSource` metadata changes. `--full` shows
all lines instead of the first 20 per category.

No file changes happen without `--apply`. Before an apply, each changed map is
checked with `gen.validate_navmesh`; the helper refuses to write if the new
graph breaks source metadata, spawn doors, route targets, or map settings.
`--apply` rewrites the selected `navmeshes/<slug>.json` files with the new
graph, doors, and pinned `navmeshSource` commit URL/date/version. Run
`python3 gen.py --check` afterwards to regenerate `dist/`. For a local checkout
without Git metadata, pass `--version` and `--date YYYY-MM-DD`.

## Gap check and fix

`python3 gen.py --check` also checks each graph for parts with no route to the
rest of the map. A part is a group of nodes joined by edges. The check has two
parts:

- **Nearby gaps:** if two parts have nodes within `NAV_BRIDGE_MAX` (15.0 m) of
  each other, the check fails and prints the nearest node pair and distance.
  Run `python3 gen.py --fix-nav --check` to add a two-way edge between the
  nearest nodes of each nearby part. The fix rewrites the changed JSON files
  and regenerates `dist/`.
- **Isolated points:** when no nearby gap is left, any part with fewer than
  `NAV_SUBMAP_MIN` (20) nodes that has no route to another part is printed as a
  warning with its first node position. These are usually single stray nodes
  far from the walkable area. The fix does not join them because a long edge
  could cross walls or empty space. Large parts (20 nodes or more, such as the
  sub-maps in Control graphs) are allowed and do not cause a warning.

`python3 gen.py --fix-nav` is safe to run again: it only adds edges when a
nearby gap exists.

## Offline route audit

Run `python3 gen.py --audit-routes` to check all 42 maps without Overwatch.
The audit uses the real per-map `routeTargets` and checks Team 1 and Team 2
spawn-door groups separately. Escort, Hybrid, and Push need an ordered
`payloadRoute`; Hybrid also needs an `objectiveTargets` point. Control maps
need one objective target in each sub-map part. Team Deathmatch must have kind
`none` with empty target lists and valid spawn doors for both teams. Each
target must be within `ROUTE_TARGET_MAX_DIST` (12 m) of a nav node in a main
part, and each neighbor pair of payload targets must be in the same graph part.
`gen.py --check` runs this audit for every navmesh and also checks
`navmeshSource` metadata, route target sources, and the 4 m height warning. If
the closest node in 3-D is on another floor, the audit uses the closest node on
the target floor within the 12 m limit and warns only when no floor-level node
is available.

For an optional in-game check, build one map with `gen.py --debug-route
--map <slug> --team-size 5 --output <path>`. The debug-only rules print each
stored route target with its nearest node, then repeat the tester's live
position and nearest node, each team's live spawn point and nearest node, and
the current objective or payload position. Normal builds do not include these
rules.

## Result of the first fix

The first run of `--fix-nav` added 21 two-way edges to 17 files:

- `black_forest`: 45-61 (13.4 m)
- `blizzard_world`: 86-217 (4.7 m)
- `ecopoint_antarctica`: 102-103 (3.5 m)
- `eichenwalde_rework_2026`: 180-183 (1.9 m)
- `hanaoka`: 23-40 (2.5 m)
- `horizon_lunar_colony`: 102-103 (3.7 m), 88-89 (4.0 m)
- `kingsrow`: 49-131 (12.4 m)
- `malevento`: 94-95 (4.3 m)
- `midtown`: 116-117 (2.8 m), 4-22 (4.4 m)
- `neon_junction`: 123-110 (5.0 m)
- `numbani`: 14-15 (4.5 m)
- `oasis`: 1-93 (2.2 m)
- `petra`: 116-117 (5.5 m)
- `rialto`: 141-160 (1.6 m), 90-30 (4.1 m)
- `runasapi`: 60-61 (3.5 m), 28-102 (6.5 m)
- `watchpoint_gibraltar`: 183-203 (2.8 m)

Six single stray nodes had no route to the rest of their graph. They were far
from the walkable area (one nearest node was 22 m to 95 m away, across walls or
empty space), so they were removed from the JSON files and all following node
indexes were shifted down:

- `oasis`: old node 286 at (218.3, 23.0, -285.3)
- `rialto`: old node 125 at (-74.5, -4.4, -26.6)
- `samoa`: old node 184 at (124.3, -1.3, -338.9)
- `volskaya_industries`: old node 93 at (-110.8, -1.4, 100.9) and old node 139
  at (112.3, -8.1, 109.3)
- `watchpoint_gibraltar`: old node 179 at (132.1, -5.4, 3.6)

`gen.py --check` now prints `CHECK OK` with no navmesh warnings.

## Spawn-room handling

The source graphs do not include the spawn rooms, and the spawn point moves in
some modes, so spawn-room nodes are not stored as fixed points in the JSON
files. Bots spawn at the live game spawn points inside the spawn room after the
match enters its main phase. While a bot is in the spawn room, the `Spawn exit`
rule checks the nearest graph node to the bot with one ray. If that node is not
visible, the bot walks toward a saved exit point or the `Global.spawnPos` node
nearest its team spawn. A 16-ray fan steers around walls and drops toward that
target, keeps its heading at corners, and turns around only at a dead end. If
the bot moves less than 2 m in 2 s, it clears the saved exit point and turns
90° for a new direction. If it stalls again for 2 s, it teleports to the
team's nearest graph node so it cannot stay in the spawn room forever. While
inside the spawn room, Move uses this exit direction, not the objective.
Once outside, normal pathfinding starts from the nearest graph node. The
`Navmesh` rule also reads the live Team 1 spawn point (`First Of(Spawn Points(Team(Team 1)))`) and Team 2
spawn point (`First Of(Spawn Points(Team(Team 2)))`), finds the nearest node on
the map graph for each team, and stores those positions in `Global.spawnPos`
for the fallback goal midpoint and retreat point. No spawn-room node is added to
the graph. When the map does not match the script, the graph stays empty.
