#!/usr/bin/env python3
"""Flag reviewer-facing problems in saved PR snapshots: repeated base merges, unanswered pings, nudges while waiting on first review or CI approval, and commits not linked to the author. Reads local files only."""
import argparse
import json
import re
import sys
from pathlib import Path

MERGE_THRESHOLD = 2
UNANSWERED_THRESHOLD = 2
NUDGE = re.compile(r"\b(ping|bump|any update|gentle reminder|friendly reminder|following up|could (someone|you) (take a look|review))\b", re.I)
ADVICE = {
    "base_merges": "Stop merging the base branch to keep the PR fresh. Update it only when there is a conflict, a failing check caused by the base, or a maintainer asks.",
    "foreign_authors": "GitHub links these commits to a different account or to none. Check whether they are legitimate collaborator commits or an identity/configuration problem; the flag alone does not establish the cause. A project may require a recognized commit email for CLA or preview checks. Check with `git log --format='%an <%ae>'`, set your real email with `git config user.email`, and ask before rewriting history the maintainers have already reviewed.",
    "unanswered_comments": "Several of your comments have no reply yet. Wait for a maintainer before posting again, and put new information in one edited comment.",
    "waiting_nudge": "This PR is waiting only on first human review or maintainer CI approval. Do not nudge. Follow up at most once, and only with new technical information.",
}


def _is_bot(account):
    account = account or {}
    return account.get("type") == "Bot" or str(account.get("login", "")).endswith("[bot]")


def is_base_merge(entry, base):
    message = (((entry.get("commit") or {}).get("message") or "").splitlines() or [""])[0]
    name = re.escape(base)
    # The whole branch name must match, so `main-fix` or `main/cleanup` is not `main`.
    patterns = (
        rf"Merge branch '{name}'",
        rf"Merge remote-tracking branch '[^'/]+/{name}'",
        rf"Merge (?:[^\s/]+/)?{name}(?: into .+)?$",
    )
    return any(re.match(p, message) for p in patterns)


def _human_other(account, author):
    return bool(account) and not _is_bot(account) and account.get("login") != author


def waiting_on_maintainer(snap):
    """Return why the PR is waiting on a maintainer, or None if the author still owes work."""
    sections = snap.get("sections") or {}
    author = ((snap.get("pr") or {}).get("user") or {}).get("login")
    for run in sections.get("workflow_runs") or []:
        if run.get("conclusion") == "action_required":
            return "ci_approval"
    for check in sections.get("check_runs") or []:
        if str(check.get("conclusion") or "").lower() == "action_required":
            return "ci_approval"
    if any(section not in sections for section in ("reviews", "issue_comments", "review_comments")):
        return None
    human_reviews = [r for r in sections.get("reviews") or [] if _human_other(r.get("user"), author)]
    human_comments = [
        c for c in (sections.get("issue_comments") or []) + (sections.get("review_comments") or [])
        if _human_other(c.get("user"), author)
    ]
    if not human_reviews and not human_comments:
        return "first_review"
    return None


def assess(snap):
    pr = snap.get("pr") or {}
    author = (pr.get("user") or {}).get("login")
    base = ((pr.get("base") or {}).get("ref")) or "main"
    sections = snap.get("sections") or {}
    incomplete = sorted(set(snap.get("errors") or {}) | {s for s in ("commits", "issue_comments", "reviews", "review_comments") if s not in sections})

    base_merges = sum(is_base_merge(c, base) for c in sections.get("commits") or [])

    # The REST commit list sets `author` to the linked GitHub account, or null when the email matches none.
    foreign = []
    for c in sections.get("commits") or []:
        if "author" not in c or _is_bot(c.get("author")):
            continue
        login = (c.get("author") or {}).get("login")
        if login != author:
            foreign.append((str(c.get("sha", ""))[:7], login))

    events = []
    for c in (sections.get("issue_comments") or []) + (sections.get("review_comments") or []):
        events.append((c.get("created_at") or "", c.get("user"), c.get("body") or ""))
    for r in sections.get("reviews") or []:
        # An inline comment arrives with an empty COMMENTED review around it; count the comment once.
        if r.get("state") == "COMMENTED" and not (r.get("body") or "").strip() and (r.get("user") or {}).get("login") == author:
            continue
        events.append((r.get("submitted_at") or "", r.get("user"), r.get("body") or ""))
    events = sorted((e for e in events if e[0] and not _is_bot(e[1])), key=lambda e: e[0])
    trailing = []
    for when, account, body in reversed(events):
        if (account or {}).get("login") != author:
            break
        trailing.append(body)

    flags = []
    if base_merges >= MERGE_THRESHOLD:
        flags.append("base_merges")
    if len(trailing) >= UNANSWERED_THRESHOLD:
        flags.append("unanswered_comments")
    if foreign:
        flags.append("foreign_authors")
    waiting = waiting_on_maintainer(snap)
    nudges = sum(bool(NUDGE.search(b)) for b in trailing)
    if waiting and nudges:
        flags.append("waiting_nudge")
    return {
        "repository": snap.get("repository"), "number": snap.get("number"), "base": base,
        "base_merges": base_merges, "unanswered_author_comments": len(trailing),
        "nudges": nudges, "foreign_authors": foreign, "waiting_on": waiting,
        "flags": flags, "incomplete": incomplete,
    }


def render(result):
    head = f"{result['repository']}#{result['number']}"
    lines = []
    if "base_merges" in result["flags"]:
        lines.append(f"  {result['base_merges']} merge commits from {result['base']}. {ADVICE['base_merges']}")
    if "unanswered_comments" in result["flags"]:
        nudges = f", {result['nudges']} of them nudges" if result["nudges"] else ""
        lines.append(f"  {result['unanswered_author_comments']} of your comments in a row with no human reply{nudges}. {ADVICE['unanswered_comments']}")
    if "foreign_authors" in result["flags"]:
        listed = ", ".join(f"{sha} ({'GitHub account ' + login if login else 'no GitHub account'})" for sha, login in result["foreign_authors"])
        lines.append(f"  Commits not linked to the PR author: {listed}. {ADVICE['foreign_authors']}")
    if "waiting_nudge" in result["flags"]:
        reason = "first human review" if result.get("waiting_on") == "first_review" else "maintainer CI approval"
        lines.append(f"  Nudge while waiting on {reason}. {ADVICE['waiting_nudge']}")
    if not lines:
        lines.append("  No problems found.")
    if result["incomplete"]:
        lines.append(f"  Snapshot incomplete ({', '.join(result['incomplete'])}); refresh it before trusting this result.")
    return "\n".join([head] + lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", nargs="+", type=Path, help="Files saved by collect_pr_evidence.py")
    args = parser.parse_args(argv)
    flagged = False
    for path in args.snapshots:
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"{path}: cannot read ({type(exc).__name__})", file=sys.stderr)
            return 2
        if not isinstance(snap, dict) or snap.get("schema_version") != 1 or not isinstance(snap.get("sections"), dict):
            print(f"{path}: not a collect_pr_evidence snapshot", file=sys.stderr)
            return 2
        result = assess(snap)
        flagged |= bool(result["flags"])
        print(render(result))
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
