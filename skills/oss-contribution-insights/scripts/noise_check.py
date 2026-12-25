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
    account = account if isinstance(account, dict) else {}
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
    return isinstance(account, dict) and bool(account.get("login")) and not _is_bot(account) and account.get("login") != author


FAILED_CHECK = {"failure", "timed_out", "cancelled", "startup_failure", "action_required"}


def _latest_workflow_runs(snap):
    sections = snap.get("sections") or {}
    sha = snap.get("sampled_head_sha") or ((snap.get("pr") or {}).get("head") or {}).get("sha")
    number = snap.get("number")
    latest = {}
    for run in sections.get("workflow_runs") or []:
        if not isinstance(run, dict):
            continue
        if sha and run.get("head_sha") and run.get("head_sha") != sha:
            continue
        related = run.get("pull_requests") or []
        if related and number and not any(p.get("number") == number for p in related):
            continue
        key = (run.get("workflow_id") or run.get("id"), run.get("event"))
        if key not in latest or (run.get("id") or 0) > (latest[key].get("id") or 0):
            latest[key] = run
    return list(latest.values())


def _latest_check_runs(snap):
    sections = snap.get("sections") or {}
    sha = snap.get("sampled_head_sha") or ((snap.get("pr") or {}).get("head") or {}).get("sha")
    latest = {}
    for check in sections.get("check_runs") or []:
        if not isinstance(check, dict):
            continue
        if sha and check.get("head_sha") and check.get("head_sha") != sha:
            continue
        key = check.get("name") or check.get("id")
        previous = latest.get(key)
        if previous is None or (check.get("id") or 0) > (previous.get("id") or 0):
            latest[key] = check
    return list(latest.values())


def _latest_commit_statuses(snap):
    latest = {}
    for status in (snap.get("sections") or {}).get("commit_statuses") or []:
        if not isinstance(status, dict):
            continue
        key = status.get("context") or status.get("id")
        previous = latest.get(key)
        stamp = status.get("updated_at") or status.get("created_at") or ""
        previous_stamp = ((previous or {}).get("updated_at") or (previous or {}).get("created_at") or "")
        newer = previous is None or stamp > previous_stamp or (
            stamp == previous_stamp and (status.get("id") or 0) > ((previous or {}).get("id") or 0)
        )
        if newer:
            latest[key] = status
    return list(latest.values())


def _latest_opinionated_reviews(snap):
    author = (((snap.get("pr") or {}).get("user") or {}).get("login"))
    latest = {}
    for review in (snap.get("sections") or {}).get("reviews") or []:
        if not isinstance(review, dict):
            continue
        if review.get("state") not in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            continue
        if not _human_other(review.get("user"), author):
            continue
        login = (review.get("user") or {}).get("login")
        previous = latest.get(login)
        stamp = review.get("submitted_at") or ""
        previous_stamp = (previous or {}).get("submitted_at") or ""
        newer = previous is None or stamp > previous_stamp or (
            stamp == previous_stamp and (review.get("id") or 0) > ((previous or {}).get("id") or 0)
        )
        if newer:
            latest[login] = review
    return list(latest.values())


def _author_owes_work(snap):
    pr = snap.get("pr") or {}
    if pr.get("mergeable") is False or pr.get("mergeable_state") == "dirty":
        return True
    if any(review.get("state") == "CHANGES_REQUESTED" for review in _latest_opinionated_reviews(snap)):
        return True
    for check in _latest_check_runs(snap):
        conclusion = str(check.get("conclusion") or "").lower()
        if conclusion in FAILED_CHECK - {"action_required"}:
            return True
    for status in _latest_commit_statuses(snap):
        if str(status.get("state") or "").lower() in {"failure", "error"}:
            return True
    return False


def waiting_on_maintainer(snap):
    """Return why the PR is waiting on a maintainer, or None if the author still owes work."""
    if _author_owes_work(snap):
        return None
    sections = snap.get("sections") or {}
    author = ((snap.get("pr") or {}).get("user") or {}).get("login")
    if any(run.get("conclusion") == "action_required" for run in _latest_workflow_runs(snap)):
        return "ci_approval"
    if any(str(check.get("conclusion") or "").lower() == "action_required" for check in _latest_check_runs(snap)):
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
        if not isinstance(c, dict) or "author" not in c or _is_bot(c.get("author")):
            continue
        login = (c.get("author") or {}).get("login")
        if login != author:
            foreign.append((str(c.get("sha", ""))[:7], login))

    events = []
    for c in (sections.get("issue_comments") or []) + (sections.get("review_comments") or []):
        if isinstance(c, dict):
            events.append((c.get("created_at") or "", c.get("user"), c.get("body") or ""))
    for r in sections.get("reviews") or []:
        if not isinstance(r, dict):
            continue
        # An inline comment arrives with an empty COMMENTED review around it; count the comment once.
        if r.get("state") == "COMMENTED" and not (r.get("body") or "").strip() and (r.get("user") or {}).get("login") == author:
            continue
        events.append((r.get("submitted_at") or "", r.get("user"), r.get("body") or ""))
    events = sorted((e for e in events if e[0] and not _is_bot(e[1])), key=lambda e: e[0])
    trailing = []
    for when, account, body in reversed(events):
        login = account.get("login") if isinstance(account, dict) else None
        if login != author:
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
