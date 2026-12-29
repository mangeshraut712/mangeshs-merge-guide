# Contribution details


1. Check [scope and eligibility](field-tested-decisions.md#pre-pr-gates), recent fixes, offers to work, assignments, CLA and [overlapping changes](contributor-playbook.md#check-for-an-existing-fix). Recheck before publication. Stop if covered, unwanted or prohibited.
2. Use the supported base and real entry point. Reproduce the failure, test the smallest fix and an unchanged neighbor, run required checks and review the diff independently. Follow [validation](validation.md#reproduction-and-final-validation) for patches and the [C/C++ guide](c-cpp-contributions.md) where relevant. Verify identity, sign-offs and files before pushing. Never force-push during review.
3. For existing PRs read [latest feedback](maintenance.md#review-follow-up-before-editing) before editing. Respect requests to leave a branch alone. Match each concern to proof. Recheck scope and approvals on changes. Before updating a waiting PR run `scripts/noise_check.py` and follow the [follow-up ceiling](field-tested-decisions.md#follow-up-ceiling). Flag attribution mismatches before any rewrite.
4. Before merge verify current base and head, permissions, actual branch rules, required approvals, [CI](validation.md#read-a-hosted-ci-receipt), conflicts, blocking requests and unresolved threads including outdated ones. Complete pagination. Missing data, blank CI and scanner-only results cannot prove readiness. Use the expected head and verify the merged commit and destination.
5. Follow the template, draft policy and disclosure rules. Summarize target, fix, local and hosted evidence, unrun checks, blocker and next owner. Explain terms for beginners. Resume on substantive changes.

## Fallbacks

Batch connected GitHub reads. When discovering tools, filter by exact service and action first. Inspect only matching argument schemas. Return the few fields needed for the decision. Keep raw responses private.

Start with changed paths, relevant symbols and the failing assertion. Read mandatory instructions in full. For optional long files use line ranges. Keep passing logs to a count and exit code. Expand on ambiguity, failure or incomplete coverage. Reuse local proof only for identical inputs, revisions and environment. Refresh live gates.

For missing public checks run `python3 scripts/public_checks.py OWNER/REPO BASE_BRANCH BASE_SHA HEAD_SHA --retries 3` from the skill folder. It sends public identifiers to GitHub and waits up to 90 seconds between reads in total. Verify statuses, reviews and rules separately. Prefer authenticated connector or CLI data. Use the browser only for UI tests or a missing decision. If opening a tab prints a full page automatically, start blank and navigate. Filter to the relevant panel and reuse the tab. Never infer approval from mergeability.

## Only for broader requests

- For a queue, start with `scripts/open_pr_triage.py --author LOGIN` (add `--include-own` for owned repositories) and address author-owned blockers first. Respect allowlists and project limits. Verify the selected PR directly.
- For onboarding or communication use the [playbook](contributor-playbook.md). For choosing projects use [merge lessons](lessons-from-merges.md) as historical evidence only.
- For tracking use the [private ledger](evidence-and-ledger.md) and [incremental refresh](maintenance.md#incremental-refresh). Keep observed results, interpretations and experiments separate. Record later corrections without erasing earlier outcomes. Bundled examples are synthetic.
- Find optional commands in the [helper catalog](helpers.md). Resolve scripts from this skill directory. For cross-session test reuse use the [verification cache](core-engine.md#incremental-verification-cache) with identical head, base and environment. Keep reviews, checks and mergeability live.
