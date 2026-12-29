# Reproduction and final validation

1. Reproduce the reported behavior against a recorded base revision. Separate observed failure, expected contract, and root-cause hypothesis. Trace real consumer wiring and existing helpers. Compare the reported failing invocation with the actual CI commands and record any gap in entry-point coverage. Distinguish a supported upstream defect from a local setup failure or already-fixed release.
2. For a behavioral code fix, design regression evidence that observes the promised behavior, not merely an implementation detail. Follow the repository’s test policy: use its supported harness and, where a committed test suite is disallowed, a permitted reproduction or validation instead. Do not force test infrastructure onto a bounded docs or data fix. Run the same behavioral check against the unfixed base and fixed tree. Verify it fails for the intended reason before the fix, then passes after it. If practical, revert only the fix or use a targeted mutation to check that the assertion detects the defect. Preserve the working tree and user changes.
3. Preflight the intended runtime or tool executable and version; a command name alone does not establish toolchain identity. Verify the executed or imported code comes from the intended checkout, not a stale installed release. If red/green execution is blocked, label it unverified and describe the exact missing dependency or environment. Do not turn a plausible test or green-only run into proven regression coverage.
4. Validate the actual contract rather than a convenient proxy: visibility rather than mounted text, authenticated versus logged-out flows when relevant, real supported platforms rather than a renamed fixture, and actual consumer/API behavior rather than disconnected helper tests. When a change promises callback or event side effects, assert those effects as well as visible state. Do not claim first-hand account testing you could not perform. Measure added per-item/network work where relevant. Preserve authentication, authorization, replay protection, resource bounds, and data integrity; stop or narrow a design that weakens them. Use supported security reporting instead of publicly exposing sensitive vulnerability details.
5. Keep the patch aligned with project conventions and feedback, including compatibility, ownership, naming, docs, changelog, and release notes when required. Avoid unrelated refactors, speculative hardening, and duplicate fixes.
6. Run relevant tests, lint, type checks, formatting, and required aggregate checks against the final revision. Record commands, outcomes, scope, and head SHA. Distinguish pass, fail, blocked, not run, skipped, neutral, and pending. Green focused tests do not imply full CI success.
7. Before each push, check what you are about to publish:
   - The commits carry the contributor's real identity: `git log --format='%an <%ae>' BASE..HEAD` shows the name and an email linked to their GitHub account, not a placeholder or a machine default. A project’s CLA or deployment checks may require a recognized commit email; inspect its actual policy and diagnostics.
   - Follow the repository’s DCO process. The [GitHub DCO app](https://github.com/apps/dco) normally checks for a `Signed-off-by` trailer on each commit; [Carbon](https://github.com/carbon-design-system/carbon-dco#overview) records consent through a PR comment scoped to the repository. Check the current PR’s result and whether an existing attestation covers the contributors before asking them to sign again. Do not attest on a contributor’s behalf.
   - `git diff --stat BASE..HEAD` lists only intended files, with no lockfile churn, generated output or local config.
   - While a PR is under review, add new commits rather than force-pushing, so reviewers can see what changed since they last looked. Rewrite history only when the project asks for it or before anyone has reviewed. Never force-push to a branch someone else is also pushing to.
8. Review the diff independently when warranted or required. Distinguish author claims, CI results, bot/AI-assisted reviews, verified maintainer direction, and independently reproduced evidence. A non-author account is not automatically human or a maintainer. Do not present automated review as maintainer approval. Verify remote checks and review disposition on the latest head; an earlier pass does not certify later changes. Do not claim readiness with unanswered blocking feedback, required checks missing, or policy gates unresolved.


## When local validation is blocked

After diagnosing the local blocker, record the checks that ran and the checks that still need the supported environment. When a draft PR is authorized and repository policy allows it, use hosted CI to finish verification. Record the tested head and check links. Where drafts are accepted, move the PR out of draft after the applicable checks pass and the diff is ready for review. Where the project requires ready submissions, follow that policy within existing authorization and disclose any allowed baseline failures; submission does not certify merge readiness. Follow the repository’s ordinary review and merge rules.

For example, a dependency patch can pass lint and the lockfile audit while a local engine download stalls. A draft can exercise the supported CI job for installation, generation, build, and tests. If the job requires maintainer authorization, report that gate and keep the missing results pending. If CI passes on the same head, record the hosted results and the remaining review decision.

## Read a hosted CI receipt

Inspect the checkout log or tested Git revision before equating a workflow's event `head_sha` with the code it executed. A pull-request workflow may test a synthetic merge with a newer base. Record the standalone head, base and tested merge separately when they differ. Before calling different local and hosted test counts a coverage gap, compare the actual test trees, commands, selectors and dependency versions. A newer base can legitimately add tests; an identical revision with a narrower selector still needs its scope disclosed.

Never treat a blank check rollup, or a rollup whose only contexts are IaC or security scanners, as green. Inspect exact-head workflow runs and check-runs. Classify the receipt separately:

- **Green.** Required project checks completed successfully on this head.
- **`action_required`.** A fork workflow is waiting for maintainer approval. The triage helper reports this as `approval_required`.
- **Approval expired.** A run concluded `failure` with 0 jobs about 30 days after creation. That is an expired approval window, not a test failure.
- **Zero-job failure.** A failed run with 0 jobs that is still inside the approval window. Not a test failure.
- **Deploy authorization.** A preview host such as Vercel is waiting for authorization, not reporting a code regression.
- **`startup_failure`.** The workflow did not start because of trigger or policy configuration.
- **Scanner-only.** Only scanners reported. Look up the project's own workflows before calling CI green.
- **No CI configured.** No rollup and no hosted run. Confirm the repository has no workflows before treating review as the only remaining gate.
- **Unknown.** The exact-head workflow lookup was unavailable. Do not treat that as green or as no CI.

When a PR has no check rollup, inspect the snapshot's `sections.workflow_runs`. It contains upstream repository runs filtered by the sampled head SHA. Match the event and PR before attributing a run; two branches can point to the same commit. A run with `action_required` needs an upstream decision. Report its URL, the head and the next owner. An empty array means the search returned no runs for that SHA; PR merge-ref workflows or external CI may still exist. If the section is absent, check `errors` and the collector version.

`ci_bottleneck.py` can separate queue wait (`started_at - created_at`, or `run_started_at`) from execution (`completed_at - started_at`). Keep `action_required`, zero-job failures and runner/`startup_failure` faults distinct from a job that started and then failed its tests. `merge_readiness.py` treats missing, neutral, pending or `action_required` checks as not ready. `review_fix_map.py` requires a failing-before and passing-after receipt on different revisions before a finding is verified. See [the core engine helpers](core-engine.md) and [the workflow helpers](workflow-release.md).

For a first contribution, ask “What can I verify locally on this PR?” Pick the changed behavior, run its focused test, then the project-prescribed suite. Report the runner, revision, passed and skipped counts, plus any hosted scenario left to exercise. A contributor with release experience can also compare the head with the last validated revision: changes to a dependency lockfile, package version or runner image may require a new consumer test even when the workflow file is identical.

## Compare failures and classify gates before changing code

For filename or path failures, inspect the producer's naming contract and actual directory entries. A successful read on a case-insensitive filesystem can hide incorrect casing that fails on Linux. If the producer deliberately normalizes paths, read its canonical output path while preserving mixed-case input and assertions about labels or content. Do not remove the input variation or change production naming merely to make the fixture pass. If the producer promises case preservation, investigate the producer instead.

If a full suite fails outside the changed behavior, reproduce the same failing cases on the untouched recorded base using the same environment and verify import/executable identity in both checkouts. Report base failures separately; do not quietly fix unrelated behavior or call the entire suite green because focused tests pass. For native/package changes, exercise the built artifact through its real consumer (load/link/runtime), not merely workflow syntax or package metadata.

A failed hosted run with zero jobs or `startup_failure` does not establish a code regression. Inspect its available diagnostics and leave the cause unknown when no explanation is accessible. A successful CLA check and a failed CLA-named workflow can coexist: name the actual checks instead of flattening them into “CLA failed.” Team-only previews, workflow approval and legal acceptance need their respective owners. Verify an existing submission and any receipt separately before requesting duplicate paperwork; never publish private email or signed-document links.

## Isolate a disputed test

When a log and an assertion point to different tests, run each test separately in a fresh process. Identify which emitted the log and which failed. Correct any misleading claim within the authorized scope.

For shared state, replay the reported order first. Then run A and B separately and compare A → B with B → A on base and head. Use a fresh process for each pair, sharing state within the pair. Check fixture cleanup before the next test reads the state.
