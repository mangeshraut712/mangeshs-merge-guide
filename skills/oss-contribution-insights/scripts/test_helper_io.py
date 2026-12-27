"""Offline tests for shared snapshot and batch JSON helpers."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("helper_io", Path(__file__).with_name("helper_io.py"))
helper_io = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper_io)


class HelperIoTests(unittest.TestCase):
    def test_single_snapshot_batch_unwraps(self):
        snapshot = {"sections": {"reviews": []}, "sampled_head_sha": "a" * 40, "pr": {}}
        payload = {"schema_version": 1, "mode": "serial", "jobs": [{}], "snapshots": [snapshot]}
        self.assertTrue(helper_io.is_batch_wrapper(payload))
        self.assertEqual(helper_io.unwrap_snapshot(payload), snapshot)

    def test_multi_snapshot_batch_fails_closed(self):
        payload = {"schema_version": 1, "mode": "parallel", "jobs": [{}, {}], "snapshots": [{}, {}]}
        with self.assertRaisesRegex(helper_io.InputError, "2 snapshots"):
            helper_io.unwrap_snapshot(payload)

    def test_collector_snapshot_is_detected(self):
        self.assertTrue(helper_io.is_collector_snapshot({
            "sampled_head_sha": "a" * 40, "pr": {}, "sections": {},
        }))
        self.assertFalse(helper_io.is_collector_snapshot({"pull_requests": []}))


if __name__ == "__main__":
    unittest.main()
