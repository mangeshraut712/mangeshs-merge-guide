"""Offline tests for bounded parallel evidence collection and the benchmark harness."""
import importlib.util
import re
import threading
import time
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("batch", Path(__file__).with_name("collect_pr_batch.py"))
batch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch)

HEADS = {
    ("owner/one", 1): "1" * 40,
    ("owner/two", 2): "2" * 40,
    ("owner/three", 3): "3" * 40,
    ("owner/four", 4): "4" * 40,
}


def snapshot(repo, number, delay=0.0):
    if delay:
        time.sleep(delay)
    sha = HEADS.get((repo, number), "a" * 40)
    return {
        "schema_version": 1,
        "repository": repo,
        "number": number,
        "sampled_head_sha": sha,
        "ending_head_sha": sha,
        "collection_complete": True,
        "errors": {},
        "pr": {"mergeable": True, "mergeable_state": "clean"},
        "sections": {
            "check_runs": [{"name": "unit", "status": "completed", "conclusion": "success", "head_sha": sha}],
            "reviews": [{"user": {"login": "maint"}, "state": "APPROVED", "commit_id": sha,
                         "submitted_at": "2026-12-01T00:00:00Z"}],
            "workflow_runs": [{"id": 9, "conclusion": "success", "head_sha": sha}],
        },
    }


def jobs():
    return [
        {"repository": repo, "number": number, "expected_head_sha": sha}
        for (repo, number), sha in HEADS.items()
    ]


class ParseTests(unittest.TestCase):
    def test_parses_exact_head_jobs(self):
        parsed = batch.parse_jobs(["owner/one 1 " + "1" * 40])
        self.assertEqual(parsed[0]["expected_head_sha"], "1" * 40)

    def test_rejects_duplicate_or_invalid_jobs(self):
        with self.assertRaises(batch.BatchError):
            batch.parse_jobs(["owner/one 1", "owner/one 1"])
        with self.assertRaises(batch.BatchError):
            batch.parse_jobs(["owner/.. 1"])
        with self.assertRaises(batch.BatchError):
            batch.parse_jobs(["owner/one 0"])


class CollectionTests(unittest.TestCase):
    def test_serial_and_parallel_fingerprints_match(self):
        serial = batch.collect_jobs(jobs(), mode="serial", collector=snapshot)
        parallel = batch.collect_jobs(jobs(), mode="parallel", collector=snapshot)
        self.assertEqual([row["gate_fingerprint"] for row in serial["jobs"]],
                         [row["gate_fingerprint"] for row in parallel["jobs"]])
        self.assertEqual(len(serial["jobs"]), 4)

    def test_same_repository_jobs_are_not_overlapped(self):
        active = {"count": 0, "max": 0}
        lock = threading.Lock()

        def tracking(repo, number):
            with lock:
                active["count"] += 1
                active["max"] = max(active["max"], active["count"])
            time.sleep(0.05)
            with lock:
                active["count"] -= 1
            return snapshot(repo, number)

        same_repo = [
            {"repository": "owner/one", "number": 1, "expected_head_sha": "1" * 40},
            {"repository": "owner/one", "number": 2, "expected_head_sha": None},
        ]
        batch.collect_jobs(same_repo, mode="parallel", collector=tracking)
        self.assertEqual(active["max"], 1)

    def test_head_mismatch_marks_the_snapshot_incomplete(self):
        mismatched = [{"repository": "owner/one", "number": 1, "expected_head_sha": "f" * 40}]
        result = batch.collect_jobs(mismatched, mode="serial", collector=snapshot)
        self.assertFalse(result["snapshots"][0]["collection_complete"])
        self.assertIn("expected_head", result["snapshots"][0]["errors"])

    def test_fingerprint_ignores_wall_clock_fields(self):
        first = snapshot("owner/one", 1)
        second = dict(first)
        second["started_at"] = "2026-12-01T00:00:00Z"
        second["finished_at"] = "2026-12-01T00:00:05Z"
        self.assertEqual(batch.gate_fingerprint(first), batch.gate_fingerprint(second))

    def test_fingerprint_survives_a_deleted_review_author(self):
        snap = snapshot("owner/one", 1)
        snap["sections"]["reviews"].append({
            "user": None, "state": "COMMENTED", "commit_id": None, "submitted_at": None,
        })
        self.assertTrue(batch.gate_fingerprint(snap))

    def test_uppercase_requested_head_matches_lowercase_sample(self):
        jobs = [{"repository": "owner/one", "number": 1, "expected_head_sha": ("1" * 40).upper()}]
        result = batch.collect_jobs(jobs, mode="serial", collector=snapshot)
        self.assertTrue(result["snapshots"][0]["collection_complete"])
        self.assertNotIn("expected_head", result["snapshots"][0].get("errors") or {})

    def test_fingerprint_changes_when_a_gate_changes(self):
        first = snapshot("owner/one", 1)
        second = snapshot("owner/one", 1)
        second["sections"]["check_runs"][0]["conclusion"] = "failure"
        self.assertNotEqual(batch.gate_fingerprint(first), batch.gate_fingerprint(second))

    def test_fingerprint_changes_when_only_review_threads_change(self):
        first = snapshot("owner/one", 1)
        first["review_threads"] = [{"id": "T1", "isResolved": True, "isOutdated": False, "path": "a.py", "line": 1}]
        first["sections"]["review_threads"] = first["review_threads"]
        second = snapshot("owner/one", 1)
        second["review_threads"] = [{"id": "T1", "isResolved": False, "isOutdated": False, "path": "a.py", "line": 1}]
        second["sections"]["review_threads"] = second["review_threads"]
        self.assertNotEqual(batch.gate_fingerprint(first), batch.gate_fingerprint(second))


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_requires_four_independent_exact_heads(self):
        with self.assertRaises(batch.BatchError):
            batch.benchmark(jobs()[:3], collector=snapshot)
        same = jobs()
        same[1]["repository"] = "owner/one"
        with self.assertRaises(batch.BatchError):
            batch.benchmark(same, collector=snapshot)
        missing = jobs()
        missing[0]["expected_head_sha"] = None
        with self.assertRaises(batch.BatchError):
            batch.benchmark(missing, collector=snapshot)

    def test_benchmark_reports_identical_fingerprints_and_measured_times(self):
        def delayed(repo, number):
            return snapshot(repo, number, delay=0.05)

        result = batch.benchmark(jobs(), collector=delayed)
        self.assertTrue(result["fingerprints_match"])
        self.assertEqual(result["serial_fingerprints"], result["parallel_fingerprints"])
        self.assertGreater(result["serial_seconds"], 0)
        self.assertGreater(result["parallel_seconds"], 0)
        self.assertIsInstance(result["measured_speedup"], float)
        # A measured ratio such as 3.650x contains the characters "50x".
        # Reject only a standalone fixed-multiplier claim.
        fixed_claim = re.compile(r"(?<![\d.])50x\b")
        self.assertIsNone(fixed_claim.search(result["note"]))
        text = batch.render_benchmark(result)
        self.assertIn("identical", text)
        self.assertIn("Measured speedup", text)
        self.assertIsNone(fixed_claim.search(text))
        self.assertIsNone(fixed_claim.search("Measured speedup: 3.650x"))
        self.assertIsNotNone(fixed_claim.search("Do not report a fixed 50x multiplier."))

    def test_parallel_mode_caps_workers_at_four_repos(self):
        result = batch.collect_jobs(jobs(), mode="parallel", collector=snapshot)
        self.assertLessEqual(result["workers"], 4)
        self.assertEqual(result["max_parallel_repos"], 4)


if __name__ == "__main__":
    unittest.main()
