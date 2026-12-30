"""Focused tests for the pathGraphs navmesh refresh helper.

Run from the project folder:
    python3 -m unittest discover -s tests
"""

import copy
import json
import os
import tempfile
import unittest

import refresh_navmesh
from gen import NAV_DIR, load_navmeshes


def source_text(nodes, adj):
    vectors = ", ".join(
        f"Vector({x:.2f}, {y:.2f}, {z:.2f})" for x, y, z in nodes)
    rows = []
    for row in adj:
        items = ",".join(f"Array({i}, Empty Array)" for i in row)
        rows.append(f"Array({items})")
    return (
        "rule(\"【Map】Test (nodes)\")\n{\n"
        "\tactions\n\t{\n"
        "\t\t/* [00:00:01] */ global.pfLoadedMap_nodes = Array(\n"
        f"\t\t\t{vectors}\n\t\t);\n\t}}\n}}\n"
        "rule(\"【Map】Test (neighbors)\")\n{\n"
        "\tactions\n\t{\n"
        "\t\tglobal.pfLoadedMap_neighbors = Array(\n"
        f"\t\t\t{', '.join(rows)}\n\t\t);\n\t}}\n}}\n"
    )


class ParsePathGraphsTests(unittest.TestCase):
    def test_parses_nodes_neighbors_placeholders_and_comments(self):
        text = (
            "/* [00:09:36] */ global.pfLoadedMap_nodes = Array("
            "/* note */ Vector(1.00, 2.00, 3.00), Vector(4.50, 5.00, 6.25));"
            "global.pfLoadedMap_neighbors = Array("
            "Array(Array(1, Empty Array), Array(-1, Empty Array)),"
            "Array(Array(0, Empty Array), Array(0, Empty Array)));"
        )
        text = text.replace("Array(0, Empty Array)));",
                            "Array(0, Empty Array)));")
        # The second row has a duplicate edge and must fail.
        with self.assertRaises(ValueError):
            refresh_navmesh.parse_pathgraphs(text)
        text = (
            "/* [00:09:36] */ global.pfLoadedMap_nodes = Array("
            "/* note */ Vector(1.00, 2.00, 3.00), Vector(4.50, 5.00, 6.25));"
            "global.pfLoadedMap_neighbors = Array("
            "Array(Array(1, Empty Array), Array(-1, Empty Array)),"
            "Array(Array(0, Empty Array)));"
        )
        nodes, adj = refresh_navmesh.parse_pathgraphs(text)
        self.assertEqual(nodes, [[1.0, 2.0, 3.0], [4.5, 5.0, 6.25]])
        self.assertEqual(adj, [[1], [0]])

    def test_rejects_asymmetric_or_bad_neighbor(self):
        text = source_text([[0, 0, 0], [1, 0, 0]], [[1], []])
        with self.assertRaises(ValueError):
            refresh_navmesh.parse_pathgraphs(text)
        text = source_text([[0, 0, 0]], [[0]])
        with self.assertRaises(ValueError):
            refresh_navmesh.parse_pathgraphs(text)

    def test_rejects_row_count_mismatch(self):
        text = source_text([[0, 0, 0], [1, 0, 0]], [[1], [0]])
        text = text.replace("Array(Array(0, Empty Array))", "")
        with self.assertRaises(ValueError):
            refresh_navmesh.parse_pathgraphs(text)


class CleanGraphTests(unittest.TestCase):
    def test_bridges_near_isolated_node_and_removes_far_stray(self):
        nodes = [
            [0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
            [10.0, 0.0, 0.0],
            [100.0, 0.0, 0.0],
        ]
        adj = [[1], [0], [], []]
        clean_nodes, clean_adj, removed, bridges = \
            refresh_navmesh.clean_graph(nodes, adj, bridge_max=15.0)
        self.assertEqual(clean_nodes, nodes[:3])
        self.assertEqual(removed, [(3, [100.0, 0.0, 0.0])])
        self.assertEqual(len(bridges), 1)
        i, j, _distance = bridges[0]
        self.assertIn(j, clean_adj[i])
        self.assertIn(i, clean_adj[j])

    def test_removes_far_isolated_node_after_bridging(self):
        nodes = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
                 [10.0, 0.0, 0.0], [11.0, 0.0, 0.0],
                 [100.0, 0.0, 0.0]]
        adj = [[1], [0], [3], [2], []]
        clean_nodes, clean_adj, removed, bridges = \
            refresh_navmesh.clean_graph(nodes, adj, bridge_max=15.0)
        self.assertEqual(len(clean_nodes), 4)
        self.assertEqual(removed, [(4, [100.0, 0.0, 0.0])])
        self.assertEqual(len(bridges), 1)


class NodeMatchAndDiffTests(unittest.TestCase):
    def test_match_nodes_handles_exact_added_removed_and_moved(self):
        old = [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [20.0, 0.0, 0.0]]
        new = [[0.0, 0.0, 0.0], [10.5, 0.0, 0.0], [30.0, 0.0, 0.0]]
        match = refresh_navmesh.match_nodes(old, new)
        self.assertEqual(match["old_to_new"], {0: 0, 1: 1})
        self.assertEqual(match["new_to_old"], {0: 0, 1: 1})
        self.assertEqual(match["added"], [2])
        self.assertEqual(match["removed"], [2])
        self.assertEqual(len(match["moved"]), 1)

    def test_diff_reports_new_leaf_door_and_bridge(self):
        old = load_navmeshes()["kingsrow"]
        old = copy.deepcopy(old)
        nodes = [list(pos) for pos in old["nodes"]]
        adj = [list(row) for row in old["adj"]]
        nodes.append([-30.0, 9.0, -15.5])
        new_i = len(nodes) - 1
        leaf_i = old["spawnDoors"][0][3]
        adj.append([leaf_i])
        adj[leaf_i].append(new_i)
        target_text = source_text(nodes, adj)
        target, context = refresh_navmesh.make_target_nav(
            old, target_text, old["navmeshSource"])
        diff = refresh_navmesh.diff_navmesh(old, target, context)
        self.assertTrue(diff["changed"])
        self.assertEqual(len(diff["nodes"]["added"]), 1)
        self.assertEqual(diff["nodes"]["removed"], [])
        self.assertIn(tuple(sorted((leaf_i, new_i))), diff["edges"]["added"])
        self.assertEqual(diff["edges"]["removed"], [])
        self.assertEqual(len(diff["doors"]["added"]), 1)
        self.assertEqual(len(diff["doors"]["removed"]), 1)
        self.assertEqual(diff["doors"]["added"][0][3], new_i)
        self.assertEqual(diff["doors"]["added"][0][4], "team1")


class RefreshApplyTests(unittest.TestCase):
    def test_preview_does_not_write_and_apply_updates_metadata(self):
        navs = load_navmeshes()
        old_nav = copy.deepcopy(navs["kingsrow"])
        nodes = [list(pos) for pos in old_nav["nodes"]]
        adj = [list(row) for row in old_nav["adj"]]
        nodes.append([-30.0, 9.0, -15.5])
        new_i = len(nodes) - 1
        leaf_i = old_nav["spawnDoors"][0][3]
        adj.append([leaf_i])
        adj[leaf_i].append(new_i)
        with tempfile.TemporaryDirectory() as temp:
            nav_dir = os.path.join(temp, "navmeshes")
            src_dir = os.path.join(temp, "source")
            os.makedirs(nav_dir)
            os.makedirs(src_dir)
            nav_path = os.path.join(nav_dir, "kingsrow.json")
            with open(nav_path, "w", encoding="utf-8") as handle:
                json.dump(old_nav, handle, separators=(",", ":"))
            with open(os.path.join(src_dir, "Kingsrow"), "w",
                      encoding="utf-8") as handle:
                handle.write(source_text(nodes, adj))
            code = refresh_navmesh.refresh(
                ["kingsrow"], source_dir=src_dir, apply=False,
                nav_dir=nav_dir, version="test@1", date="2026-12-30")
            self.assertEqual(code, 0)
            with open(nav_path, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), old_nav)
            code = refresh_navmesh.refresh(
                ["kingsrow"], source_dir=src_dir, apply=True,
                nav_dir=nav_dir, version="test@1", date="2026-12-30")
            self.assertEqual(code, 0)
            with open(nav_path, encoding="utf-8") as handle:
                updated = json.load(handle)
            self.assertEqual(len(updated["nodes"]), len(old_nav["nodes"]) + 1)
            self.assertEqual(updated["navmeshSource"]["version"], "test@1")
            self.assertEqual(updated["navmeshSource"]["date"], "2026-12-30")
            self.assertEqual(updated["routeTargets"], old_nav["routeTargets"])
            self.assertEqual(updated["spawnDoors"][-1][3], new_i)

    def test_invalid_update_is_not_written(self):
        old_nav = copy.deepcopy(load_navmeshes()["kingsrow"])
        nodes = [list(pos) for pos in old_nav["nodes"]]
        adj = [list(row) for row in old_nav["adj"]]
        nodes.append([-30.0, 9.0, -15.5])
        new_i = len(nodes) - 1
        leaf_i = old_nav["spawnDoors"][0][3]
        adj.append([leaf_i])
        adj[leaf_i].append(new_i)
        with tempfile.TemporaryDirectory() as temp:
            nav_dir = os.path.join(temp, "navmeshes")
            src_dir = os.path.join(temp, "source")
            os.makedirs(nav_dir)
            os.makedirs(src_dir)
            nav_path = os.path.join(nav_dir, "kingsrow.json")
            with open(nav_path, "w", encoding="utf-8") as handle:
                json.dump(old_nav, handle, separators=(",", ":"))
            with open(os.path.join(src_dir, "Kingsrow"), "w",
                      encoding="utf-8") as handle:
                handle.write(source_text(nodes, adj))
            # Invalid date from --date is rejected before any write.
            with self.assertRaises(RuntimeError):
                refresh_navmesh.refresh(
                    ["kingsrow"], source_dir=src_dir, apply=True,
                    nav_dir=nav_dir, version="test@1", date="not-a-date")
            with open(nav_path, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), old_nav)


if __name__ == "__main__":
    unittest.main()
