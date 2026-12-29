"""Check the skill's activation policy without starting a model."""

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
