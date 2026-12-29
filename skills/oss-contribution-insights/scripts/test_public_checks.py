import unittest
from unittest.mock import patch
from public_checks import inspect, observe, read


class PublicChecksTests(unittest.TestCase):
    def setUp(self):
        self.branch = {"name": "fix/x", "protected": True, "commit": {"sha": "base"}}
        self.run = {"head_sha": "head", "status": "completed", "conclusion": "success",
                    "name": "unit", "id": 3}
        self.payload = {"total_count": 1, "check_runs": [self.run]}

    def inspect(self):
        data = {"a/b/branches/fix%2Fx": self.branch,
                "a/b/commits/head/check-runs?per_page=100": self.payload}
        return inspect("a/b", "fix/x", "base", "head", data.__getitem__)

    def test_reports_queued_and_neutral_separately(self):
        self.payload["check_runs"].extend([dict(self.run, status="queued", conclusion=None),
                                           dict(self.run, conclusion="neutral")])
        self.payload["total_count"] = 3
        result = self.inspect()
        self.assertEqual(result["checks"], {"queued": 1, "neutral": 1, "success": 1})
        self.assertEqual(len(result["exceptions"]), 2)
        self.assertTrue(result["protected"])

    def test_partial_page(self):
        self.payload["total_count"] = 105
        with self.assertRaises(ValueError):
            self.inspect()

    def test_changed_head(self):
        self.run["head_sha"] = "old"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_changed_base(self):
        self.branch["commit"]["sha"] = "new"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_no_checks_is_empty(self):
        self.payload = {"check_runs": [], "total_count": 0}
        self.assertEqual(self.inspect()["checks"], {})

    @patch("public_checks.urlopen")
    def test_revalidate_cached_results(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"check_runs":[]}'
        self.assertEqual(read("a/b/commits/abc/check-runs"), {"check_runs": []})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Cache-control"), "no-cache")
        self.assertEqual(request.get_method(), "GET")

    def test_wait_stops_on_success_and_returns_one_final_snapshot(self):
        states = iter(["queued", "in_progress", "completed"])
        def fetch(path):
            if "/branches/" in path:
                return self.branch
            status = next(states)
            return {"total_count": 1, "check_runs": [dict(
                self.run, status=status, conclusion="success" if status == "completed" else None
            )]}
        delays = []
        result = observe("a/b", "fix/x", "base", "head", 3, fetch, delays.append)
        self.assertEqual(delays, [15, 30])
        self.assertEqual(result["checks"], {"success": 1})

    def test_wait_does_not_hide_failures(self):
        self.run["conclusion"] = "failure"
        delays = []
        with patch("public_checks.inspect", return_value=self.inspect()) as snapshot:
            result = observe("a/b", "fix/x", "base", "head", 3, sleep=delays.append)
        self.assertEqual(result["checks"], {"failure": 1})
        self.assertEqual(snapshot.call_count, 1)
        self.assertFalse(delays)

    def test_wait_stops_when_base_moves(self):
        self.run.update(status="queued", conclusion=None)
        with patch("public_checks.inspect", side_effect=[self.inspect(), ValueError("Base changed")]):
            with self.assertRaisesRegex(ValueError, "Base changed"):
                observe("a/b", "fix/x", "base", "head", 3, sleep=lambda _: None)

    def test_wait_bound_preserves_pending(self):
        self.run.update(status="queued", conclusion=None)
        delays = []
        with patch("public_checks.inspect", return_value=self.inspect()) as snapshot:
            result = observe("a/b", "fix/x", "base", "head", 2, sleep=delays.append)
        self.assertEqual(snapshot.call_count, 3)
        self.assertEqual(delays, [15, 30])
        self.assertEqual(result["checks"], {"queued": 1})
