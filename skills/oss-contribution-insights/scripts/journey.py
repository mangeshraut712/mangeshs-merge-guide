"""Shortlist public GitHub projects or check a specific pull request. Reads only."""

import argparse
import json
import re
import subprocess
import sys


def get(path, fields=None):
    args = ["gh", "api", "--hostname", "github.com", "--method", "GET", path]
    for key, value in (fields or {}).items():
        args.extend(["-f", f"{key}={value}"])
    try:
        proc = subprocess.run(
            args, capture_output=True, check=True, timeout=25, encoding="utf-8"
        )
        return json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(
            "GitHub read failed. Check gh, access, query and rate limits."
        ) from exc


def validate(name, repo=True):
    owner, slash, project = name.partition("/")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", owner):
        raise ValueError("Expected a GitHub organization or owner")
    if bool(slash) != repo or (
        repo
        and (
            not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", project)
            or project in (".", "..")
        )
    ):
        raise ValueError("Expected OWNER/REPO" if repo else "Expected one organization")


def search(mode, name, term, read=get):
    repos = mode == "repos"
    validate(name, not repos)
    if len(term) > 64 or not term.isprintable() or '"' in term or "\\" in term:
        raise ValueError("Use one language or label without quotes or backslashes")
    if repos:
        path = "search/repositories"
        query = f"org:{name} is:public archived:false fork:false"
        qualifier = "language"
    else:
        path = "search/issues"
        query = f"repo:{name} is:public is:issue is:open no:assignee"
        qualifier = "label"
    if term.strip():
        query += f' {qualifier}:"{term.strip()}"'
    result = read(
        path, {"q": query, "sort": "updated", "order": "desc", "per_page": 10}
    )
    rows = []
    for item in result["items"]:
        if repos:
            full = item["full_name"]
            if (
                full.partition("/")[0].lower() != name.lower()
                or item.get("private")
                or item.get("archived")
                or item.get("fork")
                or not item.get("has_issues")
            ):
                continue
            rows.append(
                {
                    "repo": full,
                    "language": item.get("language"),
                    "last_push": (item.get("pushed_at") or "")[:10],
                    "description": " ".join((item.get("description") or "").split())[
                        :90
                    ],
                }
            )
        else:
            if (
                item.get("repository_url", "").lower()
                != f"https://api.github.com/repos/{name.lower()}"
                or item.get("state") != "open"
                or item.get("assignees") != []
                or item.get("locked")
                or "pull_request" in item
            ):
                continue
            rows.append(
                {
                    "issue": item["number"],
                    "title": " ".join(item["title"].split())[:100],
                    "updated": (item.get("updated_at") or "")[:10],
                    "url": f"https://github.com/{name}/issues/{item['number']}",
                }
            )
        if len(rows) == 3:
            break
    return {
        "sample": "up to 3 from first 10 updated results",
        "incomplete": bool(result.get("incomplete_results")),
        "candidates": rows,
    }


def receipt(repo, number, read=get):
    validate(repo)
    if number < 1:
        raise ValueError("Expected a positive PR number")
    data = read(f"repos/{repo}/pulls/{number}")
    url = f"https://github.com/{repo}/pull/{number}"
    if data.get("merged") is False and data.get("state") in ("open", "closed"):
        return {"status": data["state"], "merged": False, "url": url}
    branch = (data.get("base") or {}).get("ref")
    sha = data.get("merge_commit_sha")
    if (
        data.get("merged") is not True
        or not data.get("merged_at")
        or not branch
        or not re.fullmatch("[0-9a-f]{40}", sha or "")
    ):
        raise ValueError("Incomplete merge evidence. Check the PR on GitHub.")
    author = (data.get("user") or {}).get("login")
    merger = data.get("merged_by") or {}
    login = merger.get("login")
    kind, role = "unknown", None
    if login and merger.get("type") == "Bot":
        kind = "bot"
    elif login and merger.get("type") == "User":
        if author and login.lower() == author.lower():
            kind = "self"
        elif author:
            kind = "other user"
            try:
                validate(login, False)
                role = read(f"repos/{repo}/collaborators/{login}/permission").get(
                    "role_name"
                )
            except ValueError:
                pass  # Role visibility is optional. Do not infer it from the merge.
    return {
        "status": "merged",
        "merged": True,
        "url": url,
        "author": author,
        "merged_by": login,
        "actor": kind,
        "current_role": role,
        "base": branch,
        "commit": sha,
        "merged_at": data["merged_at"],
        "celebration": f"PR #{number} landed on {branch}! Celebrate the change and credit its contributors.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode, arg, flag in (
        ("repos", "ORG", "--language"),
        ("issues", "OWNER/REPO", "--label"),
    ):
        sub = modes.add_parser(mode)
        sub.add_argument("name", metavar=arg)
        sub.add_argument(flag, dest="term", default="")
    sub = modes.add_parser("receipt")
    sub.add_argument("name", metavar="OWNER/REPO")
    sub.add_argument("number", type=int, metavar="PR")
    args = parser.parse_args()
    try:
        if args.mode == "receipt":
            result = receipt(args.name, args.number)
        else:
            result = search(args.mode, args.name, args.term)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(
            str(exc) if isinstance(exc, ValueError) else "Unexpected GitHub response"
        )
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    sys.exit(main())
