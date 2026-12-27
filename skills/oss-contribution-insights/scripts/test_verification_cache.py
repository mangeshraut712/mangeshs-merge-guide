"""Offline tests for the immutable verification cache."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("cache", Path(__file__).with_name("verification_cache.py"))
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)

HEAD = "a" * 40
BASE = "b" * 40
ENV = "python-3.12-linux"
EVIDENCE = {"commands_and_results": [["python3 -m unittest", "pass"]], "green": "pass"}


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.dir = self.folder.name

    def tearDown(self):
        self.folder.cleanup()

    def test_exact_match_is_a_hit(self):
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        result = cache.lookup(self.dir, HEAD, BASE, ENV)
        self.assertEqual(result["status"], "hit")
        self.assertEqual(result["immutable_evidence"]["green"], "pass")

    def test_head_change_invalidates(self):
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        result = cache.lookup(self.dir, "c" * 40, BASE, ENV)
        self.assertEqual(result["status"], "miss")
        self.assertIsNone(result["immutable_evidence"])

    def test_base_change_invalidates(self):
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        result = cache.lookup(self.dir, HEAD, "d" * 40, ENV)
        self.assertEqual(result["status"], "miss")

    def test_environment_change_invalidates(self):
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        result = cache.lookup(self.dir, HEAD, BASE, "python-3.12-macos")
        self.assertEqual(result["status"], "miss")

    def test_incomplete_failed_and_corrupt_entries_invalidate(self):
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE, complete=False)
        self.assertEqual(cache.lookup(self.dir, HEAD, BASE, ENV)["reason"], "incomplete")
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE, failed=True)
        self.assertEqual(cache.lookup(self.dir, HEAD, BASE, ENV)["reason"], "failed")
        path = cache.cache_path(self.dir, HEAD, BASE, ENV)
        path.write_text("{not json", encoding="utf-8")
        self.assertEqual(cache.lookup(self.dir, HEAD, BASE, ENV)["reason"], "corrupt")

    def test_empty_evidence_is_incomplete(self):
        cache.store(self.dir, HEAD, BASE, ENV, {})
        self.assertEqual(cache.lookup(self.dir, HEAD, BASE, ENV)["status"], "invalid")

    def test_volatile_signals_are_never_served_from_cache(self):
        stored = dict(EVIDENCE)
        stored["review_status"] = "APPROVED"
        stored["check_runs"] = [{"name": "unit", "conclusion": "success"}]
        stored["mergeable_state"] = "clean"
        cache.store(self.dir, HEAD, BASE, ENV, stored)
        live = {
            "review_status": "CHANGES_REQUESTED",
            "check_runs": [{"name": "unit", "conclusion": "failure"}],
            "mergeable_state": "dirty",
        }
        combined = cache.combine(self.dir, HEAD, BASE, ENV, live)
        self.assertEqual(combined["cache"]["status"], "hit")
        self.assertNotIn("review_status", combined["immutable_evidence"])
        self.assertEqual(combined["volatile"]["review_status"], "CHANGES_REQUESTED")
        self.assertEqual(combined["volatile"]["check_runs"][0]["conclusion"], "failure")
        self.assertEqual(combined["volatile"]["mergeable_state"], "dirty")
        self.assertEqual(combined["volatile"]["source"], "live")

    def test_volatile_only_cache_entry_is_not_a_hit(self):
        path = cache.cache_path(self.dir, HEAD, BASE, ENV)
        Path(self.dir).mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "schema_version": 1,
            "head_sha": HEAD,
            "base_sha": BASE,
            "environment_fingerprint": ENV,
            "complete": True,
            "failed": False,
            "immutable_evidence": {
                "review_status": "APPROVED",
                "mergeable_state": "clean",
            },
        }), encoding="utf-8")
        result = cache.lookup(self.dir, HEAD, BASE, ENV)
        self.assertEqual(result["status"], "invalid")
        self.assertIsNone(result["immutable_evidence"])

    def test_store_writes_private_cache_files(self):
        path = cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_store_does_not_chmod_an_existing_cache_directory(self):
        if os.name != "posix":
            self.skipTest("POSIX directory modes only")
        Path(self.dir).chmod(0o755)
        cache.store(self.dir, HEAD, BASE, ENV, EVIDENCE)
        self.assertEqual(Path(self.dir).stat().st_mode & 0o777, 0o755)

    def test_store_sets_private_mode_on_a_new_cache_directory(self):
        if os.name != "posix":
            self.skipTest("POSIX directory modes only")
        fresh = Path(self.dir) / "new-cache"
        cache.store(fresh, HEAD, BASE, ENV, EVIDENCE)
        self.assertEqual(fresh.stat().st_mode & 0o777, 0o700)

    def test_stale_cached_volatile_fields_are_stripped_on_lookup(self):
        path = cache.cache_path(self.dir, HEAD, BASE, ENV)
        Path(self.dir).mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "schema_version": 1,
            "head_sha": HEAD,
            "base_sha": BASE,
            "environment_fingerprint": ENV,
            "complete": True,
            "failed": False,
            "immutable_evidence": {
                "green": "pass",
                "review_status": "APPROVED",
                "mergeable_state": "clean",
            },
        }), encoding="utf-8")
        result = cache.lookup(self.dir, HEAD, BASE, ENV)
        self.assertEqual(result["status"], "hit")
        self.assertNotIn("review_status", result["immutable_evidence"])
        self.assertNotIn("mergeable_state", result["immutable_evidence"])

    def test_nested_volatile_fields_are_stripped(self):
        stored = dict(EVIDENCE)
        stored["sections"] = {
            "reviews": [{"state": "APPROVED"}],
            "check_runs": [{"name": "unit"}],
            "notes": "keep",
        }
        stored["pr"] = {"mergeable_state": "clean", "title": "fix"}
        stored["updated_at"] = "2026-12-01T00:00:00Z"
        stored["etag"] = "abc"
        cache.store(self.dir, HEAD, BASE, ENV, stored)
        result = cache.lookup(self.dir, HEAD, BASE, ENV)
        evidence = result["immutable_evidence"]
        self.assertEqual(result["status"], "hit")
        self.assertNotIn("reviews", evidence.get("sections", {}))
        self.assertNotIn("check_runs", evidence.get("sections", {}))
        self.assertEqual(evidence["sections"]["notes"], "keep")
        self.assertNotIn("mergeable_state", evidence.get("pr", {}))
        self.assertEqual(evidence["pr"]["title"], "fix")
        self.assertNotIn("updated_at", evidence)
        self.assertNotIn("etag", evidence)

    def test_raw_snapshot_is_rejected_as_verification_evidence(self):
        snapshot = {
            "schema_version": 1,
            "sampled_head_sha": HEAD,
            "collection_complete": True,
            "pr": {"mergeable_state": "clean"},
            "sections": {"reviews": [], "check_runs": []},
        }
        with self.assertRaisesRegex(cache.CacheError, "snapshots"):
            cache.store(self.dir, HEAD, BASE, ENV, snapshot)


if __name__ == "__main__":
    unittest.main()
