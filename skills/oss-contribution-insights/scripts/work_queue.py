"""Read-only prioritization of an open_pr_triage report. Never authorizes publication."""
import argparse
import json
from pathlib import Path

ACTIONS = {
    "address_review": (0, "inspect requested changes"),
    "resolve_conflict": (1, "reproduce integration conflict"),
    "checks_failing": (2, "separate regression from baseline or infrastructure"),
    "draft": (3, "check remaining draft work"),
    "inspect_gates": (4, "identify next owner"),
    "approved": (5, "verify approval and checks"),
    "awaiting_review": (6, "watch"),
    "awaiting_rereview": (6, "watch"),
}


def paused(owner, prefixes):
    if not isinstance(prefixes, (list, tuple)) or not all(
            isinstance(p, str) and p.strip() for p in prefixes):
        raise ValueError("Expected a list of paused owner prefixes")
    return owner.casefold().startswith(tuple(p.strip().casefold() for p in prefixes))


def plan(report, scope, lane):
    author = scope["author"].casefold()
    targets = {k.casefold(): v for k, v in scope.get("targets", {}).items()}
    if lane not in ("owned", "target") or not author or author in targets:
        raise ValueError("Separate the author from target organizations")
    if any(v is not None and (type(v) is not int or v < 0) for v in targets.values()):
        raise ValueError("Merge counts must be nonnegative integers or null")
    rows = report["pull_requests"]
    excluded = {x.casefold() for x in scope.get("reserved", [])}
    excluded.update(x["repository"].casefold() for x in rows if x["bucket"] == "archived")

    def included(repo):
        owner, sep, name = repo.partition("/")
        if not sep or not name or "/" in name or repo in excluded:
            return False
        if paused(owner, scope.get("paused_owner_prefixes", [])):
            return False
        return owner == author if lane == "owned" else owner in targets

    def history(repo):
        count = targets.get(repo.split("/")[0])
        if lane == "owned":
            return "owned"
        return "unknown" if count is None else "first merge" if count == 0 else "prior merge"

    known = {x.casefold() for x in scope.get("worked", []) if included(x.casefold())}
    tasks, seen = [], {}
    for row in rows:
        repo = row["repository"].casefold()
        if not included(repo):
            continue
        key = (repo, row["number"])
        if key in seen:
            if row != seen[key]:
                raise ValueError(f"Refresh inconsistent snapshots for {key}")
            continue
        seen[key] = row
        known.add(repo)
        priority, action = ACTIONS.get(row["bucket"], (4, "verify missing evidence"))
        if not row.get("head_sha"):
            priority, action = 4, "refresh missing head"
        elif row.get("threads_partial") and priority >= 4:
            priority, action = 4, "page missing threads"
        elif row.get("checks_partial") and priority >= 4:
            priority, action = 4, "page missing checks"
        elif row.get("open_threads") is None and priority >= 4:
            priority, action = 4, "verify missing review evidence"
        elif row.get("open_threads") and priority >= 4:
            priority, action = 4, "inspect unresolved feedback"
        tasks.append(dict(critical=row.get("critical", False), repository=repo, number=row["number"], head=row.get("head_sha"),
                          base=row.get("base_sha"),
                          history=history(repo), priority=priority, action=action,
                          stale=row.get("stale", False), bucket=row["bucket"]))
    tasks.sort(key=lambda t: (t["priority"], t["history"] != "first merge",
                              t["repository"], t["number"]))
    isolated, eligible = [], []
    for task in tasks:
        row = seen[task["repository"], task["number"]]
        if row["bucket"] in ("checks_failing", "resolve_conflict") or row.get("failed"):
            isolated.append(task)
        else:
            eligible.append(task)

    active = {repo.casefold() for repo in scope.get("active", [])}
    critical = next((task for task in eligible
                     if task["critical"]), None)
    batch = []
    busy = scope.get("active_critical") or any(
        row.get("critical") and row["repository"].casefold() in active for row in rows)
    if not busy:
        if critical is not None:
            if not active:
                batch.append(critical)
        else:
            for task in eligible:
                if len(active) >= 3:
                    break
                repo = task["repository"]
                if repo not in active:
                    active.add(repo)
                    batch.append(task)
    return dict(lane=lane, snapshot=report.get("generated_at"), tasks=tasks, batch=batch,
                isolated=isolated,
                inspect_issues=sorted(known, key=lambda r: (history(r) != "first merge", r)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("scope", type=Path)
    parser.add_argument("--lane", required=True, choices=("owned", "target"))
    args = parser.parse_args()
    print(json.dumps(plan(json.loads(args.report.read_text(encoding="utf-8")),
                          json.loads(args.scope.read_text(encoding="utf-8")), args.lane), indent=2))
