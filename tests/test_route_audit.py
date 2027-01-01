"""Focused tests for route audit marker and source metadata rules.

Run from the project folder:
    python3 -m unittest discover -s tests
"""

import copy
import unittest

from gen import (MAP_SETTINGS, MAP_SETTINGS_SOURCE, audit_routes,
                 load_navmeshes, validate_navmesh_source,
                 validate_route_targets)


TEST_CHECKED = {
    "name": "test checked source",
    "url": "https://example.test/checked",
    "date": "2026-12-30",
    "version": "test-check@1",
    "note": "No exact public source in test fixture.",
}


def make_source(used_for):
    return {
        "name": "test source",
        "url": "https://example.test/source",
        "date": "2026-01-01",
        "version": "test@1",
        "usedFor": list(used_for),
    }


def mark_partial(meta, fields):
    meta["missingPublicSource"] = list(fields)
    meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
    meta["checkedOn"] = "2026-12-30"


def make_nav(route_targets=None, mode="escort"):
    """Return a small connected navmesh with one door for each team."""
    nav = {
        "nodes": [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [20.0, 0.0, 0.0]],
        "adj": [[1], [0, 2], [1]],
        "spawnDoors": [
            [0.0, 0.0, 0.0, 0, "team1"],
            [20.0, 0.0, 0.0, 2, "team2"],
        ],
    }
    if mode == "hybrid":
        default = {
            "kind": "payload+objective",
            "objectiveTargets": [[10.0, 0.0, 0.0]],
            "payloadRoute": [[0.0, 0.0, 0.0], [20.0, 0.0, 0.0]],
            "source": "test fixture",
            "sources": [make_source(["objectiveTargets", "payloadRoute"])],
            "checkedSources": [],
        }
    elif mode == "tdm":
        default = {
            "kind": "none",
            "objectiveTargets": [],
            "payloadRoute": [],
            "source": "test fixture",
            "sources": [],
            "checkedSources": [],
        }
    else:
        default = {
            "kind": "payload",
            "objectiveTargets": [],
            "payloadRoute": [[0.0, 0.0, 0.0], [20.0, 0.0, 0.0]],
            "source": "test fixture",
            "sources": [make_source(["payloadRoute"])],
            "checkedSources": [],
        }
    nav["routeTargets"] = default if route_targets is None else route_targets
    return nav


def target_errors(errors):
    return [e for e in errors if e.startswith("routeTargets")]


class RouteTargetMetadataTests(unittest.TestCase):
    def test_valid_escort_metadata_has_no_error(self):
        errors, _obj, payload, missing = validate_route_targets(
            make_nav()["routeTargets"], "Escort")
        self.assertEqual(errors, [])
        self.assertEqual(len(payload), 2)
        self.assertEqual(missing, [])

    def test_partial_marker_on_needed_field_is_allowed(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        mark_partial(meta, ["payloadRoute"])
        errors, _obj, _payload, missing = validate_route_targets(meta, "Escort")
        self.assertEqual(errors, [])
        self.assertEqual(missing, ["payloadRoute"])

    def test_wrong_kind_for_mode_fails(self):
        meta = make_nav()["routeTargets"]
        meta["kind"] = "objective"
        errors, _obj, _payload, _missing = validate_route_targets(meta, "Escort")
        self.assertTrue(any("does not match Escort" in e for e in errors),
                        errors)

    def test_unknown_kind_fails(self):
        meta = make_nav()["routeTargets"]
        meta["kind"] = "mixed"
        errors, _obj, _payload, _missing = validate_route_targets(meta, "Escort")
        self.assertTrue(any("is not objective" in e for e in errors), errors)

    def test_unused_objective_marker_on_escort_fails(self):
        meta = make_nav()["routeTargets"]
        meta["missingPublicSource"] = ["objectiveTargets"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _obj, _payload, _missing = validate_route_targets(meta, "Escort")
        self.assertTrue(any("not used by Escort" in e for e in errors), errors)

    def test_duplicate_marker_entries_fail(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        meta["missingPublicSource"] = ["payloadRoute", "payloadRoute"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _obj, _payload, _missing = validate_route_targets(meta, "Escort")
        self.assertTrue(any("duplicate entries" in e for e in errors), errors)

    def test_team_deathmatch_marker_fails(self):
        meta = make_nav(mode="tdm")["routeTargets"]
        meta["missingPublicSource"] = ["payloadRoute"]
        errors, _obj, _payload, _missing = validate_route_targets(
            meta, "Team Deathmatch")
        self.assertTrue(any("kind none must not use missingPublicSource" in e
                            for e in errors), errors)


class RouteSourceMetadataTests(unittest.TestCase):
    def test_missing_sources_list_fails(self):
        meta = make_nav()["routeTargets"]
        del meta["sources"]
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertIn("routeTargets sources is missing or not a list", errors)

    def test_bad_source_url_fails(self):
        meta = make_nav()["routeTargets"]
        meta["sources"][0]["url"] = "example.test/source"
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("url must start with" in e for e in errors), errors)

    def test_bad_source_date_fails(self):
        meta = make_nav()["routeTargets"]
        meta["sources"][0]["date"] = "01/02/2026"
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("date must be YYYY-MM-DD" in e for e in errors),
                        errors)

    def test_missing_source_for_target_field_fails(self):
        meta = make_nav(mode="hybrid")["routeTargets"]
        meta["sources"] = [make_source(["objectiveTargets"])]
        errors, *_ = validate_route_targets(meta, "Hybrid")
        self.assertTrue(any("no entry for payloadRoute" in e for e in errors),
                        errors)

    def test_source_for_empty_field_fails(self):
        meta = make_nav()["routeTargets"]
        meta["sources"][0]["usedFor"] = ["objectiveTargets"]
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("usedFor lists objectiveTargets" in e
                            for e in errors), errors)

    def test_partial_marker_needs_checked_sources(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        meta["missingPublicSource"] = ["payloadRoute"]
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("checkedSources must list" in e for e in errors),
                        errors)

    def test_partial_marker_needs_valid_checked_on(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        meta["missingPublicSource"] = ["payloadRoute"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-13-40"
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertIn("routeTargets checkedOn must be YYYY-MM-DD", errors)

    def test_stale_checked_sources_fail(self):
        meta = make_nav()["routeTargets"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("checkedSources must be empty" in e
                            for e in errors), errors)

    def test_stale_checked_on_fails(self):
        meta = make_nav()["routeTargets"]
        meta["checkedOn"] = "2026-12-30"
        errors, *_ = validate_route_targets(meta, "Escort")
        self.assertTrue(any("checkedOn must not be set" in e for e in errors),
                        errors)

    def test_shipped_navmeshes_have_valid_metadata(self):
        for slug, nav in load_navmeshes().items():
            mode = MAP_SETTINGS[slug][2]
            with self.subTest(slug=slug):
                errors, *_ = validate_route_targets(
                    nav.get("routeTargets"), mode)
                self.assertEqual(errors, [])


class NavmeshSourceMetadataTests(unittest.TestCase):
    def test_valid_navmesh_source_passes(self):
        source = {
            "name": "test graph",
            "url": "https://example.test/graph",
            "date": "2026-08-16",
            "version": "main@34c2225",
        }
        self.assertEqual(validate_navmesh_source(source), [])

    def test_missing_navmesh_source_fails(self):
        errors = validate_navmesh_source(None)
        self.assertIn("navmeshSource metadata is missing", errors)

    def test_bad_navmesh_source_fields_fail(self):
        base = {
            "name": "test graph",
            "url": "https://example.test/graph",
            "date": "2026-08-16",
            "version": "main@34c2225",
        }
        cases = [
            (dict(base, version=""), "needs a non-empty version"),
            (dict(base, url="example.test/graph"), "url must start with"),
            (dict(base, date="16/08/2026"), "date must be YYYY-MM-DD"),
        ]
        for source, expected in cases:
            with self.subTest(expected=expected):
                errors = validate_navmesh_source(source)
                self.assertTrue(any(expected in e for e in errors), errors)

    def test_shipped_navmeshes_have_valid_navmesh_source(self):
        for slug, nav in load_navmeshes().items():
            with self.subTest(slug=slug):
                self.assertEqual(
                    validate_navmesh_source(nav.get("navmeshSource")), [])

    def test_map_settings_source_metadata_is_valid(self):
        self.assertEqual(validate_navmesh_source(MAP_SETTINGS_SOURCE), [])


class RouteAuditMarkerTests(unittest.TestCase):
    def audit(self, nav, slug="dorado"):
        return audit_routes(slug, nav)

    def test_control_map_without_main_graph_part_fails_cleanly(self):
        errors, warnings, summary = self.audit(make_nav(), slug="busan")
        self.assertEqual(errors, ["route audit found no main graph part"])
        self.assertEqual(warnings, [])
        self.assertEqual(summary, "no main graph")

    def test_clean_escort_passes(self):
        errors, warnings, _summary = self.audit(make_nav())
        self.assertEqual(target_errors(errors), [])
        self.assertEqual(warnings, [])

    def test_clean_hybrid_passes(self):
        errors, warnings, _summary = self.audit(make_nav(mode="hybrid"),
                                                slug="kingsrow")
        self.assertEqual(target_errors(errors), [])
        self.assertEqual(warnings, [])

    def test_missing_metadata_fails(self):
        nav = make_nav()
        del nav["routeTargets"]
        errors, _warnings, _summary = self.audit(nav)
        self.assertIn("routeTargets metadata is missing", errors)

    def test_missing_payload_targets_without_marker_fails(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        errors, _warnings, _summary = self.audit(make_nav(meta))
        self.assertTrue(any("needs at least 2 payloadRoute targets" in e
                            for e in errors), errors)

    def test_missing_payload_targets_with_marker_is_partial_and_passes(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        mark_partial(meta, ["payloadRoute"])
        errors, _warnings, summary = self.audit(make_nav(meta))
        self.assertEqual(target_errors(errors), [])
        self.assertIn("missing public source: payloadRoute", summary)

    def test_unused_marker_fails(self):
        meta = make_nav()["routeTargets"]
        meta["missingPublicSource"] = ["objectiveTargets"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _warnings, _summary = self.audit(make_nav(meta))
        self.assertTrue(any("not used by Escort" in e for e in errors), errors)

    def test_stale_payload_marker_fails(self):
        meta = make_nav()["routeTargets"]
        meta["missingPublicSource"] = ["payloadRoute"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _warnings, _summary = self.audit(make_nav(meta))
        self.assertTrue(any("already has at least 2 valid payloadRoute" in e
                            for e in errors), errors)

    def test_stale_objective_marker_fails(self):
        meta = make_nav(mode="hybrid")["routeTargets"]
        meta["missingPublicSource"] = ["objectiveTargets"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _warnings, _summary = self.audit(
            make_nav(meta, mode="hybrid"), slug="kingsrow")
        self.assertTrue(any("objectiveTargets already covers every required part"
                            in e for e in errors), errors)

    def test_duplicate_marker_entries_fail_once(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = []
        meta["sources"] = []
        meta["missingPublicSource"] = ["payloadRoute", "payloadRoute"]
        meta["checkedSources"] = [copy.deepcopy(TEST_CHECKED)]
        meta["checkedOn"] = "2026-12-30"
        errors, _warnings, _summary = self.audit(make_nav(meta))
        dup = [e for e in errors if "duplicate entries" in e]
        self.assertEqual(len(dup), 1, errors)

    def test_wrong_kind_fails_once(self):
        meta = make_nav()["routeTargets"]
        meta["kind"] = "objective"
        errors, _warnings, _summary = self.audit(make_nav(meta))
        kind_errors = [e for e in errors if "does not match Escort" in e]
        self.assertEqual(len(kind_errors), 1, errors)

    def test_team_deathmatch_marker_fails(self):
        meta = make_nav(mode="tdm")["routeTargets"]
        meta["missingPublicSource"] = ["payloadRoute"]
        errors, _warnings, _summary = self.audit(
            make_nav(meta, mode="tdm"), slug="black_forest")
        self.assertTrue(any("kind none must not use missingPublicSource" in e
                            for e in errors), errors)

    def test_target_far_above_node_warns(self):
        meta = make_nav()["routeTargets"]
        meta["payloadRoute"] = [[0.0, 6.0, 0.0], [20.0, 0.0, 0.0]]
        errors, warnings, _summary = self.audit(make_nav(meta))
        self.assertEqual(target_errors(errors), [])
        self.assertTrue(any("below the target" in w for w in warnings), warnings)
        self.assertTrue(any("no floor-level node" in w for w in warnings), warnings)

    def test_upper_node_uses_floor_level_node_without_warning(self):
        nav = make_nav()
        nav["nodes"] = [[0.0, 13.0, 0.0], [5.0, 0.0, 0.0], [20.0, 0.0, 0.0]]
        nav["adj"] = [[1], [0, 2], [1]]
        nav["spawnDoors"] = [
            [5.0, 0.0, 0.0, 1, "team1"],
            [20.0, 0.0, 0.0, 2, "team2"],
        ]
        meta = nav["routeTargets"]
        meta["payloadRoute"] = [[0.0, 0.0, 0.0], [20.0, 0.0, 0.0]]
        errors, warnings, _summary = self.audit(nav)
        self.assertEqual(errors, [])
        self.assertFalse(any("floor" in w for w in warnings), warnings)

    def test_junkertown_floor_target_has_no_floor_warning(self):
        nav = load_navmeshes()["junkertown"]
        errors, warnings, _summary = audit_routes("junkertown", nav)
        self.assertEqual(errors, [])
        self.assertFalse(any("floor" in w for w in warnings), warnings)


if __name__ == "__main__":
    unittest.main()
