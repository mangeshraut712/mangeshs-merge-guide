#!/usr/bin/env python3
"""Classify open PRs into one inbox view: actionable review, CI failures, maintainer gates, archived, or unknown."""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

from open_pr_triage import (
    LOGIN,
    TriageError,
    build_report,
    fetch_open_prs,
)

INBOX_BUCKETS = {
    "actionable_review": "Actionable review feedback: you need to act",
    "ci_failures": "CI failures: check whether the failure is yours",
    "maintainer_gates": "Maintainer-only gates: wait for the eligible owner",
    "archived": "Archived or read-only repositories",
    "unknown": "Unknown or incomplete: do not treat as ready or clean",
}
SHA = re.compile(r"[0-9a-fA-F]{40,64}")
AUTHOR_BUCKETS = {"resolve_conflict", "address_review"}
MAINTAINER_BUCKETS = {
    "inspect_gates", "approved", "awaiting_rereview", "awaiting_review", "draft",
}


class InboxError(RuntimeError):
    pass


def _valid_sha(value):
    return isinstance(value, str) and bool(SHA.fullmatch(value))


def unknown_reasons(row):
    """Return why a triage row cannot be treated as ready, clean, or fully classified."""
    reasons = []
    if row.get("incomplete") or row.get("collection_complete") is False:
        reasons.append("incomplete_evidence")
    if row.get("errors"):
        reasons.append("collection_errors")
    if not _valid_sha(row.get("head_sha")):
        reasons.append("missing_head_sha")
    if row.get("threads_partial"):
        reasons.append("partial_review_threads")
    if row.get("open_threads") is None:
        reasons.append("unknown_review_threads")
    hosted = row.get("hosted_ci") or {}
    if hosted.get("state") == "unknown":
        reasons.append("unknown_hosted_ci")
    merge_state = row.get("merge_state")
    if merge_state in {None, "", "UNKNOWN"}:
        reasons.append("unknown_merge_state")
    if row.get("mergeable") in {None, "", "UNKNOWN"} and "mergeable" in row:
        reasons.append("unknown_mergeable")
    if row.get("draft") or row.get("bucket") == "draft":
        reasons.append("draft")
    if row.get("checks_partial") or row.get("reviews_partial"):
        reasons.append("partial_pagination")
    return reasons


def inbox_bucket(row):
    """Map one triage row to a single inbox bucket. Unknown always wins over ready/clean."""
    if row.get("archived") or row.get("bucket") == "archived":
        return "archived", ["archived_repository"]
    reasons = unknown_reasons(row)
    if reasons:
        return "unknown", reasons
    bucket = row.get("bucket")
    if bucket in AUTHOR_BUCKETS:
        return "actionable_review", [bucket]
    if bucket == "checks_failing" or row.get("failing_checks"):
        return "ci_failures", ["failing_checks"]
    if bucket == "inspect_gates" and (row.get("open_threads") or 0) > 0:
        return "actionable_review", ["unresolved_review_threads"]
    if bucket in MAINTAINER_BUCKETS:
        return "maintainer_gates", [bucket]
    return "unknown", ["unclassified_state"]


def classify_rows(rows):
    classified = []
    for row in rows:
        bucket, reasons = inbox_bucket(row)
        classified.append({
            "repository": row.get("repository"),
            "number": row.get("number"),
            "title": row.get("title", ""),
            "url": row.get("url", ""),
            "head_sha": row.get("head_sha"),
            "triage_bucket": row.get("bucket"),
            "inbox_bucket": bucket,
            "reasons": reasons,
            # The inbox names the next owner. It never certifies merge readiness.
            "ready": False,
            "clean": False,
            "archived": bucket == "archived",
        })
    counts = {key: sum(item["inbox_bucket"] == key for item in classified) for key in INBOX_BUCKETS}
    return {
        "schema_version": 1,
        "counts": counts,
        "pull_requests": classified,
    }


def classify_report(report):
    if not isinstance(report, dict) or not isinstance(report.get("pull_requests"), list):
        raise InboxError("Expected an open_pr_triage report with a pull_requests list")
    classified = classify_rows(report["pull_requests"])
    if report.get("search_count_drift"):
        classified["search_count_drift"] = True
        for row in classified["pull_requests"]:
            if "search_count_drift" not in row["reasons"]:
                row["reasons"] = list(row["reasons"]) + ["search_count_drift"]
            row["inbox_bucket"] = "unknown"
            row["ready"] = False
            row["clean"] = False
        classified["counts"] = {
            key: sum(item["inbox_bucket"] == key for item in classified["pull_requests"])
            for key in INBOX_BUCKETS
        }
    return classified


def render(report):
    lines = [f"PR inbox: {len(report['pull_requests'])} pull requests"]
    for key, label in INBOX_BUCKETS.items():
        rows = [row for row in report["pull_requests"] if row["inbox_bucket"] == key]
        if not rows:
            continue
        lines += ["", f"{label} ({len(rows)})"]
        for row in rows:
            reasons = f" [{', '.join(row['reasons'])}]" if row["reasons"] else ""
            title = (row.get("title") or "")[:70]
            lines.append(f"  {row['repository']}#{row['number']} {title}{reasons}")
    if report["counts"]["unknown"]:
        lines += ["", "Unknown or incomplete rows are not ready and not clean. Refresh the missing evidence before acting."]
    if report.get("search_count_drift"):
        lines += ["", "Search count changed during triage pagination. This inbox is not a complete inventory."]
    return "\n".join(lines)


def _load_report(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InboxError(f"Cannot read triage report ({type(exc).__name__})") from exc
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-triage", type=Path, help="Existing open_pr_triage JSON report")
    parser.add_argument("--author", help="GitHub login; runs open_pr_triage first")
    parser.add_argument("--owner", help="Limit live triage to a GitHub organization")
    parser.add_argument("--include-own", action="store_true")
    parser.add_argument("--stale-days", type=int, default=30)
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    parser.add_argument("--now", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if bool(args.from_triage) == bool(args.author):
        parser.error("Provide either --from-triage PATH or --author LOGIN")
    if args.author and not LOGIN.fullmatch(args.author):
        parser.error("Provide a valid GitHub login")
    if args.owner and not LOGIN.fullmatch(args.owner):
        parser.error("Provide a valid GitHub organization")
    if args.stale_days < 1:
        parser.error("--stale-days must be positive")
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        if args.from_triage:
            source = _load_report(args.from_triage)
        else:
            now = args.now or dt.datetime.now(dt.timezone.utc).isoformat()
            source = build_report(fetch_open_prs(args.author, args.include_own, args.owner), now, args.stale_days)
        report = classify_report(source)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (InboxError, TriageError, OSError) as exc:
        print(f"Inbox failed: {exc}", file=sys.stderr)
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
