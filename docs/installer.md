# Terminal installer

The installer copies the bundled skill to an explicit agent destination. It does not install or authenticate the agent, run a model, upload evidence, add telemetry, start background jobs or change account settings.

For [ChatGPT dots, Grok Bot and other platforms](../README.md#choose-your-platform), check the host-specific workflow first. The [interactive installer](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#install) builds a command for the selected agent, scope and edition.

## Current availability

Use `@latest` for the published release. The checkout below previews v0.4.1. Use `npm view @mangeshraut712/merge-guide version` to see the current registry version. The installer’s `--version` reports its own version.

```sh
npx @mangeshraut712/merge-guide@latest install --target codex --dry-run
npx @mangeshraut712/merge-guide@latest install --target codex
```

Use `--target claude` or `--target cursor` for those tools. To reproduce the published benchmark, replace `@latest` with `@0.4.0`. See [validation results](results.md) for the distinction between installer checks, runtime discovery, and native task execution.

After reviewing/downloading this repository, from its root:

```sh
node cli/merge-guide.js install --target codex --dry-run
node cli/merge-guide.js install --target codex
```

To test the real npm packaging locally (no registry publication):

```sh
npm pack
npx --package ./mangeshraut712-merge-guide-0.4.1.tgz merge-guide install --target codex --dry-run
npx --package ./mangeshraut712-merge-guide-0.4.1.tgz merge-guide install --target codex
```

These commands use Node/npm, not POSIX-specific copy syntax; npm may ask for execution consent. Node 20+ and npm are prerequisites. A package name alone is not ownership proof; verify the npm owner and linked source repository.

## Destinations and compatibility

| Target | User scope (default) | Project scope |
| --- | --- | --- |
| `--target codex` | home `.agents/skills/oss-contribution-insights` | current directory `.agents/skills/oss-contribution-insights` |
| `--target claude` | home `.claude/skills/oss-contribution-insights`, or `CLAUDE_CONFIG_DIR/skills/...` | current directory `.claude/skills/oss-contribution-insights` |
| `--target cursor` | home `.cursor/skills/oss-contribution-insights` | current directory `.cursor/skills/oss-contribution-insights` |

Use `--scope project` only from the intended repository root. `--dest PATH` selects the **exact skill folder**, is mutually exclusive with `--target`, and does not certify that another agent supports this format.

Official documentation: [Codex](https://learn.chatgpt.com/docs/build-skills), [Claude Code](https://code.claude.com/docs/en/skills/), [Claude configuration roots](https://code.claude.com/docs/en/claude-directory), [Cursor](https://cursor.com/docs/skills). Codex uses `$oss-contribution-insights`; Claude Code uses `/oss-contribution-insights`; Cursor exposes `/oss-contribution-insights` in its Agent chat skill selector. Verify discovery in your installed version.

The suite includes Node tests, packed installer checks, Python helper tests and repository tests. CI runs these on native Linux, macOS and Windows with Node 22, 24 and 26. [View release checks](https://github.com/mangeshraut712/mangeshs-merge-guide/actions/workflows/ci.yml). Claude/Cursor discovery and native agent-task invocation remain **unverified**; installer success does not establish runtime execution or every filesystem/ACL configuration. This is not universal IDE support, cloud installation or synchronization. A working agent runtime remains required; the earlier Codex task invocation was host-blocked despite successful discovery.

## Update notices

Use `npx @mangeshraut712/merge-guide@latest status --target codex` to compare a managed installation to the latest installer. Use the same target and scope as the original install. The status command only reads the local marker. It does not install, upgrade, validate every file or send installation data. Fetching the installer through npx can contact npm. A pinned installer compares against its own version. An unknown or unmanaged result requires a manual comparison.

Starting with 0.3.1, when you invoke `pr_brief.py OWNER/REPO start`, a successful scope lookup also checks the public Merge Guide release tag with GitHub CLI. That request is the same for every project and does not include the project name, local version, logs or usage data. It uses GitHub CLI authentication and its 24-hour cache. A two-second timeout, malformed tag or unavailable release suppresses the notice. Only newer stable versions generate an update field for the user. Do not include notices in PRs. Set `MERGE_GUIDE_NO_UPDATE_CHECK=1` to skip this extra request.

No background jobs, automatic upgrades or direct messages are involved. Older versions cannot display the new notice until upgraded. For notifications from GitHub, use **Watch → Custom → Releases** on the [project page](https://github.com/mangeshraut712/mangeshs-merge-guide).

## Existing installations and upgrades

To check an existing installation, run `npx @mangeshraut712/merge-guide@latest install --target codex --upgrade --dry-run`. Select the same target, scope or custom destination used originally. Check `previousVersion`, `version`, `edition` and destination. Remove `--dry-run` to apply the update. Restart your agent session. The invocation is unchanged.

Lite installs every runtime helper with one reference. Add `--full` to the same install or upgrade command for the complete reference library. Repeat the flag on future upgrades to retain it. Extended references remain in GitHub and the package. The default upgrade removes older managed reference files from the installation. Manual GitHub copies and plugin installs retain the full library.

If your old copy was edited or manually installed, preserve it. Install to a separate empty path with `--dest PATH`, compare the files and reconcile local changes before selecting one active copy. Avoid activating duplicate copies.

`--upgrade` stages the previous managed install in a hidden temporary directory on the same filesystem, swaps in the new files, then removes that temporary backup. It does not leave a permanent `*.backup-<uuid>` sibling next to the skill folder. If the swap fails, the previous install is restored from that same-filesystem backup. Reload the agent and check for one `oss-contribution-insights` entry.

By default existing directories, files and symlinks are refused. The installer also refuses symlink ancestors, so symlinked home/config paths need deliberate inspection and an explicit real destination, not a blind workaround.

`--upgrade` accepts only a previous installer-managed directory whose recorded files are unchanged and which has no additional files. Manual installations and edited copies are refused. A successful upgrade does not leave a sibling backup directory. Keep private ledgers outside the skill folder. Generated regular `.pyc` and `.pyo` files do not block managed upgrades. Other additions, including notes inside `__pycache__`, must be preserved manually before upgrading. Symlinks are refused even when named like bytecode or cache directories. Generated bytecode and `test_*.py` files are excluded from the npm package. A stale `.install-lock` needs inspection before any manual cleanup; do not remove a lock while another installation is active. The CLI also accepts `--version`, `-V`, `version`, and `--target=codex` equals syntax.

The lock coordinates instances of this installer, not hostile filesystem mutations or every third-party installer. Stop other writers first. `--dry-run` checks the plan but cannot guarantee that state will remain unchanged afterward.

## Maintainer validation and release

```sh
npm test
npm run test:package
python3 -B -m unittest discover -s skills/oss-contribution-insights/scripts -p 'test_*.py' -v
npm pack --dry-run
```

Review the allowlisted manifest: only installer, skill sources, synthetic example, public documentation/metadata and MIT notices belong in a package. No private data, bytecode, tokens or machine paths. There are no npm lifecycle scripts or dependencies.

Publishing is separate: verify the correct npm identity and scope ownership through supported authentication, comply with npm's required approval/2FA flow, and verify the resulting registry version and a fresh npx install before announcing release. Do not register accounts, create tokens or change credentials just to bypass an access failure. See [npm publishing requirements](https://docs.npmjs.com/creating-and-publishing-scoped-public-packages).

## npm authentication and updates

Installing this public package does not require `npm login`. Check registry access with `npm ping`, then use the documented `npx` command. Publisher authentication is separate: maintainers can verify their account with `npm whoami` and use `npm login --auth-type=web` when signed out. Complete email and two-factor verification in the browser; never paste credentials into a chat or issue.

Running the Python helpers may create `__pycache__` directories and `.pyc` files. Managed upgrades ignore regular generated bytecode files when checking for local edits. Cache directories are still inspected for other files and symlinks. Changes to source files or added notes still block an upgrade, so they can be preserved deliberately.
