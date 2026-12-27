#!/usr/bin/env python3
"""Reuse immutable test evidence only when head SHA, base SHA and environment fingerprint all match."""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-fA-F]{40,64}")
VOLATILE_FIELDS = {
    "review_status", "check_runs", "mergeable_state", "reviews", "mergeable",
    "review_comments", "review_threads", "commit_statuses", "workflow_runs",
    "issue_comments", "statuses", "etag", "ETag", "updated_at", "created_at",
    "started_at", "completed_at", "submitted_at", "pushed_at", "timestamp",
    "sampled_at", "started_at_utc", "finished_at", "generated_at",
}
SNAPSHOT_MARKERS = ("sampled_head_sha", "collection_complete", "ending_head_sha", "sections")


class CacheError(RuntimeError):
    pass


def cache_key(head_sha, base_sha, environment_fingerprint):
    if not isinstance(head_sha, str) or not SHA.fullmatch(head_sha):
        raise CacheError("head_sha must be a 40-64 character hex digest")
    if not isinstance(base_sha, str) or not SHA.fullmatch(base_sha):
        raise CacheError("base_sha must be a 40-64 character hex digest")
    if not isinstance(environment_fingerprint, str) or not environment_fingerprint.strip():
        raise CacheError("environment_fingerprint must be a non-empty string")
    material = f"{head_sha.lower()}\n{base_sha.lower()}\n{environment_fingerprint}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def cache_path(cache_dir, head_sha, base_sha, environment_fingerprint):
    return Path(cache_dir) / f"{cache_key(head_sha, base_sha, environment_fingerprint)}.json"


def _looks_like_snapshot(evidence):
    if not isinstance(evidence, dict):
        return False
    if all(key in evidence for key in ("schema_version", "pr", "sections")):
        return True
    return sum(1 for key in SNAPSHOT_MARKERS if key in evidence) >= 2 and "pr" in evidence


def _strip_volatile(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key in VOLATILE_FIELDS or str(key).lower() in {"etag", "updated_at", "created_at"}:
                continue
            cleaned[key] = _strip_volatile(item)
        return cleaned
    if isinstance(value, list):
        return [_strip_volatile(item) for item in value]
    return value


def _immutable_only(evidence):
    if not isinstance(evidence, dict):
        raise CacheError("Immutable evidence must be an object")
    if _looks_like_snapshot(evidence):
        raise CacheError("Raw PR snapshots are not test verification evidence")
    cleaned = _strip_volatile(evidence)
    if not isinstance(cleaned, dict):
        raise CacheError("Immutable evidence must be an object")
    return cleaned


def store(cache_dir, head_sha, base_sha, environment_fingerprint, evidence, complete=True, failed=False):
    cache_dir = Path(cache_dir)
    created = not cache_dir.exists()
    cache_dir.mkdir(parents=True, exist_ok=True)
    if created and os.name == "posix":
        os.chmod(cache_dir, 0o700)
    record = {
        "schema_version": 1,
        "head_sha": head_sha.lower(),
        "base_sha": base_sha.lower(),
        "environment_fingerprint": environment_fingerprint,
        "complete": bool(complete),
        "failed": bool(failed),
        "immutable_evidence": _immutable_only(evidence),
    }
    path = cache_path(cache_dir, head_sha, base_sha, environment_fingerprint)
    tmp = path.with_suffix(".tmp")
    payload = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
        out.write(payload)
    os.replace(tmp, path)
    if os.name == "posix":
        os.chmod(path, 0o600)
    return path


def _read_record(path):
    try:
        raw = path.read_text(encoding="utf-8")
        record = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, "corrupt"
    if not isinstance(record, dict):
        return None, "corrupt"
    return record, None


def lookup(cache_dir, head_sha, base_sha, environment_fingerprint):
    path = cache_path(cache_dir, head_sha, base_sha, environment_fingerprint)
    if not path.is_file():
        return {"status": "miss", "reason": "absent", "immutable_evidence": None}
    record, error = _read_record(path)
    if error:
        return {"status": "invalid", "reason": error, "immutable_evidence": None}
    if record.get("schema_version") != 1:
        return {"status": "invalid", "reason": "corrupt", "immutable_evidence": None}
    if (record.get("head_sha") or "").lower() != head_sha.lower():
        return {"status": "invalid", "reason": "head_mismatch", "immutable_evidence": None}
    if (record.get("base_sha") or "").lower() != base_sha.lower():
        return {"status": "invalid", "reason": "base_mismatch", "immutable_evidence": None}
    if record.get("environment_fingerprint") != environment_fingerprint:
        return {"status": "invalid", "reason": "environment_mismatch", "immutable_evidence": None}
    if record.get("complete") is not True:
        return {"status": "invalid", "reason": "incomplete", "immutable_evidence": None}
    if record.get("failed") is True:
        return {"status": "invalid", "reason": "failed", "immutable_evidence": None}
    evidence = record.get("immutable_evidence")
    if not isinstance(evidence, dict):
        return {"status": "invalid", "reason": "incomplete", "immutable_evidence": None}
    try:
        evidence = _immutable_only(evidence)
    except CacheError:
        return {"status": "invalid", "reason": "snapshot", "immutable_evidence": None}
    if not evidence:
        return {"status": "invalid", "reason": "incomplete", "immutable_evidence": None}
    return {"status": "hit", "reason": "exact_match", "immutable_evidence": evidence}


def refresh_volatile(live_signals):
    """Always take review, check and mergeable state from the live observation."""
    live = live_signals if isinstance(live_signals, dict) else {}
    return {
        "review_status": live.get("review_status"),
        "check_runs": live.get("check_runs"),
        "mergeable_state": live.get("mergeable_state"),
        "source": "live",
    }


def combine(cache_dir, head_sha, base_sha, environment_fingerprint, live_signals):
    cached = lookup(cache_dir, head_sha, base_sha, environment_fingerprint)
    return {
        "cache": cached,
        "immutable_evidence": cached["immutable_evidence"] if cached["status"] == "hit" else None,
        "volatile": refresh_volatile(live_signals),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lookup", "store", "combine"))
    parser.add_argument("--cache-dir", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--env", required=True, dest="environment")
    parser.add_argument("--evidence", type=Path, help="JSON immutable evidence for store")
    parser.add_argument("--live", type=Path, help="JSON live volatile signals for combine")
    parser.add_argument("--incomplete", action="store_true")
    parser.add_argument("--failed", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "store":
            if not args.evidence:
                parser.error("store requires --evidence PATH")
            evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
            path = store(args.cache_dir, args.head, args.base, args.environment, evidence,
                         complete=not args.incomplete, failed=args.failed)
            print(f"Stored immutable evidence: {path}")
            return 0
        if args.action == "lookup":
            result = lookup(args.cache_dir, args.head, args.base, args.environment)
        else:
            live = json.loads(args.live.read_text(encoding="utf-8")) if args.live else {}
            result = combine(args.cache_dir, args.head, args.base, args.environment, live)
    except (CacheError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Cache failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status", result.get("cache", {}).get("status")) == "hit" or args.action == "combine" else 2


if __name__ == "__main__":
    sys.exit(main())
