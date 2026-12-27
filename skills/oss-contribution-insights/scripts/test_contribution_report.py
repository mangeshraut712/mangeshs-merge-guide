"""Offline contribution evidence report tests; synthetic IDs only."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("contrib", Path(__file__).with_name("contribution_report.py"))
contrib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contrib)
HEAD = "a" * 40


def dataset(contributions, **metadata):
    meta = {"coverage": "complete", "complete": True}
    meta.update(metadata)
    return {"metadata": meta, "contributions": contributions}


class ContributionReportTests(unittest.TestCase):
    def test_duplicate_stable_ids_are_counted_once(self):
        result = contrib.report(dataset([
            {"kind": "pr", "id": "PR_1", "repository": "owner/repo", "number": 1,
             "state": "github_merged", "merged": True, "landed_branch": "main"},
            {"kind": "pr", "id": "PR_1", "repository": "owner/repo", "number": 1,
             "state": "github_merged", "merged": True, "landed_branch": "main"},
            {"kind": "commit", "id": "abc123", "repository": "owner/repo",
             "state": "landed", "merged": True, "landed_branch": "master"},
            {"kind": "commit", "id": "abc123", "repository": "owner/repo",
             "state": "landed", "merged": True, "landed_branch": "master"},
        ]))
        self.assertEqual(result["counts"]["unique_credits"], 2)
        self.assertEqual(result["counts"]["duplicates_dropped"], 2)
        self.assertEqual(result["counts"]["default_branch_landings"], 2)
        self.assertEqual(result["duplicate_ids"], ["pr:PR_1", "commit:abc123"])

    def test_default_branch_landings_are_separated_from_pending_work(self):
        result = contrib.report(dataset([
            {"kind": "pr", "id": "PR_MAIN", "state": "github_merged", "merged": True, "landed_branch": "main"},
            {"kind": "pr", "id": "PR_MASTER", "state": "merged", "merged": True, "landed_branch": "master"},
            {"kind": "pr", "id": "PR_OPEN", "state": "open", "merged": False, "landed_branch": "feature"},
            {"kind": "pr", "id": "PR_TOPIC", "state": "merged", "merged": True, "landed_branch": "release"},
        ]))
        landed_ids = {row["id"] for row in result["default_branch_landings"]}
        pending_ids = {row["id"] for row in result["pending_work"]}
        self.assertEqual(landed_ids, {"PR_MAIN", "PR_MASTER"})
        other_ids = {row["id"] for row in result["other_credits"]}
        self.assertIn("PR_OPEN", pending_ids)
        self.assertIn("PR_TOPIC", other_ids)
        self.assertNotIn("PR_TOPIC", pending_ids)
        self.assertNotIn("PR_OPEN", landed_ids)
        self.assertEqual(result["counts"]["default_branch_landings"], 2)
        self.assertTrue(result["complete"])

    def test_review_and_issue_ids_do_not_inflate_landing_counts(self):
        result = contrib.report(dataset([
            {"kind": "pr", "id": "PR_1", "state": "github_merged", "merged": True, "landed_branch": "main"},
            {"kind": "review", "id": "REV_1", "state": "submitted"},
            {"kind": "issue", "id": "ISSUE_1", "state": "closed"},
            {"kind": "review", "id": "REV_1", "state": "submitted"},
        ]))
        self.assertEqual(result["counts"]["unique_credits"], 3)
        self.assertEqual(result["counts"]["default_branch_landings"], 1)
        self.assertEqual(result["counts"]["duplicates_dropped"], 1)

    def test_incomplete_dataset_reports_limitations_without_inflating(self):
        result = contrib.report(dataset(
            [
                {"kind": "pr", "id": "PR_1", "state": "github_merged", "merged": True, "landed_branch": "main"},
                {"kind": "pr", "repository": "owner/repo", "number": 2, "state": "open"},
            ],
            coverage="partial",
            complete=False,
        ))
        self.assertFalse(result["complete"])
        self.assertIn("incomplete_dataset", result["limitations"])
        self.assertIn("coverage_not_complete", result["limitations"])
        self.assertIn("missing_stable_id", result["limitations"])
        self.assertEqual(result["counts"]["unique_credits"], 1)
        self.assertEqual(result["counts"]["default_branch_landings"], 1)
        self.assertEqual(result["counts"]["skipped"], 1)

    def test_undeclared_coverage_fails_closed(self):
        result = contrib.report({"contributions": [
            {"kind": "pr", "id": "PR_1", "state": "open"},
        ]})
        self.assertFalse(result["complete"])
        self.assertIn("coverage_undeclared", result["limitations"])

    def test_ledger_records_are_accepted_and_deduplicated_by_node_id(self):
        ledger = {
            "metadata": {"author": "example", "scope": "synthetic", "as_of": "2026-12-26",
                         "coverage": "complete", "complete": True},
            "records": [
                {
                    "pull_request_node_id": "SYNTHETIC_PR_1",
                    "repository": "example/project",
                    "number": 1,
                    "url": "https://github.com/example/project/pull/1",
                    "github_lifecycle": "github_merged",
                    "disposition": "github_merged",
                    "landed_branch": "main",
                },
                {
                    "pull_request_node_id": "SYNTHETIC_PR_2",
                    "repository": "example/project",
                    "number": 2,
                    "url": "https://github.com/example/project/pull/2",
                    "github_lifecycle": "open",
                    "disposition": "open",
                },
            ],
        }
        result = contrib.report(ledger)
        self.assertEqual(result["counts"]["unique_credits"], 2)
        self.assertEqual(result["counts"]["default_branch_landings"], 1)
        self.assertEqual(result["counts"]["pending_work"], 1)

    def test_cli_partial_dataset_exits_2(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dataset.json"
            path.write_text(json.dumps(dataset(
                [{"kind": "pr", "id": "PR_1", "state": "open"}],
                coverage="partial",
                complete=False,
            )), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(contrib.main([str(path)]), 2)

    def test_missing_kind_is_not_counted_as_a_pull_request(self):
        result = contrib.report(dataset([
            {"id": "PR_1", "state": "github_merged", "merged": True, "landed_branch": "main"},
        ]))
        self.assertEqual(result["counts"]["unique_credits"], 0)
        self.assertEqual(result["counts"]["default_branch_landings"], 0)
        self.assertIn("missing_stable_id", result["limitations"])

    def test_ledger_default_branch_does_not_infer_a_landing(self):
        ledger = {
            "metadata": {"author": "example", "scope": "synthetic", "as_of": "2026-12-26",
                         "coverage": "complete", "complete": True},
            "records": [{
                "pull_request_node_id": "SYNTHETIC_PR_1",
                "repository": "example/project",
                "number": 1,
                "url": "https://github.com/example/project/pull/1",
                "github_lifecycle": "github_merged",
                "disposition": "github_merged",
                "default_branch": "main",
            }],
        }
        result = contrib.report(ledger)
        self.assertEqual(result["counts"]["default_branch_landings"], 0)
        self.assertIn("missing_landed_branch", result["limitations"])

    def test_unknown_coverage_values_fail_closed(self):
        result = contrib.report(dataset(
            [{"kind": "pr", "id": "PR_1", "state": "open"}],
            coverage="full",
        ))
        self.assertFalse(result["complete"])
        self.assertIn("coverage_not_complete", result["limitations"])

    def test_review_marked_merged_on_main_is_not_a_landing(self):
        result = contrib.report(dataset([
            {"kind": "review", "id": "REV_1", "state": "merged", "merged": True, "landed_branch": "main"},
        ]))
        self.assertEqual(result["counts"]["default_branch_landings"], 0)
        self.assertEqual(result["counts"]["unique_credits"], 1)

    def test_merged_without_landed_branch_is_a_limitation_not_a_landing(self):
        result = contrib.report(dataset([
            {"kind": "pr", "id": "PR_1", "state": "github_merged", "merged": True},
        ]))
        self.assertEqual(result["counts"]["default_branch_landings"], 0)
        self.assertIn("missing_landed_branch", result["limitations"])
        self.assertFalse(result["complete"])

    def test_disposition_can_stand_in_for_state(self):
        result = contrib.report(dataset([
            {"kind": "pr", "id": "PR_1", "disposition": "open"},
        ]))
        self.assertEqual(result["counts"]["pending_work"], 1)

    def test_example_ledger_is_valid_for_ledger_but_report_exits_2_without_coverage(self):
        ledger_path = Path(__file__).resolve().parents[1] / "assets/example-ledger.json"
        payload = json.loads(ledger_path.read_text(encoding="utf-8"))
        result = contrib.report(payload)
        self.assertEqual(result["counts"]["unique_credits"], 3)
        self.assertFalse(result["complete"])
        self.assertIn("coverage_undeclared", result["limitations"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(contrib.main([str(path)]), 2)

    def test_passing_example_contributions_are_complete(self):
        path = Path(__file__).resolve().parents[1] / "assets/example-contributions.json"
        result = contrib.report(json.loads(path.read_text(encoding="utf-8")))
        self.assertTrue(result["complete"])
        self.assertEqual(result["counts"]["default_branch_landings"], 1)

    def test_triage_rows_and_snapshots_are_adapted_as_partial_inventories(self):
        triage = contrib.report({"pull_requests": [{
            "repository": "owner/repo", "number": 7, "state": "open", "head_sha": HEAD,
        }]})
        self.assertEqual(triage["counts"]["unique_credits"], 1)
        self.assertFalse(triage["complete"])
        snapshot = contrib.report({
            "schema_version": 1, "repository": "owner/repo", "number": 8,
            "sampled_head_sha": HEAD, "pr": {"state": "open", "node_id": "PR_8"},
            "sections": {},
        })
        self.assertEqual(snapshot["pending_work"][0]["id"], "PR_8")


if __name__ == "__main__":
    unittest.main()
