# Merge Guide 2027 Release Candidate Verification Matrix

This matrix records the Merge Guide 2027 January 1 source helpers on the release-candidate branch. It is not an npm publication, version bump, or maintainer acceptance.

- **Base revision:** `8e347cc6df725ed42ecbe849c179feee3569e434` (`main`, including PR #34 and Batch 2 PR #35)
- **Revised implementation revision:** `7ff9f7c3f9a415ae01a51012d337fd10cdce1463`
- **Revised candidate head:** the Batch 3 pull request head after this matrix records that implementation revision
- **Published npm version:** still `0.1.10`. This candidate does not bump `package.json` and does not publish to npm.
- **Local verification on this environment:** Python helper suites, `npm test`, and `npm run test:package`. Live GitHub collection was not run.

| Feature | Base behavior on `8e347cc` | Revised behavior | Positive coverage | Negative coverage | Known limits |
| --- | --- | --- | --- | --- | --- |
| 1. Smart PR inbox | `pr_inbox.py` maps triage rows into actionable review, CI failures, maintainer gates, archived, or unknown. Unknown rows are never ready or clean. | Unchanged. | `test_pr_inbox.py` classifies author work, CI failures, maintainer gates and archived repositories. | Unknown hosted CI, partial threads, missing head, drafts and incomplete snapshots stay unknown. | Inbox output is not merge certification. Live `--author` triage was not run here. |
| 2. Open PR triage | `open_pr_triage.py` sorts open PRs by next actor and stops on duplicate or incomplete search pages. | Unchanged. | Existing triage tests cover buckets, noise flags and hosted CI classification. | Duplicate search pages, shifting totals and short final pages fail before writing a report. | Search coverage is not a live GitHub measurement in this candidate. |
| 3. Parallel evidence collection | `collect_pr_batch.py` reuses the one-PR collector. Independent repositories may run in parallel, at most four at a time; same-repository jobs stay serial. | Unchanged. | Batch tests cover serial same-repo collection, bounded parallel collection and benchmark fingerprints. | Duplicate jobs, invalid SHAs and mismatched sampled heads fail closed. | `--benchmark` reports one run's measured times only. |
| 4. Verification cache | Cache hits require the same head SHA, base SHA and environment fingerprint. Volatile review and check state is refreshed live. | Unchanged. | Exact-match store/lookup/combine tests. | Head, base, environment, incomplete, failed or corrupt entries miss or invalidate. | A cache hit reuses only immutable test evidence. |
| 5. Exact-head merge readiness | `merge_readiness.py` fails closed on stale approvals, partial pagination, missing checks and unresolved threads. | Unchanged. | Complete exact-head approval and checks can be ready. | Stale/dismissed approval, missing threads, unverified check heads and lifecycle changes stay not ready. | A ready result is not permission to merge. Collector snapshots still need a complete `review_threads` list. |
| 6. CI bottleneck analyzer | Queue wait and execution stay separate. Fork approval, zero-job failures, infra faults and test failures stay distinct. | Unchanged. | Timestamp and classification tests. | Failed runs without job evidence, or started jobs without step evidence, stay unknown. | Missing timestamps stay unknown. |
| 7. Review-to-fix map | No dedicated mapper. Review follow-up lived in skill guidance only. | `review_fix_map.py` maps each finding to a regression test and before/after receipt, and keeps author-only actions separate from maintainer-only gates. | Author code-fix/test/push/reply findings with failing-before and passing-after receipts on different revisions verify. | Maintainer approval, branch protection, merge and gated reruns are never author-fixable. A claimed maintainer owner cannot skip author proof. `error` receipts and `inspect_gates` fail closed. Missing before/after proof, same-revision receipts and missing identity fail closed. | The helper checks receipt shape and revisions. It does not rerun the tests. |
| 8. Duplicate / low-value PR detector | No advisory detector. Noise and inbox helpers did not suggest supersession. | `duplicate_pr_detector.py` emits advisory suggestions with provenance and never a close action. Viable waiting PRs with green CI are preserved. | Verified supersession and maintainer-declined scope produce sourced suggestions. Waiting-on-review PRs with green CI stay `preserve_waiting`. | Incomplete metadata, duplicate identities, decline without actor, `checks_reported` CI, unverified replacement, and title similarity alone fail closed or stay `keep`. | Suggestions are not closure decisions. Overlap uses declared files or linked issues, not a semantic diff. |
| 9. Multi-agent batch handoff | `collect_pr_batch.py` serializes same-repository collection, but there was no multi-agent ownership lock. | `batch_handoff.py` enforces one owner per repository, serial sibling PRs, collision detection and stale-base rejection. Auto-publish and quota-driven tasks are forbidden. | Non-overlapping multi-repo batches are accepted. Sibling PRs in one repository are ordered serially. | Same-repo collisions, overlapping PR/head claims, stale bases, missing current base, auto-publish and quota/synthetic tasks are rejected. | The helper validates a plan. It does not start agents or publish. |
| 10. Contribution evidence report | `ledger.py` summarizes PR ledger rows and rejects duplicate node IDs. | `contribution_report.py` deduplicates PR/commit/review/issue credits by stable ID, separates `main`/`master` landings from pending work, and reports coverage limitations. | Duplicate IDs count once. Default-branch landings stay separate from open or non-default branch work. Ledger input is accepted when `landed_branch` or `base_ref` is recorded. | Partial or unknown coverage, missing kind or stable IDs, and merged rows without a landed branch stay limitations. Reviews and issues never count as landings. A known non-default merge does not by itself mark the inventory incomplete. | The report trusts declared IDs and coverage. It does not independently verify GitHub landings. |

## Suite results for this candidate

Commands were run from the repository root on Linux with Python 3.12.3 and Node 22.24.0:

- `python3 -B -m unittest discover -s skills/oss-contribution-insights/scripts -p 'test_*.py'` — 290 tests, OK
- `python3 -B -m unittest discover -s scripts -p 'test_*.py'` — 7 tests, OK
- `npm test` — 29 tests, pass
- `npm run test:package` — packed CLI install, dry run, file parity, upgrade backup and local-edit preservation passed for `codex`, `claude` and `cursor`

Batch 3 added 47 helper tests: 13 review-to-fix, 13 duplicate detector, 9 batch handoff and 12 contribution report.

These results cover the tested offline scenarios and packed installer behavior. They do not certify live GitHub access, agent task execution, npm publication or maintainer merge.
