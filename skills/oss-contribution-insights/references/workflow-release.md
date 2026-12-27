# Workflow and release-candidate helpers

These optional Python 3.10+ helpers cover review follow-through, advisory duplicate detection, multi-agent handoff, and contribution evidence. They sit beside [the core engine helpers](core-engine.md). They read local JSON. They do not publish, close pull requests, merge, or send messages.

Offline tests use synthetic fixtures. A green suite is not live GitHub access, maintainer acceptance, or a published release.

## Review-to-fix map

```bash
python3 scripts/review_fix_map.py /path/to/private/findings.json
```

Each finding needs a `finding_id`, target file and line, and an action. A collector snapshot can supply unresolved review threads as findings; without before/after proof those findings fail closed. Author-only actions are a code fix, test, push or reply. Maintainer-only actions are approval, branch protection, merge, and rerun of a maintainer-gated workflow. A maintainer gate is never marked author-fixable, even if the input claims otherwise.

A verified author fix also needs a focused regression test and before/after receipts: the before receipt must fail on one revision, and the after receipt must pass on a different revision. An `error` receipt is not failing proof. Missing proof fails closed. Action decides ownership: a claimed maintainer owner cannot skip author proof, and `inspect_gates` is not treated as a completed maintainer gate.

## Duplicate / low-value PR detector

```bash
python3 scripts/duplicate_pr_detector.py /path/to/private/prs.json
```

The detector is advisory only. Every suggestion includes provenance. It never emits a close action. Triage JSON works directly once rows include `state` and `head_sha`. Collector snapshots and one-or-more batch snapshots are adapted into inventory rows.

- `consider_superseded` requires a named replacement, overlapping files or the same linked issue, and a merged or otherwise verified replacement.
- `consider_declined_scope` requires maintainer decline evidence, including the maintainer actor.
- `preserve_waiting` keeps an open PR that is waiting on maintainer review with green CI. `checks_reported` is not green.
- Incomplete metadata, duplicate repository/number rows, and unverified replacements fail closed as `insufficient_metadata`. Title similarity alone is not supersession.

## Multi-agent batch handoff

```bash
python3 scripts/batch_handoff.py /path/to/private/plan.json
```

A plan is accepted only when repositories do not overlap across agents, sibling PRs in one repository are serialized, claimed bases match the current base, and no claim asks for automatic publishing or quota-driven synthetic activity. Two agents claiming the same repository, pull request or same-repository head are a collision. A stale base is rejected. Triage rows or snapshots can be adapted with `--agent-id` when `base_sha` is present; missing base SHAs fail closed.

## Contribution evidence report

```bash
python3 scripts/contribution_report.py /path/to/private/contributions.json
python3 scripts/contribution_report.py skills/oss-contribution-insights/assets/example-contributions.json
python3 scripts/contribution_report.py skills/oss-contribution-insights/assets/example-ledger.json
```

Credits are deduplicated by stable PR, commit, review or issue IDs. A missing kind is not treated as a pull request. Default-branch landings are only `main` or `master`, and only for pull requests or commits with a recorded landed branch. A repository `default_branch` is not used as the merge target. Open or pending branch work stays separate. Reviews and issues do not inflate landing counts. Incomplete coverage, missing IDs and undeclared scope are reported as limitations. Ledger `disposition` and `github_lifecycle` interoperate with report `state`. Triage rows and collector snapshots can be adapted, but they are treated as partial inventories. The bundled example ledger is synthetic and valid for `ledger.py`; `contribution_report.py` exits 2 on that file because coverage is undeclared. `example-contributions.json` is the passing synthetic report fixture.

A complete inventory must declare `"coverage": "complete"`. Partial datasets stay incomplete. A merge onto a known non-default branch is not a default-branch landing and does not by itself make the inventory incomplete.
