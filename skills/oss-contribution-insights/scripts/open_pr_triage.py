#!/usr/bin/env python3
"""Sort your open pull requests by who has to act next, using read-only GitHub queries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from collect_pr_evidence import CollectionError, api, pages
from noise_check import is_base_merge

QUERY = """
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 10, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        url number title isDraft createdAt updatedAt state baseRefName baseRefOid headRefOid isCrossRepository
        repository { nameWithOwner isArchived }
        author { login }
        reviewDecision mergeable mergeStateStatus
        files(first: 50) { pageInfo { hasNextPage } nodes { path } }
        closingIssuesReferences(first: 10) { nodes { number } }
        reviewThreads(first: 50) { pageInfo { hasNextPage } nodes { isResolved isOutdated } }
        latestOpinionatedReviews(first: 50) { nodes { state submittedAt author { login __typename } } }
        commits(last: 1) { nodes { commit { committedDate statusCheckRollup { state
          contexts(first: 50) { pageInfo { hasNextPage } nodes { __typename
            ... on CheckRun { name conclusion status }
            ... on StatusContext { context state description } } } } } } }
        allReviews: reviews(last: 30) { nodes { submittedAt author { login __typename } } }
        recent: commits(last: 30) { nodes { commit { messageHeadline } } }
        comments(last: 30) { nodes { author { login __typename } createdAt } }
      }
    }
  }
}
"""

# Ordered by who acts next: the author first, then maintainers.
BUCKETS = {
    "resolve_conflict": "Merge conflict: you need to act",
    "address_review": "Changes requested and not yet answered: you need to act",
    "checks_failing": "Checks failing: check whether the failure is yours",
    "inspect_gates": "Inspect review threads and merge rules before deciding who acts",
    "approved": "Approved, verify remaining merge requirements",
    "awaiting_rereview": "Review answered, waiting for re-review",
    "awaiting_review": "Waiting for a first review",
    "draft": "Drafts",
    "archived": "Archived repositories",
}
FAILED = {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
SCANNER = re.compile(
    r"checkov|trivy|snyk|tfsec|terrascan|\bkics\b|semgrep|codeql|gitleaks|"
    r"osv[-_ ]?scanner|dependabot|dependency[-_ ]review|\bfossa\b|sonar|"
    r"prisma cloud|\bwiz\b|scorecard|iac scan|security scan",
    re.I,
)
DEPLOY = re.compile(r"^(vercel|netlify|cloudflare pages|aws amplify|render)\b", re.I)
DEPLOY_AUTH = re.compile(r"authori[sz]|approval required|permission required|deploy.*approv", re.I)
APPROVAL_EXPIRY_DAYS = 28
CI_GATES = {
    "approval_required", "approval_expired", "startup_failure",
    "zero_job_failure", "scanner_only", "deploy_authorization",
}


class TriageError(RuntimeError):
    pass


def _search_pr_key(pr):
    """Return a case-insensitive (repo, number) key, or None for empty search fragments."""
    if pr is None:
        return None
    if not isinstance(pr, dict):
        raise TriageError("GitHub search returned an invalid PR entry. Retry triage.")
    if not pr:
        return None
    number = pr.get("number")
    repository = pr.get("repository")
    # GraphQL search unions can emit empty objects for non-matching node types.
    if number is None and repository is None and not pr.get("url"):
        return None
    if type(number) is not int or number < 1:
        raise TriageError("GitHub search returned a PR with a missing or invalid identifier. Retry triage.")
    if not isinstance(repository, dict):
        raise TriageError("GitHub search returned a PR with a missing or invalid identifier. Retry triage.")
    name = repository.get("nameWithOwner")
    if not isinstance(name, str) or "/" not in name or not name.strip():
        raise TriageError("GitHub search returned a PR with a missing or invalid identifier. Retry triage.")
    return (name.casefold(), number)


def graphql(variables):
    command = ["gh", "api", "graphql", "--hostname", "github.com", "-f", f"query={QUERY}"]
    for key, value in variables.items():
        command += ["-f", f"{key}={value}"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except FileNotFoundError as exc:
        raise TriageError("GitHub CLI (gh) is not installed or not on PATH. Install it from https://cli.github.com, then run `gh auth login`.") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TriageError(f"GitHub read failed: {type(exc).__name__}") from exc
    if result.returncode:
        raise TriageError((result.stderr.strip() or "gh api graphql failed")[:600])
    try:
        body = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise TriageError("gh returned invalid JSON") from exc
    if body.get("errors"):
        raise TriageError("; ".join(str(e.get("message", e)) for e in body["errors"])[:600])
    return body["data"]["search"]


def fetch_open_prs(author, include_own, owner=None):
    query = f"is:pr is:open author:{author}" + ("" if include_own else f" -user:{author}")
    if owner:
        query += f" org:{owner}"
    nodes, after = [], None
    seen_cursors = set()
    seen_prs = set()
    expected = None
    drifted = False
    reported_counts = []
    fetch_open_prs.last_meta = {"search_count_drift": False, "reported_counts": [], "collected": 0}
    while True:
        variables = {"q": query}
        if after:
            variables["after"] = after
        page = graphql(variables)
        total = page.get("issueCount")
        if type(total) is not int or total < 0:
            raise TriageError("GitHub search returned no valid PR count. Retry triage.")
        if expected is not None and total != expected:
            # Live search indexes can shift while paging, especially with --include-own.
            drifted = True
        expected = total
        reported_counts.append(total)
        page_nodes = page.get("nodes")
        if not isinstance(page_nodes, list):
            raise TriageError("GitHub search returned an invalid PR page. Retry triage.")
        for pr in page_nodes:
            key = _search_pr_key(pr)
            if key is None:
                continue
            # Search pagination can shift items across page boundaries and repeat a PR.
            if key in seen_prs:
                continue
            seen_prs.add(key)
            nodes.append(pr)
        if not page["pageInfo"]["hasNextPage"]:
            if not drifted and len(nodes) != total:
                raise TriageError(f"GitHub search returned {len(nodes)} of {total} PRs. Retry or narrow with --owner.")
            fetch_open_prs.last_meta = {
                "search_count_drift": drifted,
                "reported_counts": reported_counts,
                "collected": len(nodes),
            }
            return nodes
        after = page["pageInfo"].get("endCursor")
        if not after or after in seen_cursors:
            raise TriageError("GitHub search returned a missing or repeated cursor. Retry triage.")
        seen_cursors.add(after)


fetch_open_prs.last_meta = {"search_count_drift": False, "reported_counts": [], "collected": 0}


def _time(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def normalize(n):
    threads = n.get("reviewThreads") or {}
    unresolved = [t for t in threads.get("nodes", []) if t and t["isResolved"] is False]
    commit = ((n.get("commits") or {}).get("nodes") or [{}])[-1].get("commit") or {}
    rollup = commit.get("statusCheckRollup")
    connection = (rollup or {}).get("contexts") or {}
    contexts = connection.get("nodes") or []
    failing = []
    action_required = []
    startup_failure = []
    deploy_authorization = []
    names = []
    for c in contexts:
        name = c.get("name") or c.get("context") or "unnamed check"
        names.append(name)
        state = c.get("conclusion") or c.get("state")
        description = c.get("description") or ""
        if DEPLOY.search(name) and (
            state == "ACTION_REQUIRED"
            or (state in {"PENDING", "FAILURE", "ERROR"} and DEPLOY_AUTH.search(description))
        ):
            deploy_authorization.append(name)
        elif state == "ACTION_REQUIRED":
            action_required.append(name)
        elif state == "STARTUP_FAILURE":
            startup_failure.append(name)
        elif state in FAILED:
            failing.append(name)
    scanner_only = bool(names) and all(SCANNER.search(name) for name in names)
    author = (n.get("author") or {}).get("login")
    # Comment-only reviews are excluded, so a later comment cannot hide an active change request.
    reviews = (n.get("latestOpinionatedReviews") or {}).get("nodes") or []
    states = {r.get("state") for r in reviews}
    change_requests = [_time(r["submittedAt"]) for r in reviews if r.get("state") == "CHANGES_REQUESTED" and r.get("submittedAt")]
    # reviewDecision is null when the branch requires no reviews; fall back to the reviews themselves.
    decision = n.get("reviewDecision") or ("CHANGES_REQUESTED" if "CHANGES_REQUESTED" in states else "APPROVED" if "APPROVED" in states else None)
    comments = [c for c in (n.get("comments") or {}).get("nodes") or []
                if c.get("createdAt") and (c.get("author") or {}).get("__typename") != "Bot"]
    author_comments = [_time(c["createdAt"]) for c in comments if (c.get("author") or {}).get("login") == author]
    # Human activity by anyone else: comments plus reviews. Author comments after the last of it went unanswered.
    replies = [_time(c["createdAt"]) for c in comments if (c.get("author") or {}).get("login") != author]
    every_review = reviews + ((n.get("allReviews") or {}).get("nodes") or [])
    # Submitted author reviews can contain inline replies. Keep them separate
    # from conversation comments so response activity does not inflate noise.
    author_reviews = [_time(r["submittedAt"]) for r in every_review if r.get("submittedAt")
                      and (r.get("author") or {}).get("login") == author
                      and (r.get("author") or {}).get("__typename") != "Bot"]
    replies += [_time(r["submittedAt"]) for r in every_review if r.get("submittedAt")
                and (r.get("author") or {}).get("login") != author and (r.get("author") or {}).get("__typename") != "Bot"]
    last_reply = max(replies) if replies else None
    unanswered = sum(1 for t in author_comments if last_reply is None or t > last_reply)
    base = n.get("baseRefName") or "main"
    merges = sum(is_base_merge({"commit": {"message": c["commit"].get("messageHeadline", "")}}, base)
                 for c in (n.get("recent") or {}).get("nodes") or [] if c.get("commit"))
    files_conn = n.get("files") if isinstance(n.get("files"), dict) else {}
    files = [item.get("path") for item in files_conn.get("nodes") or []
             if isinstance(item, dict) and isinstance(item.get("path"), str) and item.get("path").strip()]
    issue_nodes = ((n.get("closingIssuesReferences") or {}).get("nodes") or [])
    linked_issues = [item.get("number") for item in issue_nodes
                     if isinstance(item, dict) and isinstance(item.get("number"), int) and not isinstance(item.get("number"), bool)]
    state = str(n.get("state") or "OPEN").strip().lower() or "open"
    return {
        "repository": n["repository"]["nameWithOwner"],
        "number": n["number"],
        "title": n.get("title", ""),
        "url": n.get("url", ""),
        "state": state,
        "draft": bool(n.get("isDraft")),
        "review_decision": decision,
        "mergeable": n.get("mergeable"),
        "merge_state": n.get("mergeStateStatus"),
        "open_threads": len(unresolved) if threads else None,
        "outdated_open_threads": sum(t["isOutdated"] for t in unresolved) if threads else None,
        "threads_partial": threads.get("pageInfo", {}).get("hasNextPage", False),
        "head_sha": n.get("headRefOid"),
        "base_sha": n.get("baseRefOid"),
        "files": files or None,
        "files_partial": bool((files_conn.get("pageInfo") or {}).get("hasNextPage")),
        "linked_issue": linked_issues[0] if linked_issues else None,
        "linked_issues": linked_issues or None,
        "cross_repository": bool(n.get("isCrossRepository")),
        "has_check_contexts": bool(contexts),
        "checks_partial": bool((connection.get("pageInfo") or {}).get("hasNextPage")),
        "checks_state": (rollup or {}).get("state"),
        "failing_checks": failing,
        "action_required_checks": action_required,
        "startup_failure_checks": startup_failure,
        "deploy_authorization_checks": deploy_authorization,
        "scanner_only": scanner_only,
        "archived": bool((n.get("repository") or {}).get("isArchived")),
        "updated_at": _time(n.get("updatedAt")),
        "last_commit_at": _time(commit.get("committedDate")),
        "last_change_request_at": max(change_requests) if change_requests else None,
        "last_author_comment_at": max(author_comments + author_reviews) if author_comments or author_reviews else None,
        "base": base,
        "base_merges": merges,
        "unanswered_comments": unanswered,
    }


def _answered(pr):
    asked = pr["last_change_request_at"]
    # A commit date is set by the author's machine, so treat it as a hint, not proof.
    answers = [t for t in (pr["last_commit_at"], pr["last_author_comment_at"]) if t]
    return bool(asked and answers and max(answers) > asked)


def classify(pr, now, stale_days):
    now = _time(now) if isinstance(now, str) else now
    if pr.get("archived"):
        bucket = "archived"
    elif pr["draft"]:
        bucket = "draft"
    elif pr["mergeable"] == "CONFLICTING":
        bucket = "resolve_conflict"
    elif pr["review_decision"] == "CHANGES_REQUESTED" and not _answered(pr):
        bucket = "address_review"
    elif (pr.get("action_required_checks") or pr.get("startup_failure_checks")
          or pr.get("deploy_authorization_checks")
          or (pr.get("scanner_only") and pr.get("checks_state") not in FAILED)) and not pr["failing_checks"]:
        bucket = "inspect_gates"
    elif pr["failing_checks"] or pr["checks_state"] in FAILED:
        bucket = "checks_failing"
    elif pr["open_threads"] or pr["threads_partial"] or pr.get("checks_partial"):
        bucket = "inspect_gates"
    elif pr["merge_state"] == "BLOCKED" and pr["open_threads"] is None:
        bucket = "inspect_gates"
    elif pr["review_decision"] == "CHANGES_REQUESTED":
        bucket = "awaiting_rereview"
    elif pr["merge_state"] == "BLOCKED" and pr["review_decision"] != "REVIEW_REQUIRED":
        bucket = "inspect_gates"
    elif pr["review_decision"] == "APPROVED":
        bucket = "approved"
    else:
        bucket = "awaiting_review"
    updated = pr["updated_at"]
    stale = bool(updated and (now - updated).days >= stale_days)
    noise = []
    if pr.get("base_merges", 0) >= 2:
        noise.append(f"{pr['base_merges']} merges from {pr['base']}")
    if pr.get("unanswered_comments", 0) >= 2:
        noise.append(f"{pr['unanswered_comments']} comments with no reply")
    return {"bucket": bucket, "stale": stale, "failing_checks": pr["failing_checks"],
            "action_required_checks": pr.get("action_required_checks", []),
            "startup_failure_checks": pr.get("startup_failure_checks", []),
            "deploy_authorization_checks": pr.get("deploy_authorization_checks", []),
            "scanner_only": bool(pr.get("scanner_only")),
            "archived": bool(pr.get("archived")),
            "noise": noise}


def workflow_endpoint(pr):
    sha = pr["head_sha"]
    needs_runs = (not pr["has_check_contexts"]) or pr.get("scanner_only")
    if needs_runs and isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{40,64}", sha):
        return f"repos/{pr['repository']}/actions/runs?head_sha={sha}"
    return None


def job_count(repository, run_id):
    data = api(f"repos/{repository}/actions/runs/{run_id}/jobs")
    if not isinstance(data, dict) or not isinstance(data.get("total_count"), int):
        raise CollectionError("Unexpected jobs payload")
    return data["total_count"]


def hosted_ci(pr, lookup, now=None):
    if pr.get("deploy_authorization_checks") and not pr.get("failing_checks"):
        return {"state": "deploy_authorization"}
    if pr["has_check_contexts"] and not pr.get("scanner_only"):
        if pr.get("startup_failure_checks") and not pr.get("failing_checks"):
            return {"state": "startup_failure"}
        return {"state": "checks_reported"}
    if lookup is None:
        return {"state": "unknown", "reason": "Exact head SHA unavailable"}
    sha = pr["head_sha"]
    try:
        runs = lookup.result()
    except CollectionError as exc:
        return {"state": "unknown", "reason": str(exc)}

    latest = {}
    for run in runs:
        if run.get("head_sha") != sha:
            continue
        related = run.get("pull_requests") or []
        if related and not any(p.get("number") == pr["number"] for p in related):
            continue
        key = (run.get("workflow_id") or run.get("id"), run.get("event"))
        if key not in latest or run.get("id", 0) > latest[key].get("id", 0):
            latest[key] = run
    receipts = [
        {k: run.get(k) for k in ("name", "status", "conclusion", "html_url")}
        for run in latest.values()
    ]
    if pr["cross_repository"] and any(
        run.get("event") == "pull_request" and run.get("conclusion") == "action_required"
        for run in latest.values()
    ):
        state = "approval_required"
    elif any(run.get("conclusion") == "startup_failure" for run in latest.values()):
        state = "startup_failure"
    else:
        expired = False
        zero_job = False
        now_t = _time(now) if isinstance(now, str) else now
        for run in latest.values():
            if run.get("conclusion") != "failure" or not run.get("id"):
                continue
            try:
                jobs = job_count(pr["repository"], run["id"])
            except CollectionError as exc:
                return {"state": "unknown", "reason": str(exc), "runs": receipts}
            if jobs != 0:
                continue
            created = _time(run.get("created_at"))
            expired_fork = (
                pr.get("cross_repository")
                and run.get("event") == "pull_request"
                and created and now_t and (now_t - created).days >= APPROVAL_EXPIRY_DAYS
            )
            if expired_fork:
                expired = True
            else:
                zero_job = True
        if expired:
            state = "approval_expired"
        elif zero_job:
            state = "zero_job_failure"
        elif pr.get("scanner_only"):
            state = "scanner_only"
        elif receipts:
            state = "runs_found"
        else:
            state = "no_run"
    if pr.get("scanner_only") and state in {"runs_found", "no_run"}:
        state = "scanner_only"
    return {"state": state, "runs": receipts}


def build_report(nodes, now, stale_days):
    rows = []
    prs = [normalize(n) for n in nodes]
    endpoints = [workflow_endpoint(pr) for pr in prs]
    with ThreadPoolExecutor(max_workers=8) as pool:
        lookups = {endpoint: pool.submit(pages, endpoint, "workflow_runs")
                   for endpoint in dict.fromkeys(endpoints) if endpoint is not None}
    for pr, endpoint in zip(prs, endpoints):
        ci = hosted_ci(pr, lookups.get(endpoint), now)
        verdict = classify(pr, now, stale_days)
        if (ci["state"] in CI_GATES and not verdict["failing_checks"]
                and verdict["bucket"] in {"awaiting_review", "approved", "awaiting_rereview"}):
            verdict["bucket"] = "inspect_gates"
        rows.append({"repository": pr["repository"], "number": pr["number"], "title": pr["title"], "url": pr["url"],
                     "state": pr.get("state") or "open",
                     "updated_at": pr["updated_at"].isoformat() if pr["updated_at"] else None,
                     "head_sha": pr["head_sha"], "base_sha": pr.get("base_sha"),
                     "current_base_sha": pr.get("base_sha"),
                     "files": pr.get("files"), "linked_issue": pr.get("linked_issue"),
                     "linked_issues": pr.get("linked_issues"),
                     "hosted_ci": ci, **verdict,
                     "merge_state": pr["merge_state"], "open_threads": pr["open_threads"],
                     "outdated_open_threads": pr["outdated_open_threads"],
                     "threads_partial": pr["threads_partial"], "checks_partial": pr["checks_partial"],
                     "review_decision": pr["review_decision"]})
    counts = {key: sum(r["bucket"] == key for r in rows) for key in BUCKETS}
    meta = getattr(fetch_open_prs, "last_meta", {}) or {}
    report = {"schema_version": 1, "generated_at": now, "stale_days": stale_days, "counts": counts, "pull_requests": rows}
    if meta.get("search_count_drift"):
        report["search_count_drift"] = True
        report["reported_search_counts"] = list(meta.get("reported_counts") or [])
    return report


def render(report):
    lines = [f"Open pull requests: {len(report['pull_requests'])} (stale = no update in {report['stale_days']}+ days)"]
    if report.get("search_count_drift"):
        lines.append("Search count changed during pagination; treat this inventory as possibly incomplete.")
    for key, label in BUCKETS.items():
        rows = [r for r in report["pull_requests"] if r["bucket"] == key]
        if not rows:
            continue
        lines += ["", f"{label} ({len(rows)})"]
        for r in sorted(rows, key=lambda r: r["updated_at"] or ""):
            extra = f" [failing: {', '.join(r['failing_checks'])}]" if r["failing_checks"] else ""
            if r.get("action_required_checks"):
                extra += f" [action required: {', '.join(r['action_required_checks'])}]"
            if r.get("startup_failure_checks"):
                extra += f" [startup failure: {', '.join(r['startup_failure_checks'])}]"
            if r.get("deploy_authorization_checks"):
                extra += f" [deploy authorization: {', '.join(r['deploy_authorization_checks'])}]"
            if r.get("scanner_only"):
                extra += " [scanner-only rollup]"
            if r.get("merge_state"):
                extra += f" [merge: {r['merge_state']}]"
            if r.get("open_threads") or r.get("threads_partial"):
                coverage = ", partial" if r["threads_partial"] else ""
                extra += f" [open threads: {r['open_threads']}, {r['outdated_open_threads']} outdated{coverage}]"
            stale = " [stale]" if r["stale"] else ""
            noise = f" [noise: {'; '.join(r['noise'])}]" if r["noise"] else ""
            ci = {
                "approval_required": " [CI: maintainer approval required]",
                "approval_expired": " [CI: fork approval expired]",
                "startup_failure": " [CI: workflow startup failure]",
                "zero_job_failure": " [CI: failed run with 0 jobs]",
                "scanner_only": " [CI: scanner-only rollup, not green]",
                "deploy_authorization": " [CI: deploy authorization required]",
                "no_run": " [CI: no hosted run found]",
                "runs_found": " [CI: hosted runs found, no check rollup]",
                "unknown": " [CI: exact-head workflow status unavailable]",
            }.get(r["hosted_ci"]["state"], "")
            lines.append(f"  {r['repository']}#{r['number']} {r['title'][:70]}{extra}{ci}{stale}{noise}")
    if any(r["noise"] for r in report["pull_requests"]):
        lines += ["", "[noise] means repeated merges from the base branch or comments nobody has answered yet. "
                  "Don't add another until a maintainer replies, unless there is a conflict or new information."]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--author", required=True, help="GitHub login whose open PRs to sort")
    parser.add_argument("--owner", help="Limit results to a GitHub organization")
    parser.add_argument("--include-own", action="store_true", help="Also include PRs to repositories the author owns")
    parser.add_argument("--stale-days", type=int, default=30, help="Mark PRs with no update for this many days")
    parser.add_argument("--output", type=Path, help="Also save the report as a new private JSON file")
    parser.add_argument("--now", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not LOGIN.fullmatch(args.author):
        parser.error("Provide a valid GitHub login")
    if args.owner and not LOGIN.fullmatch(args.owner):
        parser.error("Provide a valid GitHub organization")
    if args.stale_days < 1:
        parser.error("--stale-days must be positive")
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    now = args.now or dt.datetime.now(dt.timezone.utc).isoformat()
    try:
        report = build_report(fetch_open_prs(args.author, args.include_own, args.owner), now, args.stale_days)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (TriageError, OSError) as exc:
        print(f"Triage failed: {exc}", file=sys.stderr)
        return 1
    text = render(report)
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))
    return 0


if __name__ == "__main__":
    sys.exit(main())
