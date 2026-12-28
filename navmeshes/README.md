# Navmesh source

These waypoint graphs come from the community project
[WallerTrevor/pathGraphs](https://github.com/WallerTrevor/pathGraphs)
(Overwatch Workshop pathfinding data, January 2026).

Each JSON file has the same fields:

- `name`: source map name
- `map`: Workshop `Map(...)` enum name used in the `Current Map` check
  (`null` means no check)
- `slug`: output file name in `dist/maps/`
- `nodes`: list of `[x, y, z]` waypoint positions
- `adj`: for each node, the list of connected node indexes

The source README says spawn rooms and some payload doorways are not in the
graphs. Control maps include all sub-maps in one graph, so some graphs have
more than one connected part.
