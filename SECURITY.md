# Security

The installer copies local skill files; optional evidence helpers read GitHub data using your existing CLI access. Installation does not grant permission to send messages, publish code or change accounts. Keep real ledgers, tokens and private session data outside this repository.

The optional [release notice](docs/installer.md#update-notices) checks a fixed public GitHub endpoint during online scope lookup. The response never triggers an install or executes a command. Disable it with `MERGE_GUIDE_NO_UPDATE_CHECK=1`.

## Report a concern

Do not put credentials, personal data or exploitable vulnerability details in public issues. GitHub private vulnerability reporting is not enabled for this repository as checked on 14 November 2026, and no dedicated private reporting address or response SLA is established here. You may open an issue asking the maintainer for a private contact route without including sensitive details. Wait for that route before sharing them.

Ordinary reproducible bugs without sensitive details belong in the issue templates. Include package/source version, runtime, operating system and a synthetic reproducer. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Version scope

This source targets version 0.3.1; confirm the published registry version with `npm view @mangeshraut712/merge-guide version`. Review source/release notes before assuming later `main` fixes are in that artifact. No guaranteed support window or security response time is promised. This policy does not replace an upstream project's own disclosure rules.

## Security review guidelines

- Keep installation and evidence collection separate from posting or pushing changes.
- Check that changes preserve access controls and keep each user's data isolated. For permission changes, look for tests covering both allowed and denied requests.
- Check how new inputs reach file operations, queries, rendered output, and external services. Use the project's validation and safe handling patterns.
- Keep credentials and personal data out of logs, examples, fixtures, and build artifacts. Review changes to dependencies and CI permissions for unnecessary access.
- Use synthetic data for verification. If a finding involves sensitive information, describe the impact privately through the project's reporting process and omit confidential details from public comments.
