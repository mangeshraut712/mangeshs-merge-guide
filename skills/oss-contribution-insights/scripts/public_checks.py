"""Read public GitHub check runs and branch metadata. No credentials or writes."""
import argparse
from collections import Counter
import json
import re
import time
from urllib.parse import quote
from urllib.request import Request, urlopen


def read(path):
    request = Request(
        "https://api.github.com/repos/" + path,
        headers={"Cache-Control": "no-cache", "Accept": "application/vnd.github+json"},
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def inspect(repo, branch, base, head, fetch=read):
    """Supplement a live PR lookup. Never infer approval from mergeability."""
    name = quote(branch, safe="")
    ref = fetch(f"{repo}/branches/{name}")
    if ref["commit"]["sha"] != base or ref["name"] != branch:
        raise ValueError("Base changed. Refresh the PR and retest.")
    if not isinstance(ref.get("protected"), bool):
        raise ValueError("Branch protection unknown")
    payload = fetch(f"{repo}/commits/{head}/check-runs?per_page=100")
    runs = payload["check_runs"]
    if len(runs) != payload["total_count"]:
        raise ValueError("Partial checks. Read all pages.")
    counts = Counter()
    exceptions = []
    for run in runs:
        if run["head_sha"] != head:
            raise ValueError("Check from another revision")
        state = run["conclusion"] if run["status"] == "completed" else run["status"]
        if not state:
            raise ValueError("Missing check state")
        counts[state] += 1
        if state != "success":
            exceptions.append([run["name"][:100], state, run["id"]])
    return {
        "base": base, "head": head, "protected": ref["protected"],
        "checks": dict(counts), "exceptions": exceptions[:10],
        "additional_exceptions": max(0, len(exceptions) - 10),
    }


def observe(repo, branch, base, head, retries, fetch=read, sleep=time.sleep):
    """Bound read-only polling. Report pending jobs even when the wait expires."""
    pending = {"queued", "in_progress", "waiting", "requested", "pending"}
    for attempt in range(retries + 1):
        result = inspect(repo, branch, base, head, fetch)
        states = set(result["checks"])
        if (attempt == retries or result["additional_exceptions"]
                or states - pending - {"success", "neutral", "skipped"}
                or (states and not states & pending)):
            return result
        sleep(min(15 * (attempt + 1), 45))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("branch")
    parser.add_argument("base")
    parser.add_argument("head")
    parser.add_argument("--retries", type=int, choices=range(4), default=0,
                        help="Recheck pending or absent runs after 15, 30 and 45 seconds")
    args = parser.parse_args()
    if (not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo, re.ASCII)
            or any(part in {".", ".."} for part in args.repo.split("/") + [args.branch])
            or not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (args.base, args.head))):
        parser.error("Expected OWNER/REPO BRANCH BASE_SHA HEAD_SHA")
    try:
        result = observe(args.repo, args.branch, args.base, args.head, args.retries)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"Incomplete evidence: {exc}\n")
    print(json.dumps(result))
    if not result["checks"] or result["additional_exceptions"]:
        parser.exit(2, "Missing or abbreviated checks. Inspect the full results.\n")


if __name__ == "__main__":
    main()
