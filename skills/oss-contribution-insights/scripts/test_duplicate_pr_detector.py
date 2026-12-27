"""Offline advisory duplicate/low-value PR detector tests; synthetic inventories only."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("dupes", Path(__file__).with_name("duplicate_pr_detector.py"))
dupes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dupes)

HEAD = "a" * 40
OTHER = "b" * 40


def pr(**overrides):
    base = {
        "repository": "owner/repo",
        "number": 7,
        "title": "fix: example",
        "state": "open",
        "head_sha": HEAD,
        "files": ["src/app.py"],
        "linked_issue": 12,
        "ci_status": "green",
        "bucket": "address_review",
    }
    base.update(overrides)
    return base


class DuplicateDetectorTests(unittest.TestCase):
    def classify(self, rows):
        return dupes.detect({"pull_requests": rows})

    def test_verified_supersession_is_advisory_only(self):
        report = self.classify([
            pr(number=7, superseded_by=9),
            pr(number=9, state="merged", merged=True, head_sha=OTHER, bucket="approved"),
        ])
        row = report["pull_requests"][0]
        self.assertEqual(row["suggestion"], "consider_superseded")
        self.assertTrue(row["advisory_only"])
        self.assertFalse(row["close_action"])
        self.assertFalse(row["autonomous_close"])
        self.assertEqual(row["provenance"]["kind"], "verified_supersession")
        self.assertEqual(report["close_actions"], [])
        self.assertTrue(report["advisory_only"])

    def test_declined_scope_requires_maintainer_provenance(self):
        report = self.classify([
            pr(maintainer_declined=True, declined_scope_evidence={
                "url": "https://github.com/owner/repo/pull/7#issuecomment-1",
                "actor": "maintainer",
            }),
        ])
        row = report["pull_requests"][0]
        self.assertEqual(row["suggestion"], "consider_declined_scope")
        self.assertEqual(row["provenance"]["kind"], "maintainer_decline")
        self.assertFalse(row["close_action"])

    def test_viable_waiting_pr_with_green_ci_is_preserved(self):
        report = self.classify([
            pr(bucket="awaiting_review", ci_status="green", waiting_on="awaiting_review"),
        ])
        row = report["pull_requests"][0]
        self.assertEqual(row["suggestion"], "preserve_waiting")
        self.assertTrue(row["preserve"])
        self.assertNotEqual(row["suggestion"], "consider_superseded")
        self.assertFalse(row["close_action"])

    def test_waiting_pr_is_not_treated_as_low_value_duplicate(self):
        report = self.classify([
            pr(number=7, bucket="awaiting_review", ci_status="success"),
            pr(number=8, bucket="awaiting_rereview", ci_status="green", head_sha=OTHER, files=["docs/readme.md"], linked_issue=99),
        ])
        suggestions = {row["number"]: row["suggestion"] for row in report["pull_requests"]}
        self.assertEqual(suggestions[7], "preserve_waiting")
        self.assertEqual(suggestions[8], "preserve_waiting")

    def test_incomplete_metadata_fails_closed_without_suggestion_to_close(self):
        report = self.classify([
            pr(head_sha=None),
            {"repository": "owner/repo", "number": 8, "title": "maybe duplicate"},
        ])
        for row in report["pull_requests"]:
            self.assertEqual(row["suggestion"], "insufficient_metadata")
            self.assertTrue(row["preserve"])
            self.assertFalse(row["close_action"])
            self.assertEqual(row["provenance"]["kind"], "incomplete_metadata")

    def test_title_similarity_alone_is_not_supersession(self):
        report = self.classify([
            pr(number=7, title="fix: crash on empty input"),
            pr(number=8, title="fix: crash on empty input", head_sha=OTHER, files=["other.py"], linked_issue=44),
        ])
        for row in report["pull_requests"]:
            self.assertEqual(row["suggestion"], "keep")
            self.assertFalse(row["close_action"])

    def test_unverified_supersession_fails_closed(self):
        report = self.classify([
            pr(number=7, superseded_by=9),
            pr(number=9, state="open", head_sha=OTHER, files=["unrelated.py"], linked_issue=99),
        ])
        row = report["pull_requests"][0]
        self.assertEqual(row["suggestion"], "insufficient_metadata")
        self.assertEqual(row["provenance"]["kind"], "unverified_supersession")

    def test_decline_without_evidence_fails_closed(self):
        report = self.classify([pr(maintainer_declined=True)])
        row = report["pull_requests"][0]
        self.assertEqual(row["suggestion"], "insufficient_metadata")
        self.assertFalse(row["close_action"])

    def test_duplicate_replacement_rows_fail_closed(self):
        report = self.classify([
            pr(number=7, superseded_by=9),
            pr(number=9, state="merged", merged=True, head_sha=OTHER),
            pr(number=9, state="open", head_sha="c" * 40, files=["other.py"], linked_issue=99),
        ])
        self.assertEqual(report["pull_requests"][0]["suggestion"], "insufficient_metadata")
        self.assertIn("duplicate_identity", report["pull_requests"][1]["provenance"]["missing"])

    def test_string_decline_without_actor_fails_closed(self):
        report = self.classify([
            pr(maintainer_declined=True, declined_scope_evidence="https://github.com/owner/repo/pull/7#issuecomment-1"),
        ])
        self.assertEqual(report["pull_requests"][0]["suggestion"], "insufficient_metadata")

    def test_checks_reported_is_not_green_ci(self):
        report = self.classify([
            pr(bucket="awaiting_review", ci_status=None, hosted_ci={"state": "checks_reported"}, failing_checks=[]),
        ])
        self.assertNotEqual(report["pull_requests"][0]["suggestion"], "preserve_waiting")

    def test_cli_incomplete_metadata_exits_2_and_writes_no_close_action(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prs.json"
            path.write_text(json.dumps({"pull_requests": [pr(head_sha=None)]}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dupes.main([str(path)]), 2)

    def test_triage_rows_with_state_are_not_insufficient_metadata(self):
        report = dupes.detect({"pull_requests": [{
            "repository": "owner/repo", "number": 7, "title": "fix",
            "state": "open", "head_sha": HEAD, "bucket": "awaiting_review",
            "hosted_ci": {"state": "checks_reported"},
        }]})
        self.assertNotEqual(report["pull_requests"][0]["suggestion"], "insufficient_metadata")

    def test_batch_snapshots_are_adapted_or_fail_closed(self):
        snapshot = {
            "repository": "owner/repo", "number": 7, "sampled_head_sha": HEAD,
            "collection_complete": True, "errors": {},
            "pr": {"state": "open", "title": "fix", "merged": False},
            "sections": {},
        }
        report = dupes.detect({"schema_version": 1, "mode": "serial", "jobs": [{}], "snapshots": [snapshot]})
        self.assertEqual(report["pull_requests"][0]["repository"], "owner/repo")
        self.assertNotIn("close_action", [row["suggestion"] for row in report["pull_requests"]])

    def test_detector_never_emits_close_actions(self):
        report = self.classify([
            pr(number=7, superseded_by=9),
            pr(number=9, state="merged", merged=True, head_sha=OTHER),
            pr(number=10, bucket="awaiting_review", ci_status="green", head_sha="c" * 40, linked_issue=3, files=["z.py"]),
        ])
        self.assertEqual(report["close_actions"], [])
        self.assertTrue(all(row["close_action"] is False for row in report["pull_requests"]))
        self.assertTrue(all(row["autonomous_close"] is False for row in report["pull_requests"]))


if __name__ == "__main__":
    unittest.main()
