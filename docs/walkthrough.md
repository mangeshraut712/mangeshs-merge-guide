# Beginner walkthrough: from install to a weekly PR check

This walkthrough uses Claude Code and the plugin. The same skill works in the other runtimes listed in the [README](../README.md#terminal-installer); there, you invoke it by its folder name, `oss-contribution-insights`.

## 1. Install and confirm the skill loads

```text
/plugin install mangeshs-merge-guide --marketplace mangeshraut712/mangeshs-merge-guide
```

This needs Claude Code 2.1.275 or later; on older versions, see [troubleshooting](troubleshooting.md) for the two-step install. Run `/plugin` and check that `mangeshs-merge-guide` is listed and enabled. If it is missing, see [troubleshooting](troubleshooting.md).

## 2. Pick one issue

If you know only the organization, try [the discovery prompt](../README.md#start-with-an-organization). Compare human review activity, policy and a test you can actually run. Ask for one choice and a fallback. When an issue already has a working fix, avoid a duplicate and investigate another candidate.

Ask for help choosing, and give Claude the repository you care about:

```text
/mangeshs-merge-guide:oss-contribution-insights
Find a beginner-sized open issue in OWNER/REPO that nobody is working on, and explain why it fits.
```

Before writing code, check that nobody else has it: `python3 scripts/issue_claims.py OWNER/REPO ISSUE --me YOUR_LOGIN` (from the skill folder) lists assignees, open PRs and people who offered to take it. Then read the project's contributing guide. If the issue isn't clearly open to outside contributors, comment on it and ask whether a fix would be welcome.

## 3. Reproduce, fix and test

Ask Claude to reproduce the bug on the current default branch first. A fix is ready when there is:

- a test that fails before the change and passes after it
- a run of the project's own required checks

Claude reports which checks passed, failed or were not run. Read that list before you open the PR.

## 4. Open a PR that is easy to review

Keep the change small. Match the title and description style of recently merged PRs in the same repository. Say what was wrong, what changed and how you tested it. If AI helped, say so, following the project's policy.

## 5. Check your open PRs once a week

These helpers need Python 3.10 or later and an authenticated `gh` CLI (`gh auth status`). The easiest way is to ask Claude to run them, because it knows where the plugin installed the scripts. To run them yourself, clone this repository and run `cd skills/oss-contribution-insights` first, so the `scripts/` paths below work.

The `v0.2.0` helpers form one loop. The catalog is in [helpers.md](../skills/oss-contribution-insights/references/helpers.md).

1. **Triage.** `open_pr_triage.py` sorts open PRs and now records `state`, `base_sha`, and best-effort files or linked issues so later helpers can read the same rows.
2. **Inbox.** `pr_inbox.py` turns that triage JSON into one next-owner view.
3. **Collect.** `collect_pr_evidence.py` saves one snapshot, including paginated GraphQL review threads. `collect_pr_batch.py` wraps several snapshots.
4. **Cache tests.** `verification_cache.py` reuses immutable test evidence only for the same head, base and environment.
5. **Readiness.** `merge_readiness.py` can reach `ready` on a collector snapshot because review threads are present. Benign skipped checks stay non-blocking unless you `--require` them.
6. **CI timing.** `ci_bottleneck.py` measures queue wait versus execution on the current head.
7. **Review map.** `review_fix_map.py` maps findings, or unresolved threads from a snapshot, to proof.
8. **Duplicates.** `duplicate_pr_detector.py` is advisory only.
9. **Handoff.** `batch_handoff.py` checks one owner per repository.
10. **Credits.** `contribution_report.py` deduplicates stable IDs and separates default-branch landings.

```bash
python3 scripts/open_pr_triage.py --author YOUR_LOGIN --output ~/pr-notes/triage.json
python3 scripts/pr_inbox.py --from-triage ~/pr-notes/triage.json
python3 scripts/collect_pr_evidence.py OWNER/REPO NUMBER --output ~/pr-notes/REPO-NUMBER.json
python3 scripts/collect_pr_batch.py OWNER/REPO NUMBER HEAD_SHA --output ~/pr-notes/batch.json
python3 scripts/verification_cache.py lookup --cache-dir ~/pr-notes/cache --head HEAD_SHA --base BASE_SHA --env ENV_FINGERPRINT
python3 scripts/merge_readiness.py ~/pr-notes/REPO-NUMBER.json --require unit
python3 scripts/ci_bottleneck.py ~/pr-notes/REPO-NUMBER.json
python3 scripts/review_fix_map.py ~/pr-notes/REPO-NUMBER.json
python3 scripts/duplicate_pr_detector.py ~/pr-notes/triage.json
python3 scripts/batch_handoff.py ~/pr-notes/triage.json --agent-id YOUR_AGENT
python3 scripts/contribution_report.py ~/pr-notes/contributions.json
```

Act on the groups at the top: conflicts and unanswered change requests need you. "Approved" and "Waiting for a first review" need a maintainer, so leave those alone. A blank or scanner-only check list is not a green CI result. A `[noise]` tag means the PR already has repeated merges from `main` or comments nobody has answered, so don't add another.

Unknown or incomplete inbox rows are not ready. Keep approval, merge and maintainer-gated reruns with the maintainer. A possible duplicate suggestion is advisory only; do not close a PR that is waiting on review with green CI. A one-snapshot batch file can feed readiness or CI timing; a multi-snapshot batch fails closed until you extract one snapshot. `assets/example-ledger.json` is valid for `ledger.py` and exits 2 in `contribution_report.py` because coverage is undeclared. Use `assets/example-contributions.json` for a complete synthetic report.

To look closer at one PR before you post on it, save a snapshot and check it for noise. The collector won't overwrite a file, so use a new file name each time:

```bash
mkdir -p ~/pr-notes
python3 scripts/collect_pr_evidence.py OWNER/REPO NUMBER --output ~/pr-notes/REPO-NUMBER.json
python3 scripts/noise_check.py ~/pr-notes/REPO-NUMBER.json
```

If it reports repeated merges from `main`, several unanswered comments in a row, or a nudge while the PR is still waiting for first review or CI approval, don't add another one. After a human reply, post at most once, and only with new technical information or because a maintainer asks.

## 6. Learn from your own history

Once you have a few merges, see how they landed:

```bash
python3 scripts/merge_stats.py --author YOUR_LOGIN
```

Then compare the result with [lessons from 105 merged PRs](../skills/oss-contribution-insights/references/lessons-from-merges.md).

The skill never merges, approves or pings on your behalf. Every one of those actions is yours to take.


## 7. Verify a maintainer merge and celebrate

Ask the agent to check the PR after you see the merge event. Confirm the author, actor, branch, time and commit. A green check alone leaves the PR open. Check the linked issue separately. Credit maintainers only when you can verify their role. Use the [Stickler example](../README.md#celebrate-a-verified-merge) to write a short private recap with a link, the user benefit and what you learned.
