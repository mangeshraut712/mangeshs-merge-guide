"""Offline Merge Guide evidence checks. No network, publication or merge authority."""
import argparse
import json
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def present(*values):
    return all(isinstance(v, str) and v.strip() for v in values)


def identity(value):
    require(present(value), "missing identity")
    return value.strip().casefold()


def gate(item):
    """Validate a substantial fix's private review receipt before publication handoff."""
    runs = item["runs"]
    require(len(runs) == 2, "need two implementations")
    for key in ("agent", "tree", "label", "head"):
        require(len({r[key] for r in runs if present(r[key])}) == 2, "duplicate or missing " + key)
    for r in runs:
        require(r["base"] == item["base"] and item["base"] and r["brief"] == item["brief"]
                and present(item["brief"], item["base"], r["red"], r["green"]), "missing matched red/green evidence")
    heads = {r["label"]: r["head"] for r in runs}
    require(all(heads.values()) and item["tested"] == heads[item["winner"]], "retest winner")
    require(len(item["rounds"]) in (1, 2), "escalate review")
    used = {identity(r["agent"]) for r in runs}
    require(len(used) == 2, "distinct agents required")
    require(len({Path(r["tree"]).resolve() for r in runs}) == 2, "distinct worktrees required")
    for pair in item["rounds"]:
        require(len(pair) == 2, "need two reviewers")
        for review in pair:
            who = identity(review["reviewer"])
            require(present(who) and who not in used, "fresh reviewers required")
            used.add(who)
            require(set(review["heads"]) == set(heads), "review both")
            for bug in review["bugs"]:
                require(present(bug["command"], bug["expected"], bug["actual"]), "reproduce objection")
    for review in item["rounds"][-1]:
        require(review["heads"] == heads and review["approve"] == item["winner"]
                and review["unresolved"] is False, "stale or unresolved review")
    for key in ("rules", "overlap", "neighbor", "tests", "lint", "build", "ci", "selection"):
        require(isinstance(item[key], str) and item[key].strip(), "missing evidence " + key)


def progress(rows, account):
    login = identity(account["login"])
    account_id = account["id"]
    require(type(account_id) is int and account_id > 0, "invalid GitHub user ID")
    merged, credited = set(), set()
    identities = {}
    for row in rows:
        repo = row["repo"]
        name = repo["full_name"].lower()
        if repo["fork"] is not False or repo["owner"]["id"] == account_id or name.split("/")[0] == login:
            continue
        rid = repo["id"]
        require(type(rid) is int and rid > 0 and identities.setdefault(name, rid) == rid,
                "conflicting repository identity")
        root = "https://api.github.com/repos/" + name
        require(repo["url"].lower() == root and row["observed"], "check repository provenance")
        pr = row.get("pr")
        if pr and pr["merged_at"] and pr["user"]["id"] == account_id:
            require(pr["base"]["repo"]["id"] == rid and
                    pr["html_url"].lower() == f"https://github.com/{name}/pull/{pr['number']}",
                    "wrong PR")
            merged.add((rid, pr["number"]))
        if "contributors" in row:
            page = row["page"]
            require(type(page) is int and page > 0 and row["source"].lower() ==
                    f"{root}/contributors?per_page=100&page={page}", "wrong roster")
            if any(u["id"] == account_id and u["login"].lower() == login for u in row["contributors"]):
                credited.add(rid)
    return dict(merged_prs=len(merged), verified_external_ids=sorted(credited),
                verified=len(credited))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["gate", "progress"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    data = json.loads(args.file.read_text())
    if args.mode == "gate":
        gate(data)
        print("Receipt complete. Recheck live gates and authority separately.")
    else:
        print(json.dumps(progress(data["roster"], data["account"])))
