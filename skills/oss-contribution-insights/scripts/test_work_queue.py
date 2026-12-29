import unittest
from work_queue import plan


def pr(repo="org/tool", bucket="awaiting_review", **more):
    more.setdefault("open_threads", 0)
    return dict(repository=repo, number=1, head_sha="abc", bucket=bucket, **more)


class QueueTests(unittest.TestCase):
    def run_plan(self, rows, **extra):
        scope = dict(author="me", targets={"org": 0, "other": 4, "unknown": None},
                     worked=["org/tool", "other/tool"], **extra)
        return plan({"pull_requests": rows}, scope, "target")

    def test_fix_before_discovery_then_first_merge_breaks_tie(self):
        q = self.run_plan([pr("other/tool", "address_review"), pr(bucket="address_review")])
        self.assertEqual([r["repository"] for r in q["tasks"]], ["org/tool", "other/tool"])
        self.assertEqual(q["inspect_issues"], ["org/tool", "other/tool"])

    def test_known_repos_without_open_pr_remain_candidates(self):
        q = self.run_plan([pr(bucket="awaiting_review")])
        self.assertIn("other/tool", q["inspect_issues"])
        self.assertEqual(q["tasks"][0]["action"], "watch")
        self.assertIn("org/tool", q["inspect_issues"])

    def test_unknown_history_is_not_zero(self):
        self.assertEqual(self.run_plan([pr("Unknown/Tool")])["tasks"][0]["history"], "unknown")

    def test_approval_never_implies_ready(self):
        q = self.run_plan([pr(bucket="approved"), pr("other/tool", "approved", threads_partial=True)])
        self.assertEqual({r["action"] for r in q["tasks"]}, {"verify approval and checks", "page missing threads"})

    def test_archived_and_reserved_never_enter_discovery(self):
        q = self.run_plan([pr(bucket="archived"), pr("other/tool")], reserved=["Other/Tool"])
        self.assertEqual(q["inspect_issues"], [])
        self.assertEqual(q["tasks"], [])
        self.assertEqual(q["batch"], [])

    def test_excluded_owner_families_in_both_lanes(self):
        for owner in ["AWS", "awslabs", "AmazonWebServices", "awsdocs", "aWs-Labs", "Amazon", "AMAZON-Web"]:
            for lane in ["owned", "target"]:
                with self.subTest(owner=owner, lane=lane):
                    scope = dict(author=owner if lane == "owned" else "me",
                                 targets={owner: 0} if lane == "target" else {},
                                 worked=[owner + "/old"], paused_owner_prefixes=["aws", "amazon"])
                    q = plan(dict(pull_requests=[pr(owner + "/tool")]), scope, lane)
                    self.assertEqual(q["tasks"], [])
                    self.assertEqual(q["inspect_issues"], [])
                    self.assertEqual(q["batch"], [])

    def test_no_implicit_owner_exclusions(self):
        result = plan(dict(pull_requests=[pr("aws/tool")]), dict(author="aws"), "owned")
        self.assertEqual(len(result["batch"]), 1)

    def test_similar_names_remain_eligible(self):
        scope = dict(author="me", targets={"otherlabs": 0, "exampleorg": 0})
        rows = [pr("otherlabs/amazon"), pr("exampleorg/aws-tool")]
        q = plan(dict(pull_requests=rows), scope, "target")
        self.assertEqual(q["inspect_issues"], ["exampleorg/aws-tool", "otherlabs/amazon"])
        self.assertEqual(q["batch"], q["tasks"])

    def test_batch_keeps_first_sorted_task_per_repo_and_full_backlog(self):
        q = self.run_plan([pr("other/z"), pr("org/b"), pr("org/a"),
                           dict(pr("ORG/A", "address_review"), number=2),
                           pr("other/c", "draft"), pr("org/d", "address_review")],
                          reserved=["ORG/D"])
        self.assertEqual([(t["repository"], t["number"]) for t in q["tasks"]],
                         [("org/a", 2), ("other/c", 1), ("org/a", 1),
                          ("org/b", 1), ("other/z", 1)])
        self.assertEqual(q["batch"], [q["tasks"][i] for i in (0, 1, 3)])

    def test_owned_and_external_do_not_mix(self):
        report = dict(pull_requests=[pr("me/tool"), pr("ORG/tool"), pr("stranger/tool")])
        scope = dict(author="me", targets={"org": 0})
        for lane, repo in [("owned","me/tool"), ("target","org/tool")]:
            self.assertEqual([x["repository"] for x in plan(report,scope,lane)["tasks"]], [repo])

    def test_conflicting_duplicate_heads_require_refresh(self):
        with self.assertRaises(ValueError):
            self.run_plan([pr(), dict(pr(), head_sha="moved")])

    def test_unchanged_duplicates_count_once(self):
        self.assertEqual(len(self.run_plan([pr(),pr()])["tasks"]), 1)


class GateTests(unittest.TestCase):
    def test_partial_checks_in_approved_rollup_need_inspection(self):
        from test_open_pr_triage import node, triage, NOW
        sample = node(baseRefOid="base1", headRefOid="head2", reviewDecision="APPROVED")
        checks = sample["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]
        checks["pageInfo"] = {"hasNextPage": True}
        report = triage.build_report([sample], NOW, 30)
        row = report["pull_requests"][0]
        self.assertEqual(row["bucket"], "inspect_gates")
        self.assertTrue(row["checks_partial"])
        self.assertEqual(row["base_sha"], "base1")
        self.assertEqual(row["review_decision"], "APPROVED")
        owner = row["repository"].split("/")[0]
        task = plan(report, {"author": "me", "targets": {owner: 0}}, "target")["tasks"][0]
        self.assertEqual(task["action"], "page missing checks")
        self.assertEqual((task["base"], task["head"]), ("base1", "head2"))

    def test_missing_review_evidence_is_not_a_passive_wait(self):
        report = {"pull_requests": [pr(open_threads=None)]}
        result = plan(report, {"author": "me", "targets": {"org": None}}, "target")
        self.assertEqual(result["tasks"][0]["action"], "verify missing review evidence")


class SchedulingTests(unittest.TestCase):
    def test_generated_batches(self):
        from itertools import product

        rows = [pr("org/a", "address_review"), pr("org/b"), pr("org/c"), pr("org/d"),
                dict(pr("org/a"), number=2)]
        for active_count, busy, critical, failure in product(
                range(5), (False, True), (None, 0, 3, 4),
                (None, "checks_failing", "resolve_conflict", "flag")):
            with self.subTest(active_count=active_count, busy=busy,
                              critical=critical, failure=failure):
                active = ["ORG/A", "other/x", "other/y", "other/z"][:active_count]
                if active:
                    active.append("org/a")
                inputs = [dict(row) for row in rows]
                if critical is not None:
                    inputs[critical]["critical"] = True
                if failure == "flag":
                    inputs[0]["failed"] = True
                elif failure:
                    inputs[0]["bucket"] = failure
                result = plan({"pull_requests": inputs},
                              dict(author="me", targets={"org": 0},
                                   active=active, active_critical=busy), "target")
                self.assertEqual(len(result["tasks"]), len(rows))
                isolated = [t for t in result["tasks"] if failure and
                            (t["repository"], t["number"]) == ("org/a", 1)]
                self.assertEqual(result["isolated"], isolated)
                eligible = [t for t in result["tasks"] if t not in isolated]
                if busy or active_count >= 3 or (active_count and critical in (0, 4)):
                    expected = []
                elif critical is not None and not (critical == 0 and failure):
                    expected = [] if active_count else [
                        t for t in eligible if (t["repository"], t["number"]) ==
                        (rows[critical]["repository"], rows[critical]["number"])]
                else:
                    first = {}
                    for task in eligible:
                        if active_count and task["repository"] == "org/a":
                            continue
                        first.setdefault(task["repository"], task)
                    expected = list(first.values())[:3 - active_count]
                self.assertEqual(result["batch"], expected)

    def test_first_sorted_critical_runs_alone(self):
        rows = [pr("org/z", critical=True), pr("org/b", "draft", critical=True),
                pr("org/a", "address_review")]
        result = plan({"pull_requests": rows}, dict(author="me", targets={"org": 0}), "target")
        self.assertEqual(result["batch"], [result["tasks"][1]])
