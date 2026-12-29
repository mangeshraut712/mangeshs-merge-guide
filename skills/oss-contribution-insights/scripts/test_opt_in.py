"""Check the skill's activation policy without starting a model."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OptIn(unittest.TestCase):
    def test_explicit_lite_only(self):
        policy = (ROOT / "agents/openai.yaml").read_text()
        self.assertIn("policy:\n  allow_implicit_invocation: false", policy)
        self.assertEqual(policy.count("allow_implicit_invocation:"), 1)
        self.assertIn("$oss-contribution-insights", policy)
        guide = (ROOT / "SKILL.md").read_text()
        for text in ("explicitly invoke", "Lite by default", "Never spawn subagents"):
            self.assertIn(text, guide)
        self.assertIn("--no-subagents", (ROOT / "references/runtime.md").read_text())

    def test_lite_routes_keep_live_gates(self):
        entry = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(entry.encode()), 1800)
        self.assertIn("Offline replay:", entry)
        self.assertIn("800 characters", entry)
        for required in ("--overlap", "--collect", "authorization", "unresolved threads",
                         "tested head", "Missing evidence blocks merge", "attribution"):
            self.assertIn(required, entry)

    def test_finish_requires_tree_verification_before_attribution(self):
        phase = subprocess.check_output(
            [sys.executable, str(ROOT / "scripts/focus.py"), "guide", "finish"],
            text=True,
        )
        verify = "pr_brief.py OWNER/REPO PR --verify ISSUE BASE_BRANCH HEAD_SHA"
        self.assertLess(phase.index(verify), phase.index("journey.py receipt"))
        self.assertIn("identical tested and merged trees", phase)
        self.assertIn("On mismatch or missing evidence stop", phase)
        self.assertIn("Current role cannot prove past authority", phase)
        self.assertIn("Never post automatically", phase)
