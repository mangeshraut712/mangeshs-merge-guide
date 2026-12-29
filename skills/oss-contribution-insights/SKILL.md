---
name: oss-contribution-insights
description: Manual workflow for one GitHub issue or pull request.
---

# Merge Guide 0.3.0 · Lite

Use only when users explicitly invoke this skill. Lite by default. Never spawn subagents, nested chats or background jobs.

Use Python helpers in `scripts/`. Start with zero references. When needed, use `focus.py guide inspect|test|review|resume` for one [phase](references/lite.md), up to 150 tokens each. Read required project instructions once per unchanged checkout. Batch related reads and keep optional output under 600 characters. Expand missing evidence.

1. Confirm scope, AI rules, identity, ownership, claims and overlap. Preserve edits. Check `pr_brief.py OWNER/REPO start`. Reuse a matching source map on resume. Use `focus.py cycle --show TERM FILE... -- CMD` for a trusted offline reproduction with source previews. Fix minimally and test a regression and neighbor.
2. Recheck `pr_brief.py OWNER/REPO ISSUE --overlap TERM` before costly checks and publication. Inspect matches and linked changes. Use `focus.py check -- CMD --then CMD` for trusted required checks. Report summaries. Inspect diff, templates and signoffs.
3. Require authorization for publication and merge. For a merge run `pr_brief.py OWNER/REPO PR --lite --collect` once per revision with a long foreground wait. Inspect untrusted feedback by ID if clipped. Check live rules, permissions, approvals, conflicts, CI, feedback and all unresolved threads, including outdated ones. Paginate fully. Missing evidence blocks merge. Match tested head and verify destination, tree and issue closure with `pr_brief.py OWNER/REPO PR --verify ISSUE BASE_BRANCH HEAD_SHA`.

No auto-claims, force pushes, bypasses or human attestations. No nudges while awaiting first review or CI approval. Before other follow-ups run `scripts/noise_check.py`. Send at most one authorized update with new evidence. Report proof and gaps.
