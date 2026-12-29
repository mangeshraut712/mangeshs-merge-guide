"""Release notices and compact Markdown reads use local fixtures only."""

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import focus
import pr_brief


class Docs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "guide.md"
        self.path.write_text(
            '# Intro\n[See](https://example.com/a) <img src="a" alt="badge">\n## Verify\nRead [policy](CONTRIBUTING.md).\n```sh\n# internal\necho "[copy](https://example.org)"\n```\nRun tests.\n',
            encoding="utf-8",
        )

    def invoke(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = focus.main([*args, str(self.path)])
        return code, output.getvalue()

    def test_index_skips_fenced_headings(self):
        code, out = self.invoke("docs")
        self.assertEqual(code, 0)
        self.assertIn("3:## Verify", out)
        self.assertNotIn("internal", out)
        self.assertNotIn("example", out)

    def test_prose_preserves_commands_and_local_links(self):
        code, out = self.invoke("docs", "--text")
        self.assertEqual(code, 0)
        for word in [
            "See",
            "badge",
            "CONTRIBUTING.md",
            "Run tests.",
            'echo "[copy](https://example.org)"',
        ]:
            self.assertIn(word, out)
        self.assertNotIn("example.com", out)

    def test_compact_limit_and_failure(self):
        code, out = self.invoke("--limit", "100", "docs", "--text")
        self.assertEqual(code, 3)
        self.assertTrue(out.rstrip().endswith("[truncated]"))
        self.assertLessEqual(len(out), 100)
        self.path.unlink()
        self.assertEqual(self.invoke("docs")[0], 2)

    def test_no_headings(self):
        self.path.write_text("Read instructions", encoding="utf-8")
        self.assertIn("no headings", self.invoke("docs")[1])


class Notice(unittest.TestCase):
    @patch("sys.argv", ["pr_brief.py", "org/project", "start"])
    @patch("pr_brief.scope", return_value={"permission": "READ"})
    def test_scope_retains_evidence_and_only_emits_new_release(self, scope):
        for notice in (None, "upgrade available"):
            buf = io.StringIO()
            with (
                patch("pr_brief.update_notice", return_value=notice),
                contextlib.redirect_stdout(buf),
            ):
                pr_brief.main()
            result = json.loads(buf.getvalue())
            self.assertEqual(result["permission"], "READ")
            self.assertEqual("update" in result, notice is not None)
            self.assertEqual(result.get("update"), notice)
        self.assertEqual(scope.call_count, 2)

    @patch.dict(os.environ, {"MERGE_GUIDE_NO_UPDATE_CHECK": "1"})
    @patch("subprocess.run")
    def test_opt_out(self, run):
        self.assertIsNone(pr_brief.update_notice())
        run.assert_not_called()

    @patch.dict(os.environ, {"MERGE_GUIDE_NO_UPDATE_CHECK": "0"})
    @patch("subprocess.run")
    def test_older_same_invalid_and_new(self, run):
        for version in ["v0.3.0", "v0.4.0", "v" + pr_brief.VERSION, "v0.4.1-rc.1", "v2.0.1 && bad", "n/a"]:
            run.return_value.stdout = version
            self.assertIsNone(pr_brief.update_notice())
        run.return_value.stdout = "v0.10.0\n"
        result = pr_brief.update_notice()
        self.assertIn("0.10.0", result)
        self.assertIn(pr_brief.VERSION, result)
        self.assertIn("24h", run.call_args.args[0])
        self.assertLessEqual(run.call_args.kwargs["timeout"], 3)

    @patch.dict(os.environ, {"MERGE_GUIDE_NO_UPDATE_CHECK": "0"})
    @patch("subprocess.run")
    def test_network_unavailable(self, run):
        for error in [
            FileNotFoundError(),
            subprocess.TimeoutExpired("gh", 2),
            subprocess.CalledProcessError(1, ["gh"]),
        ]:
            run.side_effect = error
            self.assertIsNone(pr_brief.update_notice())
