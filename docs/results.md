# Validation results and limits

## Compact source preview · 31 December 2026 UTC

The [compact comparison](https://mangeshraut712.github.io/mangeshs-merge-guide/#compact) measures one chat per condition. The same prompts and fixtures were used for four published versions per skill, a pilot, a draft and the final compact run. Earlier development previews used different tasks or settings and remain separate below. The [22 runs](compact-runs.csv) and [individual model calls](compact-calls.csv) identify the npm base and mode. Only the npm rows describe the published packages.

| Skill | Base | Mode | Startup | Uncached + output | Cached | Full total | Calls | Weekly meter |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Merge Guide | 0.4.0 | npm | 9,781 | 15,273 | 73,863 | 89,136 | 7 | 79% → 79% |
| Merge Guide | 0.4.1 | npm | 9,781 | 14,902 | 72,728 | 87,630 | 7 | 79% → 79% |
| Merge Guide | 0.4.2 | npm | 9,797 | 15,180 | 110,481 | 125,661 | 10 | 48% → 48% |
| Merge Guide | 0.4.3 | npm | 10,250 | 15,152 | 75,077 | 90,229 | 7 | 48% → 48% |
| Merge Guide | 0.4.3 | pilot | 9,805 | 15,318 | 87,504 | 102,822 | 8 | 59% → 59% |
| Merge Guide | 0.4.3 | draft | 8,531 | 13,481 | 76,293 | 89,774 | 8 | 60% → 60% |
| Merge Guide | 0.4.3 | compact | 8,984 | 14,090 | 79,255 | 93,345 | 8 | 61% → 61% |
| Merge Guide | 0.4.3 | revision | 8,531 | 13,738 | 64,479 | 78,217 | 7 | 60% → 60% |
| Codex Insights | 0.9.0 | npm | 9,714 | 13,849 | 47,629 | 61,478 | 5 | 79% → 79% |
| Codex Insights | 0.9.1 | npm | 9,261 | 11,155 | 19,694 | 30,849 | 3 | 79% → 79% |
| Codex Insights | 0.9.2 | npm | 9,269 | 11,615 | 19,713 | 31,328 | 3 | 48% → 48% |
| Codex Insights | 0.9.3 | npm | 9,277 | 11,142 | 19,727 | 30,869 | 3 | 48% → 48% |
| Codex Insights | 0.9.3 | pilot | 9,285 | 10,506 | 19,074 | 29,580 | 3 | 59% → 59% |
| Codex Insights | 0.9.3 | draft | 8,561 | 10,377 | 18,162 | 28,539 | 3 | 60% → 60% |
| Codex Insights | 0.9.3 | compact | 8,561 | 10,320 | 18,178 | 28,498 | 3 | 60% → 60% |
| Actions Nurse | 0.1.2 | npm | 9,187 | 10,982 | 19,723 | 30,705 | 3 | 79% → 79% |
| Actions Nurse | 0.1.3 | npm | 9,187 | 10,321 | 19,087 | 29,408 | 3 | 79% → 79% |
| Actions Nurse | 0.1.4 | npm | 9,203 | 10,354 | 19,123 | 29,477 | 3 | 48% → 48% |
| Actions Nurse | 0.1.5 | npm | 9,203 | 10,342 | 19,122 | 29,464 | 3 | 48% → 48% |
| Actions Nurse | 0.1.5 | pilot | 9,664 | 10,714 | 19,961 | 30,675 | 3 | 59% → 59% |
| Actions Nurse | 0.1.5 | draft | 8,557 | 9,720 | 17,835 | 27,555 | 3 | 59% → 60% |
| Actions Nurse | 0.1.5 | compact | 8,557 | 9,596 | 17,751 | 27,347 | 3 | 60% → 60% |

### Tested source

- [Merge Guide](https://github.com/mangeshraut712/mangeshs-merge-guide/tree/3b59e6a6c48ea72b57e8677b7a5b0ded88920991/skills/oss-contribution-insights) keeps the full live review gates in the bundled Lite reference. The offline path loads the short entry alone. No live commands were benchmarked.
- [Codex Insights](https://github.com/mangeshraut712/codex-insights/tree/e71160cc7d5f85dae53e035eea5a656a9de36674/plugin/codex-insights) uses the published CLI with a shorter local report workflow.
- [Actions Nurse](https://github.com/mangeshraut712/actions-nurse/tree/17e40512d839cdd2504eb5d3359226e0b0dc02d1/skills/actions-nurse) groups numbered diagnostics with the local Rules run.

### What changed

The compact runs used Codex CLI 0.180.0-alpha.5.1 at low effort with the same model as the published comparisons. We counted all output through the final reply and counted the first uncached input once. Setup, validation outside the chats and reporting are excluded. Input already includes cached tokens, so only add them to uncached input plus output. Each run reconciles with its per-call counters.

We kept the same tasks and offline limits. The pilot added the experimental compact filesystem context and skip host skill discovery flags and disabled unified exec. It still loaded a second Merge Guide copy. We retained the pilot in the data. The pilot and draft ran Actions Nurse, Codex Insights and Merge Guide in that order. The draft used the compact settings before review. After restoring explicit live checks, evidence requirements and command restrictions, we repeated all three tasks in reverse order. Merge Guide then ran once more after review clarified the offline read limits and starting stage. Its earlier result remains in the revision row. Compact always means the last tested instructions, regardless of which run used fewer tokens.

The final runs used the original baseline switches below with `personality="none"`. For the sanitized excerpt we used a read-only sandbox. For the Intel fixture only, we excluded a duplicate installed skill from discovery for that process. The prompt still named the supplied local entry, and the chat read the mandatory local controls. Do not disable required rules or replace an existing skill configuration. These settings are optional, version-specific and do not change account defaults.

```sh
umask 077
codex exec -c 'personality="none"' --no-read-memories --no-subagents \
  --disable apps --disable plugins --verbosity low --effort low \
  --web-search disabled --disable incremental_tools --disable incremental_exec_tools \
  --disable sleep_tool --sandbox workspace-write --skip-git-repo-check \
  --json -o ../reply.txt - < ../prompt.txt > ../events.jsonl
```

Run only in an isolated trusted fixture with private output paths. Use `--sandbox read-only` for the excerpt. For the Intel comparison we supplied a per-process `skills.config` entry with `enabled=false` for the duplicate host SKILL.md only. The explicit fixture copy remained enabled. The task never attempted a new contribution. No raw session files or prompts containing private paths are published.

The 10,000 target includes startup, later uncached input and all output. Cached input is shown separately. The weekly percentage belongs to the account. A one-point increase cannot be assigned to a particular chat, and a flat meter cannot establish free usage. Model calls, runtime context and generated answers vary. The preview combines instruction and runtime changes, so these observations cannot predict savings in a different setup.

## December 31, 2026 UTC · [Published patch releases](https://mangeshraut712.github.io/mangeshs-merge-guide/#benchmarks)

We ran six fresh Codex CLI chats with the December 29 prompts and fixtures. Each latest package ran first, in the order Merge Guide, Codex Insights, Actions Nurse. We then ran the preceding releases in the same order. Each package matched its npm SHA-512 digest. We used the same CLI version, model, low reasoning effort and measurement rules as on December 29. Setup, independent checks and publication are excluded.

| Skill | Version | Startup | Later uncached | Output | Uncached + output | Cached | Including cache | Calls | Weekly meter |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Merge Guide | 0.4.2 | 9,797 | 4,332 | 1,051 | 15,180 | 110,481 | 125,661 | 10 | 48% → 48% |
| Merge Guide | 0.4.3 | 10,250 | 3,981 | 921 | 15,152 | 75,077 | 90,229 | 7 | 48% → 48% |
| Codex Insights | 0.9.2 | 9,269 | 1,982 | 364 | 11,615 | 19,713 | 31,328 | 3 | 48% → 48% |
| Codex Insights | 0.9.3 | 9,277 | 1,519 | 346 | 11,142 | 19,727 | 30,869 | 3 | 48% → 48% |
| Actions Nurse | 0.1.4 | 9,203 | 894 | 257 | 10,354 | 19,123 | 29,477 | 3 | 48% → 48% |
| Actions Nurse | 0.1.5 | 9,203 | 889 | 250 | 10,342 | 19,122 | 29,464 | 3 | 48% → 48% |

Each run completed its task. Both timer fixes passed 38 isolated tests and eight additional checks using the recorded Intel case. Both reports covered two synthetic sessions with 3,000 historical tokens, including 1,800 cached. Both CI diagnoses identified the two missing exports on lines 5 and 6. The task descriptions below also apply to these runs.

Counts reconcile with the [individual calls](published-calls.csv). The [totals CSV](published-benchmarks.csv) lists the December 29 runs first, followed by December 31. Startup is the first call’s uncached input. The shared weekly meter rounds to whole percentages. The exact subscription usage per chat is unknown. One run per release cannot isolate the effect of a documentation change.

## December 29, 2026 UTC · [Published packages](https://mangeshraut712.github.io/mangeshs-merge-guide/#benchmarks)

We checked the SHA-512 integrity of six npm tarballs and used the skill bundled with each version. Each pair used the same task and prompt in two fresh Codex CLI chats. The budget counts the first uncached input once as startup, later uncached input and all output. The full total adds cached input. Every row reconciles with the individual model calls.

| Skill and versions | Startup | Budget | Cached input | Including cache | Calls | Weekly change (percentage points) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Merge Guide v0.4.0 → v0.4.1 | 9,781 → 9,781 | 15,273 → 14,902 | 73,863 → 72,728 | 89,136 → 87,630 | 7 → 7 | 0 → 0 |
| Codex Insights v0.9.0 → v0.9.1 | 9,714 → 9,261 | 13,849 → 11,155 | 47,629 → 19,694 | 61,478 → 30,849 | 5 → 3 | 0 → 0 |
| Actions Nurse v0.1.2 → v0.1.3 | 9,187 → 9,187 | 10,982 → 10,321 | 19,723 → 19,087 | 30,705 → 29,408 | 3 → 3 | 0 → 0 |

[All run totals](published-benchmarks.csv) · [Per-call counters](published-calls.csv)

- **Merge Guide** started from a two-file extract of [Intel Torch Tweak at 5734784](https://github.com/intel/torch-tweak/tree/5734784420edb2a4e50b543103ca30ec2e123f20). The brief supplied [issue #214](https://github.com/intel/torch-tweak/issues/214) as the only eligible case. Both chats reproduced the sink error, added a failing regression, fixed it, passed 38 isolated tests, reviewed the diff, drafted a PR and read a record of [the original approval and merge](https://github.com/intel/torch-tweak/pull/215). Independent checks found three failures in eight cases before the fixes and none afterward. No live PR, upstream CI or maintainer review occurred in the replay.
- **Codex Insights** used the matching local-only wrapper and CLI with identical synthetic legacy data, separate writable caches and the same installed dependencies. Each verified both sessions and reported 3,000 historical tokens including 1,800 cached. The table counts the work to run and check the report.
- **Actions Nurse** used local Rules on the same sanitized TypeScript excerpt. Both chats cited the two affected imports and suggested a read-only comparison with the exports. The test excluded live URL retrieval.

We ran Actions Nurse 0.1.3 then 0.1.2, Merge Guide 0.4.0 then 0.4.1, and Insights 0.9.0 then 0.9.1. All chats used Codex CLI 0.180.0-alpha.5.1 with the same model at low reasoning effort, memory and subagents disabled. We excluded setup, independent checks, publication and reporting. The weekly display is shared and rounded. Zero visible movement cannot establish zero usage or per-chat subscription cost. One run per version cannot establish causality. Compare within a pair only. The earlier previews below used a separate setup.

## December 29, 2026 · [Three source previews](https://mangeshraut712.github.io/mangeshs-merge-guide/#preview-cards)

Each row compares one pair of fresh CLI chats on the same task. The budget includes the first uncached input, later uncached input and output. Cached input is separate. Model calls include the final response.

| Task | Baseline → preview | Startup | Budget | Cached input | Calls | Weekly meter movement (percentage points) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Intel timer replay | 0.4.0 → 0.4.1 | 9,250 → 9,274 | 17,197 → 14,551 | 87,867 → 89,851 | 8 → 9 | 0 → 0 |
| Two synthetic sessions | 0.9.0 → 0.9.1 | 9,674 → 9,674 | 13,335 → 11,375 | 34,442 → 19,917 | 4 → 3 | +1 → 0 |
| Synthetic TypeScript error | 0.1.2 → 0.1.3 | 9,600 → 9,147 | 11,338 → 10,329 | 20,546 → 19,069 | 3 → 3 | 0 → 0 |

The 0.4.1 replay used the Intel setup below and passed 38 isolated tests. We selected the variant under 15,000. Two other variants missed that target (16,294 and 15,821) but used less cached input (71,577 and 84,303). The 0.4.1 preview used more total tokens including cache than 0.3.1. No new upstream PR was submitted.

[Insights at 993ece7](https://github.com/mangeshraut712/codex-insights/commit/993ece7e97e2a17894e3076d7dcbfeedadb2d41f) verified two sessions with 3,000 historical tokens, including 1,800 cached, using an explicit writable cache directory. We excluded an invalid setup and an earlier draft. The [follow-up prompt and report guidance](https://github.com/mangeshraut712/codex-insights/pull/54) is outside this measurement. [Actions Nurse at e66c533](https://github.com/mangeshraut712/actions-nurse/commit/e66c533c5ecea1591fb94525d9b4403e0bf593d7) used local Rules to identify both missing exports before [follow-up guidance on evidence and uncertainty](https://github.com/mangeshraut712/actions-nurse/pull/71). The shared meter cannot attribute plan usage to a single chat. Different tasks, one run per revision and changing startup context limit comparisons. Use the installation pages for current release links. These measurements cover the specified previews.

## December 29, 2026 · [npm v0.4.0](https://www.npmjs.com/package/@mangeshraut712/merge-guide/v/0.4.0)

[All 12 release jobs](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52519025086) passed for [the release commit](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/72a692071be4333a103502f7fbbc675af352b4b4). The [npm workflow](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52519038396) published with provenance. The installer has three targets. ChatGPT dots and Grok instructions describe setup paths without end-to-end validation in those hosts.

The [matched replay](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#preview) used two fresh Codex CLI chats on [Intel Torch Tweak #214](https://github.com/intel/torch-tweak/issues/214). The same prompt, Intel shortlist, policy summary, [base revision](https://github.com/intel/torch-tweak/tree/5734784420edb2a4e50b543103ca30ec2e123f20), standalone test harness and historical evidence were supplied to both. Each chat reproduced the defect, added a failing regression, fixed it, passed 38 isolated timer tests, drafted a PR and checked the recorded outcome of [PR #215](https://github.com/intel/torch-tweak/pull/215). The original PR had seven successful checks. The replay patches did not run upstream CI or receive maintainer review.

Each chat had eight model calls and 9,250 initial uncached input tokens. The v0.3.1 run used 15,510 uncached input tokens including startup, 1,259 output tokens and 86,129 cached input tokens. The v0.4.0 run used 15,924, 1,273 and 87,867 respectively. All eight increments reconciled to the CLI totals for each chat. The shared weekly meter showed no whole percentage point change during either run. Exact plan cost is unknown.

The [14 earlier observations](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#history) include a v0.4.0 triage run and earlier tasks with different starting points. Neither series measures the cost of a new live contribution through acceptance on the same issue.

## December 27, 2026 · [npm v0.2.0](https://www.npmjs.com/package/@mangeshraut712/merge-guide/v/0.2.0)

[All 12 release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52072553792) passed on [b6130ff](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/b6130ff8aadc2c75ed2f8ebf83c23565284ae960). The [publish run](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52072582178) completed successfully, and the registry lists `0.2.0` as `latest`. `npm pack --dry-run` on that tagged source lists 50 files and no `test_*.py` entries. A later documentation update adds `references/helpers.md`, so a pack of that source lists 51 files. This checks delivery. Discovery and invocation depend on the agent and its configuration. Live GitHub helper runs and a fresh independent usability session were not part of this documentation update.

## December 17, 2026 · [npm v0.1.10](https://www.npmjs.com/package/@mangeshraut712/merge-guide/v/0.1.10)

[All 12 checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/50044856880) passed on [7bb5ed9](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/7bb5ed9387f772276fd920b949331ba0b67e29b5). The [publish run](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/50045128570) produced a package whose SHA-512 digest and source revision matched the npm provenance statement. All 43 packaged files matched the tagged source. A fresh npx installation reproduced the 24 skill files byte for byte. This checks delivery. Discovery and invocation depend on the agent and its configuration.

## December 11, 2026 · [Release 0.1.9](https://github.com/mangeshraut712/mangeshs-merge-guide/releases/tag/v0.1.9)

An approved pull request can still be blocked. [PR #28](https://github.com/mangeshraut712/mangeshs-merge-guide/pull/28) surfaced unresolved discussions and incomplete thread data. [PR #29](https://github.com/mangeshraut712/mangeshs-merge-guide/pull/29) preserved the distinction between a required first review and a follow-up review when the thread list is complete and clear. The helper flags missing thread data on blocked PRs for inspection.

| Check | Verified evidence |
| --- | --- |
| Source | [Release commit a3e6592](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/a3e6592b72efb40509d7139df173b5ed35c85e59) includes [regression tests for these cases](https://github.com/mangeshraut712/mangeshs-merge-guide/blob/a3e6592b72efb40509d7139df173b5ed35c85e59/skills/oss-contribution-insights/scripts/test_open_pr_triage.py#L47-L105). |
| Continuous integration | [All 12 jobs passed](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/48879327624). Nine covered Node 22, 24 and 26 on Linux, macOS and Windows. Two tested Python helpers on 3.10 and 3.13. One validated the plugin. |
| Publication | The [publish workflow](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/48881159622) and the [npm provenance record](https://registry.npmjs.org/-/npm/v1/attestations/@mangeshraut712%2fmerge-guide@0.1.9) identify the same source commit. The [package archive](https://registry.npmjs.org/@mangeshraut712/merge-guide/-/merge-guide-0.1.9.tgz) matched both the registry integrity value and the SHA-512 digest in the provenance record. |

All 40 offline tests in the published `test_open_pr_triage.py` module passed on a separate run using synthetic data. These checks cover the tested scenarios and package contents. They do not independently authenticate the signing chain or measure how often a real PR gets merged.

## November 28 release candidate 0.1.6

On macOS with Node 26.13.1, 19 installer tests and 36 Python tests passed. Packed-package journeys passed with npm 11 and npm 12 for all three targets: dry run, project install, file integrity, managed upgrade, backup and local edit preservation. The npm 12 check initially failed because the harness expected an array from npm pack; it now accepts both report formats.

A live read-only collection of [Claude Agent SDK Python #1536](https://github.com/anthropics/claude-agent-sdk-python/pull/1536) produced a complete snapshot for head `18a0e76ae0203cc87cebe6445beed0d782040946` and three workflow runs requiring authorization. Synthetic tests exercised eligible and ineligible merge decisions. Hosted merge execution, model-driven invocation in each IDE, and a fresh independent human usability session remain unverified for this candidate.

## November 14 release 0.1.3 with provenance

The [publish workflow](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/43575722083) passed and npm accepted version 0.1.3. After registry processing completed, anonymous metadata and tarball downloads returned HTTP 200. The downloaded SHA-512 matched the provenance subject, which identifies this repository and source commit `26e2830df116ea6cf162ca7a1b91225f2bedbc63`. The tarball SHA-1 is `6acd29d712c5cc5c7c5c594151753c0bf274ebef`.

Fresh-cache public npx checks passed for Codex, Claude Code and Cursor: write-free dry runs, actual project installs, marker version 0.1.3 and installed-file hash verification. All nine [source CI checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/43575529372) passed. These verify package installation, not agent task execution or upstream acceptance. Version 0.1.2 remains unchanged and has no provenance metadata.

## November 14 release 0.1.2

Registry version 0.1.2 and the latest tag are confirmed. Fresh-cache npm execution on macOS passed for Codex, Claude Code and Cursor: write-free dry runs, managed upgrades from 0.1.1, preservation of Python bytecode in backups, and refusal to overwrite added cache-directory notes. These checks verify installation and upgrade behavior, not agent task execution or upstream acceptance.

The release source passed 18 installer tests, 28 Python tests and packed-package checks. All nine [hosted release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/43573480190) passed. The published tarball SHA-1 is `af1fe87b81ed0aef3ddfe1a15de11a9040a7928f`.

## November 14 upgrade regression

Release 0.1.1 passes 16 installer tests, including a failing-before/passing-after regression for managed upgrades after Python helpers generate bytecode. Packed Codex, Claude and Cursor installs preserve the complete backup and still refuse edited source or additional notes. Independent review found no blockers. npm accepted version 0.1.1 and the registry confirms it is available. All nine hosted checks passed on Linux, macOS and Windows with Node 22, 24 and 26.

## November 13 registry and installed-skill verification

Fresh-cache `npx @mangeshraut712/merge-guide@0.1.0` checks passed on macOS with Node 26.13.0: Codex, Claude Code and Cursor project installs, write-free dry runs, refusal to overwrite, managed upgrades, and refusal to upgrade edited files without changing them. This verifies the published registry release, superseding the earlier pending-publication note below.

The current source also passes 15 installer tests, 28 helper/packaging tests, 3 adoption tests, and expanded packed-package checks that verify upgrade backups and preservation of local edits for all three targets. A first-reader scenario check found that helper paths depended on the working directory; commands now resolve from the installed skill root. The anchored ledger command was executed successfully outside the skill repository against synthetic data. These checks do not certify native agent task invocation or maintainer acceptance.

## November 12 maintenance refresh

Local macOS / Node 26.13.0: 15 installer tests, 28 evidence-helper tests, and 3 analytics tests passed. Packed installs into isolated Codex, Claude Code and Cursor targets verified complete file parity, dry runs and refusal to overwrite existing files. The skill metadata validator passed. The detailed validation workflow moved into a linked reference; it remains part of the installed package. This does not measure model quality or contribution acceptance.

The current CI matrix targets Node 22, 24 and 26 on Linux, macOS and Windows. Check the latest [release-check run](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/workflows/ci.yml) for the exact revision and outcomes. Earlier results below remain dated historical evidence.

## Earlier audit

Observed 12 November 2026 against public commit [1fc6cf2](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/1fc6cf2730c1f0aa9a1ec325534e10be7ddecb36). This is a reproducibility report, not a merge-rate or adoption claim.

| Check | Observed result | Boundary |
| --- | --- | --- |
| Public package | 20 files matched published Git blob hashes | Source export, not a fresh unauthenticated clone |
| Folder-only installation | Complete skill and MIT notice copied into isolated home | Existing Linux host, not a fresh operating system |
| No-overwrite instructions | Empty target succeeded; existing directory, file and dangling symlink refused unchanged | POSIX shell; not concurrent installer protection |
| Codex discovery | Enabled user skill, exact Mangesh’s Merge Guide title/default prompt, zero errors | Codex 0.167.0-alpha.4 only |
| Repository helpers | 28 tests passed | Offline tests with synthetic or mocked data |
| Installed-folder tests | 27 passed, one expected repository-parity skip | No repository root in standalone installation |
| Native task invocation | Blocked before thread start by host sandbox setup | No successful model execution or authentication established |

The invocation error was `app-server socket directory must be a user-owned directory with mode 0700`. No credential copying, security bypass or permission workaround was performed. This host failure is not evidence of a failed package installation; discovery and execution are separate checks. Do not treat these results as Windows, macOS, all-runtime or live GitHub collector certification.

## Fixes driven by first-reader testing

- [Preserved the MIT notice in standalone installations](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/99975c7f728f813b750caf1907ee6fe5779e5161), with packaging regression tests.
- [Clarified first-time installation](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/9e7261db02b2d9f726f7c5d988e49fefd1d3dddc), prerequisites and distinct verification stages.
- [Fixed public CLI interface metadata](https://github.com/mangeshraut712/mangeshs-merge-guide/commit/1fc6cf2730c1f0aa9a1ec325534e10be7ddecb36) after a controlled comparison. This does not alter separately managed personal-skill requirements.

The broader guide has also been applied manually to an existing issue as a separate read-only exercise. That does not establish native invocation, an independently tested upstream fix or maintainer acceptance. No merge improvement percentage is supported.

## Native macOS release check

On 12 November 2026, Node 24.22.0/npm 11.19.1 ran all 15 installer tests and 28 Python tests successfully. The initial installer tests failed because macOS temporary paths used a `/var` symlink; canonicalizing the freshly created test fixture directory fixed the harness without relaxing product symlink refusal. Deliberate symlink-rejection tests still passed. This does not establish native Windows support or successful agent-task invocation. The npm release was still pending at that stage.


## Version 0.1.0 release validation

The renamed repository was freshly cloned from `mangeshraut712/mangeshs-merge-guide`. On 12 November 2026, local macOS validation with Node 26.13.0/npm 11.20.0 passed 15 installer tests, 28 Python tests, and packed CLI installation checks for all three explicit target destinations. All 27 local Markdown file links resolved; no GitHub links to the old repository name remained. The installed skill identifier intentionally remains `oss-contribution-insights`.

[Native CI on commit 09d4106](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/43182990902) passed all six Linux/macOS/Windows × Node 20/24 jobs. Every job ran:

- All 15 installer tests, including refusal of symlinks, edited installations and existing destinations.
- `npm pack` and execution through the packaged CLI for Codex, Claude Code and Cursor project destinations: dry run without writes, full byte-for-byte source parity, marker version/hash checks, and refusal to overwrite.
- All 28 offline Python helper and packaging tests.

The first matrix run exposed a Windows/Node 20 shell-glob difference in the test command. Naming the installer test file explicitly fixed the harness; no tests were removed or skipped. Native installer checks do not certify agent discovery, model invocation, every ACL configuration or every IDE version. The earlier host startup limitation remains relevant to task invocation.

The prepared release package is [`@mangeshraut712/merge-guide@0.1.0`](https://www.npmjs.com/package/@mangeshraut712/merge-guide). The tarball allowlist contains 24 public files, no runtime dependencies and no install hooks. Public registry installation is a separate final release check from the local tarball smoke tests above. npm publication was attempted and rejected with E403 because the account requires 2FA. At that earlier checkpoint, the registry release and post-publication npx check were pending. The November 13 verification above confirms the subsequent publication.
