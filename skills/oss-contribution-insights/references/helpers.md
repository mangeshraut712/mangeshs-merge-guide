# Helper catalog

These optional Python 3.10+ scripts live in `scripts/` next to this skill. `helper_io.py` is a shared library and is not invoked directly.

The public check summary sends public repository, branch and revision identifiers to api.github.com without credentials. Other live GitHub helpers need an already authenticated `gh` CLI. Evidence analyzers read local JSON. The validation wrapper executes the project commands you supply. Choose trusted checks and review their side effects first. Keep real snapshots outside the skill folder.

| Script | Role | Network | Details |
| --- | --- | --- | --- |
| `journey.py` | Shortlist public repos and issues or verify a PR merge. | Yes, gh | [Usage](#discovery-and-merge-receipts) |
| `focus.py` | Read selected definitions or run bounded validation. | Depends on your command | [Usage](runtime.md#selective-reading-and-validation) |
| `pr_brief.py` | Read one GitHub PR, checks, rules and feedback IDs. | Yes, gh | [Usage](#one-pr) |
| `public_checks.py` | Summarize public check runs and branch protection. A successful read never certifies readiness. | Yes, public REST GET | [Validation](validation.md#read-a-hosted-ci-receipt) |
| `ledger.py` | Summarize, show or diff a local contribution ledger | No | [Evidence and ledger](evidence-and-ledger.md) |
| `collect_pr_evidence.py` | Save one read-only PR snapshot, including review threads | Yes, `gh` GET/GraphQL | [Validation](validation.md) |
| `issue_claims.py` | List assignees, linked PRs and offers to take an issue | Yes, `gh` GET | [Contributor playbook](contributor-playbook.md) |
| `noise_check.py` | Flag repeated base merges, unanswered pings and waiting-state nudges | No | [Maintenance](maintenance.md) |
| `merge_stats.py` | Summarize how an author's merged PRs landed | Yes, `gh` search | [Lessons from merges](lessons-from-merges.md) |
| `open_pr_triage.py` | Sort open PRs by who acts next | Yes, `gh` GraphQL | [Contributor playbook](contributor-playbook.md) |
| `work_queue.py` | Shortlist independent work from triage | No | [Independent review](independent-review.md) |
| `upstream.py` | Check blind reviews and contributor evidence | No | [Independent review](independent-review.md) |
| `quality.py` | Coordinate local assignments, check platforms and summarize outcomes | No | [Independent review](independent-review.md) |
| `evaluate.py` | Compare trusted planner code against fixed cases | Executes supplied Python | [Independent review](independent-review.md) |
| `pr_inbox.py` | Map triage rows to one next-owner inbox | Live `--author` uses triage | [Core engine](core-engine.md) |
| `collect_pr_batch.py` | Collect several PR snapshots; same-repo jobs stay serial | Yes, through the collector | [Core engine](core-engine.md) |
| `verification_cache.py` | Reuse immutable test evidence for the same head, base and environment | No | [Core engine](core-engine.md) |
| `merge_readiness.py` | Fail-closed exact-head readiness from a saved snapshot | No | [Core engine](core-engine.md) |
| `ci_bottleneck.py` | Separate CI queue wait from execution and classify failure kinds | No | [Core engine](core-engine.md) |
| `review_fix_map.py` | Map findings to a regression test and before/after proof | No | [Workflow helpers](workflow-release.md) |
| `duplicate_pr_detector.py` | Advisory suggestions for superseded or declined-scope PRs | No | [Workflow helpers](workflow-release.md) |
| `batch_handoff.py` | Check one owner per repository and forbid auto-publish | No | [Workflow helpers](workflow-release.md) |
| `contribution_report.py` | Deduplicate credits and separate default-branch landings | No | [Workflow helpers](workflow-release.md) |
| `helper_io.py` | Shared JSON shape helpers for snapshots, batches and triage rows | No | Imported by the local helpers above |

From the skill root:

```bash
python3 scripts/ledger.py summary assets/example-ledger.json
python3 scripts/contribution_report.py assets/example-contributions.json
```

`assets/example-ledger.json` is valid for `ledger.py`. `contribution_report.py` exits 2 on that file because coverage is undeclared. Use `assets/example-contributions.json` for a complete synthetic report.

A green helper result is not live GitHub certification, merge permission or maintainer acceptance.

## Lite workflow

See [phase guidance](lite.md) and [runtime examples](runtime.md). Use `focus.py guide test` for a single section. Optional failure logs stay in an explicit private directory. Checkpoints store a source map only, keyed by task, head, base and environment. Refresh all live evidence before a decision.

Run `pr_brief.py OWNER/REPO ISSUE --overlap TERM` before costly validation or publication. It reads all open PR pages via authenticated GitHub CLI and returns matching numbers. Exit 3 means inspect potential matches. Check linked and recently merged work separately. Stop on an incomplete read.

Use `focus.py docs FILE` for the [heading index and bounded prose](runtime.md#reading-markdown). The `start` action also looks up the latest public release with a 24-hour GitHub CLI cache. Set `MERGE_GUIDE_NO_UPDATE_CHECK=1` to opt out.

## One PR

Run `python3 scripts/pr_brief.py OWNER/REPO NUMBER` in the skill directory with gh authenticated to github.com. The helper reads GitHub without changing it. Each review lists its ID, state and whether its commit matches the head. Each unresolved thread includes its ID and outdated flag. Read new feedback by ID. Rule names require a separate rule detail lookup. A null classic protection result needs confirmation. Checks report the latest rollup, including external statuses. Check required providers and CI coverage separately.

For example, if pytest passed but a thread is outdated and unresolved, inspect the discussion before merging. A successful command only confirms data retrieval. Over 100 checks, reviews, comments or threads, missing CI or a head mismatch require direct reads. Paginate all remaining results and recheck after a push.

See [live reads](runtime.md#live-reads) for scope, bounded CI waits and post-merge verification.

## Discovery and merge receipts

Run these commands in the skill directory with Python 3.10+ and authenticated GitHub CLI.

```sh
python3 scripts/journey.py repos awslabs --language Python
python3 scripts/journey.py issues awslabs/stickler
python3 scripts/journey.py receipt awslabs/stickler 553
```

Repository and issue search use one page of up to ten recently updated public results and show at most three. Omit the optional language or add `--label "help wanted"` for issues. Check any incomplete results on GitHub. Read the full discussion, policy and related work before proposing a fix. A label, unassigned issue or recent push cannot establish maintainer interest.

A receipt reads the PR and, for another human merger, attempts one current role lookup. An inaccessible role stays unknown. A closed unmerged PR gets no celebration. Check historical roles against the project's maintainer list, and verify tree, tests and linked issue state separately. The helper never writes to GitHub.
