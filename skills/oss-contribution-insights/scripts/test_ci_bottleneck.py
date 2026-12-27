"""Offline CI bottleneck tests; synthetic workflow timestamps only."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("bottleneck", Path(__file__).with_name("ci_bottleneck.py"))
bottleneck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bottleneck)


def run(**overrides):
    base = {
        "id": 11,
        "name": "unit",
        "status": "completed",
        "conclusion": "success",
        "created_at": "2026-12-01T00:00:00Z",
        "started_at": "2026-12-01T00:01:00Z",
        "run_started_at": "2026-12-01T00:01:00Z",
        "completed_at": "2026-12-01T00:11:00Z",
        "jobs": [{
            "name": "unit",
            "conclusion": "success",
            "runner_name": "GitHub Actions 1",
            "created_at": "2026-12-01T00:00:00Z",
            "started_at": "2026-12-01T00:01:00Z",
            "completed_at": "2026-12-01T00:11:00Z",
            "steps": [{"name": "test", "conclusion": "success"}],
        }],
    }
    base.update(overrides)
    return base


class BottleneckTests(unittest.TestCase):
    def analyze(self, record):
        return bottleneck.analyze_record(record)

    def test_queue_bound_run_spends_more_time_waiting_than_executing(self):
        row = self.analyze(run(
            started_at="2026-12-01T00:10:00Z",
            run_started_at="2026-12-01T00:10:00Z",
            completed_at="2026-12-01T00:12:00Z",
        ))
        self.assertEqual(row["bound"], "queue_bound")
        self.assertEqual(row["queue_wait_seconds"], 600)
        self.assertEqual(row["execution_seconds"], 120)
        self.assertEqual(row["failure_kind"], "none")

    def test_execution_bound_run_spends_more_time_running_than_waiting(self):
        row = self.analyze(run())
        self.assertEqual(row["bound"], "execution_bound")
        self.assertEqual(row["queue_wait_seconds"], 60)
        self.assertEqual(row["execution_seconds"], 600)

    def test_run_started_at_is_used_when_started_at_is_absent(self):
        record = run()
        del record["started_at"]
        row = self.analyze(record)
        self.assertEqual(row["queue_wait_seconds"], 60)

    def test_fork_approval_is_not_a_test_failure(self):
        row = self.analyze(run(status="waiting", conclusion="action_required", jobs=[],
                               started_at=None, completed_at=None))
        self.assertEqual(row["failure_kind"], "fork_approval")
        self.assertNotEqual(row["failure_kind"], "test_failure")

    def test_zero_job_failure_is_not_a_test_failure(self):
        row = self.analyze(run(conclusion="failure", jobs=[], job_count=0))
        self.assertEqual(row["failure_kind"], "zero_job_failure")

    def test_startup_failure_is_infrastructure(self):
        row = self.analyze(run(conclusion="startup_failure", jobs=[]))
        self.assertEqual(row["failure_kind"], "infra_failure")

    def test_runner_failure_without_a_runner_is_infrastructure(self):
        row = self.analyze(run(conclusion="failure", jobs=[{
            "name": "unit",
            "conclusion": "failure",
            "runner_name": None,
            "started_at": None,
            "completed_at": "2026-12-01T00:01:00Z",
            "steps": [],
        }]))
        self.assertEqual(row["failure_kind"], "infra_failure")

    def test_real_test_failure_is_distinct_from_gates_and_infra(self):
        row = self.analyze(run(conclusion="failure", jobs=[{
            "name": "unit",
            "conclusion": "failure",
            "runner_name": "GitHub Actions 1",
            "created_at": "2026-12-01T00:00:00Z",
            "started_at": "2026-12-01T00:01:00Z",
            "completed_at": "2026-12-01T00:11:00Z",
            "steps": [{"name": "test", "conclusion": "failure"}],
        }]))
        self.assertEqual(row["failure_kind"], "test_failure")
        self.assertEqual(row["bound"], "execution_bound")

    def test_missing_timestamps_stay_unknown(self):
        row = self.analyze(run(created_at=None, started_at=None, run_started_at=None, completed_at=None))
        self.assertEqual(row["bound"], "unknown")
        self.assertIsNone(row["queue_wait_seconds"])

    def test_failed_run_without_jobs_is_unknown_not_a_test_failure(self):
        record = run(conclusion="failure")
        record.pop("jobs")
        row = self.analyze(record)
        self.assertEqual(row["failure_kind"], "unknown")
        self.assertNotEqual(row["failure_kind"], "test_failure")

    def test_started_job_with_empty_steps_is_unknown_not_infrastructure(self):
        bare = {
            "name": "unit",
            "conclusion": "failure",
            "runner_name": "GitHub Actions 1",
            "started_at": "2026-12-01T00:01:00Z",
            "created_at": "2026-12-01T00:00:00Z",
            "completed_at": "2026-12-01T00:02:00Z",
            "steps": [],
        }
        self.assertEqual(self.analyze(bare)["failure_kind"], "unknown")
        nested = self.analyze(run(conclusion="failure", jobs=[bare]))
        self.assertEqual(nested["failure_kind"], "unknown")
        self.assertEqual(nested["jobs"][0]["failure_kind"], "unknown")
        self.assertNotEqual(nested["failure_kind"], "infra_failure")

    def test_started_job_with_missing_or_invalid_steps_is_unknown(self):
        base = {
            "name": "unit",
            "conclusion": "failure",
            "runner_name": "GitHub Actions 1",
            "started_at": "2026-12-01T00:01:00Z",
            "created_at": "2026-12-01T00:00:00Z",
            "completed_at": "2026-12-01T00:02:00Z",
        }
        omitted = dict(base)
        null_steps = {**base, "steps": None}
        invalid_steps = {**base, "steps": "test"}
        for job in (omitted, null_steps, invalid_steps):
            with self.subTest(steps=job.get("steps", "omitted")):
                self.assertEqual(self.analyze(job)["failure_kind"], "unknown")
                nested = self.analyze(run(conclusion="failure", jobs=[job]))
                self.assertEqual(nested["failure_kind"], "unknown")
                self.assertEqual(nested["jobs"][0]["failure_kind"], "unknown")
                self.assertNotEqual(nested["failure_kind"], "test_failure")

    def test_bare_failed_job_without_runner_is_infrastructure(self):
        row = self.analyze({
            "name": "unit",
            "conclusion": "failure",
            "runner_name": None,
            "started_at": None,
            "created_at": "2026-12-01T00:00:00Z",
            "completed_at": "2026-12-01T00:01:00Z",
            "steps": [],
        })
        self.assertEqual(row["failure_kind"], "infra_failure")

    def test_empty_snapshot_workflow_runs_are_not_analyzed_as_one_run(self):
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / "empty.json"
            empty.write_text(json.dumps({"schema_version": 1, "sections": {"workflow_runs": []}}), encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(bottleneck.main([str(empty)]), 0)
            self.assertIn("0 runs", stdout.getvalue())
            missing = Path(folder) / "missing.json"
            missing.write_text(json.dumps({"schema_version": 1, "sections": {}}), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(bottleneck.main([str(missing)]), 1)

    def test_report_counts_separate_failure_kinds(self):
        report = bottleneck.analyze([
            run(started_at="2026-12-01T00:10:00Z", run_started_at="2026-12-01T00:10:00Z",
                completed_at="2026-12-01T00:12:00Z"),
            run(conclusion="action_required", status="waiting", jobs=[]),
            run(conclusion="failure", jobs=[], job_count=0),
            run(conclusion="startup_failure", jobs=[]),
        ])
        self.assertEqual(report["counts"]["queue_bound"], 1)
        self.assertEqual(report["counts"]["fork_approval"], 1)
        self.assertEqual(report["counts"]["zero_job_failure"], 1)
        self.assertEqual(report["counts"]["infra_failure"], 1)
        self.assertEqual(report["counts"]["test_failure"], 0)

    def test_updated_at_fills_missing_completed_at(self):
        row = self.analyze(run(completed_at=None, updated_at="2026-12-01T00:11:00Z"))
        self.assertEqual(row["execution_seconds"], 600)
        self.assertEqual(row["bound"], "execution_bound")

    def test_in_progress_run_does_not_invent_a_finish_time(self):
        row = self.analyze(run(
            status="in_progress", conclusion=None, completed_at=None,
            updated_at="2026-12-01T00:11:00Z",
        ))
        self.assertIsNone(row["execution_seconds"])
        self.assertEqual(row["bound"], "unknown")

    def test_snapshot_filters_to_current_head_and_pull_request_runs(self):
        payload = {
            "schema_version": 1,
            "number": 7,
            "sampled_head_sha": "a" * 40,
            "sections": {"workflow_runs": [
                run(head_sha="a" * 40, event="pull_request", workflow_id=1, pull_requests=[{"number": 7}]),
                run(name="old", head_sha="b" * 40, event="pull_request", workflow_id=1),
                run(name="push", head_sha="a" * 40, event="push", workflow_id=2),
            ]},
        }
        report = bottleneck.analyze(payload)
        self.assertEqual(len(report["runs"]), 1)
        self.assertEqual(report["runs"][0]["name"], "unit")
        self.assertNotEqual(report["runs"][0]["execution_seconds"], None)

    def test_plain_runs_list_keeps_push_and_dispatch_events(self):
        report = bottleneck.analyze([
            run(name="push-ci", event="push", workflow_id=2),
            run(name="dispatch-ci", event="workflow_dispatch", workflow_id=3),
        ])
        self.assertEqual([row["name"] for row in report["runs"]], ["push-ci", "dispatch-ci"])

    def test_batch_wrapper_with_one_snapshot_is_unpacked(self):
        snapshot = {
            "schema_version": 1,
            "sampled_head_sha": "a" * 40,
            "number": 7,
            "pr": {"head": {"sha": "a" * 40}},
            "sections": {"workflow_runs": [run(head_sha="a" * 40, event="pull_request", workflow_id=1)]},
        }
        report = bottleneck.analyze({"schema_version": 1, "mode": "serial", "jobs": [{}], "snapshots": [snapshot]})
        self.assertEqual(len(report["runs"]), 1)
        self.assertEqual(report["runs"][0]["name"], "unit")

    def test_batch_wrapper_with_many_snapshots_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "batch.json"
            path.write_text(json.dumps({
                "schema_version": 1, "mode": "serial", "jobs": [{}, {}],
                "snapshots": [{"sections": {}}, {"sections": {}}],
            }), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(bottleneck.main([str(path)]), 1)
            self.assertIn("snapshots", stderr.getvalue())
            self.assertNotIn("None: unknown", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
