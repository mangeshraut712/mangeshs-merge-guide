# Evidence method and contribution ledger

## Collect a defensible inventory

State the account, contribution types, repositories/namespaces included or excluded, date range, exact query, UTC snapshot time, pagination, and coverage limits. “Every contribution” can include authored PRs, issues, reviews, direct commits, and own-repository work: enumerate those separately when requested and permitted. An authored-upstream-PR query does not establish completeness for those other categories. Do not silently rename a PR-only inventory “all GitHub contributions.”

Use all accessible relevant outcomes in the agreed scope rather than only wins. If only a sample is practical, label its selection. Check search result ceilings, per-page totals, incomplete flags, unique IDs, and discussion pagination. See [incremental maintenance](maintenance.md) for growth beyond search caps. Keep held/inaccessible records and collection errors explicit, not zero-filled or omitted. Do not re-read a held source to fill a gap without current authorization.

For a specific PR, inspect its metadata, current head and base, diff, linked issue, reviews, inline comments, discussion, and checks. Read current repository policy before acting on a historical case. A complete inventory and discussion assessment is not a complete code audit or a rerun of every test suite.

Record evidence provenance: author claim, CI/check output, automated or AI-assisted review, verified maintainer statement, independently reproduced test, or verified landed commit. Preserve unknown identity and automation status. A different account, reviewer badge, or positive review alone does not prove a human maintainer ran the tests. Prefer exact comment permalinks for review claims. Treat any old ledger wording about “human feedback” as historical classification, not verified actor identity.

For daily contribution targets, read the GitHub contribution calendar bucket for the requested date and report its activity types and observation time. A query spanning the user’s local day can expose adjacent calendar buckets. Select by returned date and label the calendar basis. Report authored PR counts and confirmed upstream merges separately. Keep a shortfall visible and use it to prioritize substantive work.

## Separate lifecycle, disposition, and quality

Keep three independent dimensions:

1. **Lifecycle:** `github_merged`, `open`, or `closed_without_github_merge`, based on native metadata.
2. **Disposition:** full credited landing elsewhere; partial incorporation; superseded/duplicate; explicit withdrawal; documented rejection/out-of-scope; inferred reason; explicit stale closure; or unresolved. Keep the evidence and confidence for each reason.
3. **Post-landing quality:** unknown, no known correction in checked sources, correction reported, correction verified, reverted, or repaired. Do not erase a genuine merge because a later defect is reported, or let a merge badge hide the defect. Absence of reports is not proof of correctness.

For an outside landing, verify equivalent code in the destination commit/PR and contributor credit. If only a comment claims landing, say “reported landing; destination not verified.” Distinguish full and partial incorporation, record the final scope, and credit maintainer follow-ups. Link ports/backports and destination PRs so the same change is not double-counted. PR-record totals are not necessarily unique fixes.

Do not infer rejection from closure, infer cause from timing, or spread a cohort-level statement to every PR in a repository. Explicitly distinguish direct evidence, bounded inference, and unresolved explanation. Keep native merges, additional full landings, partial credit, and a goal-specific company allowlist separate. Organization account type is not evidence of company eligibility.

## Preserve a usable per-PR ledger

The bundled `assets/example-ledger.json` contains synthetic `metadata` and `records` for a smoke test. Store real evidence in an authorized private location. Query ledgers with `scripts/ledger.py` rather than loading them wholesale.

Use one current record per immutable `pull_request_node_id`; retain canonical `url`, `repository`, and `number` for navigation. Keep `issue_id` (REST issue identity) distinct from `pull_request_id` (REST PR identity); unknown IDs stay null. Keep renamed/moved repository aliases associated with the immutable ID.

Preserve existing fields and annotations. Important baseline fields include:

- `author`, `title`, `created_at`, `updated_at`, `closed_at`, `merged_at`.
- `github_lifecycle`, `disposition`, `disposition_confidence`.
- `discussion_coverage`, `discussion_entry_count`.
- `merge_commit_sha`, `landing_commit_url`, `landing_commit_sha`, `verified_credit`.
- `research_note`, `evidence_urls`; optional owner/account and explicitly scoped goal fields.

Add structured observations when useful rather than replacing history with a single favorable summary:

```json
{
  "observed_at": "UTC snapshot timestamp",
  "sampled_head_sha": null,
  "positive": {
    "observation": "A directly supported strength",
    "evidence_urls": [],
    "source_kind": "verified_test | reported_test | comment | commit | check",
    "confidence": "direct | supported_inference | unverified"
  },
  "improvement": {
    "feedback": "Specific friction or review request",
    "evidence_urls": [],
    "change_made": null,
    "verification": null,
    "status": "proposed | implemented_unverified | verified | not_applicable"
  },
  "verification": {
    "base_sha": null,
    "tested_head_sha": null,
    "red": "not_run",
    "green": "not_run",
    "mutation": "not_run",
    "required_checks": "unknown",
    "commands_and_results": []
  },
  "post_landing": {
    "status": "unknown",
    "checked_at": null,
    "evidence_urls": [],
    "correction_or_revert_url": null
  },
  "related_contributions": [],
  "interpretation": null,
  "next_experiment": null,
  "next_action": null,
  "blocker": null
}
```

Store dynamic ledgers only in an authorized private task location. Do not publish account-wide retrospectives or private feedback upstream by default. Keep secrets and unnecessary personal data out. If maintaining a historical event log, keep it separate from the one-row-per-PR current view and deduplicate events by source identity/version.

## Analyze and report without overclaiming

For each pattern, identify distinct PRs and repositories, counterexamples, confounding context, and what is independently verified. Separate observation → interpretation → next experiment. Report the strongest demonstrated positive, the improvement made, remaining friction, and a concrete action. Do not convert a plausible test into proven regression detection or credit all final quality to the original patch.

Measure useful outcomes when available: substantive review response, requested versus unnecessary revision, verification gaps closed, and post-merge corrections. Do not reward comment counts, PR volume, or repeated pings. Acceptance rate is descriptive only with a justified complete denominator, observation window and clearly separated open work; this history supports no causal effect or acceptance probability.

When a target organization still has no merges, do not report raw open-PR volume as progress. Classify each open PR as `author-actionable` (conflict, unanswered change request, or a real failing test), `maintainer-gated` (first review, re-review, fork-workflow approval, deploy authorization, CLA confirmation), or `archived/stale` (archived repository, or no human outside merge in the last six months with a backlog of outside PRs). Keep those three counts separate.

## Read-only helpers

- `collect_pr_evidence.py OWNER/REPO NUMBER --output NEW_PATH` uses authenticated `gh api --method GET`. It collects PR metadata, paginated comments/reviews/commits, and check-runs/statuses for a sampled head. An initial failure creates no file; later failures save a marked partial result with nonzero status. A head change during collection is flagged. Commit-list length is checked against PR metadata because pagination can still cap the endpoint at 250 commits; incomplete or unknown coverage is marked partial. It does not fetch policy, diffs, check logs, or independently verify reported tests. Use an available connector when `gh` authentication is absent; do not change credentials just for the helper.
- `open_pr_triage.py --author LOGIN` runs read-only `gh api graphql` search queries for the author's open PRs (excluding repositories they own unless `--include-own`) and buckets each by the next actor: merge conflict, unanswered change request, failing checks, approved, awaiting re-review, awaiting first review, draft, archived repository. If search repeats a PR, changes its count between pages or returns a different number of PRs than advertised, triage stops before writing a report. Retry the search or use `--owner` to narrow it to one organization. A change request counts as answered when a later commit, author conversation comment or submitted author review exists. This is an activity hint; it does not establish that the requested changes were made. Commit dates come from the author's machine. Each PR also carries `noise` signals: two or more of the last 30 commits merging its base branch, or two or more author conversation comments since the last human reply or review (bots ignored). Author reviews do not add conversation-noise counts. A blank or scanner-only check rollup is not treated as green: the helper inspects exact-head workflow runs and classifies `approval_required`, expired approval (failure with 0 jobs about 30 days after creation), `zero_job_failure`, `startup_failure`, deploy authorization, `scanner_only`, no hosted run, or an unavailable lookup. `--output` writes a new 0600 JSON file and never overwrites. It does not read diffs, logs or review text; open the PR before acting on its bucket.
- `issue_claims.py OWNER/REPO ISSUE --me LOGIN` uses read-only `gh api --method GET` on the issue, its comments and its timeline. It reports assignees other than you (logins compared case-insensitively), open PRs by others that say they fix the issue, open PRs that only mention it, PRs linked from the Development sidebar (REST does not say which), offers or reported candidate fix branches with GitHub compare/tree links in the issue description or comments (comment offers indicate whether a maintainer commented later; description offers do not infer edit/reply timing), labels such as `triage` or `blocked`, and a milestone. Exit status is 0 when nothing suggests someone else has it, 1 when something does, and 2 when GitHub could not be read. Offer detection is a phrase match, so read the issue description and discussion before deciding. Reported patches include bounded first-person phrases such as “I have prepared a fix” or “I’ve put together a fix” paired with a GitHub tree/compare link or an explicitly labeled `owner/repo:branch` reference. Shorthand references are rendered as GitHub tree links; this does not verify that the branch exists or that its patch works. Diagnostic-only reports and bare branch references are not sufficient. The phrase and reference are matched within the same body, so unrelated references can still require manual interpretation. A clear helper result means no recognized evidence was found, not proof that nobody intends to contribute or that no existing PR fixes the behavior. It does not perform a semantic duplicate search; use [the existing-fix check](contributor-playbook.md#check-for-an-existing-fix) before coding.
- `noise_check.py SNAPSHOT...` reads snapshots saved by `collect_pr_evidence.py` and makes no network calls. It counts merge commits whose subject merges the PR's base branch and the author's trailing comments, issue comments, review comments and reviews, with no later human reply (bots are ignored). It flags each when there are two or more, and counts nudge phrases such as "ping" or "any update". It also flags a nudge posted while the PR is waiting only on first human review or maintainer CI approval. It also flags commits whose linked GitHub account is not the PR author's, or is missing (bot commits are ignored); inspect whether these are legitimate collaborator commits or an identity/configuration problem; the flag alone does not establish the cause. Exit status is 1 when anything is flagged and 2 for an unreadable or non-snapshot file. Missing or errored sections are listed as incomplete.
- `merge_stats.py --author LOGIN [--exclude-owner OWNER] [--since YYYY-MM-DD] [--json]` uses read-only `gh api --method GET search/issues` to summarize merged PRs outside the author's own repositories: days to merge, merges per repository, comment counts against merge time, and how many open PRs are older than the slowest merge, listing the ten oldest. Search returns at most 1000 results, so it stops with an error rather than reporting a partial total. It does not see review rounds or CI.
- `pr_inbox.py --from-triage PATH` or `--author LOGIN` maps the existing triage report into actionable review, CI failures, maintainer-only gates, archived repositories, or unknown/incomplete. Incomplete or unknown rows stay out of any ready/clean claim. Details: [core engine helpers](core-engine.md).
- `collect_pr_batch.py` reuses `collect_pr_evidence.py` for several PRs. It parallelizes at most four independent repositories and keeps same-repository jobs serial. `--benchmark` compares serial and parallel gate fingerprints for four exact heads and prints the measured times from that run.
- `verification_cache.py` stores immutable test evidence under `(head_sha, base_sha, environment_fingerprint)`. Head, base, environment, incomplete, failed or corrupt data invalidate the entry. Volatile review, check and mergeable signals are always refreshed separately.
- `merge_readiness.py SNAPSHOT --require CHECK` fails closed on stale or dismissed approvals, partial pagination, missing/neutral/pending/`action_required` checks, and unresolved threads.
- `ci_bottleneck.py RUNS.json` measures queue wait versus execution and separates fork approval, zero-job failures, infrastructure faults and test failures.
- `review_fix_map.py FINDINGS.json` maps each review finding to a regression test and before/after receipt. Maintainer-only gates are never author-fixable. Missing proof fails closed.
- `duplicate_pr_detector.py PRS.json` suggests superseded or declined-scope PRs with provenance. It is advisory only and never closes a pull request. Viable waiting PRs are preserved.
- `batch_handoff.py PLAN.json` checks single-owner repository locks, serial sibling PRs, collisions and stale bases. Automatic publishing and quota-driven tasks are rejected.
- `contribution_report.py DATASET.json` deduplicates credits by stable IDs, separates `main`/`master` landings from pending work, and reports coverage limitations. Details: [workflow helpers](workflow-release.md).
- `ledger.py summary PATH` validates record identities and computes descriptive totals. It reports recorded coverage, not independent verification of the underlying claims.
- `ledger.py show PATH --repository OWNER/REPO --number N` extracts one local row.
- `ledger.py diff OLD NEW --output NEW_PATH` compares local snapshots without altering either, preserving added, changed, and absent records. An absent record is a reconciliation warning, not permission to delete it. Output files must be new; none are overwritten.

New helper output files use exclusive creation and owner-only mode `0600` on POSIX. Windows uses different ACL semantics; verify the destination access controls there before storing private evidence. These helpers do not configure Windows ACLs.
