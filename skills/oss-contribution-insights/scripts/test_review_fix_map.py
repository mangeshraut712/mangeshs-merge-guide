"""Offline review-to-fix map tests; synthetic findings only."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("fixmap", Path(__file__).with_name("review_fix_map.py"))
fixmap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixmap)

BASE = "b" * 40
HEAD = "a" * 40


def finding(**overrides):
    base = {
        "finding_id": "RF-1",
        "target_file": "src/app.py",
        "target_line": 42,
        "action": "code_fix",
        "regression_test": "test_app.py::test_handles_empty",
        "before": {
            "status": "fail",
            "command": "python3 -m unittest test_app.EmptyTests",
            "head_sha": BASE,
            "evidence": "AssertionError: empty input",
        },
        "after": {
            "status": "pass",
            "command": "python3 -m unittest test_app.EmptyTests",
            "head_sha": HEAD,
            "evidence": "OK",
        },
    }
    base.update(overrides)
    return base


class ReviewFixMapTests(unittest.TestCase):
    def test_author_fix_with_before_after_proof_is_verified(self):
        report = fixmap.map_findings([finding()])
        row = report["findings"][0]
        self.assertEqual(row["status"], "verified")
        self.assertTrue(row["author_fixable"])
        self.assertEqual(row["owner"], "author")
        self.assertEqual(row["target_file"], "src/app.py")
        self.assertEqual(row["target_line"], 42)
        self.assertEqual(row["before_verification"]["revision"], BASE)
        self.assertEqual(row["after_verification"]["revision"], HEAD)
        self.assertFalse(report["fail_closed"])

    def test_missing_before_or_after_proof_fails_closed(self):
        missing_before = finding()
        missing_before.pop("before")
        report = fixmap.map_findings([missing_before])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertTrue(report["fail_closed"])
        self.assertIn("before_missing_verification", report["findings"][0]["reasons"])
        missing_after = finding()
        missing_after.pop("after")
        report = fixmap.map_findings([missing_after])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertTrue(report["fail_closed"])

    def test_passing_before_receipt_is_not_accepted_as_proof(self):
        bad = finding()
        bad["before"]["status"] = "pass"
        report = fixmap.map_findings([bad])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertTrue(report["fail_closed"])

    def test_maintainer_gates_are_never_author_fixable(self):
        for action in ("approval", "branch_protection", "merge", "rerun_maintainer_workflow"):
            row = fixmap.map_finding(finding(
                finding_id=f"gate-{action}",
                action=action,
                author_fixable=True,
            ))
            self.assertEqual(row["owner"], "maintainer", action)
            self.assertFalse(row["author_fixable"], action)
            self.assertEqual(row["status"], "maintainer_gate", action)
            self.assertIn("maintainer_gate_marked_author_fixable", row["reasons"])

    def test_required_review_is_not_classified_as_author_work(self):
        row = fixmap.map_finding(finding(action="required_review", finding_id="RF-review"))
        self.assertFalse(row["author_fixable"])
        self.assertEqual(row["owner"], "maintainer")

    def test_author_actions_stay_author_owned(self):
        for action in ("code_fix", "test", "push", "reply"):
            row = fixmap.map_finding(finding(finding_id=f"author-{action}", action=action))
            self.assertEqual(row["owner"], "author", action)
            self.assertTrue(row["author_fixable"], action)

    def test_missing_identity_or_location_fails_closed(self):
        row = fixmap.map_finding({"action": "code_fix"})
        self.assertEqual(row["status"], "incomplete")
        self.assertIn("missing_finding_id", row["reasons"])
        self.assertIn("missing_target_file", row["reasons"])
        self.assertIn("missing_target_line", row["reasons"])

    def test_duplicate_finding_ids_are_rejected(self):
        with self.assertRaises(fixmap.MapError):
            fixmap.map_findings([finding(), finding()])

    def test_same_revision_before_and_after_is_unverified(self):
        same = finding()
        same["after"]["head_sha"] = BASE
        report = fixmap.map_findings([same])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertIn("before_after_same_revision", report["findings"][0]["reasons"])

    def test_claimed_maintainer_owner_cannot_skip_author_proof(self):
        row = fixmap.map_finding(finding(owner="maintainer", action="code_fix"))
        self.assertEqual(row["owner"], "author")
        self.assertTrue(row["author_fixable"])
        missing = finding(owner="maintainer", action="code_fix")
        missing.pop("after")
        report = fixmap.map_findings([missing])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertTrue(report["fail_closed"])

    def test_error_before_receipt_is_not_failing_proof(self):
        bad = finding()
        bad["before"]["status"] = "error"
        report = fixmap.map_findings([bad])
        self.assertEqual(report["findings"][0]["status"], "unverified")
        self.assertTrue(report["fail_closed"])

    def test_inspect_gates_is_not_a_completed_maintainer_gate(self):
        row = fixmap.map_finding(finding(action="inspect_gates", finding_id="RF-gates"))
        self.assertEqual(row["owner"], "unknown")
        self.assertFalse(row["author_fixable"])
        self.assertEqual(row["status"], "incomplete")

    def test_cli_exits_2_when_proof_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "findings.json"
            incomplete = finding()
            incomplete.pop("after")
            path.write_text(json.dumps([incomplete]), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(fixmap.main([str(path)]), 2)

    def test_snapshot_threads_become_findings_and_fail_closed_without_proof(self):
        snapshot = {
            "schema_version": 1,
            "sampled_head_sha": HEAD,
            "pr": {"head": {"sha": HEAD}},
            "sections": {"review_threads": [{
                "id": "THREAD1", "isResolved": False, "path": "src/app.py", "line": 42,
                "comments": [{"body": "please add a test"}],
            }]},
            "review_threads": [{
                "id": "THREAD1", "isResolved": False, "path": "src/app.py", "line": 42,
                "comments": [{"body": "please add a test"}],
            }],
        }
        report = fixmap.map_findings(snapshot)
        self.assertEqual(report["findings"][0]["finding_id"], "THREAD1")
        self.assertEqual(report["findings"][0]["target_file"], "src/app.py")
        self.assertTrue(report["fail_closed"])
        self.assertEqual(report["findings"][0]["owner"], "author")

    def test_multi_snapshot_batch_fails_closed(self):
        with self.assertRaisesRegex(fixmap.MapError, "snapshots"):
            fixmap.map_findings({"schema_version": 1, "mode": "serial", "jobs": [{}, {}],
                                 "snapshots": [{}, {}]})

    def test_missing_review_collection_fails_closed(self):
        snapshot = {
            "schema_version": 1,
            "sampled_head_sha": HEAD,
            "collection_complete": False,
            "errors": {"review_threads": "GraphQL unavailable", "review_comments": "blocked"},
            "pr": {"head": {"sha": HEAD}},
            "sections": {},
        }
        with self.assertRaisesRegex(fixmap.MapError, "incomplete"):
            fixmap.map_findings(snapshot)

    def test_thread_mapping_survives_a_review_comment_collection_error(self):
        snapshot = {
            "schema_version": 1,
            "sampled_head_sha": HEAD,
            "collection_complete": False,
            "errors": {"review_comments": "blocked"},
            "pr": {"head": {"sha": HEAD}},
            "sections": {"review_threads": [{
                "id": "THREAD1", "isResolved": False, "path": "src/app.py", "line": 42,
                "comments": [{"body": "please add a test"}],
            }]},
            "review_threads": [{
                "id": "THREAD1", "isResolved": False, "path": "src/app.py", "line": 42,
                "comments": [{"body": "please add a test"}],
            }],
        }
        report = fixmap.map_findings(snapshot)
        self.assertEqual(report["findings"][0]["finding_id"], "THREAD1")
        self.assertTrue(report["fail_closed"])


if __name__ == "__main__":
    unittest.main()
