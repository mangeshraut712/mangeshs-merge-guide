#!/usr/bin/env python3
"""Advisory-only detector for superseded or declined-scope PRs. Never closes a pull request."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from helper_io import is_batch_wrapper, is_collector_snapshot

SHA = re.compile(r"[0-9a-fA-F]{40,64}")
GREEN = {"green", "success", "passing", "passed"}
WAITING = {
    "awaiting_review", "awaiting_rereview", "approved", "maintainer_review",
    "first_review", "review",
}


class DetectorError(RuntimeError):
    pass


def _sha(value):
    return value.lower() if isinstance(value, str) and SHA.fullmatch(value) else None


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _repo(value):
    text = _text(value)
    if not text or text.count("/") != 1 or not all(text.split("/")):
        return None
    return text


def _files(row):
    files = row.get("files") or row.get("changed_files")
    if files is None:
        return None
    if not isinstance(files, list) or any(not isinstance(item, str) or not item.strip() for item in files):
        return None
    return [item.strip() for item in files]


def incomplete_reasons(row):
    reasons = []
    if not isinstance(row, dict):
        return ["invalid_record"]
    if not _repo(row.get("repository")):
        reasons.append("missing_repository")
    number = row.get("number")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        reasons.append("missing_number")
    if not _text(row.get("state")):
        reasons.append("missing_state")
    if not _sha(row.get("head_sha")):
        reasons.append("missing_head_sha")
    if row.get("incomplete") or row.get("collection_complete") is False:
        reasons.append("incomplete_metadata")
    if row.get("errors"):
        reasons.append("collection_errors")
    return reasons


def _ci_green(row):
    hosted = row.get("hosted_ci") if isinstance(row.get("hosted_ci"), dict) else {}
    state = str(row.get("ci_status") or hosted.get("state") or "").strip().lower()
    return state in GREEN


def _waiting_on_maintainer(row):
    bucket = str(row.get("bucket") or row.get("waiting_on") or row.get("review_state") or "").strip().lower()
    return bucket in WAITING


def _declined_evidence(row):
    evidence = row.get("declined_scope_evidence") or row.get("decline_evidence")
    if row.get("maintainer_declined") is True or str(row.get("disposition") or "") == "declined_scope":
        if isinstance(evidence, dict):
            source = _text(evidence.get("url") or evidence.get("comment_id") or evidence.get("source"))
            actor = _text(evidence.get("actor") or evidence.get("maintainer"))
            if source and actor:
                return {"source": source, "actor": actor}
        if _text(evidence):
            actor = _text(row.get("declined_by"))
            if actor:
                return {"source": evidence.strip(), "actor": actor}
        return None
    return False


def _overlap(left, right):
    issue_left = left.get("linked_issue") or left.get("issue")
    issue_right = right.get("linked_issue") or right.get("issue")
    if issue_left is not None and issue_left == issue_right:
        return "shared_issue"
    files_left, files_right = _files(left), _files(right)
    if files_left and files_right and set(files_left) & set(files_right):
        return "overlapping_files"
    return None


def _index(rows):
    indexed = {}
    duplicates = set()
    for row in rows:
        repo = _repo(row.get("repository"))
        number = row.get("number")
        if repo and isinstance(number, int) and not isinstance(number, bool):
            key = (repo.casefold(), number)
            if key in indexed:
                duplicates.add(key)
            indexed[key] = row
    return indexed, duplicates


def classify_row(row, indexed, duplicates=None):
    duplicates = duplicates or set()
    reasons = incomplete_reasons(row)
    repo = _repo(row.get("repository")) if isinstance(row, dict) else None
    number = row.get("number") if isinstance(row, dict) else None
    if repo and isinstance(number, int) and not isinstance(number, bool) and (repo.casefold(), number) in duplicates:
        reasons.append("duplicate_identity")
    identity = {
        "repository": row.get("repository") if isinstance(row, dict) else None,
        "number": row.get("number") if isinstance(row, dict) else None,
        "title": (row.get("title") or "") if isinstance(row, dict) else "",
        "head_sha": row.get("head_sha") if isinstance(row, dict) else None,
    }
    base = {
        **identity,
        "advisory_only": True,
        "close_action": False,
        "autonomous_close": False,
    }
    if reasons:
        return {
            **base,
            "suggestion": "insufficient_metadata",
            "preserve": True,
            "reason": "Incomplete metadata cannot support a supersession or decline suggestion.",
            "provenance": {"kind": "incomplete_metadata", "missing": reasons},
        }
    declined = _declined_evidence(row)
    if declined is None:
        return {
            **base,
            "suggestion": "insufficient_metadata",
            "preserve": True,
            "reason": "A declined-scope claim lacks maintainer provenance.",
            "provenance": {"kind": "incomplete_decline_evidence"},
        }
    if declined:
        return {
            **base,
            "suggestion": "consider_declined_scope",
            "preserve": True,
            "reason": "A maintainer declined this scope; consider whether to keep the PR open.",
            "provenance": {"kind": "maintainer_decline", **declined},
        }
    replacement = row.get("superseded_by")
    if replacement is not None:
        if not isinstance(replacement, int) or isinstance(replacement, bool) or replacement < 1:
            return {
                **base,
                "suggestion": "insufficient_metadata",
                "preserve": True,
                "reason": "superseded_by is present but not a valid pull request number.",
                "provenance": {"kind": "incomplete_supersession"},
            }
        replacement_key = (_repo(row["repository"]).casefold(), replacement)
        other = indexed.get(replacement_key)
        if replacement_key in duplicates or other is None or incomplete_reasons(other):
            return {
                **base,
                "suggestion": "insufficient_metadata",
                "preserve": True,
                "reason": "The claimed replacement PR is missing or incomplete.",
                "provenance": {"kind": "incomplete_supersession", "superseded_by": replacement},
            }
        overlap = _overlap(row, other)
        other_state = str(other.get("state") or "").lower()
        verified = bool(overlap) and (
            other_state == "merged" or other.get("merged") is True or other.get("replacement_verified") is True
        )
        if not verified:
            return {
                **base,
                "suggestion": "insufficient_metadata",
                "preserve": True,
                "reason": "Supersession is not verified by overlapping work and a landed or confirmed replacement.",
                "provenance": {
                    "kind": "unverified_supersession",
                    "superseded_by": replacement,
                    "overlap": overlap,
                },
            }
        return {
            **base,
            "suggestion": "consider_superseded",
            "preserve": True,
            "reason": f"PR #{replacement} covers the same verified work.",
            "provenance": {
                "kind": "verified_supersession",
                "superseded_by": replacement,
                "overlap": overlap,
                "replacement_head_sha": other.get("head_sha"),
                "replacement_state": other_state,
            },
        }
    if _waiting_on_maintainer(row) and _ci_green(row) and str(row.get("state") or "").lower() == "open":
        return {
            **base,
            "suggestion": "preserve_waiting",
            "preserve": True,
            "reason": "The PR is waiting on maintainer review with green CI and must be preserved.",
            "provenance": {
                "kind": "viable_waiting",
                "waiting_on": row.get("bucket") or row.get("waiting_on") or row.get("review_state"),
                "ci_status": row.get("ci_status") or (row.get("hosted_ci") or {}).get("state"),
            },
        }
    return {
        **base,
        "suggestion": "keep",
        "preserve": True,
        "reason": "No verified supersession or declined-scope evidence.",
        "provenance": {"kind": "no_advisory_match"},
    }


def _row_from_snapshot(snapshot):
    pr = snapshot.get("pr") if isinstance(snapshot.get("pr"), dict) else {}
    files = []
    for item in (snapshot.get("sections") or {}).get("files") or pr.get("files") or []:
        if isinstance(item, str) and item.strip():
            files.append(item.strip())
        elif isinstance(item, dict) and isinstance(item.get("filename") or item.get("path"), str):
            files.append((item.get("filename") or item.get("path")).strip())
    return {
        "repository": snapshot.get("repository"),
        "number": snapshot.get("number"),
        "title": pr.get("title") or snapshot.get("title") or "",
        "state": pr.get("state") or snapshot.get("state"),
        "head_sha": snapshot.get("sampled_head_sha") or ((pr.get("head") or {}).get("sha")),
        "files": files or None,
        "linked_issue": snapshot.get("linked_issue"),
        "collection_complete": snapshot.get("collection_complete"),
        "errors": snapshot.get("errors"),
        "merged": pr.get("merged"),
    }


def detect(payload):
    if is_batch_wrapper(payload):
        snapshots = payload.get("snapshots") or []
        if not snapshots or any(not isinstance(item, dict) for item in snapshots):
            raise DetectorError("Batch JSON has no usable snapshots[] to classify")
        rows = [_row_from_snapshot(item) for item in snapshots]
    elif is_collector_snapshot(payload):
        rows = [_row_from_snapshot(payload)]
    elif isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("pull_requests"), list):
        rows = payload["pull_requests"]
    else:
        raise DetectorError("Expected a pull_requests list or an object with pull_requests")
    if any(not isinstance(row, dict) for row in rows):
        raise DetectorError("Each pull request record must be an object")
    indexed, duplicates = _index(rows)
    classified = [classify_row(row, indexed, duplicates) for row in rows]
    if any(item["close_action"] or item["autonomous_close"] for item in classified):
        raise DetectorError("Advisory detector must never emit a close action")
    counts = {}
    for item in classified:
        counts[item["suggestion"]] = counts.get(item["suggestion"], 0) + 1
    return {
        "schema_version": 1,
        "advisory_only": True,
        "close_actions": [],
        "counts": counts,
        "pull_requests": classified,
    }


def render(report):
    lines = [
        f"Duplicate/low-value PR detector (advisory only): {len(report['pull_requests'])} pull requests",
        "No autonomous close actions are emitted.",
    ]
    for row in report["pull_requests"]:
        lines.append(
            f"  {row['repository']}#{row['number']}: {row['suggestion']} — {row['reason']}"
        )
    return "\n".join(lines)


def _print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="JSON pull request inventory")
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
        report = detect(payload)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, DetectorError) as exc:
        print(f"Duplicate PR detection failed: {exc}", file=sys.stderr)
        return 1
    _print(render(report))
    incomplete = report["counts"].get("insufficient_metadata", 0)
    return 2 if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
