"""Synthetic tests for bounded local reads and validation."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

from focus import main


class FocusTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.source = Path(root.name) / "one.py"
        self.source.write_text(
            "raise AssertionError('must never execute')\n"
            "class Box:\n    @property\n    def price(self):\n        return 12\n"
            "async def other():\n    pass\n"
        )

    def invoke(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = main(list(args))
        return result, stream.getvalue()

    def cycle(self, *cmd, term="Box"):
        from unittest.mock import patch

        with patch("focus.branch_report", return_value="## main"):
            return self.invoke("cycle", term, str(self.source), "--", *cmd)

    def test_opt_in_success_preview(self):
        from unittest.mock import patch

        with patch("focus.branch_report", return_value="## main"):
            args = [
                "Box",
                str(self.source),
                "--",
                sys.executable,
                "-c",
                "print('error but exit zero')",
            ]
            self.assertNotIn("error but exit zero", self.invoke("cycle", *args)[1])
            code, text = self.invoke("cycle", "--show", *args)
            self.assertEqual(code, 0)
            self.assertIn("error but exit zero", text)
            self.assertIn("exit 0", text)

    def test_long_success_is_marked(self):
        from unittest.mock import patch

        with patch("focus.branch_report", return_value="## main"):
            code, text = self.invoke(
                "cycle",
                "--show",
                "Box",
                str(self.source),
                "--",
                sys.executable,
                "-c",
                "print('a'*20000+'end')",
            )
            self.assertEqual(code, 3)
            self.assertIn("[truncated]", text)
            self.assertIn("end", text)
            self.assertLessEqual(len(text), 600)

    def test_only_unique_literal_tracked_basename(self):
        from unittest.mock import patch

        from focus import inspect_path

        name = Path("one.py")
        with patch("focus.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = str(self.source) + "\0"
            self.assertEqual(inspect_path(name), self.source)
            self.assertEqual(inspect_path(Path("wrong/one.py")), Path("wrong/one.py"))
            self.assertEqual(inspect_path(Path("*.py")), Path("*.py"))
            self.assertEqual(run.call_count, 1)
            run.return_value.stdout = "a/one.py\0b/one.py\0"
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                inspect_path(name)

    def test_basename_is_not_rewritten_in_commands(self):
        from unittest.mock import patch

        with (
            patch("focus.branch_report", return_value="## main"),
            patch("focus.inspect_path", return_value=self.source),
        ):
            code, out = self.invoke(
                "cycle",
                "Box",
                "one.py",
                "--",
                sys.executable,
                "-c",
                "import sys;assert sys.argv[-1]=='one.py'",
                "one.py",
            )
            self.assertEqual(code, 0)
            self.assertIn("2:class Box", out)

    def test_combines_source_and_validation(self):
        ok = [sys.executable, "-c", "print('8 passed in 0.4s')"]
        code, text = self.cycle(*ok, "--then", *ok)
        self.assertEqual(code, 0)
        for marker in ["## main", "2:class Box", "exit 0 for 2/2", "2: 8 passed"]:
            self.assertIn(marker, text)
        self.assertLessEqual(len(text), 600)

    def test_truncated_source_keeps_failure_and_stops(self):
        self.source.write_text("Box = 42\n" * 300)
        code, text = self.cycle(
            sys.executable,
            "-c",
            "print('x'*700+'failure');exit(17)",
            "--then",
            "not-executable",
        )
        self.assertEqual(code, 17)
        self.assertIn("check 1/2 exit 17", text)
        self.assertIn("failure", text)
        self.assertIn("[truncated]", text)
        self.assertLessEqual(len(text), 600)

    def test_cycle_marks_incomplete_preview_on_success(self):
        self.source.write_text("Box = 1\n" * 100)
        code, text = self.cycle(sys.executable, "-c", "pass")
        self.assertEqual(code, 3)
        self.assertIn("exit 0", text)
        self.assertIn("[truncated]", text)

    def test_cycle_requires_source_and_explicit_separator(self):
        for args in [
            ("cycle", "Box", str(self.source)),
            ("cycle", "X", "--", "git"),
            ("cycle", "X", str(self.source), "--"),
        ]:
            self.assertEqual(self.invoke(*args)[0], 2)

    def test_qualified_symbol_includes_decorator(self):
        code, out = self.invoke("read", str(self.source), "Box.price")
        self.assertEqual(code, 0)
        self.assertIn("@property", out)
        self.assertNotIn("AssertionError", out)
        self.assertNotIn("other", out)

    def test_map_and_range(self):
        self.assertIn("Box.price", self.invoke("read", str(self.source))[1])
        self.assertIn("other", self.invoke("read", str(self.source), "6-6")[1])
        self.assertEqual(self.invoke("read", str(self.source), "7-3")[0], 2)

    def test_missing_and_duplicate(self):
        self.assertEqual(self.invoke("read", str(self.source), "gone")[0], 2)
        self.source.write_text("def x(): pass\ndef x(): pass\n")
        self.assertEqual(self.invoke("read", str(self.source), "x")[0], 2)

    def test_truncation_is_visible(self):
        self.source.write_text("#" + "🙂" * 1000, encoding="utf-8")
        code, out = self.invoke("--limit", "120", "read", str(self.source), "1-1")
        self.assertEqual(code, 3)
        self.assertIn("truncated", out)
        self.assertLessEqual(len(out), 120)

    def test_quiet_success_and_skip_count(self):
        code, out = self.invoke(
            "check",
            "--",
            sys.executable,
            "-c",
            "print('log'*3000);print('7 passed, 1 skipped in 1.2s')",
        )
        self.assertEqual(code, 0)
        self.assertIn("1 skipped", out)
        self.assertNotIn("log", out)

    def test_failure_tail_stops_chain(self):
        code, out = self.invoke(
            "--limit",
            "150",
            "check",
            "--",
            sys.executable,
            "-c",
            "print('x'*5000);print('OOPS');exit(7)",
            "--then",
            sys.executable,
            "-c",
            "print('unreachable')",
        )
        self.assertEqual(code, 7)
        self.assertLessEqual(len(out), 150)
        self.assertIn("OOPS", out)
        self.assertIn("truncated", out)

    def test_all_pass_and_argv_literal(self):
        code, out = self.invoke(
            "check",
            "--",
            sys.executable,
            "-c",
            "import sys;assert sys.argv[1]=='$HOME'",
            "$HOME",
            "--then",
            sys.executable,
            "-c",
            "pass",
        )
        self.assertEqual(code, 0)
        self.assertIn("2/2", out)

    def test_bad_commands(self):
        for args in ([], ["--then"], ["no-such-program-focus-abc"]):
            self.assertNotEqual(self.invoke("check", "--", *args)[0], 0)


class ScanTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.one = self.root / "one.py"
        self.two = self.root / "two.md"
        self.one.write_text("raise AssertionError()\n" + "PRICE = 12\n" * 30000)
        self.two.write_text("### Notes\nOnly one price here\n")

    def invoke(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = main(list(args))
        return code, stream.getvalue()

    def test_multi_file_shared_limit(self):
        status, out = self.invoke(
            "--limit", "370", "scan", "price", str(self.one), str(self.two)
        )
        self.assertEqual(status, 3)
        self.assertLessEqual(len(out), 370)
        self.assertIn("30000", out)
        self.assertIn("2:PRICE", out)
        self.assertIn("2:Only one price here", out)
        self.assertIn("truncated", out)
        self.assertNotIn("AssertionError", out)

    def test_long_line_and_literal_metacharacters(self):
        self.two.write_text("x" * 4000 + "price[0]" + "z" * 4000)
        code, out = self.invoke("scan", "price[0]", str(self.two))
        self.assertEqual(code, 3)
        self.assertIn("price[0]", out)
        self.assertLessEqual(len(out), 600)

    def test_absent_or_bad_input(self):
        code, out = self.invoke("scan", "unrelated", str(self.two))
        self.assertEqual(code, 0)
        self.assertIn("0 hits", out)
        self.assertEqual(self.invoke("scan", "", str(self.two))[0], 2)
        self.assertEqual(self.invoke("scan", "abc", str(self.root / "gone"))[0], 2)

    def test_range_does_not_materialize_whole_file(self):
        from unittest.mock import patch

        with patch.object(Path, "read_text", side_effect=AssertionError):
            code, out = self.invoke("read", str(self.one), "2-3", "1-1")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("[2-3]"))
        self.assertIn("AssertionError", out)

    def test_read_range_beyond_end(self):
        self.assertEqual(self.invoke("read", str(self.two), "1-3")[0], 2)
