"""Offline contract tests for open-PR triage; synthetic data, no network calls."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("triage", Path(__file__).with_name("open_pr_triage.py"))
triage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(triage)

NOW = "2026-11-28T00:00:00Z"


def node(**overrides):
    base = {
        "url": "https://github.com/owner/repo/pull/7",
        "number": 7,
        "title": "fix: example",
        "isDraft": False,
        "createdAt": "2026-11-01T00:00:00Z",
        "updatedAt": "2026-11-27T00:00:00Z",
        "repository": {"nameWithOwner": "owner/repo"},
        "author": {"login": "me"},
        "reviewDecision": "REVIEW_REQUIRED",
        "mergeable": "MERGEABLE",
        "reviewThreads": {"nodes": [], "pageInfo": {"hasNextPage": False}},
        "latestOpinionatedReviews": {"nodes": []},
        "commits": {"nodes": [{"commit": {"committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": {
            "state": "SUCCESS", "contexts": {"nodes": [{"__typename": "CheckRun", "name": "unit", "conclusion": "SUCCESS", "status": "COMPLETED"}]}}}}]},
        "comments": {"nodes": []},
    }
    base.update(overrides)
    return base


def bucket(**overrides):
    return triage.classify(triage.normalize(node(**overrides)), now=NOW, stale_days=30)["bucket"]


class ClassifyTests(unittest.TestCase):
    def test_action_required_is_a_gate_not_a_failed_test(self):
        n = node()
        rollup = n["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
        rollup["state"] = "FAILURE"
        rollup["contexts"]["nodes"] = [{"name": "Review approval", "conclusion": "ACTION_REQUIRED"}]
        report = triage.build_report([n], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertEqual(row["failing_checks"], [])
        self.assertEqual(row["action_required_checks"], ["Review approval"])
        self.assertIn("action required: Review approval", triage.render(report))
        # A real failure beside the gate must still reach the author-failure queue.
        rollup["contexts"]["nodes"].append({"name": "unit", "conclusion": "FAILURE"})
        report = triage.build_report([n], NOW, 30)
        self.assertEqual(report["pull_requests"][0]["bucket"], "checks_failing")
        self.assertEqual(report["pull_requests"][0]["failing_checks"], ["unit"])

    def test_unavailable_threads_are_distinct_from_an_empty_page(self):
        self.assertEqual(bucket(mergeStateStatus="BLOCKED", reviewThreads=None), "inspect_gates")
        self.assertIsNone(triage.normalize(node(reviewThreads=None))["open_threads"])
        self.assertEqual(triage.normalize(node(reviewThreads={"nodes": []}))["open_threads"], 0)

    def test_blocked_with_no_discussion_preserves_known_review_wait(self):
        self.assertEqual(bucket(mergeStateStatus="BLOCKED", reviewDecision="REVIEW_REQUIRED"),
                         "awaiting_review")
        reviews = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-10T00:00:00Z"}]}
        self.assertEqual(bucket(mergeStateStatus="BLOCKED", reviewDecision="CHANGES_REQUESTED",
                                latestOpinionatedReviews=reviews), "awaiting_rereview")
        for decision in (None, "APPROVED"):
            self.assertEqual(bucket(mergeStateStatus="BLOCKED", reviewDecision=decision), "inspect_gates")

    def test_green_but_blocked_with_outdated_discussion(self):
        threads = {"nodes": [{"isResolved": False, "isOutdated": True},
                             {"isResolved": True, "isOutdated": False},
                             {"isResolved": False, "isOutdated": False}],
                   "pageInfo": {"hasNextPage": False}}
        report = triage.build_report([node(mergeStateStatus="BLOCKED", reviewDecision="APPROVED",
                                           reviewThreads=threads)], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertEqual(row["open_threads"], 2)
        self.assertEqual(row["outdated_open_threads"], 1)
        self.assertIn("BLOCKED", triage.render(report))

    def test_partial_threads_require_inspection(self):
        threads = {"nodes": [], "pageInfo": {"hasNextPage": True}}
        report = triage.build_report([node(reviewThreads=threads)], NOW, 30)
        self.assertEqual(report["counts"]["inspect_gates"], 1)
        self.assertIn("partial", triage.render(report))

    def test_thread_is_a_signal_even_without_branch_protection(self):
        threads = {"nodes": [{"isResolved": False, "isOutdated": False}],
                   "pageInfo": {"hasNextPage": False}}
        self.assertEqual(bucket(mergeStateStatus="CLEAN", reviewThreads=threads), "inspect_gates")
        self.assertEqual(bucket(mergeable="CONFLICTING", reviewThreads=threads), "resolve_conflict")

    def test_unreviewed_green_pr_waits_for_review(self):
        self.assertEqual(bucket(), "awaiting_review")

    def test_approved_pr_is_ready_to_merge(self):
        self.assertEqual(bucket(reviewDecision="APPROVED"), "approved")

    def test_unanswered_change_request_needs_the_author(self):
        reviews = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-25T00:00:00Z", "author": {"login": "maint"}}]}
        self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=reviews), "address_review")

    def test_change_request_answered_by_a_later_commit_waits_for_rereview(self):
        reviews = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-10T00:00:00Z", "author": {"login": "maint"}}]}
        self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=reviews), "awaiting_rereview")

    def test_change_request_answered_by_an_author_comment_waits_for_rereview(self):
        reviews = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-25T00:00:00Z", "author": {"login": "maint"}}]}
        comments = {"nodes": [{"author": {"login": "me"}, "createdAt": "2026-11-26T00:00:00Z"}]}
        self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=reviews, comments=comments), "awaiting_rereview")

    def test_submitted_author_review_counts_as_a_response_after_the_request(self):
        requested = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-25T00:00:00Z",
                                "author": {"login": "maint", "__typename": "User"}}]}
        cases = [("2026-11-24T00:00:00Z", "User", "address_review"),
                 (None, "User", "address_review"),
                 ("2026-11-26T00:00:00Z", "Bot", "address_review"),
                 ("2026-11-26T00:00:00Z", "User", "awaiting_rereview")]
        for submitted, kind, expected in cases:
            with self.subTest(submitted=submitted, kind=kind):
                reviews = {"nodes": [{"submittedAt": submitted, "author": {"login": "me", "__typename": kind}}]}
                self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=requested,
                                        allReviews=reviews), expected)

    def test_author_review_response_does_not_override_unresolved_threads(self):
        requested = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-25T00:00:00Z",
                                "author": {"login": "maint", "__typename": "User"}}]}
        reviews = {"nodes": [{"submittedAt": "2026-11-26T00:00:00Z", "author": {"login": "me", "__typename": "User"}}]}
        threads = {"nodes": [{"isResolved": False, "isOutdated": False}], "pageInfo": {"hasNextPage": False}}
        self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=requested,
                                allReviews=reviews, reviewThreads=threads), "inspect_gates")

    def test_answered_change_request_with_failing_checks_needs_the_author(self):
        reviews = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-10T00:00:00Z", "author": {"login": "maint"}}]}
        rollup = {"state": "FAILURE", "contexts": {"nodes": [{"__typename": "CheckRun", "name": "unit", "conclusion": "FAILURE", "status": "COMPLETED"}]}}
        commits = {"nodes": [{"commit": {"committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": rollup}}]}
        self.assertEqual(bucket(reviewDecision="CHANGES_REQUESTED", latestOpinionatedReviews=reviews, commits=commits), "checks_failing")

    def test_reviews_count_when_the_branch_requires_none(self):
        approved = {"nodes": [{"state": "APPROVED", "submittedAt": "2026-11-25T00:00:00Z", "author": {"login": "maint"}}]}
        self.assertEqual(bucket(reviewDecision=None, latestOpinionatedReviews=approved), "approved")
        changes = {"nodes": [{"state": "CHANGES_REQUESTED", "submittedAt": "2026-11-25T00:00:00Z", "author": {"login": "maint"}}]}
        self.assertEqual(bucket(reviewDecision=None, latestOpinionatedReviews=changes), "address_review")

    def test_query_ignores_comment_only_reviews(self):
        self.assertIn("latestOpinionatedReviews", triage.QUERY)
        self.assertNotIn("latestReviews(", triage.QUERY)
        # Bot detection needs the reviewer's account type on every review source.
        for source in ("latestOpinionatedReviews", "allReviews"):
            block = triage.QUERY.split(source, 1)[1].split("}", 3)
            self.assertIn("__typename", "}".join(block[:3]), source)

    def test_conflict_needs_the_author_before_anything_else(self):
        self.assertEqual(bucket(mergeable="CONFLICTING", reviewDecision="APPROVED"), "resolve_conflict")

    def test_failing_checks_list_the_failing_names(self):
        rollup = {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "StatusContext", "context": "Vercel", "state": "FAILURE"},
            {"__typename": "CheckRun", "name": "unit", "conclusion": "SUCCESS", "status": "COMPLETED"},
        ]}}
        pr = triage.normalize(node(commits={"nodes": [{"commit": {"committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": rollup}}]}))
        result = triage.classify(pr, now=NOW, stale_days=30)
        self.assertEqual(result["bucket"], "checks_failing")
        self.assertEqual(result["failing_checks"], ["Vercel"])

    def test_missing_rollup_is_not_reported_as_failing(self):
        pr = triage.normalize(node(commits={"nodes": [{"commit": {"committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": None}}]}))
        self.assertEqual(triage.classify(pr, now=NOW, stale_days=30)["bucket"], "awaiting_review")

    def test_draft_is_kept_separate(self):
        self.assertEqual(bucket(isDraft=True, reviewDecision="APPROVED"), "draft")

    def test_stale_flag_uses_last_update(self):
        pr = triage.normalize(node(updatedAt="2026-10-01T00:00:00Z"))
        self.assertTrue(triage.classify(pr, now=NOW, stale_days=30)["stale"])
        self.assertFalse(triage.classify(triage.normalize(node()), now=NOW, stale_days=30)["stale"])

    def test_archived_repository_is_classified_separately(self):
        report = triage.build_report([node(repository={"nameWithOwner": "owner/repo", "isArchived": True})], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "archived")
        self.assertTrue(row["archived"])
        self.assertIn("Archived repositories (1)", triage.render(report))

    def test_scanner_only_success_is_not_treated_as_green(self):
        rollup = {"state": "SUCCESS", "contexts": {"nodes": [
            {"__typename": "CheckRun", "name": "Checkov", "conclusion": "SUCCESS", "status": "COMPLETED"},
        ]}}
        commits = {"nodes": [{"commit": {"committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": rollup}}]}
        pr = node(reviewDecision="APPROVED", commits=commits, headRefOid="a" * 40)
        with patch.object(triage, "pages", return_value=[]):
            report = triage.build_report([pr], NOW, 30)
        row = report["pull_requests"][0]
        self.assertTrue(row["scanner_only"])
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertEqual(row["hosted_ci"]["state"], "scanner_only")
        self.assertIn("scanner-only rollup, not green", triage.render(report))

    def test_project_tests_beside_a_scanner_are_not_scanner_only(self):
        rollup = {"state": "SUCCESS", "contexts": {"nodes": [
            {"__typename": "CheckRun", "name": "unit", "conclusion": "SUCCESS", "status": "COMPLETED"},
            {"__typename": "CheckRun", "name": "Checkov", "conclusion": "SUCCESS", "status": "COMPLETED"},
        ]}}
        pr = triage.normalize(node(commits={"nodes": [{"commit": {
            "committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": rollup}}]}))
        self.assertFalse(pr["scanner_only"])
        self.assertEqual(triage.classify(pr, now=NOW, stale_days=30)["bucket"], "awaiting_review")

    def test_startup_failure_is_a_gate_not_a_failed_test(self):
        rollup = {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "CheckRun", "name": "ci", "conclusion": "STARTUP_FAILURE", "status": "COMPLETED"},
        ]}}
        report = triage.build_report([node(commits={"nodes": [{"commit": {
            "committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": rollup}}]})], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertEqual(row["failing_checks"], [])
        self.assertEqual(row["startup_failure_checks"], ["ci"])
        self.assertEqual(row["hosted_ci"]["state"], "startup_failure")
        self.assertIn("startup failure: ci", triage.render(report))

    def test_deploy_authorization_is_distinct_from_a_vercel_failure(self):
        gated = {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "StatusContext", "context": "Vercel", "state": "FAILURE",
             "description": "Authorization required to deploy"},
        ]}}
        report = triage.build_report([node(commits={"nodes": [{"commit": {
            "committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": gated}}]})], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertEqual(row["failing_checks"], [])
        self.assertEqual(row["hosted_ci"]["state"], "deploy_authorization")
        self.assertIn("deploy authorization: Vercel", triage.render(report))
        action = {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "StatusContext", "context": "Vercel", "state": "ACTION_REQUIRED",
             "description": "Authorization required to deploy"},
        ]}}
        report = triage.build_report([node(commits={"nodes": [{"commit": {
            "committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": action}}]})], NOW, 30)
        self.assertEqual(report["pull_requests"][0]["deploy_authorization_checks"], ["Vercel"])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "deploy_authorization")
        failed = {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "StatusContext", "context": "Vercel", "state": "FAILURE"},
        ]}}
        self.assertEqual(bucket(commits={"nodes": [{"commit": {
            "committedDate": "2026-11-20T00:00:00Z", "statusCheckRollup": failed}}]}), "checks_failing")


class NoiseSignalTests(unittest.TestCase):
    def signals(self, **overrides):
        return triage.classify(triage.normalize(node(**overrides)), now=NOW, stale_days=30)["noise"]

    def test_author_review_does_not_inflate_conversation_noise(self):
        comments = {"nodes": [{"author": {"login": "me", "__typename": "User"}, "createdAt": t}
                              for t in ("2026-11-02T00:00:00Z", "2026-11-03T00:00:00Z")]}
        reviews = {"nodes": [{"submittedAt": "2026-11-04T00:00:00Z", "author": {"login": "me", "__typename": "User"}}]}
        self.assertEqual(self.signals(comments=comments, allReviews=reviews), ["2 comments with no reply"])

    def test_repeated_base_merges_are_flagged(self):
        recent = {"nodes": [{"commit": {"messageHeadline": "Merge branch 'main' into fix"}}] * 3 + [{"commit": {"messageHeadline": "fix"}}]}
        self.assertEqual(self.signals(baseRefName="main", recent=recent), ["3 merges from main"])

    def test_unanswered_author_comments_are_flagged_and_bots_ignored(self):
        comments = {"nodes": [
            {"author": {"login": "maint", "__typename": "User"}, "createdAt": "2026-11-01T00:00:00Z"},
            {"author": {"login": "me", "__typename": "User"}, "createdAt": "2026-11-02T00:00:00Z"},
            {"author": {"login": "vercel", "__typename": "Bot"}, "createdAt": "2026-11-02T01:00:00Z"},
            {"author": {"login": "me", "__typename": "User"}, "createdAt": "2026-11-09T00:00:00Z"},
        ]}
        self.assertEqual(self.signals(comments=comments), ["2 comments with no reply"])

    def test_a_maintainer_review_after_the_comments_counts_as_a_reply(self):
        comments = {"nodes": [{"author": {"login": "me", "__typename": "User"}, "createdAt": t} for t in ("2026-11-02T00:00:00Z", "2026-11-03T00:00:00Z")]}
        reviews = {"nodes": [{"state": "APPROVED", "submittedAt": "2026-11-04T00:00:00Z", "author": {"login": "maint"}}]}
        self.assertEqual(self.signals(comments=comments, latestOpinionatedReviews=reviews), [])

    def test_a_comment_only_review_counts_as_a_reply(self):
        comments = {"nodes": [{"author": {"login": "me", "__typename": "User"}, "createdAt": t} for t in ("2026-11-02T00:00:00Z", "2026-11-03T00:00:00Z")]}
        all_reviews = {"nodes": [{"submittedAt": "2026-11-04T00:00:00Z", "author": {"login": "maint", "__typename": "User"}}]}
        self.assertEqual(self.signals(comments=comments, allReviews=all_reviews), [])

    def test_a_bot_review_is_not_a_reply(self):
        comments = {"nodes": [{"author": {"login": "me", "__typename": "User"}, "createdAt": t} for t in ("2026-11-02T00:00:00Z", "2026-11-03T00:00:00Z")]}
        bot = {"nodes": [{"state": "APPROVED", "submittedAt": "2026-11-04T00:00:00Z", "author": {"login": "reviewbot", "__typename": "Bot"}}]}
        self.assertEqual(self.signals(comments=comments, latestOpinionatedReviews=bot, allReviews=bot), ["2 comments with no reply"])

    def test_quiet_pr_has_no_noise(self):
        self.assertEqual(self.signals(), [])

    def test_report_shows_noise_next_to_the_pr(self):
        recent = {"nodes": [{"commit": {"messageHeadline": "Merge branch 'main' into fix"}}] * 2}
        out = triage.render(triage.build_report([node(baseRefName="main", recent=recent)], NOW, 30))
        self.assertIn("[noise: 2 merges from main]", out)


class CollectionTests(unittest.TestCase):
    def page(self, nodes, has_next, cursor, total=1):
        return {"data": {"search": {"issueCount": total, "pageInfo": {"hasNextPage": has_next, "endCursor": cursor}, "nodes": nodes}}}

    def test_search_stops_on_missing_or_cyclic_cursor(self):
        for cursors in [(None,), ("a", "b", "a")]:
            pages = [self.page([], True, c)["data"]["search"] for c in cursors]
            with self.subTest(cursors=cursors), patch.object(triage, "graphql", side_effect=pages):
                with self.assertRaisesRegex(triage.TriageError, "cursor"):
                    triage.fetch_open_prs("me", include_own=False)

    def test_inconsistent_search_does_not_write_a_report(self):
        cases = [
            ([self.page([node()], False, None, 2)], "1 of 2"),
            ([self.page([], False, None, None)], "valid PR count"),
            ([self.page([node(number=0)], False, None, 1)], "invalid identifier"),
            ([self.page([node(repository={"nameWithOwner": ""})], False, None, 1)], "invalid identifier"),
            ([self.page([{"number": 7, "url": "https://github.com/owner/repo/pull/7"}], False, None, 1)],
             "invalid identifier"),
            ([{"issueCount": 1, "pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": None}],
             "invalid PR page"),
        ]
        for pages, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "triage.json"
                responses = [page["data"]["search"] if "data" in page else page for page in pages]
                stderr = io.StringIO()
                with patch.object(triage, "graphql", side_effect=responses), \
                        contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                    code = triage.main(["--author", "me", "--output", str(output)])
                self.assertEqual(code, 1)
                self.assertIn(message, stderr.getvalue())
                self.assertFalse(output.exists())

    def test_cross_page_duplicate_prs_are_deduplicated(self):
        first = node(number=1, url="https://github.com/owner/repo/pull/1")
        repeated = node(number=2, url="https://github.com/owner/repo/pull/2")
        shifted = node(number=2, url="https://github.com/owner/repo/pull/2",
                       repository={"nameWithOwner": "Owner/Repo"})
        last = node(number=3, url="https://github.com/owner/repo/pull/3")
        pages = [
            self.page([first, repeated], True, "c1", 3)["data"]["search"],
            self.page([shifted, last], False, None, 3)["data"]["search"],
        ]
        with patch.object(triage, "graphql", side_effect=pages):
            nodes = triage.fetch_open_prs("me", include_own=True)
        self.assertEqual([n["number"] for n in nodes], [1, 2, 3])
        self.assertEqual(nodes[1]["repository"]["nameWithOwner"], "owner/repo")

        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "triage.json"
            with patch.object(triage, "graphql", side_effect=list(pages)), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = triage.main(["--author", "me", "--include-own", "--now", NOW, "--output", str(output)])
            self.assertEqual(code, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([row["number"] for row in report["pull_requests"]], [1, 2, 3])

    def test_search_count_drift_does_not_abort_pagination(self):
        pages = [
            self.page([node(number=1)], True, "c1", 2)["data"]["search"],
            self.page([node(number=2)], False, None, 3)["data"]["search"],
        ]
        with patch.object(triage, "graphql", side_effect=pages):
            nodes = triage.fetch_open_prs("me", include_own=True)
        self.assertEqual([n["number"] for n in nodes], [1, 2])
        self.assertTrue(triage.fetch_open_prs.last_meta["search_count_drift"])

    def test_triage_rows_include_state_base_and_optional_links(self):
        report = triage.build_report([node(
            state="OPEN",
            baseRefOid="b" * 40,
            headRefOid="a" * 40,
            files={"nodes": [{"path": "src/app.py"}], "pageInfo": {"hasNextPage": False}},
            closingIssuesReferences={"nodes": [{"number": 44}]},
        )], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["state"], "open")
        self.assertEqual(row["base_sha"], "b" * 40)
        self.assertEqual(row["files"], ["src/app.py"])
        self.assertEqual(row["linked_issue"], 44)
        self.assertEqual(row["current_base_sha"], "b" * 40)

    def test_search_count_drift_is_visible_in_the_rendered_report(self):
        report = triage.build_report([node()], NOW, 30)
        report["search_count_drift"] = True
        self.assertIn("possibly incomplete", triage.render(report))

    def test_empty_inventory_is_valid(self):
        page = self.page([], False, None, 0)["data"]["search"]
        with patch.object(triage, "graphql", return_value=page):
            self.assertEqual(triage.fetch_open_prs("me", False), [])

    def test_same_number_in_two_repositories_is_distinct(self):
        other = node(repository={"nameWithOwner": "owner/other"})
        page = self.page([node(), other], False, None, 2)["data"]["search"]
        with patch.object(triage, "graphql", return_value=page):
            self.assertEqual(triage.fetch_open_prs("me", False), [node(), other])

    def test_paginates_with_read_only_graphql(self):
        pages = [self.page([node(number=1)], True, "c1", 2),
                 self.page([node(number=2), None, {}], False, None, 2)]
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, json.dumps(pages[len(calls) - 1]), "")

        with patch.object(triage.subprocess, "run", side_effect=fake_run):
            nodes = triage.fetch_open_prs("me", include_own=False)
        self.assertEqual([n["number"] for n in nodes], [1, 2])
        self.assertEqual(calls[0][:4], ["gh", "api", "graphql", "--hostname"])
        joined = " ".join(calls[0])
        self.assertIn("issueCount", joined)
        self.assertIn("is:pr is:open author:me -user:me", joined)
        self.assertNotIn("mutation", joined)
        self.assertIn("after=c1", " ".join(calls[1]))

    def test_output_is_decoded_as_utf8(self):
        page = self.page([node(title="fix: emoji \U0001F60D")], False, None)
        with patch.object(triage.subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 0, json.dumps(page), "")) as run:
            nodes = triage.fetch_open_prs("me", include_own=False)
        self.assertEqual(run.call_args.kwargs.get("encoding"), "utf-8")
        self.assertEqual(nodes[0]["title"], "fix: emoji \U0001F60D")

    def test_gh_failure_is_reported(self):
        failed = subprocess.CompletedProcess(["gh"], 1, "", "HTTP 401: Bad credentials")
        with patch.object(triage.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(triage.TriageError, "Bad credentials"):
                triage.fetch_open_prs("me", include_own=False)

    def test_graphql_errors_are_reported(self):
        body = json.dumps({"errors": [{"message": "rate limited"}]})
        with patch.object(triage.subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 0, body, "")):
            with self.assertRaisesRegex(triage.TriageError, "rate limited"):
                triage.fetch_open_prs("me", include_own=False)


class HostedCiTests(unittest.TestCase):
    sha = "a" * 40

    def report(self, runs=(), error=None):
        pr = node(headRefOid=self.sha, isCrossRepository=True, commits={"nodes": []})
        with patch.object(triage, "pages", return_value=runs, side_effect=error) as pages:
            report = triage.build_report([pr], NOW, 30)
        pages.assert_called_once_with(f"repos/owner/repo/actions/runs?head_sha={self.sha}", "workflow_runs")
        return report

    def run_record(self, **changes):
        return {"head_sha": self.sha, "event": "pull_request", "workflow_id": 3,
                "id": 4, "conclusion": "action_required", **changes}

    def test_fork_workflow_waiting_for_approval(self):
        report = self.report([self.run_record()])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "approval_required")
        self.assertIn("CI: maintainer approval required", triage.render(report))

    def test_no_run_is_distinct_from_missing_access(self):
        empty = self.report()
        unknown = self.report(error=triage.CollectionError("HTTP 403"))
        self.assertIn("CI: no hosted run found", triage.render(empty))
        self.assertIn("CI: exact-head workflow status unavailable", triage.render(unknown))

    def test_other_head_or_pull_request_does_not_supply_a_receipt(self):
        report = self.report([self.run_record(head_sha="b" * 40),
                              self.run_record(pull_requests=[{"number": 8}])])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "no_run")

    def test_older_approval_gate_does_not_override_newer_success(self):
        report = self.report([self.run_record(id=7, conclusion="success"), self.run_record()])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "runs_found")

    def test_shared_head_uses_one_lookup_but_keeps_pr_receipts_separate(self):
        from itertools import permutations

        prs = [node(number=n, headRefOid=self.sha, isCrossRepository=True, commits={"nodes": []})
               for n in (7, 8, 9)]
        runs = [
            self.run_record(id=4, pull_requests=[{"number": 7}]),
            self.run_record(id=7, conclusion="success", pull_requests=[{"number": 7}]),
            self.run_record(id=9, pull_requests=[{"number": 8}]),
        ]
        for order in permutations(runs):
            with patch.object(triage, "pages", return_value=order) as pages:
                report = triage.build_report(prs, NOW, 30)
            self.assertEqual([row["hosted_ci"]["state"] for row in report["pull_requests"]],
                             ["runs_found", "approval_required", "no_run"])
            pages.assert_called_once()

    def test_non_pr_run_does_not_report_maintainer_approval(self):
        report = self.report([self.run_record(event="push")])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "runs_found")

    def test_expired_approval_is_a_zero_job_failure_about_thirty_days_later(self):
        run = self.run_record(conclusion="failure", created_at="2026-10-28T00:00:00Z")
        with patch.object(triage, "job_count", return_value=0):
            report = self.report([run])
        row = report["pull_requests"][0]
        self.assertEqual(row["hosted_ci"]["state"], "approval_expired")
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertIn("CI: fork approval expired", triage.render(report))

    def test_recent_zero_job_failure_is_not_called_an_expired_approval(self):
        run = self.run_record(conclusion="failure", created_at="2026-11-20T00:00:00Z")
        with patch.object(triage, "job_count", return_value=0):
            report = self.report([run])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "zero_job_failure")
        self.assertIn("CI: failed run with 0 jobs", triage.render(report))

    def test_startup_failure_run_is_classified_from_the_exact_head(self):
        report = self.report([self.run_record(conclusion="startup_failure")])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "startup_failure")
        self.assertIn("CI: workflow startup failure", triage.render(report))

    def test_failed_run_with_jobs_is_not_an_expired_approval(self):
        run = self.run_record(conclusion="failure", created_at="2026-10-28T00:00:00Z")
        with patch.object(triage, "job_count", return_value=2):
            report = self.report([run])
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "runs_found")

    def test_old_zero_job_failure_on_a_same_repo_pr_is_not_an_expired_fork_approval(self):
        pr = node(headRefOid=self.sha, isCrossRepository=False, commits={"nodes": []})
        run = self.run_record(conclusion="failure", created_at="2026-10-28T00:00:00Z")
        with patch.object(triage, "pages", return_value=[run]), patch.object(triage, "job_count", return_value=0):
            report = triage.build_report([pr], NOW, 30)
        self.assertEqual(report["pull_requests"][0]["hosted_ci"]["state"], "zero_job_failure")

    def test_jobs_lookup_failure_is_reported_as_unavailable(self):
        run = self.run_record(conclusion="failure", created_at="2026-10-28T00:00:00Z")
        with patch.object(triage, "job_count", side_effect=triage.CollectionError("HTTP 403")):
            report = self.report([run])
        row = report["pull_requests"][0]
        self.assertEqual(row["hosted_ci"]["state"], "unknown")
        self.assertIn("CI: exact-head workflow status unavailable", triage.render(report))


class CliTests(unittest.TestCase):
    def run_cli(self, argv, nodes):
        stdout = io.StringIO()
        with patch.object(triage, "fetch_open_prs", return_value=nodes), contextlib.redirect_stdout(stdout):
            code = triage.main(argv)
        return code, stdout.getvalue()

    def test_prints_report_grouped_by_next_owner(self):
        code, out = self.run_cli(["--author", "me", "--now", NOW], [node(), node(number=8, reviewDecision="APPROVED")])
        self.assertEqual(code, 0)
        self.assertIn("Approved, verify remaining merge requirements (1)", out)
        self.assertIn("Waiting for a first review (1)", out)
        self.assertLess(out.index("Approved"), out.index("Waiting for a first review"))

    def test_writes_private_json_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "triage.json"
            code, _ = self.run_cli(["--author", "me", "--now", NOW, "--output", str(path)], [node()])
            self.assertEqual(code, 0)
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(report["counts"]["awaiting_review"], 1)
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(SystemExit):
                self.run_cli(["--author", "me", "--output", str(path)], [node()])

    def test_missing_output_folder_is_explained(self):
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            triage.main(["--author", "me", "--output", "/no/such/folder/t.json"])
        self.assertIn("does not exist", err.getvalue())

    def test_missing_gh_is_explained(self):
        with patch.object(triage.subprocess, "run", side_effect=FileNotFoundError("gh")):
            with self.assertRaisesRegex(triage.TriageError, "cli.github.com"):
                triage.fetch_open_prs("me", include_own=False)

    def test_rejects_an_invalid_login(self):
        for login in ("bad login; rm -rf", "trailing-", "-leading"):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                triage.main(["--author", login])


if __name__ == "__main__":
    unittest.main()
