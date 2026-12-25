"""Offline tests for the PR noise check; synthetic snapshots, no network calls."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("noise", Path(__file__).with_name("noise_check.py"))
noise = importlib.util.module_from_spec(spec)
spec.loader.exec_module(noise)


def user(login, kind="User"):
    return {"login": login, "type": kind}


def commit(message, parents=1):
    return {"commit": {"message": message}, "parents": [{"sha": str(i)} for i in range(parents)]}


def comment(login, when, body="Thanks", kind="User"):
    return {"user": user(login, kind), "created_at": when, "body": body}


def snapshot(commits=(), issue_comments=(), reviews=(), review_comments=()):
    return {
        "schema_version": 1, "repository": "owner/repo", "number": 7,
        "pr": {"user": user("me"), "base": {"ref": "main"}, "html_url": "https://github.com/owner/repo/pull/7"},
        "sections": {"commits": list(commits), "issue_comments": list(issue_comments),
                     "reviews": list(reviews), "review_comments": list(review_comments)},
        "errors": {},
    }


class MergeCommitTests(unittest.TestCase):
    def test_counts_base_merges_by_parents_and_message(self):
        result = noise.assess(snapshot(commits=[
            commit("fix: thing"),
            commit("Merge branch 'main' into fix", parents=2),
            commit("Merge remote-tracking branch 'origin/main' into fix", parents=2),
            commit("Merge branch 'main' into fix"),  # squashed-looking message, still a base merge
        ]))
        self.assertEqual(result["base_merges"], 3)
        self.assertIn("base_merges", result["flags"])

    def test_one_merge_is_not_noise(self):
        result = noise.assess(snapshot(commits=[commit("fix"), commit("Merge branch 'main' into fix", parents=2)]))
        self.assertEqual(result["base_merges"], 1)
        self.assertNotIn("base_merges", result["flags"])

    def test_branches_sharing_the_base_prefix_are_not_base_merges(self):
        for subject in ("Merge main-fix into feature", "Merge main/cleanup into feature", "Merge branch 'main-fixes' into x"):
            result = noise.assess(snapshot(commits=[commit(subject, parents=2)] * 2))
            self.assertEqual(result["base_merges"], 0, subject)

    def test_any_remote_alias_counts_for_remote_tracking_merges(self):
        subjects = ["Merge remote-tracking branch 'fork/main' into x", "Merge branch 'main' of github.com:owner/repo into x",
                    "Merge main into x"]
        result = noise.assess(snapshot(commits=[commit(s, parents=2) for s in subjects]))
        self.assertEqual(result["base_merges"], 3)

    def test_unquoted_subjects_need_merge_syntax_not_just_a_matching_word(self):
        result = noise.assess(snapshot(commits=[
            commit("Merge main documentation updates"),
            commit("Merge origin/main examples into the README"),
        ]))
        self.assertEqual(result["base_merges"], 0)
        self.assertNotIn("base_merges", result["flags"])

    def test_unquoted_bare_and_into_subjects_remain_supported(self):
        result = noise.assess(snapshot(commits=[
            commit("Merge main", parents=2),
            commit("Merge fork/main into feature", parents=2),
        ]))
        self.assertEqual(result["base_merges"], 2)
        self.assertIn("base_merges", result["flags"])

    def test_merging_a_feature_branch_is_not_a_base_merge(self):
        result = noise.assess(snapshot(commits=[commit("Merge branch 'helper' into fix", parents=2)] * 3))
        self.assertEqual(result["base_merges"], 0)


def authored(sha, login, kind="User"):
    entry = commit("fix")
    entry["sha"] = sha
    entry["author"] = {"login": login, "type": kind} if login else None
    return entry


class AuthorTests(unittest.TestCase):
    def test_commits_by_another_or_no_account_are_flagged(self):
        result = noise.assess(snapshot(commits=[authored("a" * 40, "me"), authored("b" * 40, "stranger"), authored("c" * 40, None)]))
        self.assertIn("foreign_authors", result["flags"])
        self.assertEqual(result["foreign_authors"], [("bbbbbbb", "stranger"), ("ccccccc", None)])

    def test_bot_commits_and_own_commits_are_fine(self):
        result = noise.assess(snapshot(commits=[authored("a" * 40, "me"), authored("d" * 40, "github-actions[bot]", "Bot")]))
        self.assertNotIn("foreign_authors", result["flags"])

    def test_report_explains_the_identity_problem(self):
        text = noise.render(noise.assess(snapshot(commits=[authored("b" * 40, "stranger")])))
        self.assertIn("bbbbbbb (GitHub account stranger)", text)
        self.assertIn("git log --format='%an <%ae>'", text)


class PingTests(unittest.TestCase):
    def test_trailing_author_comments_without_a_reply_are_flagged(self):
        result = noise.assess(snapshot(issue_comments=[
            comment("maint", "2026-11-01T00:00:00Z", "Please add a test"),
            comment("me", "2026-11-02T00:00:00Z", "Added the test"),
            comment("me", "2026-11-10T00:00:00Z", "Gentle ping @maint"),
        ]))
        self.assertEqual(result["unanswered_author_comments"], 2)
        self.assertEqual(result["nudges"], 1)
        self.assertIn("unanswered_comments", result["flags"])

    def test_a_maintainer_review_counts_as_a_reply(self):
        result = noise.assess(snapshot(
            issue_comments=[comment("me", "2026-11-02T00:00:00Z"), comment("me", "2026-11-03T00:00:00Z")],
            reviews=[{"user": user("maint"), "submitted_at": "2026-11-04T00:00:00Z", "state": "COMMENTED"}],
        ))
        self.assertEqual(result["unanswered_author_comments"], 0)
        self.assertEqual(result["flags"], [])

    def test_an_inline_comment_and_its_empty_review_count_once(self):
        result = noise.assess(snapshot(
            review_comments=[comment("me", "2026-11-02T00:00:00Z", "Done in abc123")],
            reviews=[{"user": user("me"), "submitted_at": "2026-11-02T00:00:00Z", "state": "COMMENTED", "body": ""}],
        ))
        self.assertEqual(result["unanswered_author_comments"], 1)
        self.assertEqual(result["flags"], [])

    def test_bot_replies_do_not_count(self):
        result = noise.assess(snapshot(issue_comments=[
            comment("me", "2026-11-02T00:00:00Z"),
            comment("vercel[bot]", "2026-11-02T01:00:00Z", "Deployment ready", kind="Bot"),
            comment("me", "2026-11-09T00:00:00Z", "Any update on this?"),
        ]))
        self.assertEqual(result["unanswered_author_comments"], 2)
        self.assertEqual(result["nudges"], 1)

    def test_a_single_status_update_is_fine(self):
        result = noise.assess(snapshot(issue_comments=[comment("me", "2026-11-02T00:00:00Z", "Rebased and green")]))
        self.assertEqual(result["flags"], [])

    def test_missing_sections_are_reported_not_guessed(self):
        snap = snapshot()
        del snap["sections"]["issue_comments"]
        snap["errors"]["issue_comments"] = "HTTP 502"
        result = noise.assess(snap)
        self.assertIn("issue_comments", result["incomplete"])
        self.assertIsNone(result["waiting_on"])

    def test_nudge_while_waiting_for_first_review_is_flagged(self):
        result = noise.assess(snapshot(issue_comments=[
            comment("me", "2026-11-10T00:00:00Z", "Gentle ping, any update?"),
        ]))
        self.assertEqual(result["waiting_on"], "first_review")
        self.assertIn("waiting_nudge", result["flags"])
        self.assertIn("first human review", noise.render(result))

    def test_nudge_while_waiting_for_ci_approval_is_flagged(self):
        snap = snapshot(
            issue_comments=[
                comment("maint", "2026-11-01T00:00:00Z", "Thanks for the patch"),
                comment("me", "2026-11-10T00:00:00Z", "Could you take a look?"),
            ],
            reviews=[{"user": user("maint"), "submitted_at": "2026-11-02T00:00:00Z", "state": "COMMENTED", "body": "CI needs approval"}],
        )
        snap["sections"]["workflow_runs"] = [{"conclusion": "action_required", "head_sha": "a" * 40}]
        result = noise.assess(snap)
        self.assertEqual(result["waiting_on"], "ci_approval")
        self.assertIn("waiting_nudge", result["flags"])
        self.assertIn("maintainer CI approval", noise.render(result))

    def test_technical_comment_while_waiting_is_not_a_nudge(self):
        result = noise.assess(snapshot(issue_comments=[
            comment("me", "2026-11-10T00:00:00Z", "Rebased onto current main; unit tests passed locally."),
        ]))
        self.assertEqual(result["waiting_on"], "first_review")
        self.assertNotIn("waiting_nudge", result["flags"])
        self.assertEqual(result["flags"], [])

    def test_superseded_or_unrelated_approval_run_does_not_flag_a_nudge(self):
        snap = snapshot(
            issue_comments=[
                comment("maint", "2026-11-01T00:00:00Z", "Thanks for the patch"),
                comment("me", "2026-11-10T00:00:00Z", "Could you take a look?"),
            ],
            reviews=[{"user": user("maint"), "submitted_at": "2026-11-02T00:00:00Z", "state": "COMMENTED", "body": "Looks fine"}],
        )
        snap["sampled_head_sha"] = "a" * 40
        snap["sections"]["workflow_runs"] = [
            {"id": 1, "workflow_id": 3, "event": "pull_request", "head_sha": "a" * 40,
             "conclusion": "action_required", "pull_requests": [{"number": 7}]},
            {"id": 2, "workflow_id": 3, "event": "pull_request", "head_sha": "a" * 40,
             "conclusion": "success", "pull_requests": [{"number": 7}]},
            {"id": 9, "workflow_id": 4, "event": "pull_request", "head_sha": "a" * 40,
             "conclusion": "action_required", "pull_requests": [{"number": 8}]},
        ]
        result = noise.assess(snap)
        self.assertIsNone(result["waiting_on"])
        self.assertNotIn("waiting_nudge", result["flags"])

    def test_nudge_is_not_a_maintainer_wait_when_the_author_still_owes_work(self):
        snap = snapshot(issue_comments=[comment("me", "2026-11-10T00:00:00Z", "Gentle ping, any update?")])
        snap["pr"]["mergeable"] = False
        snap["pr"]["mergeable_state"] = "dirty"
        result = noise.assess(snap)
        self.assertIsNone(result["waiting_on"])
        self.assertNotIn("waiting_nudge", result["flags"])
        snap = snapshot(
            issue_comments=[comment("me", "2026-11-10T00:00:00Z", "Any update?")],
            reviews=[{"user": user("maint"), "submitted_at": "2026-11-09T00:00:00Z",
                      "state": "CHANGES_REQUESTED", "body": "Please add a test"}],
        )
        snap["sections"]["workflow_runs"] = [{"conclusion": "action_required"}]
        result = noise.assess(snap)
        self.assertIsNone(result["waiting_on"])
        self.assertNotIn("waiting_nudge", result["flags"])

    def test_superseded_failure_status_or_change_request_does_not_hide_ci_wait(self):
        snap = snapshot(
            issue_comments=[
                comment("maint", "2026-11-01T00:00:00Z", "Thanks for the patch"),
                comment("me", "2026-11-10T00:00:00Z", "Could you take a look?"),
            ],
            reviews=[
                {"user": user("maint"), "submitted_at": "2026-11-02T00:00:00Z",
                 "state": "CHANGES_REQUESTED", "body": "Please add a test"},
                {"user": user("maint"), "submitted_at": "2026-11-08T00:00:00Z",
                 "state": "APPROVED", "body": "Thanks"},
            ],
        )
        snap["sections"]["workflow_runs"] = [{"conclusion": "action_required"}]
        snap["sections"]["commit_statuses"] = [
            {"id": 1, "context": "Vercel", "state": "failure", "updated_at": "2026-11-02T00:00:00Z"},
            {"id": 2, "context": "Vercel", "state": "success", "updated_at": "2026-11-08T00:00:00Z"},
        ]
        result = noise.assess(snap)
        self.assertEqual(result["waiting_on"], "ci_approval")
        self.assertIn("waiting_nudge", result["flags"])

    def test_malformed_snapshot_entries_do_not_crash_the_nudge_check(self):
        snap = snapshot(issue_comments=[
            comment("maint", "2026-11-01T00:00:00Z", "Thanks"),
            comment("me", "2026-11-10T00:00:00Z", "Could you take a look?"),
        ])
        snap["sections"]["workflow_runs"] = [None, "bad", {"conclusion": "action_required"}]
        snap["sections"]["check_runs"] = [None]
        snap["sections"]["reviews"] = [None, {"user": user("maint"), "submitted_at": "2026-11-02T00:00:00Z",
                                              "state": "COMMENTED", "body": "Looks fine"}]
        result = noise.assess(snap)
        self.assertEqual(result["waiting_on"], "ci_approval")
        self.assertIn("waiting_nudge", result["flags"])

    def test_same_second_older_status_does_not_replace_the_newer_one(self):
        snap = snapshot(
            issue_comments=[
                comment("maint", "2026-11-01T00:00:00Z", "Thanks for the patch"),
                comment("me", "2026-11-10T00:00:00Z", "Could you take a look?"),
            ],
            reviews=[{"user": user("maint"), "submitted_at": "2026-11-08T00:00:00Z",
                      "state": "APPROVED", "body": "Thanks"}],
        )
        snap["sections"]["workflow_runs"] = [{"conclusion": "action_required"}]
        # GitHub returns statuses newest first. Equal timestamps must keep the newer id.
        snap["sections"]["commit_statuses"] = [
            {"id": 2, "context": "Vercel", "state": "success", "updated_at": "2026-11-08T00:00:00Z"},
            {"id": 1, "context": "Vercel", "state": "failure", "updated_at": "2026-11-08T00:00:00Z"},
        ]
        result = noise.assess(snap)
        self.assertEqual(result["waiting_on"], "ci_approval")
        self.assertIn("waiting_nudge", result["flags"])


class CliTests(unittest.TestCase):
    def write(self, folder, name, data):
        path = Path(folder) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def test_reports_flags_with_advice_and_exit_code(self):
        noisy = snapshot(commits=[commit("Merge branch 'main' into x", parents=2)] * 2)
        with tempfile.TemporaryDirectory() as folder:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = noise.main([self.write(folder, "a.json", noisy), self.write(folder, "b.json", snapshot())])
        self.assertEqual(code, 1)
        text = out.getvalue()
        self.assertIn("owner/repo#7", text)
        self.assertIn("2 merge commits from main", text)
        self.assertIn("No problems found", text)

    def test_invalid_utf8_is_unreadable_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            path.write_bytes(b"\xff\xfe{")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(noise.main([str(path)]), 2)

    def test_rejects_a_file_that_is_not_a_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = noise.main([self.write(folder, "x.json", {"hello": 1})])
        self.assertEqual(code, 2)
        self.assertIn("not a collect_pr_evidence snapshot", err.getvalue())


if __name__ == "__main__":
    unittest.main()
