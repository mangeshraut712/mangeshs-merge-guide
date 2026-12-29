# Independent review for substantial fixes

Adapted from [Poteto’s pstack](https://github.com/cursor/plugins/tree/21a2ea88a5d73022a8f8079f6a710399e343113b/pstack) and [the original presentation](https://x.com/poteto/status/2137749795133354178). Keep routine edits lightweight. Each invocation stays in one conversation. A human coordinator can use separately authorized sessions if the project allows sharing code and AI assistance. These helpers never dispatch agents, grant permission, publish or merge.

## Coordinator

Run commands from the skill directory. Keep real evidence outside the repository. Check project rules, active assignments, existing issues and PRs first. Reuse an existing PR for the same defect.

```sh
python3 scripts/work_queue.py triage.json scope.json --lane target
python3 scripts/quality.py reserve assignment.json --db /path/to/private/queue.sqlite
python3 scripts/quality.py release assignment.json --db /path/to/private/queue.sqlite
```

Use an open_pr_triage.py snapshot and a scope such as

```json
{"author":"tester","targets":{"example":0},"active":[],"reserved":[],"worked":["example/tool"],"paused_owner_prefixes":["paused-org"]}
```

Target values are previous merge counts or null for unknown. Use the owned lane for your own repositories. Mark critical or failed rows with true. Include all active repositories and set active_critical when critical work is running. Verify independence manually. The batch allows three distinct repositories across active and new work, or one critical change alone. Inspect isolated failures separately. For a combined failure, quality.isolate(batch, check) accepts a trusted Boolean check on pinned revisions and holds ambiguous interactions.

Use the same private database and pause list across workers. An assignment contains an owner string unique to that assignment, the selected batch entries with repository and critical fields, and optional paused_owner_prefixes. A competing reservation rolls back. Release using the same owner after the handoff. SQLite coordinates participating local workers only.

## Feature Engine

Freeze the base commit, issue, acceptance criteria, policy and brief digest. Two independent builders each use a separate detached worktree. Neither sees the other's work. Require evidence of failure on the base, a passing regression test and an unaffected neighboring case. Use generated properties for complex invariants and controlled schedules for races.

Give two fresh reviewers both anonymous diffs in opposite orders. Hide authors and revision mappings. Check correctness, compatibility, regressions, maintainability, scope and upstream compliance. For functional objections require a command, expected result and observed result. Record the private revision mapping after review. Prefer the smallest correct solution. After corrections allow one further round with fresh reviewers. Escalate disagreement or missing evidence. Never self-approve.

```sh
python3 scripts/upstream.py gate receipt.json
python3 scripts/quality.py matrix receipt.json --spec supported.json
```

See the receipt fixture in test_upstream.py in the source tree. Use real agent IDs, full commit hashes, absolute worktree paths and log references. The independent spec contains head and platforms. For each platform provide a platform_runs entry with head, result, positive executed count and log. Check the actual logs, live base and head, all required CI, protections and approvals separately. Submit only the winner through the authorized PR process. Maintainers decide upstream merges.

## Performance Engine

Freeze the workload, machine, metric and tolerance. Run `python3 scripts/evaluate.py old.py new.py cases.json` only on trusted planner modules. Each case contains report, scope and lane. Inspect returned outputs for correctness before interpreting interleaved ABBA timings. Blind the outputs and score against a fixed rubric before keeping a skill change. From the source repository root run `python3 scripts/mutation_check.py` to check that targeted faults fail tests on temporary copies.

## Outcomes

Use `python3 scripts/upstream.py progress evidence.json` with account (GitHub login and numeric id) and roster (array). Each row contains observed time, canonical repo response, optional pr response and, for contributor credit, the contributors array, page and exact API source URL ending in /contributors?per_page=100&page=N. Verify source identity and pagination. Missing credit remains unknown. Keep historical snapshots. A merge alone never establishes roster membership.

Use `python3 scripts/quality.py outcomes cohort.json` with the same account and roster plus as_of, changes and prevented. See test_quality.py for a sample. Record a single external PR per row, evidence, decision, first_ci, rework, reverted, minutes and agent_usd. Use null for unknowns. Include only reproduced defects with id, base_failure, fixed_pass and before_submission evidence. Report cohort coverage separately from calendar totals.
