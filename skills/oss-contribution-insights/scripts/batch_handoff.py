#!/usr/bin/env python3
"""Validate a multi-agent batch handoff: one owner per repo, serial siblings, no auto-publish."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from helper_io import is_batch_wrapper, is_collector_snapshot

SHA = re.compile(r"[0-9a-fA-F]{40,64}")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+")
FORBIDDEN_TASKS = {
    "auto_publish", "publish", "npm_publish", "automatic_publish",
    "quota_task", "quota_driven", "synthetic_activity", "activity_quota",
    "fill_quota", "close_pr", "autonomous_close",
}
FORBIDDEN_FLAGS = ("auto_publish", "quota_driven", "synthetic_activity", "autonomous_close")


class HandoffError(RuntimeError):
    pass


def _sha(value):
    return value.lower() if isinstance(value, str) and SHA.fullmatch(value) else None


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _repo(value):
    text = _text(value)
    if not text or not REPO.fullmatch(text) or text.split("/")[1] in {".", ".."}:
        return None
    return text


def _task_name(claim):
    raw = claim.get("task") or claim.get("action") or claim.get("kind") or ""
    return str(raw).strip().lower().replace("-", "_").replace(" ", "_")


def _sampled_base(row):
    return (
        row.get("current_base_sha")
        or row.get("live_base_sha")
        or row.get("base_sha")
        or ((row.get("pr") or {}).get("base") or {}).get("sha")
    )


def _claim_from_row(row, agent_id, sampled=False):
    if not isinstance(row, dict):
        return row
    current = row.get("current_base_sha") or row.get("live_base_sha")
    if sampled and not current:
        current = _sampled_base(row)
    adapted = dict(row)
    adapted.update({
        "agent_id": row.get("agent_id") or row.get("owner") or row.get("agent") or agent_id,
        "repository": row.get("repository"),
        "pr_number": row.get("pr_number", row.get("number")),
        "head_sha": row.get("head_sha") or row.get("sampled_head_sha"),
        "base_sha": row.get("base_sha") or ((row.get("pr") or {}).get("base") or {}).get("sha"),
        "current_base_sha": current,
        "task": row.get("task") or row.get("action") or row.get("kind") or row.get("bucket") or "address_review",
    })
    return adapted


def _looks_like_triage_row(row):
    if not isinstance(row, dict):
        return False
    claim_markers = ("agent_id", "owner", "agent", "pr_number", "task", "action", "kind", "tasks") + FORBIDDEN_FLAGS
    if any(key in row for key in claim_markers):
        return False
    return "bucket" in row or ("state" in row and "number" in row)


def _claims(payload, agent_id=None):
    if isinstance(payload, list):
        if payload and _looks_like_triage_row(payload[0]):
            return [_claim_from_row(row, agent_id, sampled=True) for row in payload]
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("claims"), list):
        return payload["claims"]
    if isinstance(payload, dict) and isinstance(payload.get("agents"), list):
        return payload["agents"]
    if is_batch_wrapper(payload):
        snapshots = payload.get("snapshots") or []
        if not snapshots:
            raise HandoffError("Batch JSON has no snapshots[] to hand off")
        return [_claim_from_row(item, agent_id, sampled=True) for item in snapshots]
    if is_collector_snapshot(payload):
        return [_claim_from_row(payload, agent_id, sampled=True)]
    if isinstance(payload, dict) and isinstance(payload.get("pull_requests"), list):
        return [_claim_from_row(row, agent_id, sampled=True) for row in payload["pull_requests"]]
    raise HandoffError("Expected a claims list or an object with claims or agents")


def _forbidden(claim, plan):
    reasons = []
    task = _task_name(claim)
    if task in FORBIDDEN_TASKS:
        reasons.append(f"forbidden_task:{task}")
    for flag in FORBIDDEN_FLAGS:
        if claim.get(flag) is True or (isinstance(plan, dict) and plan.get(flag) is True):
            reasons.append(f"forbidden_flag:{flag}")
    tasks = claim.get("tasks")
    if isinstance(tasks, list):
        for item in tasks:
            name = str(item).strip().lower().replace("-", "_").replace(" ", "_")
            if name in FORBIDDEN_TASKS:
                reasons.append(f"forbidden_task:{name}")
    return reasons


def evaluate(payload, agent_id=None):
    plan = payload if isinstance(payload, dict) else {}
    claims = _claims(payload, agent_id=agent_id)
    blockers = []
    normalized = []
    if isinstance(plan, dict):
        for flag in FORBIDDEN_FLAGS:
            if plan.get(flag) is True:
                blockers.append(f"forbidden_flag:{flag}")
        plan_tasks = plan.get("tasks")
        if isinstance(plan_tasks, list):
            for item in plan_tasks:
                name = str(item).strip().lower().replace("-", "_").replace(" ", "_")
                if name in FORBIDDEN_TASKS:
                    blockers.append(f"forbidden_task:{name}")
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            blockers.append(f"invalid_claim:{index}")
            continue
        agent_id = _text(claim.get("agent_id") or claim.get("owner") or claim.get("agent"))
        repository = _repo(claim.get("repository"))
        number = claim.get("pr_number", claim.get("number"))
        head = _sha(claim.get("head_sha"))
        base = _sha(claim.get("base_sha"))
        current_base = _sha(claim.get("current_base_sha") or claim.get("live_base_sha"))
        missing = []
        if not agent_id:
            missing.append("missing_agent_id")
        if not repository:
            missing.append("missing_repository")
        if not isinstance(number, int) or isinstance(number, bool) or number < 1:
            missing.append("missing_pr_number")
            number = None
        if not head:
            missing.append("missing_head_sha")
        if not base:
            missing.append("missing_base_sha")
        if current_base is None:
            missing.append("missing_current_base_sha")
        forbidden = _forbidden(claim, plan)
        if missing:
            blockers.extend(f"{item}:{index}" for item in missing)
        blockers.extend(forbidden)
        if base and current_base and base != current_base:
            blockers.append(f"stale_base:{repository}#{number}")
        normalized.append({
            "index": index,
            "agent_id": agent_id,
            "repository": repository,
            "pr_number": number,
            "head_sha": head,
            "base_sha": base,
            "current_base_sha": current_base,
            "task": _task_name(claim) or None,
        })

    repo_owners = {}
    pr_owners = {}
    head_owners = {}
    for claim in normalized:
        repo = (claim["repository"] or "").casefold()
        agent = claim["agent_id"]
        if repo and agent:
            previous = repo_owners.get(repo)
            if previous and previous != agent:
                blockers.append(f"repo_collision:{claim['repository']}:{previous}:{agent}")
            repo_owners.setdefault(repo, agent)
        if repo and claim["pr_number"] is not None and agent:
            key = (repo, claim["pr_number"])
            previous = pr_owners.get(key)
            if previous and previous != agent:
                blockers.append(f"pr_collision:{claim['repository']}#{claim['pr_number']}")
            elif previous == agent:
                blockers.append(f"duplicate_claim:{claim['repository']}#{claim['pr_number']}")
            pr_owners[key] = agent
        if repo and claim["head_sha"] and agent:
            key = (repo, claim["head_sha"])
            previous = head_owners.get(key)
            if previous and previous != agent:
                blockers.append(f"head_collision:{claim['repository']}:{claim['head_sha']}")
            head_owners.setdefault(key, agent)

    serial_groups = {}
    for claim in normalized:
        if claim["repository"] and claim["pr_number"] is not None:
            serial_groups.setdefault(claim["repository"].casefold(), []).append(claim)
    ordered = []
    sibling_order = []
    for repo in sorted(serial_groups):
        siblings = sorted(serial_groups[repo], key=lambda item: (item["pr_number"], item["index"]))
        if len(siblings) > 1:
            sibling_order.append({
                "repository": siblings[0]["repository"],
                "order": [item["pr_number"] for item in siblings],
                "mode": "serial",
            })
        ordered.extend(siblings)

    unique = list(dict.fromkeys(blockers))
    accepted = not unique
    return {
        "schema_version": 1,
        "accepted": accepted,
        "advisory_only": True,
        "auto_publish": False,
        "blockers": unique,
        "locks": {repo: owner for repo, owner in sorted(repo_owners.items())},
        "sibling_order": sibling_order,
        "claims": ordered if accepted else normalized,
    }


def render(report):
    if report["accepted"]:
        lines = [f"Batch handoff: accepted ({len(report['claims'])} claims)"]
    else:
        lines = ["Batch handoff: rejected"]
        lines.extend(f"  - {item}" for item in report["blockers"])
    for group in report["sibling_order"]:
        order = ", ".join(f"#{number}" for number in group["order"])
        lines.append(f"  serial siblings in {group['repository']}: {order}")
    lines.append("Automatic publishing and quota-driven tasks are forbidden.")
    return "\n".join(lines)


def _print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "ascii"
        print(text.encode(encoding, errors="backslashreplace").decode(encoding))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="JSON batch handoff plan")
    parser.add_argument("--agent-id", help="Owner to assign when adapting triage rows or snapshots")
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
        report = evaluate(payload, agent_id=args.agent_id)
        if args.output:
            with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(report, out, ensure_ascii=False, indent=2)
                out.write("\n")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, HandoffError) as exc:
        print(f"Batch handoff failed: {exc}", file=sys.stderr)
        return 1
    _print(render(report))
    return 0 if report["accepted"] else 2


if __name__ == "__main__":
    sys.exit(main())
