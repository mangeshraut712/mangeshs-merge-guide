# Helper catalog

These optional Python 3.10+ scripts live in `scripts/` next to this skill. Sixteen runtime files ship with `v0.2.0`. Fifteen are commands. `helper_io.py` is a shared library and is not invoked directly.

Live GitHub helpers need an already authenticated `gh` CLI. Offline helpers read local JSON only. None of these scripts publish, merge, close pull requests or send messages. Keep real snapshots outside the skill folder.

| Script | Role | Network | Details |
| --- | --- | --- | --- |
| `ledger.py` | Summarize, show or diff a local contribution ledger | No | [Evidence and ledger](evidence-and-ledger.md) |
| `collect_pr_evidence.py` | Save one read-only PR snapshot, including review threads | Yes, `gh` GET/GraphQL | [Validation](validation.md) |
| `issue_claims.py` | List assignees, linked PRs and offers to take an issue | Yes, `gh` GET | [Contributor playbook](contributor-playbook.md) |
| `noise_check.py` | Flag repeated base merges, unanswered pings and waiting-state nudges | No | [Maintenance](maintenance.md) |
| `merge_stats.py` | Summarize how an author's merged PRs landed | Yes, `gh` search | [Lessons from merges](lessons-from-merges.md) |
| `open_pr_triage.py` | Sort open PRs by who acts next | Yes, `gh` GraphQL | [Contributor playbook](contributor-playbook.md) |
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
