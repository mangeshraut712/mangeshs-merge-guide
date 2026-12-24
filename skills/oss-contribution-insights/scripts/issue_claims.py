#!/usr/bin/env python3
"""Check whether someone else already has, or has offered to take, an issue before you start on it. Read-only gh REST calls."""
import argparse
import re
import sys
from urllib.parse import quote

from collect_pr_evidence import CollectionError, api

MAINTAINERS = {"OWNER", "MEMBER", "COLLABORATOR"}
OFFER = re.compile(
    r"\b(?:(?:can|could|may) i (?:take|work on|pick up|open a pr|submit a pr|send a pr|fix)"
    r"|i(?:['\u2019]d| would) like to (?:work on|take|fix|pick up|submit|open)"
    r"|i(?:['\u2019]m| am) (?:working on|on) (?:this|it)"
    r"|i(?:['\u2019]ll| will) (?:take|open a pr|submit a pr|send a pr|work on)"
    r"|i can (?:send|submit|open) (?:(?:a|the) (?:pr|pull request)\b"
    r"|[^.!?\r\n]{1,160}\bas a (?:pr|pull request)\b)"
    r"|(?:assign|assigning) (?:this|it) to me"
    r"|happy to (?:work on|take|submit|open|send)"
    r"|let me (?:take|work on))",
    re.I,
)
PATCH_BRANCH = re.compile(r"\b(?:fix|patch|implementation)(?:\s+(?:is|available))?\s+(?:on|in)\s+(?:a|my|the)\s+branch\b", re.I)
PATCH_REPORT = re.compile(
    r"\bi(?:['\u2019]ve| have)?\s+(?:prepared|put together)\s+(?:a|the)\s+(?:fix|patch|implementation)\b", re.I
)
BRANCH_LINK = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/(?:compare|tree)/[^\s<>()`]+", re.I)
SHORTHAND_BRANCH = re.compile(
    r"\bbranch(?:\s+and\s+tests)?(?:\s+(?:is|are)\s+ready\s+at)?\s*:?\s*`?"
    r"([\w.-]+/[\w.-]+):([^\s`]+)", re.I
)
TRIAGE = re.compile(r"triage|needs[- ]?(?:info|discussion|design|decision)|blocked|wontfix|duplicate", re.I)


def _candidate_patch_url(body):
    """A reported branch patch is a soft claim, not proof the patch works."""
    body = body or ""
    if not (PATCH_BRANCH.search(body) or PATCH_REPORT.search(body)):
        return None
    link = BRANCH_LINK.search(body)
    if link:
        return link.group(0)
    shorthand = SHORTHAND_BRANCH.search(body)
    if shorthand:
        ref = quote(shorthand.group(2).rstrip("."), safe="/")
        return f"https://github.com/{shorthand.group(1)}/tree/{ref}"
    return None


def _is_bot(account):
    account = account or {}
    return account.get("type") == "Bot" or str(account.get("login", "")).endswith("[bot]")


def _same(a, b):
    return bool(a) and bool(b) and a.lower() == b.lower()


def _closes(body, number, target, pr_repo):
    """True when `body` uses a closing keyword for this repository's issue `number`."""
    pattern = re.compile(rf"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+([\w.-]+/[\w.-]+)?#{number}\b", re.I)
    for match in pattern.finditer(body or ""):
        named = match.group(1) or pr_repo
        if _same(named, target):
            return True
    return False


def linked_prs(timeline, number=None, target=None):
    """PRs that cross-reference the issue; `fixes` is true when the PR body uses a closing keyword for it."""
    prs, seen = [], set()
    for event in timeline:
        issue = (event.get("source") or {}).get("issue") or {}
        if event.get("event") == "cross-referenced" and "pull_request" in issue:
            # GitHub emits one event per body or comment that mentions the issue; list each PR once.
            key = ((issue.get("repository") or {}).get("full_name"), issue.get("number"))
            if key in seen:
                continue
            seen.add(key)
            prs.append({"number": issue.get("number"), "user": (issue.get("user") or {}).get("login"),
                        "state": issue.get("state"), "repository": (issue.get("repository") or {}).get("full_name"),
                        "fixes": bool(number and target and _closes(issue.get("body"), number, target,
                                                                    (issue.get("repository") or {}).get("full_name")))})
    return prs


def sidebar_links(timeline):
    """PRs linked from the Development sidebar; REST records only `connected`/`disconnected` events without the PR."""
    events = [e.get("event") for e in timeline]
    return max(0, events.count("connected") - events.count("disconnected"))


def assess(issue, comments, prs, me, sidebar_links=0):
    notes = [f"Label `{label['name']}` suggests the issue is not ready for a fix yet."
             for label in issue.get("labels") or [] if TRIAGE.search(label.get("name", ""))]
    if issue.get("milestone"):
        notes.append(f"Milestone `{issue['milestone'].get('title')}` is set; some projects want you to ask first.")
    if issue.get("state") != "open":
        return {"verdict": "closed", "assignees": [], "open_prs": [], "mentions": [], "offers": [], "sidebar_links": 0, "notes": notes}

    assignees = [a["login"] for a in issue.get("assignees") or [] if not _same(a.get("login"), me)]
    others = [p for p in prs if p["state"] == "open" and not _same(p["user"], me)]
    open_prs = [p for p in others if p.get("fixes")]
    mentions = [p for p in others if not p.get("fixes")]
    humans = [c for c in comments if not _is_bot(c.get("user"))]
    offers = []
    reporter = (issue.get("user") or {}).get("login")
    patch_url = _candidate_patch_url(issue.get("body"))
    if not _is_bot(issue.get("user")) and not _same(reporter, me) and (OFFER.search(issue.get("body") or "") or patch_url):
        # REST's updated_at includes comment activity, not just body edits. Do not
        # infer the date of this offer or whether any comment was a later reply.
        maintainer_comments = any(
            not _same((c.get("user") or {}).get("login"), reporter)
            and not _same((c.get("user") or {}).get("login"), me)
            and c.get("author_association") in MAINTAINERS for c in humans
        )
        entry = {"login": reporter, "at": None, "source": "issue_body",
                 "maintainer_replied": False, "maintainer_comments_present": maintainer_comments}
        if patch_url:
            entry.update(kind="candidate_patch", url=patch_url)
        offers.append(entry)
    for i, c in enumerate(humans):
        login = (c.get("user") or {}).get("login")
        patch_url = _candidate_patch_url(c.get("body"))
        if _same(login, me) or not (OFFER.search(c.get("body") or "") or patch_url):
            continue
        replied = any(not _same((later.get("user") or {}).get("login"), login) and not _same((later.get("user") or {}).get("login"), me)
                      and later.get("author_association") in MAINTAINERS for later in humans[i + 1:])
        entry = {"login": login, "at": c.get("created_at"), "maintainer_replied": replied}
        if patch_url:
            entry.update(kind="candidate_patch", url=patch_url)
        offers.append(entry)

    verdict = "taken" if assignees or open_prs else "ask_first" if offers or mentions or sidebar_links else "clear"
    return {"verdict": verdict, "assignees": assignees, "open_prs": open_prs, "mentions": mentions, "offers": offers,
            "sidebar_links": sidebar_links, "notes": notes}


def render(repo, number, result):
    lines = [f"{repo}#{number}"]
    if result["verdict"] == "closed":
        lines.append("  The issue is closed. Check whether it was fixed before working on it.")
    for login in result["assignees"]:
        lines.append(f"  Assigned to {login}.")
    for pr in result["open_prs"]:
        lines.append(f"  Open PR {pr['repository']}#{pr['number']} by {pr['user'] or 'an unknown account'} says it fixes it.")
    for pr in result.get("mentions", []):
        lines.append(f"  Open PR {pr['repository']}#{pr['number']} by {pr['user'] or 'an unknown account'} mentions it; read it to see whether it fixes it.")
    if result.get("sidebar_links"):
        lines.append("  A PR is linked from the issue's Development sidebar; open the issue to see which one.")
    for offer in result["offers"]:
        if offer.get("kind") == "candidate_patch":
            if offer.get("source") == "issue_body":
                location = " in the issue description"
                reply = ("maintainer comments are present; read whether they address the patch"
                         if offer["maintainer_comments_present"] else "no maintainer comment found")
            else:
                location = f" on {offer['at'][:10]}" if offer.get("at") else " in a comment"
                reply = ("a maintainer commented later; read whether it addresses the patch"
                         if offer["maintainer_replied"] else "no maintainer comment since")
            lines.append(f"  {offer['login'] or 'An unknown account'} reported a candidate patch{location}: {offer['url']} ({reply}).")
            continue
        if offer.get("source") == "issue_body":
            reply = ("maintainer comments are present; read whether they address the offer"
                     if offer["maintainer_comments_present"] else "no maintainer comment found")
            lines.append(f"  {offer['login'] or 'An unknown account'} offered to work on it in the issue description ({reply}).")
            continue
        reply = "a maintainer commented later; read whether it answers the offer" if offer["maintainer_replied"] else "no maintainer comment since"
        lines.append(f"  {offer['login']} offered to work on it on {offer['at'][:10]} ({reply}).")
    lines += [f"  {note}" for note in result["notes"]]
    if result["verdict"] == "taken":
        lines.append("  Someone else has this. Offer to help or review instead of opening a competing PR.")
    elif result["verdict"] == "ask_first":
        lines.append("  Read the offer or candidate patch and any reply. Ask the person or maintainers whether the work is still available before starting.")
    elif result["verdict"] == "clear":
        lines.append("  No competing assignment, linked PR, recognized offer or candidate patch was found. Read the issue and discussion before starting.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="GitHub OWNER/REPO")
    parser.add_argument("number", type=int, help="Issue number")
    parser.add_argument("--me", required=True, help="Your GitHub login, so your own comments and PRs are ignored")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+", args.repository) or args.number < 1:
        parser.error("Provide OWNER/REPO and a positive issue number")
    route = f"repos/{args.repository}/issues/{args.number}"
    try:
        issue = api(route)
        comments = [c for page in api(route + "/comments?per_page=100", paginated=True) for c in page]
        timeline = [e for page in api(route + "/timeline?per_page=100", paginated=True) for e in page]
    except CollectionError as exc:
        print(f"Claim check failed: {exc}", file=sys.stderr)
        return 2
    result = assess(issue, comments, linked_prs(timeline, args.number, args.repository), args.me, sidebar_links=sidebar_links(timeline))
    text = render(args.repository, args.number, result)
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))
    return 0 if result["verdict"] == "clear" else 1


if __name__ == "__main__":
    sys.exit(main())
