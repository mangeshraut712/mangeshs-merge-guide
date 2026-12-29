---
name: oss-contribution-insights
description: Manual GitHub contribution workflow from organization to verified merge.
---

# Merge Guide 0.4.0

Only when users explicitly invoke this skill. Lite by default. Never spawn subagents, nested chats or background jobs.

Use Python helpers in `scripts/`. Start at the supplied stage. Load only the needed [phase](references/lite.md) with `focus.py guide discover|inspect|test|review|resume|finish`.

For an organization or repo without an issue, use discover. Recommend one fit with evidence. Respect the user’s selection and scope.

1. Read required instructions once. For Markdown use `focus.py --limit N docs --text FILE...` (external links become labels). Expand omissions. For optional reads use `docs FILE` then `read FILE START-END`. Batch scope, ownership, AI rules, claims and `pr_brief.py OWNER/REPO start`. Relay updates privately to the user once. Preserve edits.
2. Reproduce, fix minimally and test regression and neighbor. Recheck `pr_brief.py OWNER/REPO ISSUE --overlap TERM` before expensive checks and publication. Inspect matches and linked work. Run trusted checks with `focus.py check -- CMD --then CMD`. Review diff, identity, signoffs and templates.
3. Require authorization for publication and merge. Use `pr_brief.py OWNER/REPO PR --lite --collect` once with a long foreground wait. Verify live rules, permissions, approvals, conflicts, CI, feedback and unresolved threads including outdated ones. Paginate fully. Missing evidence blocks merge. Match tested head. Verify tree and closure via `PR --verify ISSUE BASE HEAD`.

No auto-claims, bypasses, force pushes or human attestations. No nudges during first review or CI approval. Otherwise run `noise_check.py` before any authorized follow-up. Report proof and gaps. For merged PRs use finish to verify attribution and celebrate privately.
