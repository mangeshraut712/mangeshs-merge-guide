#!/usr/bin/env python3
"""Fail-closed exact-head merge readiness from a saved PR evidence snapshot."""
import argparse
import json
import re
import sys
from pathlib import Path

from helper_io import unwrap_snapshot

SHA = re.compile(r"[0-9a-fA-F]{40,64}")
BLOCKING_CHECK = {
    "neutral", "pending", "queued", "in_progress", "action_required",
    "cancelled", "timed_out", "startup_failure", "stale",
}
PASSING_CHECK = {"success"}
REQUIRED_SECTIONS = ("reviews", "check_runs", "commit_statuses", "review_comments", "commits")
OPINIONATED = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}


class ReadinessError(RuntimeError):
    pass


def _sha(value):
    return value.lower() if isinstance(value, str) and SHA.fullmatch(value) else None


def _head(snapshot):
    return _sha(snapshot.get("sampled_head_sha") or ((snapshot.get("pr") or {}).get("head") or {}).get("sha"))


def _latest_reviews(snapshot):
    latest = {}
    for review in (snapshot.get("sections") or {}).get("reviews") or []:
        if not isinstance(review, dict):
            continue
        if str(review.get("state") or "").upper() not in OPINIONATED:
            continue
        login = ((review.get("user") or {}).get("login")) or f"id:{review.get('id')}"
        previous = latest.get(login)
        stamp = review.get("submitted_at") or ""
        previous_stamp = (previous or {}).get("submitted_at") or ""
        newer = previous is None or stamp > previous_stamp or (
            stamp == previous_stamp and (review.get("id") or 0) > ((previous or {}).get("id") or 0)
        )
        if newer:
            latest[login] = review
    return list(latest.values())


def _latest_checks(snapshot, head):
    latest = {}
    for check in (snapshot.get("sections") or {}).get("check_runs") or []:
        if not isinstance(check, dict):
            continue
        check_head = _sha(check.get("head_sha"))
        if not check_head or (head and check_head != head):
            continue
        key = check.get("name") or check.get("id")
        previous = latest.get(key)
        if previous is None or (check.get("id") or 0) > (previous.get("id") or 0):
            latest[key] = check
    return latest


def _unverified_check_blockers(snapshot):
    blockers = []
    for check in (snapshot.get("sections") or {}).get("check_runs") or []:
        if not isinstance(check, dict):
            blockers.append("unverified_check_head:invalid")
            continue
        if not _sha(check.get("head_sha")):
            name = check.get("name") or check.get("id") or "unnamed"
            blockers.append(f"unverified_check_head:{name}")
    return blockers


def _latest_statuses(snapshot):
    latest = {}
    for status in (snapshot.get("sections") or {}).get("commit_statuses") or []:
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
    return latest


def _pagination_blockers(snapshot):
    blockers = []
    errors = snapshot.get("errors") or {}
    if errors:
        blockers.append("incomplete_snapshot")
    if snapshot.get("collection_complete") is False:
        blockers.append("incomplete_snapshot")
    if snapshot.get("head_changed_during_collection"):
        blockers.append("head_changed_during_collection")
    sections = snapshot.get("sections") or {}
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            blockers.append(f"missing_section:{name}")
    pagination = snapshot.get("pagination") or {}
    for name in ("reviews", "check_runs", "commit_statuses", "review_comments", "review_threads"):
        page = pagination.get(name) or {}
        if page.get("has_next_page") or page.get("truncated"):
            blockers.append(f"partial_pagination:{name}")
    for flag in ("reviews_partial", "checks_partial", "statuses_partial", "threads_partial", "review_comments_partial"):
        if snapshot.get(flag):
            blockers.append(f"partial_pagination:{flag}")
    return blockers


def _approval_blockers(snapshot, head):
    blockers = []
    reviews = _latest_reviews(snapshot)
    approvals = [review for review in reviews if str(review.get("state") or "").upper() == "APPROVED"]
    dismissed = [review for review in reviews if str(review.get("state") or "").upper() == "DISMISSED"]
    changes = [review for review in reviews if str(review.get("state") or "").upper() == "CHANGES_REQUESTED"]
    if changes:
        blockers.append("changes_requested")
    if dismissed and not approvals:
        blockers.append("approval_dismissed")
    if not approvals:
        blockers.append("missing_approval")
        return blockers
    current = False
    stale = False
    for review in approvals:
        commit = _sha(review.get("commit_id"))
        if commit == head:
            current = True
        else:
            stale = True
    if not current:
        blockers.append("stale_approval" if stale else "missing_approval")
    if dismissed and not current:
        blockers.append("approval_dismissed")
    return blockers


def _status_blockers(snapshot, required_checks):
    blockers = []
    statuses = _latest_statuses(snapshot)
    names = [name for name in required_checks if name in statuses] if required_checks else list(statuses)
    for name in names:
        state = str((statuses.get(name) or {}).get("state") or "").lower()
        if state in {"pending", ""}:
            blockers.append(f"pending_check:{name}")
        elif state in {"failure", "error"}:
            blockers.append(f"failing_check:{name}")
        elif state != "success":
            blockers.append(f"{state or 'missing'}_check:{name}")
    return blockers


def _check_blockers(snapshot, head, required_checks):
    blockers = []
    checks = _latest_checks(snapshot, head)
    statuses = _latest_statuses(snapshot)
    names = required_checks or list(checks)
    if not names and not statuses:
        blockers.append("missing_checks")
        return blockers
    for name in names:
        check = checks.get(name)
        if check is None:
            if name in statuses:
                continue
            blockers.append(f"missing_check:{name}")
            continue
        status = str(check.get("status") or "").lower()
        conclusion = str(check.get("conclusion") or "").lower()
        if status and status != "completed":
            blockers.append(f"pending_check:{name}")
            continue
        if not conclusion:
            blockers.append(f"missing_check_conclusion:{name}")
            continue
        if conclusion == "skipped":
            # Path-filtered or otherwise skipped checks are non-blocking unless required.
            if required_checks and name in required_checks:
                blockers.append(f"skipped_check:{name}")
            continue
        if conclusion in BLOCKING_CHECK:
            blockers.append(f"{conclusion}_check:{name}")
            continue
        if conclusion not in PASSING_CHECK:
            blockers.append(f"failing_check:{name}")
    blockers.extend(_status_blockers(snapshot, required_checks or []))
    return blockers


def _repo_archived(snapshot, pr):
    if snapshot.get("archived") or pr.get("archived"):
        return True
    repo = ((pr.get("base") or {}).get("repo") or {})
    if repo.get("archived"):
        return True
    ending = snapshot.get("ending_pr") or {}
    ending_repo = ((ending.get("base") or {}).get("repo") or {})
    return bool(ending.get("archived") or ending_repo.get("archived"))


def _lifecycle_blockers(snapshot):
    blockers = []
    pr = snapshot.get("pr") or {}
    if pr.get("draft"):
        blockers.append("draft")
    state = str(pr.get("state") or "").lower()
    if state and state != "open":
        blockers.append("not_open")
    if pr.get("merged"):
        blockers.append("already_merged")
    mergeable_state = str(pr.get("mergeable_state") or "").lower()
    if pr.get("mergeable") is False or mergeable_state in {"dirty", "conflicting"}:
        blockers.append("merge_conflict")
    if pr.get("mergeable") is None or mergeable_state in {"", "unknown"}:
        blockers.append("unknown_mergeable")
    ending = snapshot.get("ending_pr")
    if isinstance(ending, dict):
        if ending.get("draft"):
            blockers.append("ending_draft")
        ending_state = str(ending.get("state") or "").lower()
        if ending_state and ending_state != "open":
            blockers.append("ending_not_open")
        if ending.get("merged"):
            blockers.append("ending_merged")
    if _repo_archived(snapshot, pr):
        blockers.append("archived")
    return blockers


def _thread_blockers(snapshot):
    blockers = []
    threads = snapshot.get("review_threads")
    if threads is None:
        sections = snapshot.get("sections") or {}
        threads = sections.get("review_threads")
    if threads is None:
        blockers.append("missing_review_threads")
        return blockers
    if isinstance(threads, dict):
        if (threads.get("pageInfo") or {}).get("hasNextPage") or threads.get("truncated"):
            blockers.append("partial_pagination:review_threads")
        nodes = threads.get("nodes") or threads.get("threads") or []
    elif isinstance(threads, list):
        nodes = threads
    else:
        blockers.append("missing_review_threads")
        return blockers
    unresolved = [thread for thread in nodes if isinstance(thread, dict) and thread.get("isResolved") is False]
    if unresolved:
        blockers.append("unresolved_review_threads")
    unknown = [thread for thread in nodes if isinstance(thread, dict) and thread.get("isResolved") is None]
    if unknown:
        blockers.append("unknown_review_threads")
    return blockers


def evaluate(snapshot, required_checks=None):
    snapshot = unwrap_snapshot(snapshot, ReadinessError)
    if not isinstance(snapshot, dict):
        raise ReadinessError("Snapshot must be an object")
    head = _head(snapshot)
    blockers = []
    if head is None:
        blockers.append("missing_head_sha")
        head = ""
    blockers.extend(_pagination_blockers(snapshot))
    blockers.extend(_lifecycle_blockers(snapshot))
    blockers.extend(_approval_blockers(snapshot, head))
    blockers.extend(_unverified_check_blockers(snapshot))
    blockers.extend(_check_blockers(snapshot, head, required_checks or []))
    blockers.extend(_thread_blockers(snapshot))
    # Preserve order while dropping duplicates.
    unique = list(dict.fromkeys(blockers))
    ready = not unique
    return {
        "schema_version": 1,
        "ready": ready,
        "head_sha": head or None,
        "blockers": unique,
        "required_checks": list(required_checks or []),
    }


def render(result):
    if result["ready"]:
        return f"Exact-head readiness: ready on {result['head_sha']}"
    return "Exact-head readiness: not ready\n" + "\n".join(f"  - {item}" for item in result["blockers"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Snapshot saved by collect_pr_evidence.py")
    parser.add_argument("--require", action="append", default=[], help="Required check name; repeatable")
    args = parser.parse_args(argv)
    try:
        snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
        result = evaluate(snapshot, required_checks=args.require)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ReadinessError) as exc:
        print(f"Readiness failed: {exc}", file=sys.stderr)
        return 1
    print(render(result))
    return 0 if result["ready"] else 2


if __name__ == "__main__":
    sys.exit(main())
