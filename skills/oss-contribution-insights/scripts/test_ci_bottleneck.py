"""Offline CI bottleneck tests; synthetic workflow timestamps only."""
import importlib.util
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


if __name__ == "__main__":
    unittest.main()
