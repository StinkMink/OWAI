"""Offline tests for check_sources.py with a fake GitHub client."""

import json
import os
import tempfile
import unittest

import check_sources as cs

MARBLR_URL = (
    "https://github.com/Marblr/Overwatch-Workshop/blob/"
    "5347e340e8c2c63fbc53f02910c89336abdecc2b/"
    "Payload%20Skips%20Checkpoint/PayloadSkipsCheckpoint.opy"
)
MARBLR_FULL = "5347e340e8c2c63fbc53f02910c89336abdecc2b"
MARBLR_ENTRY = {
    "name": "Marblr Payload Skips Checkpoint",
    "url": MARBLR_URL,
    "date": "2024-10-09",
    "version": "master@5347e34",
}
TREE_URL = (
    "https://github.com/WallerTrevor/pathGraphs/tree/"
    "34c22252dc6e8daf06192881e1c35a84ad28bf42"
)


class FakeGitHub:
    def __init__(self, commit, head, path=None, error=None):
        self.commit_result = commit
        self.head_result = head
        self.path_result = path
        self.error = error
        self.calls = []

    def commit(self, repo, sha):
        self.calls.append(("commit", repo, sha))
        if self.error:
            raise RuntimeError(self.error)
        return self.commit_result

    def latest_commit(self, repo, path):
        self.calls.append(("latest", repo, path))
        if self.error:
            raise RuntimeError(self.error)
        if path is None:
            return self.head_result
        return self.path_result if self.path_result is not None else self.head_result


class ParseTests(unittest.TestCase):
    def test_parse_blob_url_with_encoded_spaces(self):
        parsed = cs.parse_github_url(MARBLR_URL)
        self.assertEqual(parsed[0], "Marblr/Overwatch-Workshop")
        self.assertEqual(parsed[2], MARBLR_FULL)
        self.assertEqual(
            parsed[3], "Payload Skips Checkpoint/PayloadSkipsCheckpoint.opy")

    def test_parse_tree_url_is_repository_scope(self):
        parsed = cs.parse_github_url(TREE_URL)
        self.assertEqual(parsed[0], "WallerTrevor/pathGraphs")
        self.assertEqual(parsed[1], "repository")
        self.assertIsNone(parsed[3])

    def test_parse_tree_url_with_path_is_directory_scope(self):
        parsed = cs.parse_github_url(TREE_URL + "/Kingsrow")
        self.assertEqual(parsed[1], "directory Kingsrow")
        self.assertEqual(parsed[3], "Kingsrow")

    def test_parse_live_page_returns_none(self):
        self.assertIsNone(cs.parse_github_url("https://workshop.codes/search?search=Runasapi"))


class CheckEntryTests(unittest.TestCase):
    def test_ok_when_recorded_commit_is_repo_head(self):
        full, date = MARBLR_FULL, "2024-10-09"
        github = FakeGitHub((full, date), (full, date))
        status, detail = cs.check_entry(MARBLR_ENTRY, github)
        self.assertEqual(status, "OK")
        self.assertIn("repository head is the same commit", detail)
        self.assertNotIn(("latest", "Marblr/Overwatch-Workshop",
                          "Payload Skips Checkpoint/PayloadSkipsCheckpoint.opy"),
                         github.calls)

    def test_ok_when_repo_is_newer_but_file_is_not(self):
        github = FakeGitHub(
            (MARBLR_FULL, "2024-10-09"),
            ("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "2025-02-01"),
            ("cccccccccccccccccccccccccccccccccccccccc", "2024-01-01"),
        )
        status, detail = cs.check_entry(MARBLR_ENTRY, github)
        self.assertEqual(status, "OK")
        self.assertIn("latest file Payload Skips Checkpoint/PayloadSkipsCheckpoint.opy", detail)

    def test_stale_when_file_has_newer_commit(self):
        github = FakeGitHub(
            (MARBLR_FULL, "2024-10-09"),
            ("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "2025-02-01"),
            ("cccccccccccccccccccccccccccccccccccccccc", "2025-01-01"),
        )
        status, detail = cs.check_entry(MARBLR_ENTRY, github)
        self.assertEqual(status, "STALE")
        self.assertIn("newer than recorded", detail)

    def test_stale_tree_when_repo_head_is_newer(self):
        entry = {
            "name": "pathGraphs",
            "url": TREE_URL,
            "date": "2026-08-16",
            "version": "main@34c2225",
        }
        github = FakeGitHub(
            ("34c22252dc6e8daf06192881e1c35a84ad28bf42", "2026-08-16"),
            ("dddddddddddddddddddddddddddddddddddddddd", "2026-09-01"),
        )
        status, detail = cs.check_entry(entry, github)
        self.assertEqual(status, "STALE")
        self.assertIn("current repository commit", detail)

    def test_date_mismatch_fails(self):
        entry = dict(MARBLR_ENTRY, date="2024-10-08")
        github = FakeGitHub((MARBLR_FULL, "2024-10-09"), (MARBLR_FULL, "2024-10-09"))
        status, detail = cs.check_entry(entry, github)
        self.assertEqual(status, "MISMATCH")
        self.assertIn("recorded date", detail)

    def test_version_without_commit_fails(self):
        entry = dict(MARBLR_ENTRY, version="master")
        github = FakeGitHub((MARBLR_FULL, "2024-10-09"), (MARBLR_FULL, "2024-10-09"))
        status, detail = cs.check_entry(entry, github)
        self.assertEqual(status, "MISMATCH")
        self.assertIn("does not mention commit", detail)

    def test_same_day_newer_file_commit_is_stale(self):
        github = FakeGitHub(
            (MARBLR_FULL, "2024-10-09"),
            ("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "2025-02-01"),
            ("cccccccccccccccccccccccccccccccccccccccc", "2024-10-09"),
        )
        status, detail = cs.check_entry(MARBLR_ENTRY, github)
        self.assertEqual(status, "STALE")
        self.assertIn("differs from recorded", detail)

    def test_api_error_returns_error(self):
        github = FakeGitHub(None, None, error="rate limit reached")
        status, detail = cs.check_entry(MARBLR_ENTRY, github)
        self.assertEqual(status, "ERROR")
        self.assertIn("rate limit", detail)

    def test_malformed_api_payload_raises_clean_error(self):
        github = cs.GitHub()
        github._get = lambda path: {"message": "weird"}
        with self.assertRaises(RuntimeError):
            github.commit("owner/repo", "abcdef1")
        with self.assertRaises(RuntimeError):
            github.latest_commit("owner/repo", None)


class SettingsCheckTests(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub(
            ("7ced4b6b1ca533ab37fa9ff7a53a7b4a536cdce7", "2026-12-11"),
            ("7ced4b6b1ca533ab37fa9ff7a53a7b4a536cdce7", "2026-12-11"),
        )

    def test_match_is_ok(self):
        status, detail = cs.check_settings(
            "kingsrow", self.github, {"kingsrow": []}, None)
        self.assertEqual(status, "OK")
        self.assertIn("MAP_SETTINGS match current OverPy map data", detail)

    def test_changed_settings_are_mismatch(self):
        status, detail = cs.check_settings(
            "kingsrow", self.github,
            {"kingsrow": ["kingsrow: variant ID changed"]}, None)
        self.assertEqual(status, "MISMATCH")
        self.assertIn("variant ID changed", detail)

    def test_overpy_read_error_is_error(self):
        status, detail = cs.check_settings(
            "kingsrow", self.github, {}, "HTTP 500")
        self.assertEqual(status, "ERROR")
        self.assertIn("current OverPy map data read failed", detail)

    def test_stale_source_keeps_stale_status(self):
        github = FakeGitHub(
            ("7ced4b6b1ca533ab37fa9ff7a53a7b4a536cdce7", "2026-12-11"),
            ("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "2026-12-20"),
        )
        status, detail = cs.check_settings("kingsrow", github, {}, None)
        self.assertEqual(status, "STALE")
        self.assertIn("newer than recorded", detail)


class ReportTests(unittest.TestCase):
    def test_iter_entries_includes_navmesh_source(self):
        nav = {
            "navmeshSource": {
                "name": "pathGraphs",
                "url": TREE_URL,
                "date": "2026-08-16",
                "version": "main@34c2225",
            },
            "routeTargets": {
                "sources": [MARBLR_ENTRY],
                "checkedSources": [],
            },
        }
        rows = list(cs.iter_entries(nav))
        self.assertEqual([row[0] for row in rows], ["navmesh", "source"])

    def test_build_report_groups_and_marks_bad(self):
        results = [
            {"slug": "a", "role": "navmesh", "name": "graph", "url": TREE_URL,
             "status": "OK", "detail": "ok"},
            {"slug": "a", "role": "source", "name": "coords", "url": MARBLR_URL,
             "status": "STALE", "detail": "newer"},
            {"slug": "b", "role": "navmesh", "name": "graph", "url": TREE_URL,
             "status": "LIVE", "detail": "live"},
        ]
        counts = {"OK": 1, "STALE": 1, "LIVE": 1}
        report = cs.build_report(results, counts)
        self.assertEqual(report["summary"]["total"], 3)
        self.assertEqual(report["summary"]["bad"], 1)
        self.assertEqual(report["maps"]["a"]["status"], "STALE")
        self.assertEqual(report["maps"]["b"]["status"], "LIVE")
        self.assertEqual(len(report["maps"]["a"]["entries"]), 2)

    def test_ok_with_live_page_stays_ok(self):
        results = [
            {"slug": "a", "role": "navmesh", "name": "graph", "url": TREE_URL,
             "status": "OK", "detail": "ok"},
            {"slug": "a", "role": "checked", "name": "wiki", "url": "https://example.test",
             "status": "LIVE", "detail": "live"},
        ]
        report = cs.build_report(results, {"OK": 1, "LIVE": 1})
        self.assertEqual(report["maps"]["a"]["status"], "OK")

    def test_parse_overpy_maps_allows_trailing_commas(self):
        text = '''//begin-json
        {
            "kingsrow": {
                "gamemodes": ["hybrid",],
                "variants": {"evening": "123",},
                "en-US": "King's Row",
            },
        }
        //end-json
        '''
        data = cs.parse_overpy_maps(text)
        self.assertIn("kingsrow", data)

    def test_compare_map_settings_reports_changes(self):
        maps = {
            "kingsrow": {
                "gamemodes": ["hybrid"],
                "variants": {"evening": "972777519512068292"},
                "en-US": "King's Row",
            }
        }
        self.assertEqual(cs.compare_map_settings(maps, ["kingsrow"]), {})
        maps["kingsrow"]["variants"] = {"evening": "999"}
        problems = cs.compare_map_settings(maps, ["kingsrow"])
        self.assertIn("kingsrow", problems)
        self.assertTrue(any("variant ID" in item for item in problems["kingsrow"]))
        maps["kingsrow"]["gamemodes"] = ["escort"]
        problems = cs.compare_map_settings(maps, ["kingsrow"])
        self.assertTrue(any("mode 'Hybrid'" in item for item in problems["kingsrow"]))

    def test_commit_cache_avoids_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_path = os.path.join(tmp, "cache.json")
            with open(cache_path, "w", encoding="utf-8") as handle:
                json.dump({
                    "version": 1,
                    "commits": {
                        f"Marblr/Overwatch-Workshop@{MARBLR_FULL}":
                            [MARBLR_FULL, "2024-10-09"]
                    },
                }, handle)
            github = cs.GitHub(cache_path)
            github._get = lambda path: self.fail("cache should avoid the API")
            full, date = github.commit("Marblr/Overwatch-Workshop", MARBLR_FULL)
            self.assertEqual((full, date), (MARBLR_FULL, "2024-10-09"))


if __name__ == "__main__":
    unittest.main()
