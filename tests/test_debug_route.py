"""Focused tests for the optional in-game route debug check."""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

import gen
from gen import check, generate, load_navmeshes, validate_navmesh


class RouteDebugTests(unittest.TestCase):
    def setUp(self):
        self.navs = load_navmeshes()

    def test_normal_build_has_no_debug_rules(self):
        nav = self.navs["kingsrow"]
        normal = generate(nav, 5)
        self.assertEqual(normal, generate(nav, 5, False, False))
        self.assertNotIn("Human AI - Debug", normal)
        self.assertNotIn("Debug route", normal)

    def test_route_debug_contains_targets_doors_and_nearest_nodes(self):
        nav = self.navs["kingsrow"]
        code = generate(nav, 5, debug_route=True)
        self.assertIn('rule("Human AI - Debug route targets")', code)
        self.assertIn('rule("Human AI - Debug route live")', code)
        self.assertIn("Route objective {0}: target {1} | nearest node {2}", code)
        self.assertIn("Route payload {0}: target {1} | nearest node {2}", code)
        self.assertIn("Spawn T1: live {0} | nearest node {1} | d {2} m", code)
        self.assertIn("Spawn T2: live {0} | nearest node {1} | d {2} m", code)
        self.assertIn("Check you: {0} | nearest node {1} at {2}", code)
        self.assertIn("Live objective:", code)
        self.assertIn("Live payload:", code)
        self.assertIn(
            "Event Player.navNearIdx = Event Player.navI;", code)
        self.assertEqual(gen.undeclared_variable_errors(code), [])
        self.assertEqual(check(code, 5, nav), [])
        errors, _warnings = validate_navmesh(
            "kingsrow", nav, code)
        self.assertEqual(errors, [])

    def test_team_deathmatch_prints_no_target_message(self):
        nav = self.navs["black_forest"]
        code = generate(nav, 6, debug_route=True)
        self.assertIn("Route check: no stored route targets", code)
        self.assertNotIn("Route payload {0}", code)
        self.assertNotIn("Live payload:", code)
        self.assertEqual(check(code, 6, nav), [])

    def test_largest_map_debug_route_stays_below_element_limit(self):
        nav = self.navs["samoa"]
        for bots in (5, 6):
            normal = generate(nav, bots)
            self.assertLess(gen.estimate_workshop_elements(normal),
                            gen.WORKSHOP_ELEMENT_WARN)
        code = generate(nav, 5, debug_route=True)
        self.assertLess(gen.estimate_workshop_elements(code),
                        gen.WORKSHOP_ELEMENT_LIMIT)
        self.assertEqual(check(code, 5, nav), [])
        errors, _warnings = validate_navmesh("samoa", nav, code)
        self.assertEqual(errors, [])

    def test_check_catches_custom_string_with_more_than_three_values(self):
        nav = self.navs["kingsrow"]
        code = generate(nav, 5, debug_spawn=True)
        self.assertEqual(check(code, 5, nav), [])
        bad = code.replace(
            'Custom String("Human AI spawn: rule ran")',
            'Custom String("{0} {1} {2} {3}", 1, 2, 3, 4)')
        self.assertNotEqual(bad, code)
        errors = check(bad, 5, nav)
        self.assertTrue(any("Custom String" in e and "4 value" in e
                            for e in errors), errors)

    def test_custom_string_errors_checks_counts_and_ignores_other_text(self):
        good = "\n".join([
            'Custom String("{0} {1} {2}", 1, 2, 3);',
            'Small Message(All Teams, Custom String("Custom String({0})", 1));',
            'NotCustom String("{0} {1} {2} {3}", 1, 2, 3, 4);',
            'Custom String("{0}", Custom String("{0} {1}", 1, 2));',
        ])
        self.assertEqual(gen.custom_string_errors(good), [])
        bad = "\n".join([
            'Custom String("ok", 1);',
            'Custom String("{0} {1} {2} {3}", 1, 2, 3, 4);',
        ])
        self.assertEqual(
            gen.custom_string_errors(bad),
            ["Custom String() with 4 value(s) on line 2 (max 3)"])
        nested_bad = (
            'Custom String("{0}", '
            'Custom String("{0} {1} {2} {3}", 1, 2, 3, 4));')
        errors = gen.custom_string_errors(nested_bad)
        self.assertEqual(len(errors), 1)
        self.assertIn("4 value(s) on line 1", errors[0])
        unbalanced = 'Custom String("{0}", 1'
        self.assertTrue(any("unbalanced" in e
                            for e in gen.custom_string_errors(unbalanced)))

    def test_check_catches_undeclared_variables(self):
        nav = self.navs["kingsrow"]
        code = generate(nav, 5)
        bad = code.replace(
            "Event Player.profileSet = 1;",
            "Event Player.profileSet = 1;\n\t\tEvent Player.debugTypo = 0;",
            1)
        self.assertNotEqual(bad, code)
        errors = check(bad, 5, nav)
        self.assertTrue(any("undeclared player variable" in e
                            and "debugTypo" in e for e in errors), errors)
        direct = gen.undeclared_variable_errors(
            'Event Player.bad = 1; Global.bad = 2;')
        self.assertEqual(len(direct), 2)
        self.assertTrue(any("undeclared global variable" in e
                            for e in direct), direct)

    def test_debug_spawn_and_route_can_combine(self):
        nav = self.navs["kingsrow"]
        code = generate(nav, 5, True, True)
        self.assertIn("Human AI spawn: rule ran", code)
        self.assertIn('rule("Human AI - Debug route live")', code)
        self.assertEqual(check(code, 5, nav), [])


class GuiRouteDebugTests(unittest.TestCase):
    def test_gui_page_and_api_enable_route_debug(self):
        import gui
        self.assertIn('id="debug_route"', gui.PAGE)
        if not gui.MAPS:
            self.skipTest("no valid maps loaded for GUI test")
        server = ThreadingHTTPServer(("127.0.0.1", 0), gui.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            payload = json.dumps({
                "map": "kingsrow",
                "team_size": 5,
                "debug_route": True,
            }).encode("utf-8")
            request = Request(
                f"http://127.0.0.1:{port}/api/build",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                data = json.load(response)
            self.assertTrue(data["filename"].endswith("_debug.txt"))
            self.assertIn("Human AI - Debug route targets", data["code"])
            self.assertIn("Human AI - Debug route live", data["code"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
