import unittest

from pr_brief import summarize


class Brief(unittest.TestCase):
    def setUp(self):
        def page(nodes):
            return {"nodes": nodes, "pageInfo": {"hasNextPage": False}}

        self.check = {"name": "pytest", "status": "COMPLETED", "conclusion": "SUCCESS"}
        self.commit = {
            "oid": "a" * 40,
            "statusCheckRollup": {"contexts": page([self.check])},
        }
        self.pr = {
            "baseRefName": "main",
            "baseRef": {"target": {"oid": "b" * 40}, "branchProtectionRule": None},
            "headRefOid": "a" * 40,
            "state": "OPEN",
            "isDraft": False,
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "reviewDecision": None,
            "reviews": page([]),
            "comments": page([]),
            "reviewThreads": page([]),
            "commits": {"nodes": [{"commit": self.commit}]},
        }
        self.repo = {"viewerPermission": "WRITE", "pullRequest": self.pr}

    def test_missing_ci(self):
        self.commit["statusCheckRollup"] = None
        with self.assertRaises(ValueError):
            summarize(self.repo, [])

    def test_stale_and_paged(self):
        self.commit["oid"] = "old"
        with self.assertRaises(ValueError):
            summarize(self.repo, [])
        self.commit["oid"] = "a" * 40
        self.pr["reviewThreads"]["pageInfo"]["hasNextPage"] = True
        with self.assertRaises(ValueError):
            summarize(self.repo, [])

    def test_show_unresolved_and_non_success(self):
        self.pr["reviewThreads"]["nodes"] = [
            {"isResolved": False, "isOutdated": True, "id": "thread"}
        ]
        self.check.update(conclusion="NEUTRAL")
        v = summarize(self.repo, [{"type": "pull_request"}])
        self.assertEqual(v["threads"], [["thread", True]])
        self.assertEqual(v["checks"], [["pytest", "NEUTRAL"]])
        self.assertEqual(v["rules"], ["pull_request"])
        self.assertIsNone(v["classic"])
        self.assertNotIn("ready", v)

    def test_status_context_and_pending(self):
        self.check.update(status="IN_PROGRESS", conclusion=None)
        self.commit["statusCheckRollup"]["contexts"]["nodes"].append(
            {"context": "external", "state": "FAILURE"}
        )
        self.assertEqual(
            summarize(self.repo, [])["checks"],
            [["pytest", "IN_PROGRESS"], ["external", "FAILURE"]],
        )


class Workflow(unittest.TestCase):
    def setUp(self):
        self.h = "a" * 40
        self.m = "b" * 40
        self.pr = {
            "merged": True,
            "merge_commit_sha": self.m,
            "head": {"sha": self.h},
            "base": {"ref": "main"},
        }
        self.data = {
            "pulls/7": self.pr,
            "issues/2": {"state": "closed"},
            "branches/main": {"commit": {"sha": self.m}},
            "git/commits/" + self.h: {"tree": {"sha": "tree"}},
            "git/commits/" + self.m: {"tree": {"sha": "tree"}},
        }

    def test_delayed_merge_and_closure_have_one_retry_each(self):
        from pr_brief import verify

        pending = {
            "pulls/7": dict(self.pr, merged=False),
            "issues/2": {"state": "open"},
        }
        sleeps = []

        def get(path):
            return pending.pop(path) if path in pending else self.data[path]

        self.assertEqual(
            verify(7, 2, "main", self.h, get, retry=sleeps.append)["closed"], 2
        )
        self.assertEqual(sleeps, [3, 3])

    def test_verification_does_not_retry_different_head(self):
        from pr_brief import verify

        self.pr.update(merged=False, head={"sha": "other"})
        sleeps = []
        with self.assertRaises(ValueError):
            verify(7, 2, "main", self.h, self.data.__getitem__, retry=sleeps.append)
        self.assertEqual(sleeps, [])

    def verify(self):
        from pr_brief import verify

        return verify(7, 2, "main", self.h, self.data.__getitem__)

    def test_merge_tree(self):
        self.assertEqual(self.verify()["merge"], self.m)
        self.data["git/commits/" + self.h]["tree"]["sha"] = "other"
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_head_base_or_issue(self):
        for path, key, bad in [
            ("issues/2", "state", "open"),
            ("pulls/7", "merged", False),
            ("pulls/7", "head", {"sha": "other"}),
            ("pulls/7", "base", {"ref": "dev"}),
        ]:
            old = self.data[path][key]
            self.data[path][key] = bad
            with self.assertRaises(ValueError):
                self.verify()
            self.data[path][key] = old

    def test_branch_advanced(self):
        self.data["branches/main"]["commit"]["sha"] = "c" * 40
        key = "compare/" + self.m + "..." + "c" * 40
        self.data[key] = {"status": "diverged"}
        with self.assertRaises(ValueError):
            self.verify()
        self.data[key]["status"] = "ahead"
        self.assertEqual(self.verify()["merge"], self.m)

    def test_watch(self):
        from pr_brief import watch

        pending = {
            "head": self.h,
            "base": ["main", self.m],
            "state": "OPEN",
            "checks": [["ci", "QUEUED"]],
            "threads": [],
            "decision": None,
            "reviews": [],
            "comments": [],
        }
        done = dict(pending, checks=[["ci", "SUCCESS"]])
        waits = []
        steps = iter([pending, done])
        self.assertEqual(watch(lambda steps=steps: next(steps), 2, waits.append), done)
        self.assertEqual(len(waits), 1)
        for change in (
            {"head": "new"},
            {"base": ["main", "new"]},
            {"threads": [1]},
            {"checks": [["ci", "FAILURE"]]},
            {"comments": [1]},
        ):
            changed = dict(pending, **change)
            steps = iter([pending, changed])
            self.assertEqual(
                watch(lambda steps=steps: next(steps), 3, waits.append), changed
            )
        waits = []
        self.assertEqual(watch(lambda: pending, 2, waits.append), pending)
        self.assertEqual(len(waits), 2)


class LiteTests(unittest.TestCase):
    def test_lite_groups_duplicate_names_without_losing_blockers(self):
        from pr_brief import lite

        rows = [["pytest", "SUCCESS"], ["pytest", "SUCCESS"], ["lint", "FAILURE"]]
        source = {
            "checks": rows,
            "threads": [["t", True]],
            "classic": {
                "lockBranch": False,
                "requireLastPushApproval": True,
                "requiredApprovingReviewCount": 0,
                "requiredStatusChecks": [],
                "future": None,
            },
        }
        compact = lite(source)
        self.assertEqual(compact["checks"]["SUCCESS"], ["pytest", "pytest"])
        self.assertEqual(compact["checks"]["FAILURE"], ["lint"])
        self.assertEqual(compact["classic"]["requiredApprovingReviewCount"], 0)
        self.assertIsNone(compact["classic"]["future"])
        self.assertEqual(compact["classic"]["requireLastPushApproval"], True)
        self.assertEqual(compact["threads"], source["threads"])
        self.assertIn("lockBranch", source["classic"])

    def test_missing_protection_stays_visible(self):
        from pr_brief import lite

        self.assertIsNone(
            lite({"classic": None, "checks": [["test", "PENDING"]]})["classic"]
        )

    def test_rate_limit_no_raw_stderr(self):
        import subprocess

        from pr_brief import failure_reason

        exc = subprocess.CalledProcessError(
            1, ["gh"], stderr=b"secondary rate limit private metadata"
        )
        reason = failure_reason(exc)
        self.assertIn("rate limit", reason.lower())
        self.assertNotIn("private", reason)
        self.assertNotIn(
            "private",
            failure_reason(subprocess.CalledProcessError(1, ["gh"], stderr=b"private")),
        )


class SettleTests(unittest.TestCase):
    def setUp(self):
        import copy

        fixture = Brief()
        fixture.setUp()
        self.base = fixture.repo
        fixture.check.update(status="QUEUED", conclusion=None)
        self.done = copy.deepcopy(self.base)
        self.done["pullRequest"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"][
            "contexts"
        ]["nodes"][0].update(status="COMPLETED", conclusion="SUCCESS")
        self.sleep = []
        self.rules = []

    def run_watch(self, *rows):
        from pr_brief import settle

        it = iter(rows)
        return settle(
            lambda: next(it),
            lambda branch: self.rules.append(branch) or [],
            self.sleep.append,
        )

    def combined(self, *frames):
        from pr_brief import settle

        rows = iter(frames)
        return settle(lambda: next(rows), lambda _: [], self.sleep.append, collect=True)

    def test_bot_update_waits_and_preserves_feedback(self):
        comment = {
            "databaseId": 16,
            "author": {"__typename": "Bot", "login": "report"},
            "body": "abc" * 400,
        }
        self.done["pullRequest"]["comments"]["nodes"].append(comment)
        r = self.combined(self.base, self.done)
        self.assertEqual(r["wait"]["stop"], "completed")
        self.assertEqual(r["comments"], [16])
        self.assertIn("[truncated]", r["feedback"][0][-1])

    def test_human_or_unknown_still_stops(self):
        for typ in ["User", None]:
            self.done["pullRequest"]["comments"]["nodes"] = [
                {"databaseId": 44, "author": {"__typename": typ}, "body": "fix"}
            ]
            self.assertEqual(
                self.combined(self.base, self.done)["wait"]["stop"], "feedback"
            )

    def test_bot_thread_or_change_request_still_stops(self):
        self.base["pullRequest"]["reviews"]["nodes"] = [
            {
                "databaseId": 6,
                "state": "CHANGES_REQUESTED",
                "commit": None,
                "body": "fix",
                "author": {"__typename": "Bot"},
            }
        ]
        self.assertEqual(self.combined(self.base)["wait"]["stop"], "feedback")
        self.base["pullRequest"]["reviews"]["nodes"] = []
        self.base["pullRequest"]["reviewThreads"]["nodes"] = [
            {"id": "A", "isResolved": False, "isOutdated": True}
        ]
        self.assertEqual(self.combined(self.base)["wait"]["stop"], "feedback")

    def test_backoff_and_one_rules_read(self):
        x = self.run_watch(self.base, self.base, self.base, self.done)
        self.assertEqual(x["wait"]["reads"], 4)
        self.assertEqual(x["wait"]["stop"], "completed")
        self.assertEqual(self.sleep, [20, 40, 80])
        self.assertEqual(self.rules, ["main"])
        self.assertEqual(x["checks"], [["pytest", "SUCCESS"]])

    def test_no_wait_on_final(self):
        self.assertEqual(self.run_watch(self.done)["wait"]["reads"], 1)
        self.assertFalse(self.sleep)

    def test_edited_feedback_or_revision_stops(self):
        from copy import deepcopy

        self.base["pullRequest"]["comments"]["nodes"] = [
            {"databaseId": 1, "updatedAt": "before"}
        ]
        for key, value in [
            (
                "comments",
                {
                    "nodes": [{"databaseId": 1, "updatedAt": "after"}],
                    "pageInfo": {"hasNextPage": False},
                },
            ),
            ("baseRefName", "v2"),
            ("isDraft", True),
            ("reviewDecision", "CHANGES_REQUESTED"),
            ("mergeable", "CONFLICTING"),
        ]:
            other = deepcopy(self.base)
            other["pullRequest"][key] = value
            self.assertNotEqual(
                self.run_watch(self.base, other)["wait"]["stop"], "completed"
            )

    def test_pending_is_never_ready(self):
        x = self.run_watch(*([self.base] * 16))
        self.assertLessEqual(sum(self.sleep), 1200)
        self.assertLessEqual(x["wait"]["reads"], 10)
        self.assertEqual(x["wait"]["stop"], "timeout")
        self.assertNotIn("ready", x)

    def test_ci_registration_is_bounded(self):
        self.base["pullRequest"]["commits"]["nodes"][0]["commit"][
            "statusCheckRollup"
        ] = None
        self.assertEqual(self.run_watch(self.base, self.done)["wait"]["reads"], 2)
        with self.assertRaisesRegex(ValueError, "No CI"):
            self.run_watch(*([self.base] * 4))

    def test_failures_or_threads_stop_immediately(self):
        self.done["pullRequest"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"][
            "contexts"
        ]["nodes"][0]["conclusion"] = "FAILURE"
        self.assertEqual(self.run_watch(self.done)["wait"]["stop"], "check")
        self.base["pullRequest"]["reviewThreads"]["nodes"] = [
            {"id": "t", "isResolved": False, "isOutdated": True}
        ]
        self.assertEqual(self.run_watch(self.base)["wait"]["stop"], "feedback")
        self.assertEqual(self.sleep, [])

    def test_partial_feedback_fails_closed(self):
        self.base["pullRequest"]["reviews"]["pageInfo"]["hasNextPage"] = True
        with self.assertRaisesRegex(ValueError, "Partial"):
            self.run_watch(self.base)
        self.assertEqual(self.rules, [])
