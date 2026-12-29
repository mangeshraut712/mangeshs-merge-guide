# Mangesh’s Merge Guide

Merge Guide is a free skill for Codex, Claude Code and Cursor. It helps you take **one** open-source change from “this looks broken” to a reviewable pull request: reproduce the bug, test the fix, and see who needs to act next.

**If you are new to GitHub:** you pick a real issue, prove the failure, and prepare a clear handoff. The skill does not merge the pull request, send messages, or promise that a maintainer will accept the work.

**If you already contribute:** the same loop adds optional Python helpers for open-PR triage, evidence snapshots, exact-head readiness, CI timing, review maps and contribution reports. A ready helper result is still not permission to merge.

Current release: **[v0.3.1](https://github.com/mangeshraut712/mangeshs-merge-guide/releases/tag/v0.3.1)** · npm [`@mangeshraut712/merge-guide@0.3.1`](https://www.npmjs.com/package/@mangeshraut712/merge-guide)

[![Release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/mangeshraut712/mangeshs-merge-guide/actions)
[![npm version](https://img.shields.io/npm/v/@mangeshraut712/merge-guide)](https://www.npmjs.com/package/@mangeshraut712/merge-guide)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![npm downloads per week](https://img.shields.io/npm/dw/@mangeshraut712/merge-guide)](https://www.npmjs.com/package/@mangeshraut712/merge-guide)

[All skills](https://mangeshraut712.github.io/mangeshs-merge-guide/) · [Try Merge Guide](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/) · [Live npm downloads](https://mangeshraut712.github.io/mangeshs-merge-guide/analytics/) · [Share feedback](https://github.com/mangeshraut712/mangeshs-merge-guide/issues/new?template=skill-feedback.yml) (public, omit private data)

[Try it in 10 seconds](#try-it-in-10-seconds) · [Which skill?](#which-skill-should-i-use) · [Upgrade to Lite](#upgrade-to-lite) · [Install details](#terminal-installer) · [First contribution](docs/walkthrough.md)

## Try it in 10 seconds

Needs Node.js 20+ and npm. Preview first: `--dry-run` prints the destination and writes nothing. Your agent must already be installed.

```sh
npx @mangeshraut712/merge-guide@latest install --target codex --dry-run
npx @mangeshraut712/merge-guide@latest install --target claude --dry-run
npx @mangeshraut712/merge-guide@latest install --target cursor --dry-run
```

When the preview looks right, drop `--dry-run` for the agent you use:

```sh
npx @mangeshraut712/merge-guide@latest install --target codex
```

Replace `codex` with `claude` or `cursor`. To pin this release, use `@mangeshraut712/merge-guide@0.3.1`. An existing installation is refused; use `--upgrade` only for an unchanged managed copy. See [installer options](docs/installer.md).

After install, start a new agent session and invoke `oss-contribution-insights` (`$oss-contribution-insights` in Codex, `/oss-contribution-insights` in Claude Code or Cursor). Claude Code can also install the [plugin](#claude-code-plugin).

## Upgrade to Lite

Version 0.3.1 starts with one issue, explicit invocation and no subagents. The npm installer includes [one compact reference](skills/oss-contribution-insights/references/lite.md) and the runtime helpers. Add `--full` for the extended reference library. Both editions keep the same skill name and review requirements.

**Already installed?** Run the latest installer’s read-only version check with your original target and scope. It works with older managed copies. Preview the upgrade and apply it only to an unchanged managed installation.

```sh
npx @mangeshraut712/merge-guide@latest status --target codex
npx @mangeshraut712/merge-guide@0.3.1 install --target codex --upgrade --dry-run
npx @mangeshraut712/merge-guide@0.3.1 install --target codex --upgrade
```

Use the original target and scope. Manual copies and local edits require [separate handling](docs/installer.md#existing-installations-and-upgrades). A new GitHub or npm release does not change existing installations. Start a new session and invoke `$oss-contribution-insights` in Codex. See the [release notes](CHANGELOG.md) for the changes and limits.

For release notifications on older versions, select **Watch → Custom → Releases** on GitHub. From 0.3.1, the online GitHub scope check can also show a newer stable release. [How the notice works and how to turn it off](docs/installer.md#update-notices).

## Which skill should I use?

| Skill | Use it when | You get back | Try it |
| --- | --- | --- | --- |
| **Merge Guide** (this repo) | You have an issue, a local fix, or an open pull request | A reproduced failure, a tested change, and the next owner | [Walkthrough](docs/walkthrough.md) · [live demo](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/) |
| **[Codex Insights](https://github.com/mangeshraut712/codex-insights)** | You want a private report from local Codex sessions | An HTML report of recurring errors and a next experiment | [Insights demo](https://mangeshraut712.github.io/mangeshs-merge-guide/insights/) |
| **[Actions Nurse](https://github.com/mangeshraut712/actions-nurse)** | A GitHub Actions run failed and the log is noisy | The first useful error and one safe next check | [Actions Nurse demo](https://mangeshraut712.github.io/mangeshs-merge-guide/actions-nurse/) |

All three skills are free under the MIT license. Optional support through [GitHub Sponsors](https://github.com/sponsors/mangeshraut712) or [Buy Me a Coffee](https://buymeacoffee.com/mangeshraut) helps maintain them. [Star Merge Guide](https://github.com/mangeshraut712/mangeshs-merge-guide) if it helped you find the next step.

## What changed from v0.1.10 to v0.2.0

These rows use the published helper lists and **synthetic** `v0.2.0` command output from this repository. They are not adoption, speed or merge-rate claims.

| Check | v0.1.10 | v0.2.0 |
| --- | --- | --- |
| Optional helpers in the README | Six scripts: `ledger.py`, `collect_pr_evidence.py`, `issue_claims.py`, `noise_check.py`, `merge_stats.py`, `open_pr_triage.py` | Sixteen runtime scripts, including those six plus inbox, batch collection, verification cache, merge readiness, CI timing, review-to-fix map, advisory duplicate detection, batch handoff, contribution report, and shared `helper_io.py`. Catalog: [helpers](skills/oss-contribution-insights/references/helpers.md) |
| Evidence snapshot | Collector used GET requests and recorded partial failures and head changes | Collector also records paginated GraphQL review threads |
| Readiness on a synthetic snapshot | No `merge_readiness.py` in the published helper list | `merge_readiness.py SNAPSHOT --require unit` printed `Exact-head readiness: ready on aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` and exited 0. The same snapshot with an approval on an older commit printed `not ready` / `stale_approval` and exited 2 |
| Contribution credits | `ledger.py summary` on `example-ledger.json` | Same ledger summary still works (`pr_records`: 3). `contribution_report.py` on `example-contributions.json` printed `Contribution evidence report: 2 unique credits` and `default-branch landings 1, pending 1, duplicates dropped 0`. The undeclared ledger exits 2 with `coverage_undeclared, missing_landed_branch` |
| Packed installer | v0.1.10 results recorded 43 packaged files | `npm pack --dry-run` lists 51 files, including the helper catalog, and no `test_*.py` entries. A project dry-run reported `"files": 49` |

Reproduce the synthetic commands from the repository root with Python 3.10+:

```sh
python3 skills/oss-contribution-insights/scripts/ledger.py summary skills/oss-contribution-insights/assets/example-ledger.json
python3 skills/oss-contribution-insights/scripts/contribution_report.py skills/oss-contribution-insights/assets/example-contributions.json
```

## Start with one contribution

Choose a wanted change, reproduce the failure through the command or API that users call, and identify who can act next. The [five-line PR handoff](skills/oss-contribution-insights/references/field-tested-decisions.md#five-line-pr-handoff) covers the problem, fix, proof, limits and next owner. [Five reviewer examples](skills/oss-contribution-insights/references/field-tested-decisions.md#what-reviewers-checked) show when to correct a test claim, replay a failing sequence or leave a decision to maintainers.

## When checks pass but a PR is still blocked

Should you ask for another review, answer a comment or check a branch rule? The optional [PR triage helper](#optional-evidence-helpers) distinguishes cases like these.

| What GitHub reports | Helper result | Next step |
| --- | --- | --- |
| A required review is pending and there are no open threads | `awaiting_review` | Wait for the reviewer. |
| A reviewer requested changes, you pushed a fix and no threads remain open | `awaiting_rereview` | Check that the fix answers the request before asking for another look. |
| The PR is approved but blocked, and the thread list is incomplete | `inspect_gates` | Read the remaining discussions and check the branch rules before suggesting a merge. |

[See the regression tests](skills/oss-contribution-insights/scripts/test_open_pr_triage.py#L47-L105) or [work through a review](skills/oss-contribution-insights/references/contributor-playbook.md).

## Project status and adoption

[Mangesh Raut](https://github.com/mangeshraut712) is the primary maintainer.

- **[npm v0.2.0](https://www.npmjs.com/package/@mangeshraut712/merge-guide/v/0.2.0)** ships the helper loop above. [All 12 release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52072553792) passed on the [tagged source](https://github.com/mangeshraut712/mangeshs-merge-guide/tree/v0.2.0) before [publication with provenance](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52072582178). The previous published line remains [v0.1.10](https://www.npmjs.com/package/@mangeshraut712/merge-guide/v/0.1.10).
- **[318 npm downloads](https://api.npmjs.org/downloads/point/2026-12-10:2026-12-16/@mangeshraut712/merge-guide)** on December 10–16, 2026, up from [82 the previous week](https://api.npmjs.org/downloads/point/2026-12-03:2026-12-09/@mangeshraut712/merge-guide). The [30-day total](https://api.npmjs.org/downloads/point/2026-11-17:2026-12-16/@mangeshraut712/merge-guide) was **1,517**. These counts predate v0.1.10 and v0.2.0 and include repeat and automated downloads. [Snapshot](docs/adoption.json) · [Verify the counts](docs/analytics.md)
- **[Three upstream case studies](docs/case-studies.md)** show how the maintainer tested fixes for a CLI, a Python warning and keyboard navigation. These examples document his own contributions. Adoption by those projects remains unverified.

[Release validation](docs/results.md) · [Helper verification matrix](docs/rc-verification-matrix.md) · [Troubleshooting](docs/troubleshooting.md) · [Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Maintenance](docs/maintenance.md) · [Documentation map](docs/README.md)

## Workflow at a glance

```mermaid
flowchart LR
    A[Check policy and ownership] --> B[Reproduce the issue]
    B --> C[Implement and test]
    C --> D[Inspect the diff]
    D --> E[Publish when authorized]
    E --> F[Address review and CI]
    F --> G[Verify merge or blocker]
```

Text alternative: check policy and ownership, reproduce, fix and test, inspect the diff, publish only with authorization, address feedback, then verify the actual outcome. The diagram describes a workflow, not a promise of maintainer acceptance. See [worked examples](docs/examples.md).

## The working loop

1. **Choose useful work:** verify maintainer need, policy, ownership, duplicates and a feasible test.
2. **Reproduce:** establish the supported base, actual failure, expected contract and execution path.
3. **Fix and validate:** implement within authorized scope; demonstrate failing-before/passing-after behavior where applicable and run final-head checks.
4. **Prepare the PR:** independently inspect the diff; explain the problem, change, evidence and remaining risks. Publish only with authorization.
5. **Handle review:** map each comment to a change or reasoned response and supporting evidence. Respect authorship rules and maintainer attention.
6. **Follow through:** distinguish author-fixable issues from maintainer gates; verify acceptance or closure and learn from later corrections.

The output of a work session is a concrete patch or next step, exact validation results, unresolved feedback and the next action's owner. Historical ledgers and counts support a decision only when relevant; they are not the primary deliverable.

## Beginner to experienced contributor

The [contributor playbook](skills/oss-contribution-insights/references/contributor-playbook.md) covers first-issue setup, triage, fixes, PR preparation, review comments, respectful disagreement, blocked checks, complex changes and post-merge follow-through. Communication examples are private draft structures, never automatic messages. Expertise changes the depth of explanation, not the verification standard.

## Claude Code plugin

In Claude Code 2.1.275 or later, install the guide as a plugin from this repository's marketplace:

```text
/plugin install mangeshs-merge-guide --marketplace mangeshraut712/mangeshs-merge-guide
```

On earlier versions, add the marketplace first with `/plugin marketplace add mangeshraut712/mangeshs-merge-guide`, then run `/plugin install mangeshs-merge-guide@mangeshraut712`. Invoke the skill as `/mangeshs-merge-guide:oss-contribution-insights`. The plugin ships only the skill folder's instructions, references and optional Python helpers; it adds no hooks, MCP servers or background processes. Six helpers can reach the network, and only when you ask Claude to run them: `scripts/collect_pr_evidence.py`, `scripts/collect_pr_batch.py` and `scripts/issue_claims.py` make read-only `GET` requests to the GitHub REST API, `scripts/merge_stats.py` makes read-only `GET` search requests, and `scripts/open_pr_triage.py` and live `scripts/pr_inbox.py --author` send read-only GraphQL searches and checks hosted Actions records for an empty rollup, all through your own authenticated `gh` CLI. They print to the terminal and write only to an `--output` path you give. `scripts/ledger.py`, `scripts/noise_check.py`, `scripts/pr_inbox.py --from-triage`, `scripts/verification_cache.py`, `scripts/merge_readiness.py`, `scripts/ci_bottleneck.py`, `scripts/review_fix_map.py`, `scripts/duplicate_pr_detector.py`, `scripts/batch_handoff.py` and `scripts/contribution_report.py` only read local files. `scripts/helper_io.py` is a shared local library, not a command. Nothing runs or sends data unless you ask for it. Updates arrive when the `version` in `.claude-plugin/plugin.json` changes.

## Terminal installer

The npm package is `@mangeshraut712/merge-guide`. The installed skill keeps its original name, `oss-contribution-insights`, for compatibility. You can also [install from source](#quick-start-from-source).

Use Node.js 22, 24 or 26 (the current CI matrix) and npm:

```sh
npx @mangeshraut712/merge-guide@0.3.1 install --target codex --dry-run
npx @mangeshraut712/merge-guide@0.3.1 install --target codex
```

Replace `codex` with `claude` or `cursor`. The dry run shows the destination without writing; an existing installation is refused. To keep the installation in a project, run from that project's root and add `--scope project`. The version pin makes these commands reproducible. See [installer options and safe upgrades](docs/installer.md).

[npm package](https://www.npmjs.com/package/@mangeshraut712/merge-guide) · [release validation](docs/results.md). The installer provides the skill files; your chosen agent must already be installed and configured.

### Quick start from source

**Requirements:** Node.js 20+ for the installer and a working, configured agent runtime. Git is optional (GitHub’s Download ZIP works too). Python is needed only for the optional evidence helpers. Review downloaded source first.

After obtaining this repository, run from its root in your terminal (PowerShell or a POSIX shell):

```text
node cli/merge-guide.js install --target codex --dry-run
node cli/merge-guide.js install --target codex
```

Replace `codex` with `claude` or `cursor` for that runtime. Add `--scope project` to install only in your current project. Start with the dry run: it shows the exact destination without writing. Existing files are not overwritten. See [safe upgrades and local npx](docs/installer.md).

| Runtime | User-level destination | How to use it | Verified here |
| --- | --- | --- | --- |
| Codex | `~/.agents/skills/oss-contribution-insights` | `$oss-contribution-insights` | Linux discovery and display metadata; task execution host-blocked |
| Claude Code | `~/.claude/skills/oss-contribution-insights` (or `CLAUDE_CONFIG_DIR`), or the [plugin](#claude-code-plugin) | `/oss-contribution-insights`, or `/mangeshs-merge-guide:oss-contribution-insights` as a plugin | Plugin: `claude plugin validate --strict`, marketplace install and skill discovery on Linux with Claude Code 2.1.332; task execution not tested |
| Cursor | `~/.cursor/skills/oss-contribution-insights` | `/oss-contribution-insights` in Agent chat | Destination handling only; runtime discovery not tested |

Release checks passed on native Linux, macOS and Windows runners with Node 22, 24 and 26, including packed CLI installation, file integrity, dry runs and no-overwrite behavior. This is not a promise of support in every IDE or AI platform.

## Use the skill

Invoke the skill explicitly. Use the [fresh CLI options](skills/oss-contribution-insights/references/runtime.md#fresh-cli) when you need only local tools and GitHub CLI. For large repositories, start with [document headings](skills/oss-contribution-insights/references/runtime.md#reading-markdown) and the affected source. Group [reproduction and checks](skills/oss-contribution-insights/references/runtime.md#fewer-model-interactions). A [single foreground wait](skills/oss-contribution-insights/references/runtime.md#waiting-for-feedback) gathers CI and review updates. Read missing evidence before acting.

For one fix, start with the reported symptom and relevant paths. Request a [phase](skills/oss-contribution-insights/references/lite.md) only when needed. The [helper catalog](skills/oss-contribution-insights/references/helpers.md) covers compact checks, overlap detection and live PR evidence. The manual copy below includes all references.

First obtain this public repository using GitHub’s **Code → Download ZIP**, extract it, and open a terminal in the extracted repository root. If you prefer Git and have it installed:

```sh
git clone https://github.com/mangeshraut712/mangeshs-merge-guide.git
cd mangeshs-merge-guide
```

The release checks include a fresh clone of the renamed repository. Review the files before installing.

The skill folder is [`skills/oss-contribution-insights`](skills/oss-contribution-insights). Copy that complete directory to a skills location supported by your agent. For Codex, review the files, then copy it into `~/.agents/skills/oss-contribution-insights` without overwriting an existing installation. A working, configured Codex runtime is required to execute the skill; copying files alone does not provide one.

From the repository root, this POSIX-shell example copies the complete folder and refuses an existing target, including a dangling symlink. Stop other installers before running it; it is not a concurrent installer or updater. Windows users should copy the folder using their supported installation method without overwriting an existing copy.

```sh
(
  set -eu
  source_dir="skills/oss-contribution-insights"
  target="$HOME/.agents/skills/oss-contribution-insights"
  test -f "$source_dir/SKILL.md"
  if [ -e "$target" ] || [ -L "$target" ]; then
    printf '%s\n' "Target already exists; inspect it before updating: $target" >&2
    exit 1
  fi
  mkdir -p "$HOME/.agents/skills"
  cp -R "$source_dir" "$target"
  test -f "$target/SKILL.md"
  test -f "$target/LICENSE"
)
```

Check installation, discovery and invocation separately: files present means installed; the configured runtime listing the enabled skill means discovered; a completed task using it establishes invocation. Use your Codex version's supported skill-listing interface and verify the unchanged name `oss-contribution-insights`. Optional display metadata may vary by runtime. A runtime, sandbox or sign-in error before task execution does not prove the package failed. Use supported setup/help flows; do not copy credentials or bypass security controls to make a check pass.

Invoke `$oss-contribution-insights`, for example:

> Help me tackle this issue: check its scope and existing fixes, reproduce the bug, implement and test the smallest useful change locally, then prepare a PR draft. Do not publish yet.

For an existing PR:

> Read the current review feedback, inspect the actual diff, and address the authorized changes. Report final-head test evidence and any maintainer-only gates; draft replies without sending them.

This GitHub copy is separate from any personal skill installed in ChatGPT. Updating one does not automatically update the other. This repository does not install schedules or enable access to accounts.

## C and C++ work

The [C/C++ track](skills/oss-contribution-insights/references/c-cpp-contributions.md) covers real build configurations, regression tests, ownership and undefined behavior, sanitizers, concurrency, portability and ABI compatibility. The skill is Markdown and the optional evidence helpers remain Python: no demonstrated performance or integration need justifies a native rewrite of those small JSON/network tools. No C/C++ binary or compiler validation is claimed.

## Optional evidence helpers

Python 3.10+; live collectors also require an already authenticated GitHub CLI (`gh`). No third-party Python packages are required. The full catalog is in [helpers.md](skills/oss-contribution-insights/references/helpers.md).

```bash
python3 skills/oss-contribution-insights/scripts/ledger.py summary skills/oss-contribution-insights/assets/example-ledger.json
python3 skills/oss-contribution-insights/scripts/collect_pr_evidence.py OWNER/REPO NUMBER --output /path/to/private/new-snapshot.json
python3 skills/oss-contribution-insights/scripts/issue_claims.py OWNER/REPO ISSUE --me YOUR_LOGIN
python3 skills/oss-contribution-insights/scripts/noise_check.py /path/to/private/snapshot.json [...]
python3 skills/oss-contribution-insights/scripts/merge_stats.py --author YOUR_LOGIN [--exclude-owner OWNER] [--since YYYY-MM-DD]
python3 skills/oss-contribution-insights/scripts/open_pr_triage.py --author YOUR_LOGIN [--owner ORGANIZATION] [--stale-days 30] [--output /path/to/private/new-triage.json]
python3 skills/oss-contribution-insights/scripts/pr_inbox.py --from-triage /path/to/private/triage.json
python3 skills/oss-contribution-insights/scripts/collect_pr_batch.py OWNER/REPO NUMBER HEAD_SHA [OWNER/REPO NUMBER HEAD_SHA ...] --output /path/to/private/new-batch.json
python3 skills/oss-contribution-insights/scripts/verification_cache.py lookup --cache-dir /path/to/private/cache --head HEAD_SHA --base BASE_SHA --env ENV_FINGERPRINT
python3 skills/oss-contribution-insights/scripts/merge_readiness.py /path/to/private/snapshot.json --require CHECK
python3 skills/oss-contribution-insights/scripts/ci_bottleneck.py /path/to/private/runs.json
python3 skills/oss-contribution-insights/scripts/review_fix_map.py /path/to/private/findings.json
python3 skills/oss-contribution-insights/scripts/duplicate_pr_detector.py /path/to/private/prs.json
python3 skills/oss-contribution-insights/scripts/batch_handoff.py /path/to/private/plan.json
python3 skills/oss-contribution-insights/scripts/contribution_report.py /path/to/private/contributions.json
python3 -m unittest discover -s skills/oss-contribution-insights/scripts -p 'test_*.py' -v
```

The collector performs GET and GraphQL read requests only. It records partial failures, head changes and paginated review threads; it does not fetch repository policy, diffs or logs, verify tests, or publish anything. Offline tests use mocked responses; a green test suite is not proof of live GitHub access. Version `0.2.0` ships this helper set. See the [helper verification matrix](docs/rc-verification-matrix.md) and the [walkthrough helper loop](docs/walkthrough.md#5-check-your-open-prs-once-a-week).

## Privacy and scope

This public package contains generic guidance, code and synthetic examples only. No personal contribution ledger, private retrospective, session history, credentials or watcher checkpoints are included. Keep collected evidence outside this checkout and review it before sharing. A PR inventory is not an inventory of every kind of GitHub contribution.

Permissions remain separate: using the skill does not authorize external messages, pushes, PRs, merges, account changes or scheduling. Respect repository AI/human-authorship policies and access denials. Do not use another identity or route to bypass restrictions.

## Open-source contributions welcome

[Open an issue](https://github.com/mangeshraut712/mangeshs-merge-guide/issues/new/choose) for a reproducible problem or scoped improvement, or [submit a pull request](https://github.com/mangeshraut712/mangeshs-merge-guide/pulls). Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, tests, review expectations and privacy guidance. Acceptance depends on usefulness, correctness and maintainer review, not activity volume.

[WhoBurnedMore](https://github.com/arhxam/whoburnedmore) is a reference for inspectable open-source tooling and clear privacy documentation, not a dependency or a token-usage goal. No code is copied from it, and this guide does not upload usage data or start background sync.

If the guide helped you handle a PR, [share a workflow improvement](https://github.com/mangeshraut712/mangeshs-merge-guide/issues/new?template=workflow_improvement.md) with a public example or [support development](https://github.com/sponsors/mangeshraut712).

## Credits / Built With

Maintained by [Mangesh Raut](https://github.com/mangeshraut712) (`@mangeshraut712`). Documentation, packaging and helper work on this repository also used [Grok Bot / Cursor Agent](https://github.com/cursoragent) (`@cursoragent`), [OpenAI Codex](https://github.com/codex) (`@codex`) and [Claude](https://github.com/claude) (`@claude`). GitHub, OpenAI and Anthropic do not maintain this project.

## Provenance and development

Mangesh adapted this independent community project from his personal OSS Contribution Insights skill and removed private research. [Codex Insights](https://github.com/mangeshraut712/codex-insights) and [Actions Nurse](https://github.com/mangeshraut712/actions-nurse) are separate tools. See the [November 2026 research and validation guide](docs/november-2026-review.md) for earlier work.

Changes should include relevant offline tests and sourced, scoped reasoning. Do not turn a single merge into a universal success rule. Never commit real account-wide evidence as a test fixture.

## License

[MIT](LICENSE). The installable skill includes the same license notice. Contributions are welcome under the project’s existing terms.

[Repository guide](REPOSITORY_GUIDE.md) · [Contributing](CONTRIBUTING.md) · [Agent instructions](AGENTS.md)
