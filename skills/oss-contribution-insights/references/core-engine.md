# Core engine helpers

These optional Python 3.10+ helpers sit on top of `open_pr_triage.py`, `collect_pr_evidence.py` and `noise_check.py`. They do not replace those tools. Review-to-fix mapping, advisory duplicate detection, batch handoff and contribution reports are in [the workflow helpers](workflow-release.md).

Offline tests use synthetic fixtures. A green suite is not live GitHub access, merge readiness, or a promised speedup.

## Smart PR inbox

```bash
python3 scripts/open_pr_triage.py --author LOGIN --output /path/to/private/new-triage.json
python3 scripts/pr_inbox.py --from-triage /path/to/private/new-triage.json
python3 scripts/pr_inbox.py --author LOGIN [--owner ORGANIZATION]
```

`pr_inbox.py` reads a triage report, or runs the existing triage helper, and places each PR in one bucket:

- `actionable_review` — unanswered change requests, merge conflicts, or unresolved review threads.
- `ci_failures` — failing project checks.
- `maintainer_gates` — first review, re-review, approval follow-through, or a CI approval gate.
- `archived` — archived or read-only repositories.
- `unknown` — missing head SHA, unknown merge state, partial threads, unknown hosted CI, incomplete evidence, or a draft.

Unknown or incomplete rows are never marked ready or clean. The inbox names the next owner. It does not certify that a PR can merge.

## Parallel read-only evidence and benchmark

`collect_pr_evidence.py` still collects one PR. `collect_pr_batch.py` reuses that collector for several PRs:

```bash
python3 scripts/collect_pr_batch.py OWNER/REPO NUMBER HEAD_SHA [OWNER/REPO NUMBER HEAD_SHA ...] --mode parallel --output /path/to/private/new-batch.json
python3 scripts/collect_pr_batch.py --benchmark OWNER/REPO NUMBER HEAD_SHA OWNER/REPO NUMBER HEAD_SHA OWNER/REPO NUMBER HEAD_SHA OWNER/REPO NUMBER HEAD_SHA --output /path/to/private/new-benchmark.json
```

Independent repositories may be collected in parallel, with at most four repository workers. Jobs that share a repository stay serial. These helpers issue read-only GET requests through `collect_pr_evidence.py`; they never mutate a repository.

`--benchmark` requires exactly four PRs in four repositories, each with an exact head SHA. It runs the same jobs serially and in bounded parallel, then compares gate fingerprints. Fingerprints cover sampled head, completeness, checks, reviews and workflow conclusions. They ignore wall-clock timestamps. Report the measured serial and parallel times from that run. Do not convert one measurement into a fixed multiplier such as “50x”.

A sampled head that does not match the requested head marks that snapshot incomplete.

## Incremental verification cache

```bash
python3 scripts/verification_cache.py store --cache-dir /path/to/private/cache --head HEAD_SHA --base BASE_SHA --env ENV_FINGERPRINT --evidence /path/to/immutable-evidence.json
python3 scripts/verification_cache.py lookup --cache-dir /path/to/private/cache --head HEAD_SHA --base BASE_SHA --env ENV_FINGERPRINT
python3 scripts/verification_cache.py combine --cache-dir /path/to/private/cache --head HEAD_SHA --base BASE_SHA --env ENV_FINGERPRINT --live /path/to/live-volatile.json
```

The cache key is strictly `(head_sha, base_sha, environment_fingerprint)`. Only complete, successful, uncorrupted immutable test evidence is reusable. Any change in head, base or environment fingerprint is a miss. Incomplete, failed or corrupt cache files are invalid.

Review status, check runs and mergeable state are volatile. `combine` always takes those fields from the live observation. Nested copies of those fields, timestamps and ETags are stripped recursively. A raw collector snapshot is rejected as test verification evidence.

## Exact-head merge readiness

```bash
python3 scripts/merge_readiness.py /path/to/private/snapshot.json --require unit
```

The helper fails closed. It never returns ready when any of these are true:

- the latest approval is missing, dismissed, or recorded on a different commit than the sampled head;
- review, check, commit-status or thread pagination is partial or truncated, or the snapshot is incomplete;
- a required check is missing, neutral, pending, or `action_required`;
- a check run has no verifiable `head_sha` for the sampled head;
- the initial or ending PR lifecycle is draft, closed, merged, or archived;
- a review thread is unresolved, including an outdated unresolved thread;
- review-thread data is absent.

`collect_pr_evidence.py` fetches paginated GraphQL review threads, including resolved state, outdated flag, path, line and comments. A missing or partial thread list still fails closed. Benign `skipped` checks, such as path-filtered jobs, are non-blocking unless named with `--require`. Failed, cancelled, timed-out, `action_required` or pending required checks still block. A one-snapshot `collect_pr_batch.py` file unwraps; a multi-snapshot batch fails closed. A ready result is still not permission to merge.

## CI bottleneck analyzer

```bash
python3 scripts/ci_bottleneck.py /path/to/private/runs.json
```

For each run or job, queue wait is `started_at - created_at`, using `run_started_at` when `started_at` is absent. Execution duration is `completed_at - started_at`, falling back to `updated_at` only when the run or job has finished and `completed_at` is missing. In-progress work stays unknown. Snapshot analysis keeps the current head SHA and `pull_request` / related events. A plain runs list keeps `push` and `workflow_dispatch` runs. A batch wrapper is unpacked only when it contains one snapshot; otherwise the helper exits nonzero. A run is `queue_bound` when wait exceeds execution, and `execution_bound` when execution exceeds wait. Missing timestamps stay unknown.

Failure kinds stay separate:

- `fork_approval` — `action_required` or a waiting fork workflow.
- `zero_job_failure` — `failure` with zero jobs.
- `infra_failure` — `startup_failure`, cancellation, or a failed job with no runner and no start.
- `unknown` — a failed job that started on a runner but has missing, empty, or invalid step evidence.
- `test_failure` — a job that started on a runner and then failed.

A gate or infrastructure fault is not reported as a test failure.
