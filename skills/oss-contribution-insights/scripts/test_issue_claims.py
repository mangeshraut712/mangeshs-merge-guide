"""Offline tests for issue_claims; synthetic GitHub responses, no network calls."""
import contextlib
import importlib.util
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
spec = importlib.util.spec_from_file_location("claims", Path(__file__).with_name("issue_claims.py"))
claims = importlib.util.module_from_spec(spec)
spec.loader.exec_module(claims)


def user(login, kind="User"):
    return {"login": login, "type": kind}


def comment(login, when, body, association="NONE", kind="User"):
    return {"user": user(login, kind), "created_at": when, "body": body, "author_association": association}


ISSUE = {"state": "open", "assignees": [], "user": user("reporter"), "labels": [{"name": "bug"}], "milestone": None}


class AssessTests(unittest.TestCase):
    def test_existing_fix_branch_is_reported_as_a_candidate_patch(self):
        text = "Fix on a branch (PRs are limited): https://github.com/helper/sdk/compare/main...helper:fix/words"
        result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["kind"], "candidate_patch")
        rendered = claims.render("o/r", 1, result)
        self.assertIn("candidate patch", rendered)
        self.assertIn("https://github.com/helper/sdk/compare/", rendered)
        self.assertNotIn("offered to work", rendered)

    def test_prepared_fix_with_labeled_shorthand_branch_is_a_candidate_patch(self):
        text = "I have prepared a fix. Branch and tests are ready at `helper/widget:fix/scroll-region`."
        result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["kind"], "candidate_patch")
        self.assertEqual(result["offers"][0]["url"], "https://github.com/helper/widget/tree/fix/scroll-region")

    def test_shorthand_preserves_complete_refs_with_url_special_characters(self):
        for ref, encoded in [("fix/c++", "fix/c%2B%2B"), ("fix/(c++)", "fix/%28c%2B%2B%29"),
                             ("fix/type#2", "fix/type%232")]:
            with self.subTest(ref=ref):
                text = f"I have prepared a fix. Branch: `helper/widget:{ref}`."
                result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
                self.assertEqual(result["offers"][0]["url"], f"https://github.com/helper/widget/tree/{encoded}")

    def test_prepared_patch_with_tree_and_compare_urls_is_a_candidate_patch(self):
        text = "I've put together a fix. Branch: `https://github.com/helper/widget/tree/fix/scroll` Compare: https://github.com/upstream/widget/compare/main...helper:widget:fix/scroll"
        result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["kind"], "candidate_patch")
        self.assertEqual(result["offers"][0]["url"], "https://github.com/helper/widget/tree/fix/scroll")

    def test_prepared_patch_description_preserves_source_and_unknown_date(self):
        issue = dict(ISSUE, body="I have prepared a fix. Branch: `helper/widget:fix/name`.")
        result = claims.assess(issue, [], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["source"], "issue_body")
        self.assertIsNone(result["offers"][0]["at"])
        self.assertIn("issue description", claims.render("o/r", 1, result))

    def test_prepared_patch_references_still_ignore_own_and_bot_work(self):
        texts = ["I have prepared a fix. Branch: `helper/widget:fix/name`.",
                 "I've put together a fix. Branch: https://github.com/helper/widget/tree/fix/name"]
        for text in texts:
            for login, kind in [("ME", "User"), ("bot", "Bot")]:
                with self.subTest(text=text, login=login):
                    issue = dict(ISSUE, user=user(login, kind), body=text)
                    result = claims.assess(issue, [], [], me="me")
                    self.assertEqual(result["verdict"], "clear")
                    result = claims.assess(ISSUE, [comment(login, "2026-12-07T00:00:00Z", text, kind=kind)], [], me="me")
                    self.assertEqual(result["verdict"], "clear")

    def test_diagnostic_or_unlabeled_references_are_not_prepared_patches(self):
        for text in ["I have prepared diagnostic logs. Branch: `helper/widget:repro`.",
                     "Branch and tests are ready at `helper/widget:repro`.",
                     "I have prepared a fix. See src/file.py:123.",
                     "A fix on a branch would help: `helper/widget:repro`."]:
            with self.subTest(text=text):
                result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
                self.assertEqual(result["verdict"], "clear")

    def test_patch_in_description_has_no_inferred_offer_date(self):
        issue = dict(ISSUE, body="Patch is in my branch: https://github.com/helper/sdk/tree/fix/words")
        result = claims.assess(issue, [], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        rendered = claims.render("o/r", 1, result)
        self.assertIn("issue description", rendered)
        self.assertIn("candidate patch", rendered)
        self.assertNotIn(" on None", rendered)

    def test_unrelated_branch_links_are_not_candidate_patches(self):
        for text in ["Reproducer: https://github.com/helper/sdk/tree/repro",
                     "Fix on a branch would be helpful.",
                     "Fix on a branch: https://example.com/helper/sdk/tree/fix",
                     "Fix on a branch: https://github.com/helper/sdk"]:
            with self.subTest(text=text):
                result = claims.assess(ISSUE, [comment("helper", "2026-12-07T00:00:00Z", text)], [], me="me")
                self.assertEqual(result["verdict"], "clear")

    def test_own_and_bot_candidate_patches_are_ignored(self):
        text = "Fix on a branch: https://github.com/helper/sdk/compare/main...fix"
        for login, kind in [("ME", "User"), ("automation", "Bot")]:
            with self.subTest(login=login):
                result = claims.assess(ISSUE, [comment(login, "2026-12-07T00:00:00Z", text, kind=kind)], [], me="me")
                self.assertEqual(result["verdict"], "clear")
                result = claims.assess(dict(ISSUE, user=user(login, kind), body=text), [], [], me="me")
                self.assertEqual(result["verdict"], "clear")

    def test_later_maintainer_comment_does_not_clear_a_candidate_patch(self):
        comments = [comment("helper", "2026-12-06T00:00:00Z", "Fix on a branch: https://github.com/helper/sdk/tree/fix"),
                    comment("maint", "2026-12-07T00:00:00Z", "Thanks, checking", association="MEMBER")]
        result = claims.assess(ISSUE, comments, [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertTrue(result["offers"][0]["maintainer_replied"])

    def test_issue_description_offer_is_not_a_clear_issue(self):
        issue = dict(ISSUE, body="I'd like to work on this.")
        result = claims.assess(issue, [], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["login"], "reporter")
        self.assertIn("issue description", claims.render("o/r", 1, result))

    def test_offer_to_send_an_existing_change_as_a_pull_request(self):
        text = "I can send the parser change as a pull request if helpful."
        result = claims.assess(ISSUE, [comment("helper", "2026-11-28T02:48:01Z", text)], [], me="me")
        self.assertEqual(result["verdict"], "ask_first")

    def test_description_offer_does_not_assert_when_a_maintainer_replied(self):
        issue = dict(ISSUE, body="Happy to send a fix.")
        comments = [comment("maint", "2026-11-28T02:48:01Z", "Please provide a reproducer.", association="MEMBER")]
        rendered = claims.render("o/r", 1, claims.assess(issue, comments, [], me="me"))
        self.assertIn("issue description", rendered)
        self.assertIn("maintainer comments are present", rendered)
        self.assertNotIn("commented later", rendered)

    def test_own_and_bot_descriptions_and_diagnostic_offers_are_not_claims(self):
        for account, text in [(user("ME"), "I'd like to work on this."),
                              (user("bot", "Bot"), "Happy to send a fix."),
                              (user("reporter"), "I can send diagnostic logs if useful.")]:
            with self.subTest(account=account, text=text):
                result = claims.assess(dict(ISSUE, user=account, body=text), [], [], me="me")
                self.assertEqual(result["verdict"], "clear")

    def test_unanswered_offer_to_work_is_a_soft_claim(self):
        comments = [comment("helper", "2026-11-28T02:48:01Z", "Could I open a PR with a regression test for this?")]
        result = claims.assess(ISSUE, comments, [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertEqual(result["offers"][0]["login"], "helper")
        self.assertFalse(result["offers"][0]["maintainer_replied"])

    def test_offer_answered_by_a_maintainer_is_still_reported_with_the_reply(self):
        comments = [comment("helper", "2026-11-01T00:00:00Z", "I'd like to work on this."),
                    comment("maint", "2026-11-02T00:00:00Z", "Go ahead!", association="MEMBER")]
        result = claims.assess(ISSUE, comments, [], me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertTrue(result["offers"][0]["maintainer_replied"])

    def test_assignee_or_open_linked_pr_means_taken(self):
        self.assertEqual(claims.assess(dict(ISSUE, assignees=[user("other")]), [], [], me="me")["verdict"], "taken")
        linked = [{"number": 9, "user": "other", "state": "open", "repository": "o/r", "fixes": True}]
        self.assertEqual(claims.assess(ISSUE, [], linked, me="me")["verdict"], "taken")

    def test_own_assignment_comments_and_prs_and_bots_are_ignored(self):
        comments = [comment("me", "2026-11-01T00:00:00Z", "I'm working on this."),
                    comment("dependabot[bot]", "2026-11-01T00:00:00Z", "I will open a PR", kind="Bot"),
                    comment("someone", "2026-11-01T00:00:00Z", "Same problem here, any workaround?")]
        linked = [{"number": 9, "user": "me", "state": "open", "repository": "o/r"},
                  {"number": 8, "user": "other", "state": "closed", "repository": "o/r"}]
        result = claims.assess(dict(ISSUE, assignees=[user("me")]), comments, linked, me="me")
        self.assertEqual(result["verdict"], "clear")

    def test_login_case_does_not_matter(self):
        result = claims.assess(dict(ISSUE, assignees=[user("Me")]), [comment("ME", "2026-11-01T00:00:00Z", "I'm working on this.")],
                               [{"number": 9, "user": "mE", "state": "open", "repository": "o/r", "fixes": True}], me="me")
        self.assertEqual(result["verdict"], "clear")

    def test_a_pr_that_only_mentions_the_issue_is_not_a_claim(self):
        mention = [{"number": 9, "user": "other", "state": "open", "repository": "o/r", "fixes": False}]
        result = claims.assess(ISSUE, [], mention, me="me")
        self.assertEqual(result["verdict"], "ask_first")
        self.assertIn("mentions it", claims.render("o/r", 1, result))

    def test_sidebar_linked_pr_is_flagged(self):
        timeline = [{"event": "connected"}]
        result = claims.assess(ISSUE, [], claims.linked_prs(timeline), me="me", sidebar_links=claims.sidebar_links(timeline))
        self.assertEqual(result["verdict"], "ask_first")
        self.assertIn("Development", claims.render("o/r", 1, result))
        self.assertEqual(claims.sidebar_links([{"event": "connected"}, {"event": "disconnected"}]), 0)

    def test_deleted_author_renders_as_unknown(self):
        result = claims.assess(ISSUE, [], [{"number": 9, "user": None, "state": "open", "repository": "o/r", "fixes": True}], me="me")
        self.assertIn("by an unknown account", claims.render("o/r", 1, result))

    def test_closed_issue_or_triage_label_is_reported(self):
        self.assertEqual(claims.assess(dict(ISSUE, state="closed"), [], [], me="me")["verdict"], "closed")
        result = claims.assess(dict(ISSUE, labels=[{"name": "needs-triage"}]), [], [], me="me")
        self.assertIn("needs-triage", result["notes"][0])

    def test_offers_typed_with_a_curly_apostrophe_are_still_claims(self):
        for text in ("I\u2019ll take this", "I\u2019d like to work on this", "I\u2019m working on it"):
            result = claims.assess(ISSUE, [comment("helper", "2026-11-28T02:48:01Z", text)], [], me="me")
            self.assertEqual(result["verdict"], "ask_first", text)

    def test_a_pr_mentioning_the_issue_in_body_and_comment_is_listed_once(self):
        event = {"event": "cross-referenced", "source": {"issue": {"number": 9, "state": "open", "user": user("other"),
                 "pull_request": {}, "repository": {"full_name": "o/r"}, "body": "Fixes #656."}}}
        self.assertEqual(len(claims.linked_prs([event, dict(event)], 656, "o/r")), 1)

    def test_linked_prs_come_from_cross_reference_events(self):
        timeline = [{"event": "cross-referenced", "source": {"issue": {"number": 9, "state": "open", "user": user("other"),
                     "pull_request": {}, "repository": {"full_name": "o/r"}, "body": "Fixes #656."}}},
                    {"event": "cross-referenced", "source": {"issue": {"number": 3, "state": "open", "user": user("x")}}},
                    {"event": "labeled"}]
        self.assertEqual(claims.linked_prs(timeline, 656, "o/r"), [{"number": 9, "user": "other", "state": "open", "repository": "o/r", "fixes": True}])
        self.assertFalse(claims.linked_prs(timeline, 7, "o/r")[0]["fixes"])

    def test_closing_reference_must_point_at_this_repository(self):
        def event(body, repo="o/r"):
            return {"event": "cross-referenced", "source": {"issue": {"number": 9, "state": "open", "user": user("other"),
                    "pull_request": {}, "repository": {"full_name": repo}, "body": body}}}
        cases = [("Fixes elsewhere/repo#656. Related to o/r#656.", "o/r", False),
                 ("Fixes O/R#656", "o/r", True),
                 ("Fixes #656", "fork/other", False),
                 ("Closes #656", "o/r", True)]
        for body, repo, expected in cases:
            self.assertEqual(claims.linked_prs([event(body, repo)], 656, "o/r")[0]["fixes"], expected, body)


class CliTests(unittest.TestCase):
    def run_cli(self, argv, issue, comments, timeline):
        def fake(endpoint, paginated=False):
            if "/comments" in endpoint:
                return [comments]
            if "/timeline" in endpoint:
                return [timeline]
            return issue
        out = io.StringIO()
        with patch.object(claims, "api", side_effect=fake), contextlib.redirect_stdout(out):
            code = claims.main(argv)
        return code, out.getvalue()

    def test_reports_offer_and_exits_1(self):
        comments = [comment("helper", "2026-11-28T02:48:01Z", "Can I take this one?")]
        code, out = self.run_cli(["o/r", "656", "--me", "me"], ISSUE, comments, [])
        self.assertEqual(code, 1)
        self.assertIn("helper offered to work on it", out)
        self.assertIn("no maintainer comment since", out)

    def test_candidate_patch_exits_1(self):
        comments = [comment("helper", "2026-12-07T00:00:00Z", "Fix on a branch: https://github.com/helper/sdk/compare/main...fix")]
        code, out = self.run_cli(["o/r", "656", "--me", "me"], ISSUE, comments, [])
        self.assertEqual(code, 1)
        self.assertIn("candidate patch", out)

    def test_clear_issue_exits_0(self):
        code, out = self.run_cli(["o/r", "656", "--me", "me"], ISSUE, [], [])
        self.assertEqual(code, 0)
        self.assertIn("recognized offer", out)
        self.assertIn("Read the issue and discussion", out)

    def test_description_offer_exits_1_without_a_fabricated_date(self):
        issue = dict(ISSUE, body="I can send the parser change as a pull request if helpful.")
        code, out = self.run_cli(["o/r", "656", "--me", "me"], issue, [], [])
        self.assertEqual(code, 1)
        self.assertIn("reporter offered to work on it in the issue description", out)
        self.assertNotIn(" on None", out)

    def test_rejects_bad_arguments(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            claims.main(["not-a-repo", "1", "--me", "me"])


if __name__ == "__main__":
    unittest.main()
