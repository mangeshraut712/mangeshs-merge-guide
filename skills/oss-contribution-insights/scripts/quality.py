"""Local coordinator tools. No network or Git writes."""
import argparse
import json
import math
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from work_queue import paused
from upstream import progress, require, present


def matrix(spec, evidence):
    """spec is an independently reviewed snapshot of supported targets and live SHA."""
    head = spec["head"]
    require(re.fullmatch("[0-9a-f]{40}", head) and head == evidence["tested"], "wrong revision")
    targets = spec["platforms"]
    require(isinstance(targets, list) and targets and present(*targets)
            and len(set(targets)) == len(targets), "invalid support matrix")
    runs = evidence["platform_runs"]
    require(set(runs) == set(targets), "incomplete platform matrix")
    for target, run in runs.items():
        require(run["head"] == head and run["result"] == "success"
                and type(run["executed"]) is int and run["executed"] > 0
                and present(run["log"]), f"unverified {target}")


def isolate(batch, check):
    """Run trusted, pinned checks. Unknown results or interaction failures hold the group."""
    require(1 <= len(batch) <= 3, "invalid batch")
    result = check(batch)
    if result is True:
        return dict(retry=[], cleared=batch)
    if result is not False or len(batch) == 1:
        return dict(retry=batch, cleared=[])
    mid = len(batch)//2
    parts = [isolate(group, check) for group in (batch[:mid], batch[mid:])]
    retry = parts[0]["retry"] + parts[1]["retry"]
    cleared = parts[0]["cleared"] + parts[1]["cleared"]
    if not retry or (len(cleared) > 1 and check(cleared) is not True):
        return dict(retry=batch, cleared=[])
    return dict(retry=retry, cleared=cleared)


def reserve(db, selected, owner, release=False, paused_owner_prefixes=()):
    """Atomically record already-authorized local assignments after the human claim check."""
    require(present(owner) and 1 <= len(selected) <= 3, "invalid assignment")
    with closing(sqlite3.connect(db, timeout=5)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS active(repo TEXT PRIMARY KEY, owner TEXT, critical INTEGER)")
        for task in selected:
            repo = task["repository"].casefold()
            require(re.fullmatch(r"[a-z0-9-]+/[a-z0-9_.-]+", repo), "invalid repository")
            if release:
                changed = conn.execute("DELETE FROM active WHERE repo=? AND owner=?", (repo, owner))
                require(changed.rowcount == 1, "wrong assignment")
            else:
                require(not paused(repo.partition("/")[0], paused_owner_prefixes), "paused")
                critical = task["critical"]
                require(type(critical) is bool, "missing classification")
                conn.execute("INSERT INTO active VALUES(?,?,?)", (repo, owner, critical))
        rows = list(conn.execute("SELECT repo, critical FROM active ORDER BY repo"))
        critical = any(flag for _, flag in rows)
        require(len(rows) <= (1 if critical else 3), "capacity or critical conflict")
        return dict(active=[repo for repo, _ in rows], active_critical=critical)


def outcomes(data):
    """One dated cohort, one record per external PR. Unknown outcomes stay out of rates."""
    rows = data["changes"]
    require(present(data["as_of"]), "date required")
    seen, defects = set(), set()
    for r in rows:
        url = r["pr"].lower()
        require(re.fullmatch(r"https://github.com/[a-z0-9-]+/[a-z0-9_.-]+/pull/[1-9][0-9]*", url)
                and url not in seen and present(r["evidence"]), "duplicate or unverified PR")
        seen.add(url)
        require(r["decision"] in ("accepted", "declined", "pending", None), "unknown decision")
        for field in ("first_ci", "rework", "reverted"):
            require(r.get(field) is None or type(r[field]) is bool, field)
        for field in ("minutes", "agent_usd"):
            value = r.get(field)
            require(value is None or (type(value) in (int, float) and math.isfinite(value)
                                       and value >= 0), field)
    for defect in data["prevented"]:
        require(present(*(defect[k] for k in ("id", "base_failure", "fixed_pass", "before_submission"))),
                "missing prevention evidence")
        defects.add(defect["id"])
    accepted = [r for r in rows if r["decision"] == "accepted"]
    decided = [r for r in rows if r["decision"] in ("accepted", "declined")]

    def rate(n, d):
        return dict(count=n, known=d, fraction=n/d if d else None)

    def measured(field, cohort):
        known = [r[field] for r in cohort if r.get(field) is not None]
        return rate(sum(known), len(known))

    def unit(field):
        if accepted and all(r.get(field) is not None for r in rows):
            return sum(r[field] for r in rows) / len(accepted)

    return dict(as_of=data["as_of"], submitted=len(rows), prevented=len(defects),
                acceptance=rate(len(accepted), len(decided)), ci_first_pass=measured("first_ci", rows),
                rework=measured("rework", rows), revert=measured("reverted", accepted),
                minutes_per_acceptance=unit("minutes"), agent_usd_per_acceptance=unit("agent_usd"),
                recognition=progress(data["roster"], data["account"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["matrix", "outcomes", "reserve", "release"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--db", type=Path, help="Shared private SQLite file for assignments")
    args = parser.parse_args()
    data = json.loads(args.file.read_text())
    if args.mode == "matrix":
        if not args.spec:
            parser.error("Supply --spec from live rules and current head")
        matrix(json.loads(args.spec.read_text()), data)
        print("Matrix matches supplied snapshot. Refresh live checks before any handoff.")
    elif args.mode == "outcomes":
        print(json.dumps(outcomes(data), indent=2))
    else:
        if args.db is None:
            parser.error("Specify --db for reservations and releases")
        print(json.dumps(reserve(args.db, data["batch"], data["owner"], args.mode == "release",
                                 data.get("paused_owner_prefixes", []))))
