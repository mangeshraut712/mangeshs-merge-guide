"""Offline tests for the smart PR inbox; synthetic triage rows, no network calls."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("inbox", Path(__file__).with_name("pr_inbox.py"))
inbox = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inbox)

SHA = "a" * 40


def row(**overrides):
    base = {
        "repository": "owner/repo",
        "number": 7,
        "title": "fix: example",
        "url": "https://github.com/owner/repo/pull/7",
        "head_sha": SHA,
        "bucket": "awaiting_review",
        "archived": False,
        "failing_checks": [],
        "open_threads": 0,
        "threads_partial": False,
        "merge_state": "CLEAN",
        "hosted_ci": {"state": "checks_reported"},
        "draft": False,
    }
    base.update(overrides)
    return base


class InboxClassifyTests(unittest.TestCase):
    def bucket(self, **overrides):
        return inbox.inbox_bucket(row(**overrides))[0]

    def test_unanswered_review_is_actionable(self):
        self.assertEqual(self.bucket(bucket="address_review"), "actionable_review")
        self.assertEqual(self.bucket(bucket="resolve_conflict"), "actionable_review")

    def test_unresolved_threads_are_actionable_review(self):
        self.assertEqual(self.bucket(bucket="inspect_gates", open_threads=2), "actionable_review")

    def test_failing_checks_are_ci_failures(self):
        self.assertEqual(self.bucket(bucket="checks_failing", failing_checks=["unit"]), "ci_failures")

    def test_first_review_and_approval_gates_are_maintainer_owned(self):
        self.assertEqual(self.bucket(bucket="awaiting_review"), "maintainer_gates")
        self.assertEqual(self.bucket(bucket="awaiting_rereview"), "maintainer_gates")
        self.assertEqual(self.bucket(bucket="approved"), "maintainer_gates")
        self.assertEqual(self.bucket(bucket="inspect_gates", hosted_ci={"state": "approval_required"}),
                         "maintainer_gates")

    def test_archived_repository_is_separate_even_with_failing_checks(self):
        self.assertEqual(self.bucket(bucket="archived", archived=True, failing_checks=["unit"]), "archived")

    def test_unknown_hosted_ci_is_not_ready_or_clean(self):
        bucket, reasons = inbox.inbox_bucket(row(bucket="approved", hosted_ci={"state": "unknown"}))
        self.assertEqual(bucket, "unknown")
        self.assertIn("unknown_hosted_ci", reasons)
        report = inbox.classify_rows([row(bucket="approved", hosted_ci={"state": "unknown"})])
        self.assertFalse(report["pull_requests"][0]["ready"])
        self.assertFalse(report["pull_requests"][0]["clean"])

    def test_partial_threads_are_unknown_not_maintainer_ready(self):
        self.assertEqual(self.bucket(bucket="approved", threads_partial=True), "unknown")
        self.assertEqual(self.bucket(bucket="awaiting_review", open_threads=None), "unknown")

    def test_missing_head_or_merge_state_is_unknown(self):
        self.assertEqual(self.bucket(head_sha=None, bucket="approved"), "unknown")
        self.assertEqual(self.bucket(merge_state="UNKNOWN", bucket="approved"), "unknown")
        self.assertEqual(self.bucket(merge_state=None, bucket="approved"), "unknown")

    def test_incomplete_snapshot_is_unknown(self):
        self.assertEqual(self.bucket(bucket="approved", collection_complete=False), "unknown")
        self.assertEqual(self.bucket(bucket="checks_failing", errors={"reviews": "blocked"}), "unknown")

    def test_draft_is_unknown_not_clean(self):
        self.assertEqual(self.bucket(bucket="draft", draft=True), "unknown")
        triage_row = row(bucket="draft")
        triage_row.pop("draft")
        self.assertEqual(inbox.inbox_bucket(triage_row)[0], "unknown")

    def test_action_required_is_not_classified_as_ci_failure(self):
        self.assertNotEqual(self.bucket(bucket="inspect_gates", hosted_ci={"state": "approval_required"}),
                            "ci_failures")

    def test_report_counts_and_render_unknown_warning(self):
        report = inbox.classify_rows([
            row(bucket="address_review"),
            row(number=8, bucket="checks_failing", failing_checks=["unit"]),
            row(number=9, bucket="approved", hosted_ci={"state": "unknown"}),
            row(number=10, bucket="archived", archived=True),
        ])
        self.assertEqual(report["counts"]["actionable_review"], 1)
        self.assertEqual(report["counts"]["ci_failures"], 1)
        self.assertEqual(report["counts"]["unknown"], 1)
        self.assertEqual(report["counts"]["archived"], 1)
        text = inbox.render(report)
        self.assertIn("Unknown or incomplete", text)
        self.assertIn("not ready and not clean", text)

    def test_rejects_a_non_triage_report(self):
        with self.assertRaises(inbox.InboxError):
            inbox.classify_report({"items": []})

    def test_search_count_drift_marks_inbox_rows_unknown(self):
        report = inbox.classify_report({
            "search_count_drift": True,
            "pull_requests": [row(bucket="approved")],
        })
        self.assertEqual(report["pull_requests"][0]["inbox_bucket"], "unknown")
        self.assertIn("search_count_drift", report["pull_requests"][0]["reasons"])
        self.assertIn("not a complete inventory", inbox.render(report))


if __name__ == "__main__":
    unittest.main()
