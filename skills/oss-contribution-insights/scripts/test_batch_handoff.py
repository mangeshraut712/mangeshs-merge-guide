"""Offline multi-agent batch handoff tests; synthetic claims only."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("handoff", Path(__file__).with_name("batch_handoff.py"))
handoff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handoff)

BASE = "b" * 40
HEAD_A = "a" * 40
HEAD_B = "c" * 40
HEAD_C = "d" * 40


def claim(**overrides):
    base = {
        "agent_id": "agent-a",
        "repository": "owner/one",
        "pr_number": 1,
        "head_sha": HEAD_A,
        "base_sha": BASE,
        "current_base_sha": BASE,
        "task": "address_review",
    }
    base.update(overrides)
    return base


class BatchHandoffTests(unittest.TestCase):
    def test_non_overlapping_multi_repo_batch_is_accepted(self):
        report = handoff.evaluate({"claims": [
            claim(),
            claim(agent_id="agent-b", repository="owner/two", pr_number=2, head_sha=HEAD_B),
            claim(agent_id="agent-c", repository="owner/three", pr_number=3, head_sha=HEAD_C),
        ]})
        self.assertTrue(report["accepted"])
        self.assertEqual(report["blockers"], [])
        self.assertEqual(report["locks"]["owner/one"], "agent-a")
        self.assertFalse(report["auto_publish"])

    def test_same_repo_collision_is_rejected(self):
        report = handoff.evaluate({"claims": [
            claim(agent_id="agent-a", repository="owner/one", pr_number=1),
            claim(agent_id="agent-b", repository="owner/one", pr_number=2, head_sha=HEAD_B),
        ]})
        self.assertFalse(report["accepted"])
        self.assertTrue(any(item.startswith("repo_collision:") for item in report["blockers"]))

    def test_overlapping_pr_or_head_claim_is_rejected(self):
        same_pr = handoff.evaluate({"claims": [
            claim(agent_id="agent-a"),
            claim(agent_id="agent-b"),
        ]})
        self.assertFalse(same_pr["accepted"])
        self.assertTrue(any("collision" in item for item in same_pr["blockers"]))
        same_head = handoff.evaluate({"claims": [
            claim(agent_id="agent-a", pr_number=1, head_sha=HEAD_A),
            claim(agent_id="agent-b", repository="owner/two", pr_number=2, head_sha=HEAD_A),
        ]})
        # Different repositories may share a coincidental SHA; same-repo head overlap is the collision.
        self.assertTrue(same_head["accepted"])
        repo_head = handoff.evaluate({"claims": [
            claim(agent_id="agent-a", pr_number=1, head_sha=HEAD_A),
            claim(agent_id="agent-b", pr_number=2, head_sha=HEAD_A),
        ]})
        self.assertFalse(repo_head["accepted"])
        self.assertTrue(any(item.startswith("head_collision:") or item.startswith("repo_collision:")
                            for item in repo_head["blockers"]))

    def test_sibling_prs_in_one_repo_are_serialized(self):
        report = handoff.evaluate({"claims": [
            claim(pr_number=9, head_sha=HEAD_B),
            claim(pr_number=3, head_sha=HEAD_A),
        ]})
        self.assertTrue(report["accepted"])
        self.assertEqual(report["sibling_order"][0]["mode"], "serial")
        self.assertEqual(report["sibling_order"][0]["order"], [3, 9])
        self.assertEqual([row["pr_number"] for row in report["claims"]], [3, 9])

    def test_stale_base_is_rejected(self):
        report = handoff.evaluate({"claims": [
            claim(base_sha=BASE, current_base_sha="e" * 40),
        ]})
        self.assertFalse(report["accepted"])
        self.assertTrue(any(item.startswith("stale_base:") for item in report["blockers"]))

    def test_missing_current_base_fails_closed(self):
        row = claim()
        row.pop("current_base_sha")
        report = handoff.evaluate({"claims": [row]})
        self.assertFalse(report["accepted"])
        self.assertTrue(any(item.startswith("missing_current_base_sha") for item in report["blockers"]))

    def test_auto_publish_and_quota_tasks_are_rejected(self):
        publish = handoff.evaluate({"claims": [claim(task="auto_publish")]})
        self.assertFalse(publish["accepted"])
        self.assertTrue(any("forbidden_task:auto_publish" in item for item in publish["blockers"]))
        quota = handoff.evaluate({"auto_publish": False, "claims": [claim(task="quota_task")]})
        self.assertFalse(quota["accepted"])
        flagged = handoff.evaluate({"quota_driven": True, "claims": [claim()]})
        self.assertFalse(flagged["accepted"])
        synthetic = handoff.evaluate({"claims": [claim(synthetic_activity=True)]})
        self.assertFalse(synthetic["accepted"])
        plan_publish = handoff.evaluate({"auto_publish": True, "claims": [claim()]})
        self.assertFalse(plan_publish["accepted"])

    def test_handoff_never_enables_automatic_publishing(self):
        report = handoff.evaluate({"claims": [claim()]})
        self.assertTrue(report["accepted"])
        self.assertFalse(report["auto_publish"])
        self.assertTrue(report["advisory_only"])

    def test_cli_rejects_quota_plan_with_exit_2(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plan.json"
            path.write_text(json.dumps({"quota_driven": True, "claims": [claim()]}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(handoff.main([str(path)]), 2)

    def test_triage_rows_adapt_when_agent_id_and_base_sha_are_present(self):
        report = handoff.evaluate({"pull_requests": [{
            "repository": "owner/one", "number": 1, "head_sha": HEAD_A, "base_sha": BASE,
            "current_base_sha": BASE, "state": "open", "bucket": "address_review",
        }]}, agent_id="agent-a")
        self.assertTrue(report["accepted"])
        self.assertEqual(report["claims"][0]["agent_id"], "agent-a")

    def test_owner_based_claim_list_is_not_rewritten_as_triage(self):
        report = handoff.evaluate([{
            "owner": "agent-a", "repository": "owner/one", "pr_number": 1,
            "head_sha": HEAD_A, "base_sha": BASE,
        }])
        self.assertFalse(report["accepted"])
        self.assertTrue(any(item.startswith("missing_current_base_sha") for item in report["blockers"]))

    def test_bare_triage_row_list_adapts_with_agent_id(self):
        report = handoff.evaluate([{
            "repository": "owner/one", "number": 1, "head_sha": HEAD_A, "base_sha": BASE,
            "current_base_sha": BASE, "state": "open", "bucket": "address_review",
        }], agent_id="agent-a")
        self.assertTrue(report["accepted"])
        self.assertEqual(report["claims"][0]["agent_id"], "agent-a")

    def test_collector_snapshot_uses_sampled_base_as_current_base(self):
        report = handoff.evaluate({
            "schema_version": 1,
            "repository": "owner/one",
            "number": 1,
            "sampled_head_sha": HEAD_A,
            "pr": {"head": {"sha": HEAD_A}, "base": {"sha": BASE}},
            "sections": {},
        }, agent_id="agent-a")
        self.assertTrue(report["accepted"])
        self.assertEqual(report["claims"][0]["current_base_sha"], BASE)

    def test_bare_claim_with_current_base_keeps_forbidden_flags(self):
        report = handoff.evaluate([{
            "repository": "owner/one", "number": 1, "head_sha": HEAD_A, "base_sha": BASE,
            "current_base_sha": BASE, "auto_publish": True, "action": "publish",
        }], agent_id="agent-a")
        self.assertFalse(report["accepted"])
        self.assertTrue(any("forbidden_flag:auto_publish" in item or "forbidden_task:publish" in item
                            for item in report["blockers"]))

    def test_triage_rows_without_base_sha_fail_closed(self):
        report = handoff.evaluate({"pull_requests": [{
            "repository": "owner/one", "number": 1, "head_sha": HEAD_A, "state": "open",
        }]}, agent_id="agent-a")
        self.assertFalse(report["accepted"])
        self.assertTrue(any(item.startswith("missing_base_sha") for item in report["blockers"]))


if __name__ == "__main__":
    unittest.main()
