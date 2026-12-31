# Merge Guide releases

## 0.4.3

- Use the latest npm release for online installation and upgrade commands. Keep offline archives versioned.

## 0.4.2

- Explain how to choose an issue, verify a fix and interpret the published token comparisons. No workflow changes.

## 0.4.1

- Use a dedicated offline path for supplied evidence. Keep GitHub checks and permission requirements on the live path.
- Limit optional source reads, group reproduction and validation, and expand incomplete evidence before deciding.
- Confirm the merged tree and use evidence from the time of the merge for maintainer credit.

## 0.4.0

- Start with an organization, a repository, an issue or an existing pull request. Load discovery and completion guidance only when needed.
- Use `journey.py` for a small public shortlist and a read-only merge receipt. Verify maintainer credit before celebrating privately.
- Follow the interactive walkthrough and platform setup guide for ChatGPT dots, Grok Bot, Grok Build, Claude Code, Cursor, Codex and manual copies.

## 0.3.1

- Inspect Markdown headings by line number and request bounded, compact prose. Expand any omitted details needed for a decision.
- Shorten startup instructions and document per-run CLI options for local work.
- Run `npx @mangeshraut712/merge-guide@latest status --target codex` to compare a managed copy against the current installer.
- Show a newer stable release during the online scope check. See [updates and opt-out](docs/installer.md#update-notices). Upgrades always require user action.

## 0.3.0

- Lite is the default for single contributions. Invoke the skill explicitly. It keeps work in one conversation and loads short guidance by phase.
- Inspect source and reproduce a bug together. Summarize trusted tests and optionally save only failing logs to a private directory.
- Resume from a local source map when task, clean head, base and environment match. Recheck possible duplicate PRs before expensive validation and publication.
- Group CI and review observations while waiting. Verify the merged tree and linked issue separately. No helper grants publication or merge permission.
- The installer reports the previous and requested versions. Use [upgrade instructions](docs/installer.md#existing-installations-and-upgrades) for an unchanged managed copy. Add `--full` for the extended reference library.

The skill keeps its `oss-contribution-insights` invocation. Shorter references reduce the material a session may load. Real usage also depends on the task, model, runtime and tool output.
