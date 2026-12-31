"""Read one PR with gh. Print evidence, never a readiness decision."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import quote

QUERY = """
query($owner:String!, $repo:String!, $pr:Int!) {
 repository(owner:$owner,name:$repo) {
  viewerPermission
  pullRequest(number:$pr) {
   state isDraft mergeable mergeStateStatus reviewDecision headRefOid baseRefName
   baseRef { target { oid } branchProtectionRule {
    requiresApprovingReviews requiredApprovingReviewCount requiresCodeOwnerReviews
    dismissesStaleReviews requiresConversationResolution requiresStatusChecks
    requiresStrictStatusChecks requiredStatusChecks { context app { slug } }
    requiresCommitSignatures requiresLinearHistory restrictsPushes requireLastPushApproval lockBranch
   } }
   reviews(first:100) { pageInfo { hasNextPage } nodes { databaseId updatedAt state commit { oid } } }
   comments(first:100) { pageInfo { hasNextPage } nodes { databaseId updatedAt } }
   reviewThreads(first:100) { pageInfo { hasNextPage } nodes { isResolved isOutdated id } }
   commits(last:1) { nodes { commit { oid statusCheckRollup {
    contexts(first:100) { pageInfo { hasNextPage } nodes {
     ... on CheckRun { name status conclusion }
     ... on StatusContext { context state }
    } }
   } } } }
  }
 }
}
"""


def gh(*args):
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", *args],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return json.loads(result.stdout)


def page(connection, name):
    if connection["pageInfo"]["hasNextPage"] is not False:
        raise ValueError(f"Partial {name}. Fetch every page separately.")
    return connection["nodes"]


def summarize(repo, rules, *, allow_empty=False):
    pr = repo["pullRequest"]
    commit = pr["commits"]["nodes"][0]["commit"]
    if not pr["headRefOid"] or commit["oid"] != pr["headRefOid"]:
        raise ValueError("Head mismatch")
    rollup = commit["statusCheckRollup"]
    contexts = [] if rollup is None else page(rollup["contexts"], "checks")
    if not isinstance(contexts, list) or (not contexts and not allow_empty):
        raise ValueError("No CI evidence")
    checks = []
    for c in contexts:
        if "context" in c:
            name, state = c["context"], c["state"]
        else:
            name = c["name"]
            state = c["conclusion"] if c["status"] == "COMPLETED" else c["status"]
        if not state or not name:
            raise ValueError("Missing check state or name")
        checks.append([name, state])
    if not isinstance(rules, list):
        raise TypeError("Missing branch rules")
    threads = page(pr["reviewThreads"], "threads")
    return {
        "permission": repo["viewerPermission"],
        "base": [pr["baseRefName"], pr["baseRef"]["target"]["oid"]],
        "head": pr["headRefOid"],
        "state": pr["state"],
        "draft": pr["isDraft"],
        "merge": [pr["mergeable"], pr["mergeStateStatus"]],
        "decision": pr["reviewDecision"],
        "classic": pr["baseRef"]["branchProtectionRule"],
        "rules": [r["type"] for r in rules],
        "checks": checks,
        "threads": [
            [t["id"], t["isOutdated"]] for t in threads if t["isResolved"] is not True
        ],
        "reviews": [
            [
                r["databaseId"],
                r["state"],
                (r["commit"] or {}).get("oid") == pr["headRefOid"],
            ]
            for r in page(pr["reviews"], "reviews")
        ],
        "comments": [c["databaseId"] for c in page(pr["comments"], "comments")],
    }


def read_pr(slug, pr, *, collect=False):
    query = QUERY
    if collect:
        query = query.replace(
            "databaseId updatedAt",
            "databaseId updatedAt author { login __typename } body",
        )
    owner, name = slug.split("/")
    reply = gh(
        "graphql",
        "-f",
        "query=" + query,
        "-f",
        "owner=" + owner,
        "-f",
        "repo=" + name,
        "-F",
        f"pr={pr}",
    )
    if reply.get("errors"):
        raise ValueError("Incomplete GraphQL result")
    return reply["data"]["repository"]


def read_rules(slug, name):
    branch = quote(name, safe="")
    rules = gh(f"repos/{slug}/rules/branches/{branch}", "--paginate", "--slurp")
    if not rules or not all(isinstance(p, list) for p in rules):
        raise ValueError("Missing branch rules page")
    return [r for p in rules for r in p]


def snapshot(slug, pr):
    repo = read_pr(slug, pr)
    return summarize(repo, read_rules(slug, repo["pullRequest"]["baseRefName"]))


def feedback_preview(pr):
    """Return untrusted text alongside the IDs. Never infer approval from previews."""
    result = []
    room = 1200
    for key in ("reviews", "comments"):
        for node in page(pr[key], key):
            if room <= 0:
                result.append("[truncated]")
                return result
            body = node["body"]
            n = min(420, room)
            result.append(
                [
                    node["databaseId"],
                    (node.get("author") or {}).get("login"),
                    body[:n] + ("[truncated]" if len(body) > n else ""),
                ]
            )
            room -= min(n, len(body)) + 40
    return result


def settle(read, rules_for, sleep=time.sleep, *, collect=False):
    """One foreground wait. Keep intermediate snapshots local and fetch rules once."""
    delays = (20, 40, 80, 120, 160, 180, 240, 300)
    pending = {"IN_PROGRESS", "PENDING", "QUEUED", "WAITING", "REQUESTED", "EXPECTED"}
    baseline = None
    for i in range(len(delays) + 1):
        repo = read()
        pr = repo["pullRequest"]
        feedback = tuple(
            tuple(
                (r["databaseId"], r.get("updatedAt"), r.get("state"))
                for r in page(pr[k], k)
                if not collect or (r.get("author") or {}).get("__typename") != "Bot"
            )
            for k in ("reviews", "comments")
        )
        current = summarize(repo, [], allow_empty=True)
        identity = (current["head"], current["base"])
        if baseline is None:
            baseline = (identity, feedback)
        states = {state for _, state in current["checks"]}
        if (
            identity != baseline[0]
            or current["state"] != "OPEN"
            or current["draft"]
            or current["merge"][0] == "CONFLICTING"
        ):
            stop = "revision or state"
        elif (
            current["threads"]
            or current["decision"] == "CHANGES_REQUESTED"
            or (
                collect
                and any(row[1] == "CHANGES_REQUESTED" for row in current["reviews"])
            )
            or feedback != baseline[1]
        ):
            stop = "feedback"
        elif not states and i >= 2:
            raise ValueError("No CI evidence after registration window")
        elif states - pending - {"SUCCESS", "NEUTRAL", "SKIPPED"}:
            stop = "check"
        elif states and not states & pending:
            stop = "completed"
        elif i == len(delays):
            stop = "timeout"
        else:
            sleep(delays[i])
            continue
        if not states:
            raise ValueError("No CI evidence on status change")
        result = summarize(repo, rules_for(current["base"][0]))
        if collect:
            result["feedback"] = feedback_preview(pr)
        result["wait"] = {"stop": stop, "reads": i + 1, "slept": sum(delays[:i])}
        return result


def watch(read, retries, sleep=time.sleep):
    """Only retry pending CI while revision, branch and feedback stay stable."""
    first = read()
    current = first
    for _ in range(retries):
        if (
            current["state"] != "OPEN"
            or current["threads"]
            or current["decision"] == "CHANGES_REQUESTED"
            or any(
                current[k] != first[k] for k in ("head", "base", "reviews", "comments")
            )
        ):
            break
        states = {s for _, s in current["checks"]}
        pending = {
            "IN_PROGRESS",
            "PENDING",
            "QUEUED",
            "WAITING",
            "REQUESTED",
            "EXPECTED",
        }
        if not states & pending or states - pending - {"SUCCESS", "NEUTRAL", "SKIPPED"}:
            break
        sleep(20)
        current = read()
    return current


def verify(pr, issue, branch, head, get, *, retry=None):
    """Check the tested tree on the destination, not just the merged flag."""
    data = get(f"pulls/{pr}")
    if (
        retry
        and data["merged"] is False
        and data["base"]["ref"] == branch
        and data["head"]["sha"] == head
    ):
        retry(3)
        data = get(f"pulls/{pr}")
    if (
        data["merged"] is not True
        or data["base"]["ref"] != branch
        or data["head"]["sha"] != head
    ):
        raise ValueError("Merge, base or head mismatch")
    merge = data["merge_commit_sha"]
    tip = get("branches/" + quote(branch, safe=""))["commit"]["sha"]
    if (
        not merge
        or not tip
        or (tip != merge and get(f"compare/{merge}...{tip}")["status"] != "ahead")
    ):
        raise ValueError("Merge not confirmed on branch")
    tree = get(f"git/commits/{merge}")["tree"]["sha"]
    if not tree or tree != get(f"git/commits/{head}")["tree"]["sha"]:
        raise ValueError("Merged tree differs from tested head. Inspect and retest.")
    target = get(f"issues/{issue}")
    if retry and "pull_request" not in target and target["state"] == "open":
        retry(3)
        target = get(f"issues/{issue}")
    if "pull_request" in target or target["state"] != "closed":
        raise ValueError("Issue closure unconfirmed")
    return {"merge": merge, "branch": branch, "tree": tree, "closed": issue}


SCOPE = """
query($owner:String!, $repo:String!) {
 viewer { login }
 repository(owner:$owner,name:$repo) {
 viewerPermission isArchived defaultBranchRef { name target { oid } }
 issues(first:20,states:OPEN) { pageInfo {hasNextPage} nodes {number title} }
 pullRequests(first:20,states:OPEN) { pageInfo {hasNextPage} nodes {number title} }
 }
}
"""


VERSION = "0.4.3"


def update_notice():
    """Check one fixed public release, without sending any checkout details."""
    if os.getenv("MERGE_GUIDE_NO_UPDATE_CHECK") == "1":
        return None
    try:
        tag = subprocess.run(
            [
                "gh",
                "api",
                "--hostname",
                "github.com",
                "--cache",
                "24h",
                "repos/mangeshraut712/mangeshs-merge-guide/releases/latest",
                "--jq",
                ".tag_name",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    if not re.fullmatch(r"v[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}", tag):
        return None
    if tuple(map(int, tag[1:].split("."))) <= tuple(map(int, VERSION.split("."))):
        return None
    return f"Merge Guide {tag} available (installed {VERSION}). See https://github.com/mangeshraut712/mangeshs-merge-guide/releases/tag/{tag} for upgrade steps."


def scope(slug):
    owner, name = slug.split("/")
    data = gh(
        "graphql", "-f", "query=" + SCOPE, "-f", "owner=" + owner, "-f", "repo=" + name
    )
    if data.get("errors"):
        raise ValueError("Partial scope")
    repo = data["data"]["repository"]
    branch = repo["defaultBranchRef"]
    result = {
        "viewer": data["data"]["viewer"]["login"],
        "permission": repo["viewerPermission"],
        "archived": repo["isArchived"],
        "base": [branch["name"], branch["target"]["oid"]],
    }
    for key in ["issues", "pullRequests"]:
        result[key] = [[i["number"], i["title"][:100]] for i in page(repo[key], key)]
    return result


def overlap(slug, issue, term):
    """Advisory matches only. Keep remote PR bodies out of tool output."""
    if not term.strip():
        raise ValueError("Provide a distinctive literal term")
    pages = gh(f"repos/{slug}/pulls?state=open&per_page=100", "--paginate", "--slurp")
    if (
        not isinstance(pages, list)
        or not pages
        or not all(isinstance(group, list) for group in pages)
    ):
        raise ValueError("Missing PR pages")
    pattern = re.compile(
        rf"(?:#|/issues/){issue}(?![0-9])|{re.escape(term.strip())}", re.IGNORECASE
    )
    seen = set()
    matches = []
    for group in pages:
        for row in group:
            n = row["number"]
            if (
                type(n) is not int
                or n <= 0
                or n in seen
                or not isinstance(row["title"], str)
                or (row["body"] is not None and not isinstance(row["body"], str))
            ):
                raise ValueError("Incomplete or shifting PR list")
            seen.add(n)
            if pattern.search(row["title"] + "\n" + (row["body"] or "")):
                matches.append(n)
    return {
        "scanned": len(seen),
        "matches": matches[:15],
        "more": max(0, len(matches) - 15),
    }


def lite(snapshot):
    """Group check names by state. Retain duplicate checks and null protection."""
    groups = {}
    for name, state in snapshot["checks"]:
        groups.setdefault(state, []).append(name)
    result = dict(snapshot, checks=groups)
    protection = snapshot["classic"]
    if isinstance(protection, dict):
        # Only omit known inactive switches. Preserve zero approval counts.
        flags = {
            "requiresApprovingReviews",
            "requiresCodeOwnerReviews",
            "dismissesStaleReviews",
            "requiresConversationResolution",
            "requiresStatusChecks",
            "requiresStrictStatusChecks",
            "requiresCommitSignatures",
            "requiresLinearHistory",
            "restrictsPushes",
            "requireLastPushApproval",
            "lockBranch",
        }
        result["classic"] = {
            k: v for k, v in protection.items() if k not in flags or v is not False
        }
    return result


def failure_reason(exc):
    """Explain temporary failures without printing arbitrary gh diagnostics."""
    if isinstance(exc, subprocess.CalledProcessError):
        msg = exc.stderr or b""
        if isinstance(msg, str):
            msg = msg.encode()
        if b"rate limit" in msg.lower() or b"too many requests" in msg.lower():
            return "GitHub rate limit. Wait for the retry window before another read"
        return "GitHub CLI read failed. Check account access and repository"
    if isinstance(exc, subprocess.TimeoutExpired):
        return "GitHub read timed out"
    return str(exc) if type(exc) is ValueError else type(exc).__name__


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("action", metavar="start|PR")
    parser.add_argument(
        "--lite",
        action="store_true",
        help="Group check names by result and omit inactive classic rule switches",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--wait",
        type=int,
        choices=range(1, 7),
        help="Up to six extra reads, 20 seconds apart",
    )
    mode.add_argument(
        "--settle",
        action="store_true",
        help="Single foreground wait with backoff for one CI and review cycle",
    )
    mode.add_argument(
        "--collect",
        action="store_true",
        help="Settle CI and include bounded review and comment previews. Batch bot updates.",
    )
    mode.add_argument(
        "--overlap",
        metavar="TERM",
        help="Use an issue number. Inspect open PR titles and bodies for overlap.",
    )
    mode.add_argument("--verify", nargs=3, metavar=("ISSUE", "BRANCH", "HEAD"))
    args = parser.parse_args()
    slug = args.repo
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", slug) or slug.split("/")[
        1
    ] in {".", ".."}:
        parser.error("Expected OWNER/REPO")

    def number(s):
        if not re.fullmatch("[1-9][0-9]{0,9}", s):
            parser.error("Expected positive issue or PR number")
        return int(s)

    try:
        if args.overlap is not None:
            result = overlap(slug, number(args.action), args.overlap)
            print(json.dumps(result, separators=(",", ":")))
            if result["matches"]:
                sys.exit(3)
            return
        if args.action == "start":
            if args.wait or args.verify or args.settle or args.collect:
                parser.error("Use a PR number for wait or verification")
            result = scope(slug)
            notice = update_notice()
            if notice:
                result["update"] = notice
        elif args.verify:
            issue, branch, head = args.verify
            if (
                not re.fullmatch("[0-9a-f]{40}", head)
                or not branch
                or branch in {".", ".."}
            ):
                parser.error("Expected branch and full tested head SHA")
            result = verify(
                number(args.action),
                number(issue),
                branch,
                head,
                lambda path: gh(f"repos/{slug}/{path}"),
                retry=time.sleep,
            )
        else:
            pr = number(args.action)
            if args.settle or args.collect:
                result = settle(
                    lambda: read_pr(slug, pr, collect=args.collect),
                    lambda name: read_rules(slug, name),
                    collect=args.collect,
                )
            else:
                result = watch(lambda: snapshot(slug, pr), args.wait or 0)
            if args.lite:
                result = lite(result)
        print(json.dumps(result, separators=(",", ":")))
    except (
        OSError,
        subprocess.SubprocessError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
    ) as exc:
        reason = failure_reason(exc)
        sys.exit("Incomplete evidence: " + reason + ".")


if __name__ == "__main__":
    main()
