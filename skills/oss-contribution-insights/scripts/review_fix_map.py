#!/usr/bin/env python3
"""Map review findings to a focused regression test and before/after verification receipt."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from helper_io import is_batch_wrapper, is_collector_snapshot, unwrap_snapshot

SHA = re.compile(r"[0-9a-fA-F]{40,64}")
AUTHOR_ACTIONS = {
    "code_fix", "fix", "test", "regression_test", "push", "reply",
    "address_review", "resolve_conflict",
}
MAINTAINER_ACTIONS = {
    "approval", "approve", "required_review", "branch_protection", "merge",
    "auto_merge", "rerun_maintainer_workflow", "maintainer_rerun",
    "fork_approval", "deploy_authorization", "awaiting_review",
    "awaiting_rereview",
}
FAILING = {"fail", "failed", "failure"}
PASSING = {"pass", "passed", "success"}


class MapError(RuntimeError):
    pass


def _sha(value):
    return value.lower() if isinstance(value, str) and SHA.fullmatch(value) else None


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _action_name(finding):
    raw = finding.get("action") or finding.get("kind") or finding.get("gate") or ""
    return str(raw).strip().lower().replace("-", "_").replace(" ", "_")


def classify_owner(finding):
    """Return author, maintainer, or unknown. Action decides ownership; claims cannot skip proof."""
    action = _action_name(finding)
    claimed = str(finding.get("owner") or "").strip().lower()
    if action in MAINTAINER_ACTIONS:
        return "maintainer"
    if action in AUTHOR_ACTIONS:
        return "author"
    if claimed in {"author", "maintainer"} and action:
        return "unknown"
    return "unknown"


def _receipt(block, expected):
    if not isinstance(block, dict):
        return None, "missing_verification"
    status = str(block.get("status") or block.get("result") or "").strip().lower()
    command = _text(block.get("command"))
    revision = _sha(block.get("head_sha") or block.get("revision") or block.get("sha"))
    if not command or not revision or status not in expected:
        return None, "incomplete_verification"
    return {
        "status": status,
        "command": command,
        "revision": revision,
        "evidence": _text(block.get("evidence") or block.get("log") or block.get("receipt")),
    }, None


def map_finding(finding):
    if not isinstance(finding, dict):
        raise MapError("Each finding must be an object")
    finding_id = _text(finding.get("finding_id") or finding.get("id"))
    target_file = _text(finding.get("target_file") or finding.get("file"))
    line = finding.get("target_line", finding.get("line"))
    reasons = []
    if not finding_id:
        reasons.append("missing_finding_id")
    if not target_file:
        reasons.append("missing_target_file")
    if not isinstance(line, int) or isinstance(line, bool) or line < 1:
        reasons.append("missing_target_line")
        line = None
    owner = classify_owner(finding)
    action = _action_name(finding)
    if owner == "unknown":
        reasons.append("unknown_owner_or_action")
    if finding.get("author_fixable") is True and owner == "maintainer":
        reasons.append("maintainer_gate_marked_author_fixable")
    regression = finding.get("regression_test")
    test_name = None
    if isinstance(regression, dict):
        test_name = _text(regression.get("name") or regression.get("id") or regression.get("command"))
    else:
        test_name = _text(regression)
    before, before_error = _receipt(finding.get("before") or finding.get("before_verification"), FAILING)
    after, after_error = _receipt(finding.get("after") or finding.get("after_verification"), PASSING)
    if owner == "author":
        if not test_name:
            reasons.append("missing_regression_test")
        if before_error:
            reasons.append(f"before_{before_error}")
        if after_error:
            reasons.append(f"after_{after_error}")
        if before and after and before["revision"] == after["revision"]:
            reasons.append("before_after_same_revision")
    author_fixable = owner == "author"
    identity_missing = any(
        item in {"missing_finding_id", "missing_target_file", "missing_target_line", "unknown_owner_or_action"}
        for item in reasons
    )
    if identity_missing:
        status = "incomplete"
        if owner == "maintainer":
            author_fixable = False
    elif owner == "maintainer":
        status = "maintainer_gate"
        author_fixable = False
    elif reasons:
        status = "unverified"
    else:
        status = "verified"
    complete = status in {"verified", "maintainer_gate"}
    return {
        "finding_id": finding_id,
        "target_file": target_file,
        "target_line": line,
        "action": action or None,
        "owner": owner,
        "author_fixable": author_fixable,
        "regression_test": test_name,
        "before_verification": before,
        "after_verification": after,
        "status": status,
        "complete": complete,
        "reasons": list(dict.fromkeys(reasons)),
    }


def findings_from_snapshot(snapshot):
    snapshot = unwrap_snapshot(snapshot, MapError)
    errors = snapshot.get("errors") or {}
    sections = snapshot.get("sections") or {}
    threads = snapshot.get("review_threads")
    if threads is None:
        threads = sections.get("review_threads")
    if threads is None:
        if "review_threads" in errors or "review_comments" in errors or "review_comments" not in sections:
            raise MapError("Snapshot review evidence is incomplete")
    elif "review_threads" in errors or "review_thread_comments" in errors:
        raise MapError("Snapshot review evidence is incomplete")
    if isinstance(threads, dict):
        threads = threads.get("nodes") or threads.get("threads") or []
    findings = []
    if isinstance(threads, list):
        for index, thread in enumerate(threads, start=1):
            if not isinstance(thread, dict) or thread.get("isResolved") is True:
                continue
            path = thread.get("path")
            line = thread.get("line")
            comments = thread.get("comments") if isinstance(thread.get("comments"), list) else []
            first = comments[0] if comments and isinstance(comments[0], dict) else {}
            findings.append({
                "finding_id": thread.get("id") or f"thread-{index}",
                "target_file": path,
                "target_line": line if isinstance(line, int) and not isinstance(line, bool) else None,
                "action": "address_review",
                "body": first.get("body"),
            })
        return findings
    comments = (snapshot.get("sections") or {}).get("review_comments") or []
    if isinstance(comments, list):
        for index, comment in enumerate(comments, start=1):
            if not isinstance(comment, dict):
                continue
            findings.append({
                "finding_id": f"comment-{comment.get('id') or index}",
                "target_file": comment.get("path"),
                "target_line": comment.get("line") or comment.get("original_line"),
                "action": "address_review",
                "body": comment.get("body"),
            })
    return findings


def map_findings(payload):
    if is_batch_wrapper(payload):
        payload = unwrap_snapshot(payload, MapError)
    if is_collector_snapshot(payload):
        findings = findings_from_snapshot(payload)
    elif isinstance(payload, list):
        findings = payload
    elif isinstance(payload, dict) and isinstance(payload.get("findings"), list):
        findings = payload["findings"]
    elif isinstance(payload, dict) and isinstance(payload.get("pull_requests"), list):
        raise MapError("Triage rows are not review findings; collect a snapshot or supply a findings list")
    else:
        raise MapError("Expected a findings list or an object with a findings list")
    rows = [map_finding(item) for item in findings]
    ids = [row["finding_id"] for row in rows if row["finding_id"]]
    if len(ids) != len(set(ids)):
        raise MapError("Duplicate finding_id values are not allowed")
    counts = {
        "verified": sum(row["status"] == "verified" for row in rows),
        "unverified": sum(row["status"] == "unverified" for row in rows),
        "maintainer_gate": sum(row["status"] == "maintainer_gate" for row in rows),
        "incomplete": sum(row["status"] == "incomplete" for row in rows),
        "author_fixable": sum(row["author_fixable"] for row in rows),
    }
    fail_closed = any(row["status"] in {"unverified", "incomplete"} for row in rows)
    return {
        "schema_version": 1,
        "counts": counts,
        "fail_closed": fail_closed,
        "findings": rows,
    }


def render(report):
    lines = [
        f"Review-to-fix map: {len(report['findings'])} findings",
        (
            f"verified {report['counts']['verified']}, "
            f"unverified {report['counts']['unverified']}, "
            f"maintainer gates {report['counts']['maintainer_gate']}, "
            f"incomplete {report['counts']['incomplete']}"
        ),
    ]
    for row in report["findings"]:
        location = f"{row['target_file']}:{row['target_line']}" if row["target_file"] else "unknown"
        lines.append(
            f"  {row['finding_id'] or '?'}: {row['status']} owner={row['owner']} "
            f"author_fixable={row['author_fixable']} {location}"
        )
        if row["reasons"]:
            lines.append(f"    reasons: {', '.join(row['reasons'])}")
    if report["fail_closed"]:
        lines.append("Missing before/after proof or incomplete findings fail closed.")
    return "\n".join(lines)


def _print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="JSON findings list or object with findings")
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
        report = map_findings(payload)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, MapError) as exc:
        print(f"Review-to-fix map failed: {exc}", file=sys.stderr)
        return 1
    _print(render(report))
    return 2 if report["fail_closed"] else 0


if __name__ == "__main__":
    sys.exit(main())
