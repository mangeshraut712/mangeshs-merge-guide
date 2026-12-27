#!/usr/bin/env python3
"""Deduplicate contribution credits by stable IDs and separate default-branch landings from pending work."""
import argparse
import json
import os
import sys
from pathlib import Path

from helper_io import is_batch_wrapper, is_collector_snapshot
from ledger import LedgerError, validate

DEFAULT_BRANCHES = {"main", "master"}
KINDS = {"pr", "commit", "review", "issue"}


class ReportError(RuntimeError):
    pass


def _text(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _kind(value):
    text = str(value or "").strip().lower()
    aliases = {
        "pull_request": "pr",
        "pull-request": "pr",
        "pr": "pr",
        "commit": "commit",
        "review": "review",
        "issue": "issue",
    }
    return aliases.get(text)


def _stable_id(row):
    raw_kind = row.get("kind") if row.get("kind") not in {None, ""} else row.get("type")
    if raw_kind in {None, ""}:
        return None
    kind = _kind(raw_kind)
    identity = _text(
        row.get("id")
        or row.get("stable_id")
        or row.get("pull_request_node_id")
        or row.get("commit_sha")
        or row.get("review_id")
        or row.get("issue_id")
    )
    if not kind or kind not in KINDS or not identity:
        return None
    return f"{kind}:{identity}"


def _lifecycle_state(row):
    return (
        row.get("state")
        or row.get("github_lifecycle")
        or row.get("disposition")
        or row.get("lifecycle")
    )


def _from_ledger(data):
    validate(data)
    contributions = []
    for row in data["records"]:
        lifecycle = row.get("github_lifecycle")
        contributions.append({
            "kind": "pr",
            "id": row["pull_request_node_id"],
            "repository": row.get("repository"),
            "number": row.get("number"),
            "state": lifecycle,
            "disposition": row.get("disposition"),
            "github_lifecycle": lifecycle,
            "landed_branch": row.get("landed_branch") or row.get("base_ref"),
            "default_branch": row.get("default_branch"),
            "merged": lifecycle == "github_merged" or row.get("disposition") == "github_merged",
        })
    metadata = dict(data.get("metadata") or {})
    metadata.setdefault("source", "ledger")
    return {"metadata": metadata, "contributions": contributions}


def _from_snapshot(snapshot):
    pr = snapshot.get("pr") if isinstance(snapshot.get("pr"), dict) else {}
    identity = (
        pr.get("node_id")
        or snapshot.get("pull_request_node_id")
        or f"{snapshot.get('repository')}#{snapshot.get('number')}"
    )
    state = pr.get("state") or snapshot.get("state")
    merged = pr.get("merged") is True or str(state or "").lower() == "merged"
    base = ((pr.get("base") or {}).get("ref")) or snapshot.get("base")
    return {
        "kind": "pr",
        "id": identity,
        "repository": snapshot.get("repository"),
        "number": snapshot.get("number"),
        "state": "github_merged" if merged else state,
        "merged": merged,
        "landed_branch": base if merged else None,
        "base_ref": base,
    }


def _from_triage_row(row):
    identity = row.get("pull_request_node_id") or f"{row.get('repository')}#{row.get('number')}"
    state = row.get("state") or "open"
    return {
        "kind": "pr",
        "id": identity,
        "repository": row.get("repository"),
        "number": row.get("number"),
        "state": state,
        "merged": str(state).lower() in {"merged", "github_merged"},
        "landed_branch": row.get("landed_branch") or row.get("base"),
        "base_ref": row.get("base"),
    }


def _normalize_payload(payload):
    if is_batch_wrapper(payload):
        snapshots = payload.get("snapshots") or []
        if not snapshots or any(not isinstance(item, dict) for item in snapshots):
            raise ReportError("Batch JSON has no usable snapshots[] to report")
        return {
            "metadata": {"source": "collect_pr_batch", "coverage": "partial", "complete": False},
            "contributions": [_from_snapshot(item) for item in snapshots],
        }
    if is_collector_snapshot(payload):
        return {
            "metadata": {"source": "collect_pr_evidence", "coverage": "partial", "complete": False},
            "contributions": [_from_snapshot(payload)],
        }
    if isinstance(payload, dict) and isinstance(payload.get("records"), list) and isinstance(payload.get("metadata"), dict):
        try:
            return _from_ledger(payload)
        except LedgerError as exc:
            raise ReportError(str(exc)) from exc
    if isinstance(payload, dict) and isinstance(payload.get("contributions"), list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("pull_requests"), list):
        rows = payload["pull_requests"]
        if any(not isinstance(row, dict) for row in rows):
            raise ReportError("Each triage row must be an object")
        metadata = {"source": "open_pr_triage", "coverage": "partial", "complete": False}
        if payload.get("search_count_drift"):
            metadata["incomplete"] = True
        return {"metadata": metadata, "contributions": [_from_triage_row(row) for row in rows]}
    if isinstance(payload, list):
        return {"metadata": {}, "contributions": payload}
    raise ReportError("Expected a contribution list, a contributions object, a ledger, a snapshot, or triage rows")


def _landed_on_default(row):
    branch = _text(row.get("landed_branch") or row.get("base_ref") or row.get("destination_branch"))
    default_branch = _text(row.get("default_branch"))
    merged = row.get("merged") is True or str(row.get("state") or "").lower() in {
        "merged", "github_merged", "landed",
    }
    if not merged:
        return False, None
    if not branch:
        return False, "missing_landed_branch"
    branch_key = branch.casefold()
    if branch_key in DEFAULT_BRANCHES:
        return True, None
    if default_branch and branch_key == default_branch.casefold() and default_branch.casefold() in DEFAULT_BRANCHES:
        return True, None
    return False, None


def report(payload):
    data = _normalize_payload(payload)
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    rows = data.get("contributions")
    if not isinstance(rows, list):
        raise ReportError("contributions must be a list")
    limitations = []
    if metadata.get("complete") is False or metadata.get("incomplete") is True:
        limitations.append("incomplete_dataset")
    if metadata.get("collection_complete") is False:
        limitations.append("incomplete_collection")
    coverage = metadata.get("coverage")
    coverage_key = coverage.strip().lower() if isinstance(coverage, str) else ""
    if coverage_key != "complete":
        limitations.append("coverage_not_complete" if coverage_key else "coverage_undeclared")
    if metadata.get("errors"):
        limitations.append("collection_errors")

    unique = {}
    duplicates = []
    skipped = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            skipped.append({"index": index, "reason": "invalid_record"})
            limitations.append("invalid_record")
            continue
        identity = _stable_id(row)
        if identity is None:
            skipped.append({"index": index, "reason": "missing_stable_id"})
            limitations.append("missing_stable_id")
            continue
        if identity in unique:
            duplicates.append(identity)
            continue
        unique[identity] = row

    landings = []
    pending = []
    other = []
    for identity, row in unique.items():
        kind = identity.split(":", 1)[0]
        landed, land_limit = (False, None)
        if not row.get("state"):
            row = dict(row)
            row["state"] = _lifecycle_state(row)
        if kind in {"pr", "commit"}:
            landed, land_limit = _landed_on_default(row)
            if land_limit:
                limitations.append(land_limit)
        item = {
            "stable_id": identity,
            "kind": kind,
            "id": identity.split(":", 1)[1],
            "repository": row.get("repository"),
            "number": row.get("number"),
            "state": row.get("state"),
            "landed_branch": row.get("landed_branch") or row.get("base_ref") or row.get("destination_branch"),
        }
        if landed:
            landings.append(item)
        elif kind in {"pr", "commit"} and str(row.get("state") or "").lower() in {"open", "pending", "draft"}:
            pending.append(item)
        elif kind in {"pr", "commit"} and (
            row.get("merged") is True
            or str(row.get("state") or "").lower() in {"merged", "github_merged", "landed"}
        ):
            other.append(item)
        elif kind in {"pr", "commit"} and str(row.get("state") or "").lower() in {
            "closed_without_github_merge", "closed",
        }:
            other.append(item)
        else:
            other.append(item)

    unique_limits = list(dict.fromkeys(limitations))
    complete = not unique_limits
    return {
        "schema_version": 1,
        "complete": complete,
        "limitations": unique_limits,
        "counts": {
            "input_records": len(rows),
            "unique_credits": len(unique),
            "duplicates_dropped": len(duplicates),
            "default_branch_landings": len(landings),
            "pending_work": len(pending),
            "other_credits": len(other),
            "skipped": len(skipped),
        },
        "duplicate_ids": duplicates,
        "default_branch_landings": landings,
        "pending_work": pending,
        "other_credits": other,
        "skipped": skipped,
        "caution": (
            "Credits are deduplicated by stable IDs. Default-branch landings are only main/master. "
            "Incomplete coverage is reported as a limitation and is never inflated."
        ),
    }


def render(result):
    lines = [
        f"Contribution evidence report: {result['counts']['unique_credits']} unique credits",
        (
            f"default-branch landings {result['counts']['default_branch_landings']}, "
            f"pending {result['counts']['pending_work']}, "
            f"duplicates dropped {result['counts']['duplicates_dropped']}"
        ),
    ]
    if result["limitations"]:
        lines.append("Limitations: " + ", ".join(result["limitations"]))
        lines.append("Partial or incomplete datasets are not treated as a complete inventory.")
    return "\n".join(lines)


def _print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="JSON contribution dataset or ledger")
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
        result = report(payload)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(result, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ReportError) as exc:
        print(f"Contribution report failed: {exc}", file=sys.stderr)
        return 1
    _print(render(result))
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
