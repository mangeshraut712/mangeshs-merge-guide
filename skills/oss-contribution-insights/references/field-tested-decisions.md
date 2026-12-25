# Field-tested decisions for open-source contributions

The 17 December 2026 checkpoint covered 225 distinct public upstream merges across 52 GitHub owners. These five review discussions show what individual reviewers asked for or verified. They do not establish why the other PRs merged or predict the next decision.

## Five-line PR handoff

Use the project’s required format first. Fit these five lines into it and add any required disclosure. Report an unverified result plainly.

1. **Problem** — expected and observed behavior at the user-facing entry point.
2. **Fix** — what changed and which nearby behavior stays unchanged.
3. **Proof** — base and head SHAs, identical reproducer and observed results on each.
4. **Limits** — local checks, hosted CI and anything blocked, skipped or unrun.
5. **Next owner** — author, eligible reviewer, maintainer or no action, with the evidence and next step.

## What reviewers checked

| Decision | Public evidence | How to use it |
| --- | --- | --- |
| Correct the explanation | [Google ADK-Go #2972](https://github.com/google/adk-go/pull/2972#pullrequestreview-6368237622) traced a captured write error to a different test. The [approval](https://github.com/google/adk-go/pull/2972#pullrequestreview-6389955687) confirmed the revised description. | Separate the observed symptom from what the new regression proves. State what users see after a disconnect. |
| Test the real entry point | [FOSSLight #328](https://github.com/fosslight/fosslight_util/pull/328#issuecomment-6740813933) identified the function that handles the scanner’s `-e` flag. The reviewer [kept scanner integration as a separate check](https://github.com/fosslight/fosslight_util/pull/328#issuecomment-7133083147). | Exercise `get_excluded_paths` and the scanner when available. For `build*/`, check nested directories and preserve `build_report.c`. |
| Restore state between tests | On [Backlot #1993](https://github.com/brekkylab/backlot/pull/1993#issuecomment-7797871965) the reviewer reported two failures on main, seven passes in the specified order on the fix, and passing CI after an update. | Check that the fixture restores the data directory before the next test. Attribute the reviewer’s results to them. |
| Make a fix replayable | The [Salesforce Agent Script #106 reviewer](https://github.com/salesforce/agentscript/pull/106#pullrequestreview-5900124865) replayed the issue against current main and reported build, tests, lint and type checking. | Give the original input, the regression and the affected production path together. |
| Verify who can approve | [React Spectrum #10841](https://github.com/adobe/react-spectrum/pull/10841#issuecomment-7747889641) rejected a suggested reviewer and asked for no more AI-generated comments like it. The history records [one approval](https://github.com/adobe/react-spectrum/pull/10841#pullrequestreview-6346704195) and [another](https://github.com/adobe/react-spectrum/pull/10841#pullrequestreview-6375680895). | Verify required roles and the current head. Two historical approvals alone cannot establish today’s requirement. Respect the project’s request and avoid a generic ping. |

Count a merge only after checking the author, canonical upstream PR, destination, merged state, timestamp and commit. Another contributor’s landing belongs in a separate credit record.

## Pre-PR gates

A later audit compared 63 zero-merge pull requests aimed at Cisco, SpaceX/xAI and JPMorgan Chase with 20 merged pull requests from the same contributor. The gates below are process checks from that comparison. They do not predict the next merge, and they do not override an explicit owner instruction, a current allowlist, or a repository pause.

### Repository health

Skip an archived repository immediately. For any other target, count human outside-contributor merges in the last six months: merged pull requests whose author association is `CONTRIBUTOR` or `NONE`, excluding bots. Skip the repository when that count is 0, or when more than 30 outside pull requests are still open, unless the owner explicitly overrides. Record the last outside-merge date and the open outside-PR count with the decision.

**Scenario.** A library’s last human outside merge was eight months ago and 41 outside PRs are open. Stop and report those two numbers. **Counterexample.** The owner asks for a documentation fix on that same repository and confirms they still review outside work. Proceed, and keep the recorded dates.

### Per-repository open-PR cap

Keep at most one or two open PRs per repository. Do not open another PR in a repository where an earlier PR has not yet received a first human review.

### Overlap and scope

Search open PRs that touch the same files or issue before coding. Skip overlapping work. Before opening, flag a diff with more than 400 changed lines, more than 10 files, a lockfile-heavy test dump, or a feature PR with no linked issue, and review scope first.

### CLA confirmation

Track CLA status per organization. An emailed or manually submitted CLA is not cleared until the project’s check, bot, or maintainer explicitly confirms it.

### Exact-head CI

Never treat a blank rollup, or a rollup that contains only an IaC or security scanner, as green. Inspect exact-head workflow runs and check-runs and classify them separately: green; `action_required` while a fork workflow awaits approval; approval expired (`failure` with 0 jobs about 30 days after creation); a recent `zero_job_failure`; a deploy authorization gate such as Vercel; trigger-policy `startup_failure`; scanner-only; no CI configured; or an unavailable lookup. Use [the hosted CI receipt guide](validation.md#read-a-hosted-ci-receipt).

### Follow-up ceiling

Send zero follow-up nudges on a PR that is waiting only on maintainer CI approval or first review. After that, at most one follow-up, and only when it brings new technical information. Run `noise_check.py` first. If a maintainer pushes back on AI-assisted tooling or style, stop assistant-voiced comments on that repository and hand off to the human owner.

### Zero-merge accounting

When a target organization still has no merges, report its open work as `author-actionable`, `maintainer-gated`, or `archived/stale`. Raw open-PR volume is not a progress measure.
