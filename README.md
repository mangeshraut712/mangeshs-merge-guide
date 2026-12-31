# Mangesh’s Merge Guide

**Find an issue worth your time and give maintainers a fix they can verify.**

Start with a GitHub organization, a repository or a PR. Merge Guide checks contribution rules, recent reviews and competing work before you spend time on a patch. Then it helps you reproduce the bug, add a regression test and respond to review. You decide what to publish. Maintainers decide what lands. When it does, [verify and celebrate the merge](#celebrate-a-verified-merge).

[Plan a contribution](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#journey) · [Setup](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#install) · [Compare all three skills](https://mangeshraut712.github.io/mangeshs-merge-guide/#compare)

**[Get started with the three free tools](https://mangeshraut712.github.io/mangeshs-merge-guide/start/#issue)** · Check a real issue for an existing fix.

## What the benchmark measured

Both chats reproduced [Intel’s timer bug](https://github.com/intel/torch-tweak/issues/214), fixed it, passed 38 isolated tests and drafted a PR. They checked the [original maintainer merge](https://github.com/intel/torch-tweak/pull/215) from recorded evidence. The replay excluded live CI and review.

| Tokens per fresh chat | v0.4.0 | v0.4.1 | Change |
| --- | ---: | ---: | ---: |
| Startup input | 9,781 | 9,781 | Unchanged |
| **Uncached input + output** | 15,273 | 14,902 | 2.43% fewer |
| Cached input | 73,863 | 72,728 | 1.54% fewer |
| Total including cache | 89,136 | 87,630 | 1.69% fewer |

One chat per version on the same task. Uncached input includes startup. The shared weekly meter stayed at 79% in both chats. Its rounded display cannot show exact usage per chat. **v0.4.3 is a documentation update** and was not benchmarked separately.

[Full comparison](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#benchmark) · [Per-call data](https://mangeshraut712.github.io/mangeshs-merge-guide/published-calls.csv)

**[Release v0.4.3](https://github.com/mangeshraut712/mangeshs-merge-guide/releases/tag/v0.4.3)** · [Interactive setup](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/) · [npm](https://www.npmjs.com/package/@mangeshraut712/merge-guide) · [Download Lite ZIP](https://github.com/mangeshraut712/mangeshs-merge-guide/releases/download/v0.4.3/Merge-Guide-Lite-0.4.3.zip)

[![Release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/workflows/ci.yml/badge.svg)](https://github.com/mangeshraut712/mangeshs-merge-guide/actions)
[![npm version](https://img.shields.io/npm/v/@mangeshraut712/merge-guide)](https://www.npmjs.com/package/@mangeshraut712/merge-guide)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![npm downloads per week](https://img.shields.io/npm/dw/@mangeshraut712/merge-guide)](https://www.npmjs.com/package/@mangeshraut712/merge-guide)

## Install or upgrade

For a new shared installation, preview the destination and run the install. Use Node.js 20+ and npm.

```sh
npx @mangeshraut712/merge-guide@latest install --target codex --dry-run
npx @mangeshraut712/merge-guide@latest install --target codex
```

For an existing installer-managed copy, use the same target and scope as before. Check the preview before applying the upgrade.

```sh
npx @mangeshraut712/merge-guide@latest install --target codex --upgrade --dry-run
npx @mangeshraut712/merge-guide@latest install --target codex --upgrade
npx @mangeshraut712/merge-guide@latest status --target codex
```

Replace `codex` with `claude` or `cursor` when appropriate. For project installs, add `--scope project` in the original repository. The installer refuses edited and unmanaged copies. [Compare those manually](#upgrade-to-lite). Start a fresh chat and explicitly request Merge Guide.

## Table of contents

1. [Benchmark](#what-the-benchmark-measured) · [Start with an organization](#start-with-an-organization) · [Choose your platform](#choose-your-platform)
2. [Features](#features)
3. [Install and invoke](#terminal-installer) · [ChatGPT dots](#chatgpt-dots) · [Grok Bot](#grok-bot) · [Grok Build and Cursor](#grok-build-and-cursor) · [Claude Code](#claude-code-plugin) · [Codex](#codex) · [Other agents](#other-agents-and-manual-installation)
4. [Prompts for issues, fixes and reviews](#use-the-skill)
5. [From issue to merge](#from-issue-to-merge) · [Blocked PRs](#when-checks-pass-but-a-pr-is-still-blocked) · [Celebrate a verified merge](#celebrate-a-verified-merge)
6. [Lite, full references and usage](#lite-and-full-references)
7. [Commands and evidence helpers](#optional-evidence-helpers) · [Install from source](#quick-start-from-source)
8. [Check your version and upgrade](#upgrade-to-lite) · [Troubleshooting](#troubleshooting)
9. [Privacy and permissions](#privacy-and-scope) · [Validation](#validation-and-examples)
10. [Related tools](#which-skill-should-i-use) · [Contribute](#contributing) · [Credits](#credits-and-license)

## Start with an organization

After [installing](#terminal-installer), select the skill in your agent. Try this prompt with an organization, your experience and the time you have.

> Use Merge Guide (`oss-contribution-insights`). I want to contribute to awslabs. I know Python and have two hours. Compare up to three active repositories. Recommend one issue I can reproduce locally. Explain why it fits, link the evidence and stop before claiming or editing anything.

| Where you are | What to give the agent | What to expect |
| --- | --- | --- |
| Organization | GitHub org, language, interests and time budget | A small shortlist based on activity, actual human reviews, contribution policy and test setup |
| Repository | `OWNER/REPO` or a URL | One recommended issue, its expected behavior and any competing work |
| Issue | Link, symptom and useful file paths | A reproduction, focused local patch and regression evidence within the authorized scope |
| Pull request | PR link and current review goals | A review checklist, draft responses and the next owner |
| Merge | PR link and linked issue | Verified status, actor, branch, commit, issue state and a short private recap |

If a repo is archived, closed to outside contributions or hard to test in the available time, explain the tradeoff and try another candidate. Unassigned issues can have active work in the discussion. Check recent comments and linked PRs before committing to a fix.

## Choose your platform

**Merge Guide** is the project name. **`oss-contribution-insights`** is the name to look for in your agent. Run `npx` commands in a terminal. Use the prompts and slash commands in the agent’s chat.

| Platform | Setup | How to start |
| --- | --- | --- |
| [ChatGPT dots](#chatgpt-dots) | Connect the computer that has the local skill | Ask your dot to use Merge Guide on that computer |
| [ChatGPT desktop](#chatgpt-dots) | Check **Skills** for the local skill | Type `@` and select **Mangesh’s Merge Guide** when listed |
| [Grok Bot](#grok-bot) | Give the Bot the workflow, then optionally save it as a private skill | Ask for **Merge Guide** by name |
| [Grok Build](#grok-build-and-cursor) | Local installation in a supported skills directory | Select `/oss-contribution-insights` when available |
| [Cursor](#grok-build-and-cursor) | `--target cursor` | `/oss-contribution-insights` in Agent chat |
| [Claude Code](#claude-code-plugin) | `--target claude` or the marketplace plugin | `/oss-contribution-insights` or the [plugin command](#claude-code-plugin) |
| [Codex CLI or IDE](#codex) | `--target codex` | `$oss-contribution-insights` |
| [Other agents](#other-agents-and-manual-installation) | Import the complete skill folder if supported | Use the host’s skill picker or the [portable prompt](#grok-bot) |

The installer accepts exactly three target names — `codex`, `claude` and `cursor`. The ChatGPT and Grok paths below follow their platform documentation. Runtime access depends on your account, workspace policy and available tools.

## Features

| What you need | What the guide helps you do |
| --- | --- |
| Find a project | Shortlist public repositories and issues with optional language and label filters. Skip discovery for a known issue. |
| Pick a useful issue | Read contribution rules, check assignments and look for overlapping or already merged fixes. |
| Reproduce a bug | Capture the failing input, expected behavior, actual result and smallest reliable test. |
| Make a focused fix | Inspect the relevant code, preserve unrelated edits and test the regression plus a nearby working case. |
| Keep context small | Index Markdown headings, read selected lines, summarize trusted checks and save failure logs privately when requested. |
| Draft a PR | Explain the problem, change, proof, limitations and next owner in the repository’s format. |
| Respond to review | Match each finding to a code change, test or reasoned response. Draft replies for review. |
| Check merge readiness | Compare the tested commit with the current PR, check approvals, rules, CI and unresolved threads. Verify the merged tree and issue state afterward. |
| Celebrate a merge | Record what landed and who merged it. Distinguish people, automation, self-merges and missing evidence. |
| Resume or triage | Reuse a local checkpoint for unchanged work, refresh live evidence and group open PRs by next action. |
| Track contributions | Use optional local evidence reports to distinguish landed work, pending work and duplicate records. |

## Terminal installer

Use an installed agent, Node.js 20+ and npm. The release matrix covers Node 22, 24 and 26. Pick **one** installation path. Preview the destination with `--dry-run`, then run the matching install command.

**Shared local skills directory** · `~/.agents/skills/oss-contribution-insights`

```sh
npx @mangeshraut712/merge-guide@latest install --target codex --dry-run
npx @mangeshraut712/merge-guide@latest install --target codex
```

**Claude Code** · `~/.claude/skills/oss-contribution-insights` or your configured Claude directory

```sh
npx @mangeshraut712/merge-guide@latest install --target claude --dry-run
npx @mangeshraut712/merge-guide@latest install --target claude
```

**Cursor or local Grok Build** · `~/.cursor/skills/oss-contribution-insights`

```sh
npx @mangeshraut712/merge-guide@latest install --target cursor --dry-run
npx @mangeshraut712/merge-guide@latest install --target cursor
```

- For one project, run both commands from its root with `--scope project`. Check the destination before committing project files.
- To reproduce this release, replace `@latest` with `@0.4.3`. For existing copies, follow [upgrade instructions](#upgrade-to-lite).
- Open a new agent session, locate the skill and try a [read-only request](#use-the-skill). The installer copies files. Your agent still needs access to the repository and any tools you want it to run.

### ChatGPT dots

1. On the computer with your checkout, use the [shared local skills installation](#terminal-installer). In ChatGPT desktop, look under **Skills** for **Mangesh’s Merge Guide**.
2. Open your dot’s profile on that computer. Under **Computers**, select the computer, review the requested access and confirm if appropriate. A local skill needs a connected computer.
3. Give your dot the repository location and issue link. Ask it to confirm the local skill is available before doing any work.

> On my connected computer, use Mangesh’s Merge Guide (`oss-contribution-insights`) in the checkout for OWNER/REPO. Check issue #123 for duplicates and explain how to reproduce it. Keep this read-only. If the skill or checkout is unavailable, tell me what is missing.

For a desktop chat, type `@` and select the skill if it appears. GitHub app access is separate from local file access. See [connecting a computer to your dot](https://learn.chatgpt.com/docs/dots/computers-and-apps) and [ChatGPT skills](https://learn.chatgpt.com/docs/build-skills).

### Grok Bot

Start with a one-time request. Share the [pinned skill instructions](https://github.com/mangeshraut712/mangeshs-merge-guide/blob/v0.4.3/skills/oss-contribution-insights/SKILL.md) and an issue link the Bot can access. If it cannot open links, paste the relevant public text. This portable prompt also works for chat-only tools.

> Use the Merge Guide workflow for OWNER/REPO#123. Check the project rules, ownership and existing fixes. Give me reproduction steps, a minimal test plan and the next owner. Separate observations from proposed checks. If you cannot access the repository or execute commands, list what remains unverified. Do not publish anything.

- After checking the result, ask the Bot to **save the process as a private skill named Merge Guide**. Keep the approval boundaries and omit project data.
- Next time, ask “Use Merge Guide to review OWNER/REPO#456.” If unavailable, open **Connect apps**, select the connected count and check **Private skills** for that Bot.
- Saving instructions does not transfer the Python helpers, local checkout or GitHub access. Use [Grok Build](#grok-build-and-cursor) for a local folder-based setup. See [Grok Bot skills](https://docs.grok.com/grok-bot/skills-routines-and-automations).

### Grok Build and Cursor

Use the [Cursor directory installation](#terminal-installer) on the machine running the agent. Grok Build can also discover `.agents/skills`. If it already lists the shared copy, keep a single installation. Open the project and select `/oss-contribution-insights` in chat.

> /oss-contribution-insights Inspect the current diff and suggest the smallest regression test. Leave the files unchanged.

Check discovery separately on a cloud worker. Local skills may require additional configuration there. See [Grok Build skills](https://grok.com/help/customization/skills) and [Cursor skills](https://cursor.com/docs/skills).

### Claude Code plugin

For the npm installation, use `/oss-contribution-insights`. If you prefer the [Claude Code marketplace](https://code.claude.com/docs/en/discover-plugins), run these commands inside Claude Code instead.

```text
/plugin marketplace add mangeshraut712/mangeshs-merge-guide
/plugin install mangeshs-merge-guide@mangeshraut712
```

Confirm the plugin is enabled in `/plugin`, then use its namespaced command.

```text
/mangeshs-merge-guide:oss-contribution-insights Review OWNER/REPO#123 and draft a test plan only.
```

The plugin includes the full reference library and optional helpers. See the [Claude Code walkthrough](docs/walkthrough.md).

### Codex

In the CLI or IDE, use `/skills` to find the skill or type `$` to select it. See [skill discovery](https://learn.chatgpt.com/docs/build-skills).

```text
$oss-contribution-insights Reproduce OWNER/REPO#123 locally and report the failing command. Stop before editing.
```

### Other agents and manual installation

Download the [Lite ZIP](https://github.com/mangeshraut712/mangeshs-merge-guide/releases/download/v0.4.3/Merge-Guide-Lite-0.4.3.zip) or use the [full source folder](skills/oss-contribution-insights). Review the files and import the complete `oss-contribution-insights` directory into the agent’s documented skills location. Keep `SKILL.md`, `scripts/`, `references/`, assets and the license together.

For a custom destination, replace the example path with the exact new folder. Preview first, then remove `--dry-run` if correct. Use `--dest` on its own without `--target`.

```sh
npx @mangeshraut712/merge-guide@latest install --dest "./my-skills/oss-contribution-insights" --dry-run
```

If your platform only accepts text, use the [portable prompt](#grok-bot). Ask it to label any checks it cannot perform.

## Use the skill

Select the skill for your platform, then paste one request. Replace `OWNER/REPO`, the issue or PR number and sample paths with your own. A direct GitHub link works when the agent can open it.

| Goal | Prompt to copy |
| --- | --- |
| Assess an issue | “Check OWNER/REPO#123 for project rules, existing claims and competing fixes. Recommend whether to proceed. No edits or comments.” |
| Fix locally | “A blank date crashes the importer in `src/importer.py`. Reproduce it, add a regression test, fix it locally and test a valid date. Show commands and results. Stop before pushing.” |
| Draft a pull request | “Review my diff against the base branch. Draft the PR using the project template. Include test evidence and skipped checks. Keep it local.” |
| Submit after review | “Show me the target repository, base, proposed branch, final diff and test results. Check duplicates and signoffs. Wait for my approval before pushing or opening a PR. Leave the merge to the maintainer.” |
| Review an open PR | “Inspect OWNER/REPO#456 at its current commit. Group unresolved feedback and failed checks by owner. Draft replies without posting.” |
| Check readiness | “Check approvals, required CI, conflicts, branch rules and all review threads on OWNER/REPO#456. Report blockers. Do not merge.” |
| Verify a merge | “Check whether PR #456 landed on main, compare the merged tree with the tested revision and confirm the status of issue #123.” |

## Optional compact CLI run

Use a trusted offline fixture with a writable working copy. Keep live checks for real contributions. If another installed copy has the same name, select only the intended local copy for the run. See the benchmark notes for the process-scoped setting.

For a fresh Codex CLI chat, save your task in `task.txt` with the explicit path to the local skill. Run from the trusted task directory. These flags apply to this process only.

```sh
codex exec -c 'personality="none"' --verbosity low --effort low \
  --no-read-memories --no-subagents --disable apps --disable plugins \
  --web-search disabled --sandbox workspace-write - < task.txt
```

The [source preview measurements](https://mangeshraut712.github.io/mangeshs-merge-guide/#compact) include startup and use additional CLI instrumentation. The published npm version has its own results. Check CLI flag support before use.

## From issue to merge

1. **Check scope.** Read the repository rules, including AI use, ownership and required signoffs. If another PR already fixes the issue, inspect it before starting a second implementation.
2. **Reproduce.** Show a failure on the original revision through the interface users call. Record missing prerequisites if reproduction is blocked.
3. **Fix and test.** Change the smallest relevant area, rerun the regression and check a nearby case. Review the diff and repeat the duplicate check before expensive validation or publication.
4. **Prepare and submit the PR.** Confirm the fork, feature branch, upstream base and signoffs. Include the issue, change, evidence and limitations. Obtain authorization before pushing, opening a PR or posting a reply. Save the PR link and tested commit.
5. **Review the current commit.** Inspect checks, permissions, rules, approvals and unresolved conversations, including outdated threads. Refresh evidence when the code changes.
6. **Verify the outcome.** Merge only with authorization and satisfied repository requirements. Confirm what landed and whether the linked issue closed. Otherwise report the blocker and next owner.

**Example handoff** · Illustrative results for the importer prompt above

> - **Problem** — A blank date crashes CSV import.
> - **Fix** — Treat a blank date as missing and preserve valid dates.
> - **Proof** — The blank-date test failed before the patch. Both date cases passed locally afterward.
> - **Limit** — Hosted CI has not run.
> - **Next owner** — The author can review the patch and decide whether to publish.

See the [first contribution walkthrough](docs/walkthrough.md), [review examples](skills/oss-contribution-insights/references/field-tested-decisions.md) and [C/C++ guidance](skills/oss-contribution-insights/references/c-cpp-contributions.md).

### When checks pass but a PR is still blocked

| Situation | Triage result | Next action |
| --- | --- | --- |
| Required reviewer has not responded | `awaiting_review` | Wait for review. Avoid repeated requests. |
| Changes were requested and a fix was pushed | `awaiting_rereview` | Verify the fix addresses the feedback and follow the project’s review process. |
| Approval is visible but thread data is incomplete | `inspect_gates` | Retrieve the remaining threads and branch rules before deciding readiness. |

## Celebrate a verified merge

**An example from AWS Labs.** [Stickler issue #541](https://github.com/awslabs/stickler/issues/541) reported that warnings pointed to the library instead of the caller. [PR #553](https://github.com/awslabs/stickler/pull/553) tested the warning location and fixed it. The [maintainer list at the merge](https://github.com/awslabs/stickler/blob/f6a0493e13df0733d4678c965dc73ac6ef9ae06d/MAINTAINERS.md) identifies the person who accepted the change.

> 🎉 Merged! On 11 November 2026, maintainer @sromoam merged @mangeshraut712’s PR #553 into `dev`. The warning now points developers to their own code. Issue #541 closed. The useful regression check was the caller’s file and line.

For your own contribution, ask the agent to leave merging to the maintainer and check the PR again when you return. A green check, an approval or a closed PR alone cannot establish a merge. Verify the author before calling it yours, and confirm the actor’s role from project records before crediting a maintainer. A bot merge, self-merge or unknown role deserves an accurate label. Check linked issue closure separately.

The recap stays private unless you explicitly request publication. [Try the celebration](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#merged) or run the read-only commands below.

## Lite and full references

**Lite is the default.** Start explicitly with one issue or PR. The skill instructs the agent to work in one conversation without subagents, nested chats or background jobs. Host settings control discovery and available tools.

- **Lite installation** includes [the main instructions](skills/oss-contribution-insights/SKILL.md), [one short phase reference](skills/oss-contribution-insights/references/lite.md) and the runtime helpers.
- **Full installation** adds the extended reference library. Append `--full` when installing and on future upgrades. The library can stay on disk until needed.
- **Runtime usage** depends on the host, model, repository and checks. Provide the symptom and likely file paths, request concise test summaries and reuse unchanged evidence. Read all mandatory guidance. Expand truncated text and inspect original links before relying on them.

See [runtime settings and reading strategies](skills/oss-contribution-insights/references/runtime.md) for optional CLI settings, checkpoints and review waits.

## Optional evidence helpers

Use Python 3.10+ for the bundled scripts. Run the examples below from this repository’s root. With an installed copy, substitute its actual `scripts/` and `assets/` paths. On Windows, use `py -3` if needed.

**Try offline** with the bundled sample data.

```sh
python3 skills/oss-contribution-insights/scripts/focus.py guide inspect
python3 skills/oss-contribution-insights/scripts/focus.py --limit 3000 docs README.md
python3 skills/oss-contribution-insights/scripts/ledger.py summary skills/oss-contribution-insights/assets/example-ledger.json
python3 skills/oss-contribution-insights/scripts/contribution_report.py skills/oss-contribution-insights/assets/example-contributions.json
```

**Find a project or check a merge.** With an authenticated GitHub CLI, try these independent read-only examples from the repository root. The first two return live samples. The third reads a historical PR.

```sh
python3 skills/oss-contribution-insights/scripts/journey.py repos awslabs --language Python
python3 skills/oss-contribution-insights/scripts/journey.py issues awslabs/stickler
python3 skills/oss-contribution-insights/scripts/journey.py receipt awslabs/stickler 553
```

Replace the organization, repository and PR number with your own. Omit `--language` to widen the search, or add `--label "help wanted"` to the issues command. Each search returns at most three candidates from the first ten recently updated public results. A receipt checks GitHub’s merge record and may look up the merger’s current role. Historical roles, linked issue state and the tested tree need separate evidence.

**Read live GitHub evidence** with an authenticated GitHub CLI (`gh`). Replace the examples with a repository, issue number, search term and PR number you can access.

```sh
gh auth status
python3 skills/oss-contribution-insights/scripts/pr_brief.py OWNER/REPO start
python3 skills/oss-contribution-insights/scripts/pr_brief.py OWNER/REPO 123 --overlap "date import"
python3 skills/oss-contribution-insights/scripts/pr_brief.py OWNER/REPO 456 --lite
```

An overlap match needs inspection. An empty result can miss duplicates. For a bounded foreground wait, append `--collect` to the PR command once.

| Task | Helpers |
| --- | --- |
| Repository discovery, issue shortlists and merge receipts | `journey.py` |
| Focused reads, checks and cached evidence | `focus.py`, `verification_cache.py` |
| Scope, claims and possible duplicates | `pr_brief.py`, `issue_claims.py`, `duplicate_pr_detector.py` |
| PR evidence and public checks | `collect_pr_evidence.py`, `collect_pr_batch.py`, `public_checks.py` |
| Review, CI and readiness | `review_fix_map.py`, `ci_bottleneck.py`, `merge_readiness.py`, `noise_check.py` |
| Triage and handoff | `open_pr_triage.py`, `pr_inbox.py`, `batch_handoff.py` |
| Contribution records and reports | `ledger.py`, `merge_stats.py`, `contribution_report.py` |

See the [helper catalog](skills/oss-contribution-insights/references/helpers.md) for inputs and limitations. `helper_io.py` is a shared library. Keep snapshots and failure logs in a private directory outside your checkout.

### Quick start from source

Use Git or download the repository from GitHub. Review the source before running the installer. From the repository root, choose one target for the preview, then repeat the selected command without `--dry-run`.

```sh
node cli/merge-guide.js install --target codex --dry-run
node cli/merge-guide.js install --target claude --dry-run
node cli/merge-guide.js install --target cursor --dry-run
```

## Upgrade to Lite

Use the original installation method. For npm-managed copies, check the installed version against the latest installer. Pick the matching row.

| Target | Run in your terminal |
| --- | --- |
| Shared local directory | `npx @mangeshraut712/merge-guide@latest status --target codex` |
| Claude Code | `npx @mangeshraut712/merge-guide@latest status --target claude` |
| Cursor or Grok Build using the Cursor directory | `npx @mangeshraut712/merge-guide@latest status --target cursor` |

If the state is `update-available`, preview the upgrade, then apply it. Replace `TARGET` with `codex`, `claude` or `cursor`. Repeat the original `--scope project` on **every** command for a project install. For a custom path, replace `--target TARGET` with `--dest "PATH"`.

```sh
npx @mangeshraut712/merge-guide@latest install --target TARGET --upgrade --dry-run
npx @mangeshraut712/merge-guide@latest install --target TARGET --upgrade
npx @mangeshraut712/merge-guide@latest status --target TARGET
```

- Include `--full` on both install commands to retain extended references. Start a new session and confirm discovery.
- **Manual or edited copies** should be backed up and compared with a fresh copy in a separate location. The installer refuses to overwrite local changes.
- **Claude plugins** use the host’s plugin manager. **Saved Bot instructions** need a manual refresh from the current guide.

**Release notifications** — Select **Watch → Custom → Releases** on [GitHub](https://github.com/mangeshraut712/mangeshs-merge-guide). From v0.3.1, a successful online `pr_brief.py OWNER/REPO start` can also report a newer stable release. The optional GitHub CLI lookup uses a 24-hour cache and never installs updates. Set `MERGE_GUIDE_NO_UPDATE_CHECK=1` to disable that extra lookup. See [installer details](docs/installer.md#update-notices) and the [changelog](CHANGELOG.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Skill is missing | Compare the installer destination with the active computer, agent and project. Restart the session and search for `oss-contribution-insights`. |
| Skill appears twice | Check for both a shared folder and a host-specific copy, or a plugin and npm install. Preserve edits before choosing one. |
| Status says `missing`, `unmanaged` or `unknown` | Confirm the original target and scope. Inspect the installation record before making changes. |
| The Bot can plan but cannot test | Confirm the checkout, shell and test dependencies are available in that environment. Report unrun checks explicitly. |
| GitHub evidence is incomplete | Check repository access and `gh auth status` privately. Wait for missing evidence before merging. |

[More troubleshooting](docs/troubleshooting.md) · [Installer options](docs/installer.md) · [Compatibility](docs/compatibility.md)

## Privacy and scope

The installer adds no telemetry or background jobs. Fetching packages contacts npm. Live helpers may contact GitHub, and the optional update check requests this project’s public release tag. Your agent’s own data policy still applies.

Keep credentials, private logs, session histories and personal ledgers out of shared prompts, issues and commits. Follow repository policies on AI assistance and authorship. Installation grants no permission to post, push, claim an issue, merge, change settings or schedule work.

## Validation and examples

The [v0.3.1 release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52508025729) covered installer and package behavior on Linux, macOS and Windows. The [npm publication](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/runs/52508037892) used provenance. These checks cover packaging separately from skill discovery and task execution in each host. The ChatGPT dots and Grok instructions above have not been tested end to end in those products.

[Worked examples](docs/examples.md) · [Case studies](docs/case-studies.md) · [Historical release results](docs/results.md) · [Helper verification](docs/rc-verification-matrix.md) · [Download statistics](docs/analytics.md)

## Which skill should I use?

| Project | Use it for |
| --- | --- |
| **Merge Guide** | One issue, a tested fix, a review or a PR handoff |
| [Codex Insights](https://github.com/mangeshraut712/codex-insights) | Private analysis of recurring problems in local Codex sessions |
| [Actions Nurse](https://github.com/mangeshraut712/actions-nurse) | Finding the first useful error in a noisy GitHub Actions log |

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [repository guide](REPOSITORY_GUIDE.md). Include a reproducible example, the decision you expected and the result you observed. Use synthetic data for public examples.

[Report a problem](https://github.com/mangeshraut712/mangeshs-merge-guide/issues/new/choose) · [Share feedback](https://github.com/mangeshraut712/mangeshs-merge-guide/issues/new?template=skill-feedback.yml) · [Security reporting](SECURITY.md) · [Documentation map](docs/README.md) · [Agent instructions](AGENTS.md)

## Credits and license

[Mangesh Raut](https://github.com/mangeshraut712) maintains this independent, MIT-licensed project. It grew from his personal OSS Contribution Insights workflow. Grok Bot / Cursor Agent, OpenAI Codex and Claude assisted with documentation, packaging and helper development.

[MIT license](LICENSE) · [Project history](docs/november-2026-review.md) · [Sponsor development](https://github.com/sponsors/mangeshraut712) · [Buy Me a Coffee](https://buymeacoffee.com/mangeshraut)
