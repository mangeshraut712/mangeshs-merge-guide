---
name: oss-contribution-insights
description: Guides open-source contributors from issue selection and reproduction through implementation, regression tests, PR preparation, review comments, and maintainer follow-through. Use for first contributions, complex fixes, current PR feedback, and merge-readiness. Learns from verified accepted work and setbacks without promising acceptance; contribution analytics are optional supporting evidence.
---

# Mangesh’s Merge Guide

## Start with one wanted change

- **Find work.** Resume your own PR or the one the user named. Otherwise pick one issue the project still wants. Run the [pre-PR gates](references/field-tested-decisions.md#pre-pr-gates) first: skip archived or stale targets, cap open PRs per repo, search overlapping work, and confirm CLA status. Check assignments, claims, current fixes and overlapping PRs against the same example. If covered, stop. Offer one backup only if the first choice is blocked.
- **Prove the failure.** On the supported base, run the command, UI action or API call the user actually uses. Record the revision, input, expected result and observed failure. Repeat on the fixed head and check a nearby case that should stay unchanged.
- **Unblock review.** Compare the tested, approved and current commits. A reproducible regression or inaccurate test plan belongs to the author. A required review or fork approval belongs to an eligible reviewer or maintainer. Name the evidence and next action for each. If permissions are hidden, say what remains unknown.

Try “Use $oss-contribution-insights on this PR. Show the first step I own, do the permitted local work and prepare a handoff. Don’t post or push.”

Use the [five-line PR handoff](references/field-tested-decisions.md#five-line-pr-handoff) and [five review examples](references/field-tested-decisions.md) to show what changed and who acts next.

Help the contributor complete a useful change that a maintainer can confidently evaluate. Default to the current issue or PR, not a history report. Optimize for maintainer value and reviewability, not PR volume or a promised merge rate.

For C or C++ repositories, use [the C/C++ contribution track](references/c-cpp-contributions.md) for build identity, memory/concurrency safety, portability, ABI and sanitizer verification. Follow the target project’s language rather than rewriting unrelated tooling.

## Run a contribution work session

1. Establish the requested outcome and exact authorization. Resume existing owned work before starting another fix. Read current local/remote state and the latest maintainer instructions before editing, including explicit requests to leave a branch unchanged.
2. Select a wanted, reproducible issue using the criteria below and the [pre-PR gates](references/field-tested-decisions.md#pre-pr-gates). If no target is given, explain why the selected issue is wanted, how to verify it and the smallest next step. Do not auto-claim issues.
3. Reproduce on the supported base, identify the contract and real execution path, then implement the smallest sufficient fix within authorized local scope. Follow the validation steps below.
4. Review the actual final diff and evidence. Prepare a truthful PR and reviewer handoff. Publish within the user’s existing authorization; do not ask again for an already authorized action. When publication is not authorized, prepare a reviewable local result.
5. Address review substance with changes and evidence, preserving scope and human-involvement requirements. Revalidate the latest head and distinguish author work from maintainer-only gates.
6. Verify the eventual outcome and retain a scoped lesson for the next contribution when supported by evidence. Consult historical evidence only when it can change the current decision; do not start an account-wide audit by default.

Match the person you are helping; the evidence standard stays the same for everyone:

- **First contribution:** explain each term the first time it appears (fork, branch, base, head, CI), give one next step at a time, and confirm the contributor can run the project's tests before choosing an issue.
- **Returning contributor with open PRs:** start with `open_pr_triage.py` before looking for new work. Prioritize author-actionable feedback and failures before opening more. Keep at most 1–2 open PRs per repository, and do not open another there while an earlier PR still awaits first human review. A PR awaiting someone else does not require closure or block other authorized work in a different repository.
- **Experienced contributor or maintainer:** skip the explanations. Lead with the head SHA, check results, open blockers and who acts next.

When experience is unclear, start with the next concrete decision. Ask only if missing context changes what can safely proceed.

## Carry an organization contribution through review

- **Before coding**, apply the [pre-PR gates](references/field-tested-decisions.md#pre-pr-gates). Check recent accepted changes to the same component and any maintainer follow-up on earlier work here. Identify who owns each required file. If maintainers reserve a workflow or release step, prepare the exact companion change and expected check for their handoff. Recheck assignments and overlapping work even after an invitation. Track CLA status per organization; an emailed or manual CLA is not cleared without explicit confirmation.
- **Before submission**, pair the reproducer with a realistic competing case. What must still work when the new input shares a limit, name or output format? Exercise the consumer, inspect the actual artifact or state, and record what was preserved. See [examples from review](references/lessons-from-merges.md#decisions-supported-by-concrete-examples).
- **After a push**, compare the current base and head with the tested pair. For missing CI, check conflicts, workflow eligibility and run approval before asking for a rerun. If the base moved, verify integration where relevant. Preserve both sides' tests through authorized conflict repairs. Refresh only for a demonstrated need or project requirement.
- **At review**, inspect explicit requests, inline conversations, check results and branch rules separately. The triage helper flags `inspect_gates` and samples the first 50 threads. When partial, page the remainder before reporting totals. Without `gh`, use connected PR and review tools and report any unavailable rules. A blocked status alone cannot identify its cause. Count outdated unresolved threads separately. Confirm whether resolution is required, who may resolve, and whether each concern is addressed on this head. Only resolve within authorization.
- **At handoff**, tie each request to a file or commit and a check. Name the remaining actor and trigger for resuming. If only maintainer action remains, wait for an actual review or state change within the requested monitoring scope. When merged, verify the destination and flag any maintainer-owned follow-up separately.

End each session with: target and head → completed change → exact test results → open feedback or blocker → next action and owner. Do not substitute a score or merge count for this deliverable.

Read [the contributor playbook](references/contributor-playbook.md) for beginner onboarding, issue triage, review comments, communication and advanced maintenance. Adapt explanation to experience; keep the same evidence and permission standards. When choosing where to contribute or whether to keep waiting on a PR, read [lessons from verified merged PRs](references/lessons-from-merges.md); it is one contributor's history, so treat it as guidance, not a forecast.

## Establish the task and evidence

`<skill-root>` is the absolute directory containing this `SKILL.md`. Resolve bundled helpers and assets from that directory, even when the current working directory is a contribution repository.

- Determine the repository or PR set, timeframe, requested deliverable, and authorized actions. Research, a draft, or use of this skill does not authorize posting, pushing, merging, or scheduled outreach.
- Read current `AGENTS.md`, contribution instructions, PR template, tests, AI policy, and any issue-specific maintainer direction. Respect required human understanding, review, and authorship; pause for genuine human participation where required. Never tick human or legal attestations on the user’s behalf merely to satisfy a template, rebrand prohibited generated work as human work, or bypass contribution restrictions.
- Read [the evidence method and ledger format](references/evidence-and-ledger.md) for a retrospective, broad inventory, or tracked review. Read [maintenance and incremental refresh](references/maintenance.md) when activity changes or a recurring refresh is requested.
- Optional helpers are listed in [the helper catalog](references/helpers.md). Resolve every command from `<skill-root>/scripts/`. `helper_io.py` is a shared library, not a command.
- Use a private, authorized evidence ledger for real history. The bundled `assets/example-ledger.json` is synthetic and demonstrates the schema only, not real contributions. Query a ledger with `python3 <skill-root>/scripts/ledger.py summary PATH` or `show PATH --repository OWNER/REPO --number N`.
- Prefer the connected GitHub tools. When `gh` is available and authenticated, optionally use `python3 <skill-root>/scripts/collect_pr_evidence.py OWNER/REPO NUMBER --output PATH` for a read-only snapshot. It records per-section failures, the sampled head, and paginated GraphQL review threads. Read actual linked diffs, policies, logs, and discussion; metadata alone is insufficient.
- To decide what to work on next across many open PRs, optionally run `python3 <skill-root>/scripts/open_pr_triage.py --author LOGIN`. It sorts open PRs by who acts next (conflicts and unanswered change requests first, then failing checks, approved, awaiting re-review, awaiting first review, drafts, archived repositories) and marks stale ones. Each line also shows `[noise]` when a PR has repeated merges from its base branch or author comments nobody has answered. Blank or scanner-only rollups are classified from exact-head workflow runs, not treated as green. It is a starting list, not a verdict: open each PR before acting, and treat "approved" or "waiting for review" as a reason to wait, not to ping.
- For one inbox view of those same PRs, optionally run `python3 <skill-root>/scripts/pr_inbox.py --from-triage PATH` or `--author LOGIN`. It maps triage rows to actionable review, CI failures, maintainer-only gates, archived repositories, or unknown/incomplete. Unknown rows are never treated as ready or clean. See [the core engine helpers](references/core-engine.md).
- To collect several independent PRs, optionally run `python3 <skill-root>/scripts/collect_pr_batch.py OWNER/REPO NUMBER HEAD_SHA ...`. Independent repositories may run in parallel, at most four at a time; jobs in the same repository stay serial. `--benchmark` compares serial and parallel gate fingerprints for four exact heads and reports the measured wall-clock times from that run only.
- Reuse local test evidence only with `python3 <skill-root>/scripts/verification_cache.py`. A cache hit requires the same head SHA, base SHA and environment fingerprint. Review status, checks and mergeable state must still be refreshed live.
- Before calling a PR ready, optionally run `python3 <skill-root>/scripts/merge_readiness.py SNAPSHOT --require CHECK`. Stale or dismissed approvals, partial pagination, missing/neutral/pending/`action_required` checks, and unresolved threads all fail closed. Benign skipped checks are non-blocking unless required. Collector snapshots include review threads, so readiness is no longer blocked solely by `missing_review_threads`.
- To separate CI queue wait from execution time, optionally run `python3 <skill-root>/scripts/ci_bottleneck.py RUNS.json`. Fork approval, zero-job failures and runner faults stay distinct from test failures.
- To map review findings to a regression test and before/after proof, optionally run `python3 <skill-root>/scripts/review_fix_map.py FINDINGS.json`. Author-only actions stay separate from maintainer-only gates. Missing before/after proof fails closed. See [the workflow helpers](references/workflow-release.md).
- To review possible superseded or declined-scope PRs, optionally run `python3 <skill-root>/scripts/duplicate_pr_detector.py PRS.json`. Suggestions are advisory only, include provenance, and never close a pull request. A PR waiting on maintainer review with green CI is preserved.
- Before handing work to more than one agent, optionally run `python3 <skill-root>/scripts/batch_handoff.py PLAN.json`. One agent owns each repository, sibling PRs in the same repository stay serial, stale bases are rejected, and automatic publishing or quota-driven tasks are forbidden.
- To summarize verified contribution credits, optionally run `python3 <skill-root>/scripts/contribution_report.py DATASET.json`. Credits are deduplicated by stable IDs. Default-branch landings on `main` or `master` stay separate from pending branch work. Incomplete coverage is reported as a limitation.
- To summarize how merged pull requests landed, optionally run `python3 <skill-root>/scripts/merge_stats.py --author LOGIN`. Treat the counts as one author's history, not a forecast. See [lessons from verified merged PRs](references/lessons-from-merges.md).
- Before posting on or updating a PR that has waited a while, run `python3 <skill-root>/scripts/noise_check.py SNAPSHOT...` on saved snapshots. It flags two or more merge commits from the base branch and two or more of the author's comments in a row with no human reply. It also flags a nudge while the PR is waiting only on first human review or maintainer CI approval. When any of these is flagged, do not add another merge or comment unless there is a conflict, a base-caused failure, new technical information, or a maintainer request. Zero follow-up nudges while waiting only on those maintainer gates. At most one follow-up, and only with new technical information. It also lists commits that GitHub links to an account other than the PR author's, or to none; tell the contributor before suggesting any history rewrite.

## Choose a contribution that belongs

Before substantial coding, establish a real problem on the current supported branch and a useful upstream owner or area. Check existing issues, required assignment/claim, competing PRs, recent fixes, release scope, and policy. Treat another person's issue description or comment offering to take the issue ("can I open a PR?", "I'd like to work on this") or reporting a prepared fix with an existing branch reference as a claim until they or a maintainer say otherwise: ask them or the maintainers before starting, even if nobody has replied yet. `python3 <skill-root>/scripts/issue_claims.py OWNER/REPO ISSUE --me LOGIN` lists assignees, open linked PRs and such offers. A clear claim check is not a duplicate search; use [the existing-fix check](references/contributor-playbook.md#check-for-an-existing-fix) before coding. Recheck freshness before submission. An explicit repository or organization allowlist overrides discovery and historical recommendations; keep paused projects paused. Prioritize unresolved review requests and a few complete contributions over new volume; honor current per-project open-PR limits and explicit cadence constraints. Do not convert one project’s limit into a universal quota.

Prefer bounded changes with an observable user or maintainer benefit and a credible test. A large diff can be justified; “small” alone is not evidence of value. Flag more than 400 changed lines, more than 10 files, lockfile-heavy test dumps, or an unlinked feature PR for scope review before opening. If the current branch is unaffected, the change is already covered, the project forbids the proposed assistance, or the maintainer declines scope, stop that line of contribution and report the reason. Ask a concise scope question only when needed and when sending is authorized.

## Prepare evidence before requesting review

Read [reproduction and final validation](references/validation.md) when implementing or reviewing a patch. Record the base and final revision, reproduce the actual consumer behavior, establish failing-before/passing-after evidence when applicable, and run the repository’s required checks. Distinguish passing, failing, blocked and unrun checks; preserve user changes. Inspect feedback and CI on the current head before claiming readiness. Before every push, run the pre-push checks in that guide: real commit identity, required sign-offs, only intended files, and no force-push during review.

### When the evidence changes

- **Wrong test cited.** Run the cited test and suspected source separately in fresh processes. Trace the log to its emitter and the failure to its assertion. A log alone does not tell you whether either test failed. Correct the description when authorized, or draft the correction. Name the actual signal, the added regression and the user-visible effect.
- **Order matters.** Replay the reported sequence before shuffling. Run A and B alone, then A → B and B → A in fresh runs with a shared process per pair. Check fixture cleanup before the next test reads shared state. Repeat on base and head. Keep unrelated fixes separate and check ownership and demand before proposing more work.
- **Approval or CI is unclear.** Inspect the diff since approval, rerun affected checks and verify current review rules. Get required review on the changed code through the authorized process. Check each job against its event, PR and tested revision. Fix a real regression even if a second job needs approval. Classify exact-head CI separately: green, `action_required`, expired fork approval, deploy authorization, `startup_failure`, scanner-only, or no CI configured. Green local tests, a blank or scanner-only rollup, and a blocked run are distinct outcomes. Avoid repeated reruns and generic pings.

## Make the maintainer's decision easier

Prepare the repository's requested PR format. Include the problem and reproducer, why the chosen change fixes it, concise before/after evidence, exact verification, compatibility or risk, and any known limits. Link the relevant issue accurately. Disclose AI assistance when required and preserve truthful authorship and provenance. Do not fabricate benchmark numbers, tests, manual inspection, or maintainer statements.

When publication is authorized, choose draft or ready-for-review from the user’s instructions, repository policy and actual verification. Do not impose a draft requirement on a project that requests ready submissions. Do not publish just to increase counts.

For selecting and updating existing PRs, use [the review follow-up checklist](references/maintenance.md#review-follow-up-before-editing). Keep approved scope stable; explain necessary changes and seek renewed review rather than silently expanding it. For feedback, maintain a compact map: maintainer request → change or reasoned response → test or evidence. Address the substance before replying. Update stale branches only when needed and authorized, and recheck affected behavior afterward. Avoid empty progress comments, repeated review nudges, and automated “merged main” messages. Silence is not rejection. If a maintainer pushes back on AI-assisted tooling or style, stop assistant-voiced comments on that repository and hand off to the human owner.

Merge, auto-merge, deployment, and external communication each retain their own authorization gates. A maintainer owns the upstream decision. Never bypass protections or imply the skill can secure acceptance.

## Learn and apply

For each outcome, record the strongest demonstrated positive, the main friction or improvement, what changed, and the remaining uncertainty. Separate:

- **Observation:** a test, comment, commit, check, or lifecycle event directly shows it.
- **Interpretation:** a bounded explanation supported by those facts.
- **Experiment:** a concrete process change to try next, with a way to judge it.

When reporting outcomes across PRs, follow the lifecycle and disposition categories in [the evidence method](references/evidence-and-ledger.md): count distinct repositories and PRs, include non-wins, and don't infer cause from merge timing. For zero-merge target organizations, report `author-actionable`, `maintainer-gated`, and `archived/stale` rather than raw open-PR volume.

Recheck later feedback on merged or landed work when a follow-up is requested or relevant new activity appears. Preserve the original merge/landing and separately record a discovered defect, correction, revert, or unresolved report; merged does not mean correct or permanently complete.

Finish with a concise evidence-linked assessment: what worked, what improved, what remains blocked, and the next specific action. Update the task's approved contribution ledger in place when maintaining one; keep private retrospectives out of upstream repositories unless the user explicitly requests publication. Update the ledger when permitted evidence changes. Amend reusable guidance only for a meaningful demonstrated lesson, not every new merge; validate and verify the saved skill after an edit. Skill content does not create a running automation, broaden access, or grant GitHub write permission. Claim ongoing monitoring only after a supported schedule or event subscription is verified.

Triage checks exact-head GitHub Actions records for PRs with an empty or scanner-only check rollup. A fork workflow awaiting maintainer approval, an expired approval with zero jobs, a `startup_failure`, a deploy authorization gate, no hosted run found, and an unavailable lookup are distinct results. When reporting a blank or scanner-only check rollup, use the [hosted CI receipt guide](references/validation.md#read-a-hosted-ci-receipt).
