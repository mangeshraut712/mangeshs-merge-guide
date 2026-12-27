"""Offline exact-head merge-readiness tests; synthetic snapshots only."""
import copy
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("ready", Path(__file__).with_name("merge_readiness.py"))
ready = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ready)

HEAD = "a" * 40
OLD = "b" * 40


def snapshot(**overrides):
    base = {
        "schema_version": 1,
        "repository": "owner/repo",
        "number": 7,
        "sampled_head_sha": HEAD,
        "collection_complete": True,
        "errors": {},
        "pr": {"head": {"sha": HEAD}, "state": "open", "draft": False, "merged": False,
               "mergeable": True, "mergeable_state": "clean"},
        "sections": {
            "reviews": [{
                "id": 1, "user": {"login": "maint"}, "state": "APPROVED",
                "commit_id": HEAD, "submitted_at": "2026-12-01T00:00:00Z",
            }],
            "check_runs": [{
                "id": 2, "name": "unit", "status": "completed",
                "conclusion": "success", "head_sha": HEAD,
            }],
            "commit_statuses": [],
            "review_comments": [],
            "commits": [{"sha": HEAD}],
            "review_threads": [{"isResolved": True, "isOutdated": False}],
        },
        "review_threads": [{"isResolved": True, "isOutdated": False}],
        "pagination": {
            "reviews": {"has_next_page": False},
            "check_runs": {"has_next_page": False},
            "review_comments": {"has_next_page": False},
            "review_threads": {"has_next_page": False},
            "commit_statuses": {"has_next_page": False},
        },
        "ending_pr": {"state": "open", "merged": False, "draft": False},
    }
    base.update(overrides)
    return base


class ReadinessTests(unittest.TestCase):
    def evaluate(self, snap, required=("unit",)):
        return ready.evaluate(snap, required_checks=list(required))

    def test_complete_exact_head_approval_and_checks_are_ready(self):
        result = self.evaluate(snapshot())
        self.assertTrue(result["ready"])
        self.assertEqual(result["blockers"], [])

    def test_approval_on_an_older_commit_is_not_ready(self):
        snap = snapshot()
        snap["sections"]["reviews"][0]["commit_id"] = OLD
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("stale_approval", result["blockers"])

    def test_dismissed_approval_is_not_ready(self):
        snap = snapshot()
        snap["sections"]["reviews"] = [
            {"id": 1, "user": {"login": "maint"}, "state": "APPROVED",
             "commit_id": HEAD, "submitted_at": "2026-12-01T00:00:00Z"},
            {"id": 2, "user": {"login": "maint"}, "state": "DISMISSED",
             "commit_id": HEAD, "submitted_at": "2026-12-02T00:00:00Z"},
        ]
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertTrue({"approval_dismissed", "missing_approval"} & set(result["blockers"]))

    def test_partial_review_or_check_pagination_is_not_ready(self):
        reviews = snapshot()
        reviews["pagination"]["reviews"]["has_next_page"] = True
        self.assertIn("partial_pagination:reviews", self.evaluate(reviews)["blockers"])
        checks = snapshot()
        checks["pagination"]["check_runs"]["truncated"] = True
        self.assertFalse(self.evaluate(checks)["ready"])
        self.assertIn("partial_pagination:check_runs", self.evaluate(checks)["blockers"])

    def test_missing_neutral_pending_and_action_required_checks_are_not_ready(self):
        missing = snapshot()
        missing["sections"]["check_runs"] = []
        self.assertIn("missing_check:unit", self.evaluate(missing)["blockers"])
        for conclusion, status, token in (
            ("neutral", "completed", "neutral_check:unit"),
            (None, "in_progress", "pending_check:unit"),
            ("action_required", "completed", "action_required_check:unit"),
        ):
            snap = snapshot()
            snap["sections"]["check_runs"][0]["conclusion"] = conclusion
            snap["sections"]["check_runs"][0]["status"] = status
            result = self.evaluate(snap)
            self.assertFalse(result["ready"], conclusion)
            self.assertIn(token, result["blockers"])

    def test_unresolved_review_threads_are_not_ready(self):
        snap = snapshot()
        snap["review_threads"] = [{"isResolved": False, "isOutdated": False}]
        snap["sections"]["review_threads"] = snap["review_threads"]
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("unresolved_review_threads", result["blockers"])

    def test_outdated_unresolved_threads_still_block(self):
        snap = snapshot()
        snap["review_threads"] = [{"isResolved": False, "isOutdated": True}]
        self.assertIn("unresolved_review_threads", self.evaluate(snap)["blockers"])

    def test_incomplete_snapshot_never_returns_ready(self):
        snap = snapshot()
        snap["collection_complete"] = False
        snap["errors"] = {"reviews": "blocked"}
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("incomplete_snapshot", result["blockers"])

    def test_missing_review_threads_fail_closed(self):
        snap = snapshot()
        snap.pop("review_threads")
        snap["sections"].pop("review_threads")
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("missing_review_threads", result["blockers"])

    def test_check_from_another_head_does_not_satisfy_this_head(self):
        snap = snapshot()
        snap["sections"]["check_runs"][0]["head_sha"] = OLD
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("missing_check:unit", result["blockers"])

    def test_copy_of_ready_snapshot_stays_ready(self):
        self.assertTrue(self.evaluate(copy.deepcopy(snapshot()))["ready"])

    def test_outstanding_change_request_is_not_ready(self):
        snap = snapshot()
        snap["sections"]["reviews"].append({
            "id": 3, "user": {"login": "other"}, "state": "CHANGES_REQUESTED",
            "commit_id": HEAD, "submitted_at": "2026-12-02T00:00:00Z",
        })
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("changes_requested", result["blockers"])

    def test_later_comment_does_not_hide_an_exact_head_approval(self):
        snap = snapshot()
        snap["sections"]["reviews"].append({
            "id": 4, "user": {"login": "maint"}, "state": "COMMENTED",
            "commit_id": HEAD, "submitted_at": "2026-12-03T00:00:00Z",
        })
        self.assertTrue(self.evaluate(snap)["ready"])

    def test_failing_or_pending_commit_status_blocks_readiness(self):
        failing = snapshot()
        failing["sections"]["commit_statuses"] = [{"id": 9, "context": "legacy", "state": "failure"}]
        self.assertIn("failing_check:legacy", self.evaluate(failing, required=())["blockers"])
        pending = snapshot()
        pending["sections"]["commit_statuses"] = [{"id": 10, "context": "legacy", "state": "pending"}]
        self.assertFalse(self.evaluate(pending, required=())["ready"])

    def test_check_without_head_sha_cannot_satisfy_this_head(self):
        snap = snapshot()
        snap["sections"]["check_runs"][0].pop("head_sha")
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("unverified_check_head:unit", result["blockers"])
        self.assertIn("missing_check:unit", result["blockers"])

    def test_headless_failed_check_blocks_even_when_another_check_succeeds(self):
        snap = snapshot()
        snap["sections"]["check_runs"].append({
            "id": 8, "name": "lint", "status": "completed", "conclusion": "failure",
        })
        result = self.evaluate(snap, required=())
        self.assertFalse(result["ready"])
        self.assertIn("unverified_check_head:lint", result["blockers"])

    def test_ending_lifecycle_change_is_not_ready(self):
        closed = snapshot()
        closed["ending_pr"] = {"state": "closed", "merged": False, "draft": False}
        self.assertIn("ending_not_open", self.evaluate(closed)["blockers"])
        merged = snapshot()
        merged["ending_pr"] = {"state": "closed", "merged": True, "draft": False}
        self.assertIn("ending_merged", self.evaluate(merged)["blockers"])
        draft = snapshot()
        draft["ending_pr"] = {"state": "open", "merged": False, "draft": True}
        self.assertIn("ending_draft", self.evaluate(draft)["blockers"])
        archived = snapshot()
        archived["pr"]["base"] = {"repo": {"archived": True}}
        self.assertIn("archived", self.evaluate(archived)["blockers"])

    def test_partial_commit_status_pagination_is_not_ready(self):
        snap = snapshot()
        snap["pagination"]["commit_statuses"] = {"has_next_page": True}
        result = self.evaluate(snap)
        self.assertFalse(result["ready"])
        self.assertIn("partial_pagination:commit_statuses", result["blockers"])
        truncated = snapshot()
        truncated["statuses_partial"] = True
        self.assertIn("partial_pagination:statuses_partial", self.evaluate(truncated)["blockers"])

    def test_draft_closed_or_conflicting_pr_is_not_ready(self):
        draft = snapshot()
        draft["pr"]["draft"] = True
        self.assertIn("draft", self.evaluate(draft)["blockers"])
        closed = snapshot()
        closed["pr"]["state"] = "closed"
        self.assertIn("not_open", self.evaluate(closed)["blockers"])
        conflict = snapshot()
        conflict["pr"]["mergeable"] = False
        conflict["pr"]["mergeable_state"] = "dirty"
        self.assertIn("merge_conflict", self.evaluate(conflict)["blockers"])

    def test_benign_skipped_check_is_non_blocking_unless_required(self):
        snap = snapshot()
        snap["sections"]["check_runs"].append({
            "id": 11, "name": "zizmor-scan", "status": "completed",
            "conclusion": "skipped", "head_sha": HEAD,
        })
        self.assertTrue(self.evaluate(snap)["ready"])
        blocked = self.evaluate(snap, required=("unit", "zizmor-scan"))
        self.assertFalse(blocked["ready"])
        self.assertIn("skipped_check:zizmor-scan", blocked["blockers"])

    def test_failed_cancelled_and_pending_required_checks_still_block(self):
        for conclusion, status, token in (
            ("failure", "completed", "failing_check:unit"),
            ("cancelled", "completed", "cancelled_check:unit"),
            ("timed_out", "completed", "timed_out_check:unit"),
            (None, "queued", "pending_check:unit"),
        ):
            snap = snapshot()
            snap["sections"]["check_runs"][0]["conclusion"] = conclusion
            snap["sections"]["check_runs"][0]["status"] = status
            result = self.evaluate(snap)
            self.assertFalse(result["ready"], conclusion)
            self.assertIn(token, result["blockers"])

    def test_single_snapshot_batch_wrapper_can_be_ready(self):
        result = ready.evaluate({"schema_version": 1, "mode": "serial", "jobs": [{}], "snapshots": [snapshot()]},
                                required_checks=["unit"])
        self.assertTrue(result["ready"])

    def test_multi_snapshot_batch_wrapper_fails_closed(self):
        with self.assertRaisesRegex(ready.ReadinessError, "snapshots"):
            ready.evaluate({"schema_version": 1, "mode": "parallel", "jobs": [{}, {}],
                            "snapshots": [snapshot(), snapshot()]})


if __name__ == "__main__":
    unittest.main()
