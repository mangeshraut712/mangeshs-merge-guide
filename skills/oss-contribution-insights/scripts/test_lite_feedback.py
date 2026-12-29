"""Local tests for the standalone Lite skill. No network or model calls."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pr_brief

FOCUS = Path(__file__).resolve().with_name("focus.py")


class Lite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def cli(self, *argv):
        return subprocess.run(
            [sys.executable, str(FOCUS), *argv],
            cwd=self.root,
            check=False,
            capture_output=True,
            text=True,
        )

    def test_narrow_console_keeps_status(self):
        (self.root / "unicode.txt").write_text("🙂\n", encoding="utf-8")
        with patch.dict(os.environ, {"PYTHONIOENCODING": "cp1252:strict"}):
            result = self.cli("read", "unicode.txt", "1-1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("?", result.stdout)

    def test_many_success_lines(self):
        result = self.cli(
            "check",
            "--fail-dir",
            ".",
            "--",
            sys.executable,
            "-c",
            "print('RAW\\n'*40000);print('189 passed, 2 skipped, 3 warnings in 2.4s')",
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("189 passed, 2 skipped, 3 warnings", result.stdout)
        self.assertNotIn("RAW", result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_known_test_summaries(self):
        for output, expected in [
            ("Ran 72 tests in 1.0s\n\nOK (skipped=2)", "72 tests"),
            ("# tests 22\n# pass 21\n# fail 0\n# skipped 1", "skipped 1"),
            ("7 passed, 2 skipped, 1 warning in 1.4s", "1 warning"),
        ]:
            result = self.cli("check", "--", sys.executable, "-c", f"print({output!r})")
            self.assertEqual(result.returncode, 0)
            self.assertIn(expected, result.stdout)

    def test_failure_only_log(self):
        result = self.cli(
            "check",
            "--fail-dir",
            ".",
            "--",
            sys.executable,
            "-c",
            "print('begin');print('x'*80000);print('end');exit(9)",
        )
        self.assertEqual(result.returncode, 9)
        self.assertLessEqual(len(result.stdout), 600)
        self.assertIn("end", result.stdout)
        (log,) = self.root.glob("*.log")
        self.assertIn(log.name, result.stdout)
        self.assertTrue(log.read_text().startswith("begin"))
        if os.name == "posix":
            self.assertEqual(log.stat().st_mode & 0o077, 0)

    def test_default_does_not_keep_raw_failure(self):
        result = self.cli(
            "check", "--", sys.executable, "-c", "print('x'*80000);exit(1)"
        )
        self.assertEqual(result.returncode, 1)
        self.assertLessEqual(len(result.stdout), 600)
        self.assertFalse(list(self.root.iterdir()))

    def test_phase_budgets(self):
        for name in ("discover", "inspect", "test", "review", "resume", "finish"):
            result = self.cli("guide", name)
            self.assertEqual(result.returncode, 0)
            self.assertIn("## " + name, result.stdout)
            self.assertLessEqual(len(result.stdout), 600)
            self.assertEqual(result.stdout.count("## "), 1)

    def test_revision_checkpoint(self):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=self.root, text=True
            ).strip()

        git("init", "-q")

        def commit():
            git(
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "user.name=Fixture",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "fixture",
                "--allow-empty",
            )

        commit()
        base = git("rev-parse", "HEAD")
        commit()
        key = ["owner/project#6", base, "python3.12"]

        def read(*k):
            return self.cli("checkpoint", *k).stdout

        self.assertIn("miss", read(*key))
        note = "model.py parse / tests/test_model.py"
        self.assertIn("saved", read(*key, "--save", note))
        self.assertIn(note, read(*key))
        self.assertNotIn(note, read(*key[:-1], "python3.11"))
        self.assertNotIn(note, read("owner/project#7", *key[1:]))
        self.assertNotIn(note, read(key[0], git("rev-parse", "HEAD"), key[2]))
        (self.root / "changed").touch()
        self.assertNotIn(note, read(*key))
        (self.root / "changed").unlink()
        commit()
        self.assertNotIn(note, read(*key))

    @patch("pr_brief.gh")
    def test_overlap_in_later_page(self, api):
        api.return_value = [
            [{"number": 9, "title": "#620", "body": None}],
            [
                {"number": 8, "title": "fix", "body": "Closes #62"},
                {"number": 4, "title": "Empty load", "body": ""},
            ],
        ]
        result = pr_brief.overlap("x/y", 62, "empty")
        self.assertEqual(result["scanned"], 3)
        self.assertEqual(result["matches"], [8, 4])
        self.assertIn("--paginate", api.call_args.args)
        self.assertIn("--slurp", api.call_args.args)

    @patch("pr_brief.gh")
    def test_unknown_overlap_never_claims_clear(self, api):
        for api.return_value in ([], [None], [[{}]]):
            with self.assertRaises((ValueError, KeyError, TypeError)):
                pr_brief.overlap("x/y", 2, "cache")
