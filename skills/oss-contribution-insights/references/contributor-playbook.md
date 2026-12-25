# Contributor playbook: first issue to ongoing maintenance

Use this guide to adapt assistance to the contributor's experience. Explain unfamiliar terms, ask what they can reproduce, and offer the next small step rather than a wall of commands. Do not assume paid tools, maintainer access or a particular operating system. Let experienced contributors skip setup explanations while preserving verification and policy gates.

## Comparing projects for a first contribution

Start with something the contributor uses or wants to learn. Apply the [pre-PR gates](field-tested-decisions.md#pre-pr-gates) before investing in a target: skip archived repositories; skip a repository with no human outside-contributor merge in the last six months, or with more than 30 open outside PRs, unless the owner explicitly overrides; keep at most one or two open PRs per repository; and do not start another PR there while an earlier one still awaits first human review. Record the last outside-merge date and the open outside-PR count.

For each remaining project, find one concrete user need and check whether the contributor can reproduce it and run the relevant check with the tools, hardware and time they have.

Read a few recent external PRs in the same area, including one still waiting and one closed without merging when available. Distinguish a maintainer’s substantive reply from a bot acknowledgement. Check why work paused or closed: a duplicate, a release freeze, or a fix already on main each calls for a different decision. Read dates against the project’s release and volunteer cadence. A small sample can describe what happened; it cannot predict a response time.

Inspect how a contributor verifies a change. Look for a baseline on the default branch, a documented local command, and any fork-only CI or hardware gate. If contribution instructions are missing, check the README, templates and recent maintainer decisions for the accepted process. For an ordinary scope question, use the project’s designated channel and first check whether someone already asked it.

Give the contributor a short comparison: **candidate issue • evidence the work is wanted • what they can verify • who owns the next step**. Link the evidence and flag anything unknown. Stars, team size and a “good first issue” label alone cannot answer those questions.

For example, a busy project’s labelled installer bug already has a patch under review. A quieter library has a maintainer-confirmed typo in its migration example that you can reproduce in a clean install. Choose the documentation fix and show the working command. If the first project’s maintainer instead asks for a Windows reproduction and you have that setup, testing the existing patch could be the more useful contribution.

## First contribution

1. Identify the actual user problem, a supported release, and an accessible development environment. A “good first issue” label is a lead, not proof that it is current or unclaimed.
2. Read the contribution guide, code of conduct, issue/PR templates and AI policy. Check whether assignment, a design proposal, CLA or human sign-off is required. Explain legal attestations; never sign them for someone. Track CLA status per organization. Do not treat an emailed or manual CLA as cleared without explicit confirmation from the project’s check, bot or maintainer.
3. Search existing issues, merged and open PRs, and recent release notes. If someone owns the work, do not duplicate it. An unanswered "can I take this?" from someone else counts: reply to them or ask the maintainers first. If you have already opened a PR and then find an earlier offer, say so on the issue, credit them, and offer to step aside or collaborate. Prefer a wanted, bounded fix with an observable test, including documentation or accessibility defects when useful.
4. Follow the project's environment instructions. Explain fork (your copy), branch (isolated changes), commit (saved revision), and PR (request to incorporate changes) as needed. Preserve uncommitted user work; do not prescribe destructive resets.
5. Run the smallest baseline reproduction before changing code. Save the exact command, environment, revision and observed result. Distinguish environment failures from product defects.

## Check for an existing fix

Search repository PRs by the affected behavior, symbols and file paths as well as the issue number. Include older open PRs and differently titled patches; inspect matching diffs and tests. Check relevant authorized prior contribution or review receipts before treating the work as new. An unassigned issue with no offers or linked PRs can still describe behavior already fixed by another open patch. Skip overlapping PRs. Before opening, flag more than 400 changed lines, more than 10 files, a lockfile-heavy test dump, or a feature PR with no linked issue for scope review.

If an existing PR covers the same core behavior, continue the existing contribution or evaluate it rather than opening another implementation of the same fix. Review or communicate only within existing authorization, and post substantive feedback only when new evidence adds to the discussion. Read your prior review and the current head first so you do not repeat an already documented finding. If a separate observable failure remains outside the existing patch's scope, describe that difference and check the project's ownership and scope expectations before starting distinct work; an alternate implementation alone does not establish a separate contribution.

## Issue triage and proposals

Read the entire changed discussion and linked evidence before interpreting a maintainer request. Separate expected behavior, observed behavior and hypothesis. A useful issue draft contains version/platform, minimal reproducer, expected/actual result, relevant sanitized output and duplicate search. Do not publish security-sensitive reports through a normal public issue; follow SECURITY.md and disclosure policy.

For a larger change, propose scope and compatibility before implementation when the project requires it. Explain alternatives and trade-offs, not just the favored design. Do not equate issue activity or an emoji with permission or assignment.

## Implement and open a PR

Follow the main skill's red/green and final-head verification steps. Start with a narrowly scoped behavior change, add repository-appropriate tests, and update relevant docs/changelog. For public interfaces consider backward compatibility, accessibility, platform support, performance/resource cost and security. A refactor needs its own justification.

Before publication, review the full diff and commit content for generated noise, secrets, private paths and unrelated edits. Check licensing and provenance of copied code. Prepare the repository's PR template truthfully. State unrun checks explicitly. Only publish when the user authorized it; draft-first does not remove that requirement.

## Comments and communication

Draft first unless sending is explicitly authorized. Match repository tone and terminology, stay concise, and avoid mass pings or synthetic progress updates. Do not claim personal understanding, manual testing or human authorship that has not occurred. Mark AI assistance when required; a policy requiring substantial human input cannot be satisfied by approving an AI-only message.

Use these as structures, not automatically posted text:

- **Clarify scope:** “I can reproduce [observed behavior] on [version]. Before changing [interface], is [bounded behavior] the intended contract?” Only state reproduction if verified.
- **Respond to a review:** “Changed [specific point] in [commit]. [Exact test] now covers [behavior]. [Remaining limitation].” Link evidence; do not resolve a thread merely because a reply was posted.
- **Disagree constructively:** “I see the concern about [trade-off]. [Evidence] suggests [constraint]. Would [alternative] address it without [documented regression]?” Acknowledge what is unknown.
- **Blocked:** “[Check] cannot run because [observed error]. [Other checks] passed on [head]. The missing verification is [specific step].” Avoid presenting a workaround as permission to bypass a gate.
- **Declined or superseded:** Thank the maintainer briefly if a response is warranted and authorized, record the outcome, and stop the declined line of work. Do not debate for credit or reopen automatically.

For every review point, track requested change → code or explanation → evidence → unresolved/resolved status. Distinguish blocking review, suggestion, question and automated finding. Re-read materially edited comments. Do not pressure maintainers. Send no follow-up nudge while a PR is waiting only on maintainer CI approval or first review. After a human reply, at most one follow-up, and only with new technical information; run `noise_check.py` first. Respect explicit cadence and stop requests. If a maintainer pushes back on AI-assisted tooling or style, stop assistant-voiced comments on that repository and hand off to the human owner.

## Experienced contributors and maintainers

For architecture or multi-package changes, document invariants, migration/rollback strategy, consumer wiring and release implications. Keep security, compatibility and resource budgets explicit. Prefer staged changes only when each is independently useful, not to manufacture activity. Review others' PRs only with authorization and within project policy; evaluate actual diffs and tests rather than issuing approval from summaries. Never approve as another person or bypass branch protections.

After an authorized rebase or conflict resolution, rerun affected checks on the new head. A clean merge or green CI does not establish semantic correctness. Distinguish author-fixable work from maintainer-only workflow/review gates.

## After acceptance or closure

Verify native merge metadata or credited destination code separately. Preserve final accepted scope and collaborator credit. Monitor post-merge issues only within an agreed arrangement. A revert or correction is learning evidence, not something to hide. Record rejected, withdrawn and unexplained closures without inventing reasons. Finish the contribution with accurate evidence, not a promise of acceptance.
