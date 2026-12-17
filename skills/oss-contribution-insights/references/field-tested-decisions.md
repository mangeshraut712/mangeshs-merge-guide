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
