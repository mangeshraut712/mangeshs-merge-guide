"""Synthetic GitHub records only."""

import unittest
from unittest.mock import Mock, patch

import journey


class JourneyTests(unittest.TestCase):
    def test_org_shortlist_scoped_and_bounded(self):
        get = Mock(
            return_value={
                "items": [
                    {
                        "full_name": "acme/lib",
                        "language": "Go",
                        "pushed_at": "2026-01-01",
                        "has_issues": True,
                    },
                    {"full_name": "other/lib"},
                    {"full_name": "acme/private", "private": True},
                    {"full_name": "acme/old", "archived": True},
                    {"full_name": "acme/fork", "fork": True},
                ]
            }
        )
        result = journey.search("repos", "acme", "Go", get)
        self.assertEqual([i["repo"] for i in result["candidates"]], ["acme/lib"])
        path, fields = get.call_args.args
        self.assertIn("org:acme", fields["q"])
        self.assertIn('language:"Go"', fields["q"])
        self.assertEqual(path, "search/repositories")
        self.assertLessEqual(fields["per_page"], 10)

    def test_issues_exclude_pull_requests_locked_and_assigned(self):
        item = {
            "number": 4,
            "title": "Fix\nparsing",
            "state": "open",
            "assignees": [],
            "repository_url": "https://api.github.com/repos/acme/lib",
        }
        get = Mock(
            return_value={
                "items": [
                    item,
                    dict(item, locked=True),
                    dict(item, assignees=[{}]),
                    dict(item, state="closed"),
                    dict(item, pull_request={}),
                    dict(item, repository_url="wrong"),
                ],
                "incomplete_results": True,
            }
        )
        data = journey.search("issues", "acme/lib", "help wanted", get)
        self.assertEqual(len(data["candidates"]), 1)
        self.assertEqual(data["candidates"][0]["title"], "Fix parsing")
        self.assertTrue(data["incomplete"])
        self.assertIn('label:"help wanted"', get.call_args.args[1]["q"])

    def test_invalid_inputs_stop_before_network(self):
        get = Mock()
        for name, label in [
            ("a/..", ""),
            ("a/b/c", ""),
            ("a/b", 'x" repo:unrelated'),
            ("a/b", "a\nb"),
            ("a/b?x", ""),
        ]:
            with self.assertRaises(ValueError):
                journey.search("issues", name, label, get)
        for number in [0, -1]:
            with self.assertRaises(ValueError):
                journey.receipt("a/b", number, get)
        get.assert_not_called()

    def test_empty_search_is_not_an_exhaustive_claim(self):
        get = Mock(return_value={"items": []})
        self.assertEqual(journey.search("repos", "a", "", get)["candidates"], [])
        self.assertEqual(get.call_count, 1)

    def test_open_or_closed_without_merge(self):
        for state in ["open", "closed"]:
            get = Mock(
                return_value={
                    "state": state,
                    "merged": False,
                    "merge_commit_sha": "test",
                }
            )
            result = journey.receipt("a/b", 2, get)
            self.assertEqual(result["status"], state)
            self.assertNotIn("celebration", result)
            self.assertEqual(get.call_count, 1)

    def setUp(self):
        self.pr = {
            "merged": True,
            "merged_at": "2026-12-01T12:00:00Z",
            "merge_commit_sha": "a" * 40,
            "base": {"ref": "main"},
            "user": {"login": "Pat"},
            "merged_by": {"login": "Lee", "type": "User"},
        }

    def test_reports_actor_and_current_role(self):
        get = Mock(side_effect=[self.pr, {"role_name": "maintain"}])
        result = journey.receipt("a/b", 2, get)
        self.assertEqual(result["merged_by"], "Lee")
        self.assertEqual(result["current_role"], "maintain")
        self.assertIn("main", result["celebration"])
        self.assertEqual(
            get.call_args.args[0], "repos/a/b/collaborators/Lee/permission"
        )

    def test_bot_self_and_missing_actor(self):
        for actor, kind in [
            (None, "unknown"),
            ({"login": "pat", "type": "User"}, "self"),
            ({"login": "ci[bot]", "type": "Bot"}, "bot"),
        ]:
            get = Mock(return_value=dict(self.pr, merged_by=actor))
            result = journey.receipt("a/b", 2, get)
            self.assertEqual(result["actor"], kind)
            self.assertEqual(get.call_count, 1)

    def test_denied_role_does_not_invent_maintainer(self):
        result = journey.receipt(
            "a/b", 2, Mock(side_effect=[self.pr, ValueError("denied")])
        )
        self.assertIsNone(result["current_role"])
        self.assertNotIn("maintainer", result["celebration"])

    def test_incomplete_proof(self):
        for field in ["merged_at", "merge_commit_sha", "base", "merged"]:
            with self.assertRaises(ValueError):
                journey.receipt(
                    "a/b", 2, Mock(return_value=dict(self.pr, **{field: None}))
                )

    @patch("journey.subprocess.run")
    def test_read_only(self, run):
        run.return_value.stdout = '{"items":[]}'
        journey.get("search/issues", {"q": "repo:a/b"})
        args = run.call_args.args[0]
        self.assertIn("GET", args)
        self.assertIn("github.com", args)
        self.assertNotIn("--paginate", args)
