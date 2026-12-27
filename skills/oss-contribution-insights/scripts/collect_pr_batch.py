#!/usr/bin/env python3
"""Collect read-only PR evidence for independent repositories, with a serial-vs-parallel benchmark."""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from collect_pr_evidence import CollectionError, collect

MAX_PARALLEL_REPOS = 4
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+")
SHA = re.compile(r"[0-9a-fA-F]{40,64}")


class BatchError(RuntimeError):
    pass


def parse_job(value):
    parts = value.split()
    if len(parts) == 2:
        repo, number = parts
        expected_head = None
    elif len(parts) == 3:
        repo, number, expected_head = parts
    else:
        raise BatchError("Each job must be 'OWNER/REPO NUMBER' or 'OWNER/REPO NUMBER HEAD_SHA'")
    if not REPO.fullmatch(repo) or repo.split("/")[1] in {".", ".."}:
        raise BatchError(f"Invalid repository: {repo}")
    try:
        number = int(number)
    except ValueError as exc:
        raise BatchError(f"Invalid PR number: {number}") from exc
    if number < 1:
        raise BatchError("PR number must be positive")
    if expected_head is not None and not SHA.fullmatch(expected_head):
        raise BatchError(f"Invalid head SHA for {repo}#{number}")
    return {"repository": repo, "number": number, "expected_head_sha": expected_head}


def parse_jobs(values):
    jobs = [parse_job(value) for value in values]
    if not jobs:
        raise BatchError("Provide at least one OWNER/REPO NUMBER job")
    seen = set()
    for job in jobs:
        key = (job["repository"].casefold(), job["number"])
        if key in seen:
            raise BatchError(f"Duplicate job: {job['repository']}#{job['number']}")
        seen.add(key)
    return jobs


def gate_fingerprint(snapshot):
    """Stable fingerprint of gate-relevant evidence. Wall-clock time is excluded."""
    sections = snapshot.get("sections") or {}
    checks = []
    for check in sections.get("check_runs") or []:
        if isinstance(check, dict):
            checks.append((
                check.get("name") or "",
                check.get("status") or "",
                check.get("conclusion") or "",
                check.get("head_sha") or "",
            ))
    reviews = []
    for review in sections.get("reviews") or []:
        if isinstance(review, dict):
            reviews.append((
                (review.get("user") or {}).get("login") or "",
                review.get("state") or "",
                review.get("commit_id") or "",
                review.get("submitted_at") or "",
            ))
    threads = []
    raw_threads = snapshot.get("review_threads")
    if raw_threads is None:
        raw_threads = sections.get("review_threads")
    if isinstance(raw_threads, dict):
        raw_threads = raw_threads.get("nodes") or raw_threads.get("threads") or []
    for thread in raw_threads or []:
        if isinstance(thread, dict):
            threads.append((
                thread.get("id") or "",
                thread.get("isResolved"),
                thread.get("isOutdated"),
                thread.get("path") or "",
                thread.get("line") or 0,
            ))
    payload = {
        "repository": snapshot.get("repository"),
        "number": snapshot.get("number"),
        "sampled_head_sha": snapshot.get("sampled_head_sha"),
        "ending_head_sha": snapshot.get("ending_head_sha"),
        "collection_complete": snapshot.get("collection_complete"),
        "errors": sorted((snapshot.get("errors") or {}).keys()),
        "mergeable": (snapshot.get("pr") or {}).get("mergeable"),
        "mergeable_state": (snapshot.get("pr") or {}).get("mergeable_state"),
        "check_runs": sorted(checks),
        "reviews": sorted(reviews),
        "review_threads": sorted(threads),
        "workflow_conclusions": sorted(
            (run.get("id") or 0, run.get("conclusion") or "", run.get("head_sha") or "")
            for run in sections.get("workflow_runs") or [] if isinstance(run, dict)
        ),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _collect_one(job, collector):
    snapshot = collector(job["repository"], job["number"])
    expected = job.get("expected_head_sha")
    sampled = snapshot.get("sampled_head_sha")
    if expected and str(sampled or "").lower() != str(expected).lower():
        snapshot = dict(snapshot)
        errors = dict(snapshot.get("errors") or {})
        errors["expected_head"] = f"Sampled head {sampled} does not match requested head {expected}"
        snapshot["errors"] = errors
        snapshot["collection_complete"] = False
    snapshot = dict(snapshot)
    snapshot["gate_fingerprint"] = gate_fingerprint(snapshot)
    return snapshot


def _collect_repo_jobs(jobs, collector):
    # Same-repository work stays serial. These helpers never mutate, and they
    # still refuse to overlap reads that share one repository's rate limit.
    return [_collect_one(job, collector) for job in jobs]


def collect_jobs(jobs, mode="serial", collector=None, max_workers=MAX_PARALLEL_REPOS):
    collector = collector or collect
    if mode not in {"serial", "parallel"}:
        raise BatchError("Mode must be serial or parallel")
    grouped = defaultdict(list)
    order = []
    for job in jobs:
        key = job["repository"].casefold()
        if key not in grouped:
            order.append(key)
        grouped[key].append(job)
    started = time.perf_counter()
    snapshots = []
    if mode == "serial" or len(order) == 1:
        for key in order:
            snapshots.extend(_collect_repo_jobs(grouped[key], collector))
        workers = 1
    else:
        workers = min(max_workers, MAX_PARALLEL_REPOS, len(order))
        by_repo = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = {key: pool.submit(_collect_repo_jobs, grouped[key], collector) for key in order}
            for key in order:
                by_repo[key] = pending[key].result()
        for key in order:
            snapshots.extend(by_repo[key])
    elapsed = time.perf_counter() - started
    return {
        "schema_version": 1,
        "mode": mode,
        "max_parallel_repos": MAX_PARALLEL_REPOS,
        "workers": workers,
        "elapsed_seconds": elapsed,
        "jobs": [
            {
                "repository": snap.get("repository"),
                "number": snap.get("number"),
                "sampled_head_sha": snap.get("sampled_head_sha"),
                "collection_complete": snap.get("collection_complete"),
                "gate_fingerprint": snap.get("gate_fingerprint"),
            }
            for snap in snapshots
        ],
        "snapshots": snapshots,
    }


def benchmark(jobs, collector=None, clock=None):
    if len(jobs) != 4:
        raise BatchError("Benchmark requires exactly 4 independent PR jobs on exact heads")
    repos = {job["repository"].casefold() for job in jobs}
    if len(repos) != 4:
        raise BatchError("Benchmark requires 4 independent repositories")
    if any(not job.get("expected_head_sha") for job in jobs):
        raise BatchError("Benchmark requires an exact head SHA on every job")
    collector = collector or collect
    timer = clock or time.perf_counter
    serial_started = timer()
    serial = collect_jobs(jobs, mode="serial", collector=collector)
    serial_elapsed = timer() - serial_started
    parallel_started = timer()
    parallel = collect_jobs(jobs, mode="parallel", collector=collector)
    parallel_elapsed = timer() - parallel_started
    serial_fps = [job["gate_fingerprint"] for job in serial["jobs"]]
    parallel_fps = [job["gate_fingerprint"] for job in parallel["jobs"]]
    match = serial_fps == parallel_fps
    speedup = (serial_elapsed / parallel_elapsed) if parallel_elapsed else None
    return {
        "schema_version": 1,
        "job_count": 4,
        "fingerprints_match": match,
        "serial_fingerprints": serial_fps,
        "parallel_fingerprints": parallel_fps,
        "serial_seconds": serial_elapsed,
        "parallel_seconds": parallel_elapsed,
        "measured_speedup": speedup,
        "note": (
            "Speedup is the measured serial/parallel wall-clock ratio for this run. "
            "It is not a universal claim and must not be reported as a fixed multiplier."
        ),
        "serial": serial,
        "parallel": parallel,
    }


def render_benchmark(result):
    speedup = result["measured_speedup"]
    speedup_text = f"{speedup:.3f}x" if isinstance(speedup, float) else "unavailable"
    match = "identical" if result["fingerprints_match"] else "MISMATCH"
    return "\n".join([
        f"Serial vs bounded-parallel evidence collection ({result['job_count']} independent PRs)",
        f"Gate fingerprints: {match}",
        f"Serial wall-clock: {result['serial_seconds']:.4f}s",
        f"Parallel wall-clock: {result['parallel_seconds']:.4f}s",
        f"Measured speedup: {speedup_text}",
        result["note"],
    ])


def _write_json(path, payload):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)
        out.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", nargs="+", help="OWNER/REPO NUMBER [HEAD_SHA]")
    parser.add_argument("--mode", choices=("serial", "parallel"), default="parallel")
    parser.add_argument("--benchmark", action="store_true", help="Compare serial and parallel runs for 4 independent PRs")
    parser.add_argument("--output", type=Path, help="New private JSON file; never overwritten")
    args = parser.parse_args(argv)
    if args.output and not args.output.parent.is_dir():
        parser.error(f"Folder {args.output.parent} does not exist; create it first (mkdir -p {args.output.parent})")
    if args.output and args.output.exists():
        parser.error("Output already exists; choose a new file")
    try:
        # Jobs may be passed as separate argv tokens: OWNER/REPO NUMBER [SHA]
        raw = args.jobs
        grouped = []
        index = 0
        while index < len(raw):
            if index + 1 >= len(raw):
                raise BatchError("Each job needs OWNER/REPO and a PR number")
            token = f"{raw[index]} {raw[index + 1]}"
            index += 2
            if index < len(raw) and SHA.fullmatch(raw[index] or ""):
                token += f" {raw[index]}"
                index += 1
            grouped.append(token)
        jobs = parse_jobs(grouped)
        if args.benchmark:
            result = benchmark(jobs)
            text = render_benchmark(result)
        else:
            result = collect_jobs(jobs, mode=args.mode)
            text = (
                f"Collected {len(result['jobs'])} snapshots in {result['mode']} mode "
                f"with {result['workers']} worker(s) in {result['elapsed_seconds']:.4f}s"
            )
        if args.output:
            _write_json(args.output, result)
    except (BatchError, CollectionError, OSError) as exc:
        print(f"Batch collection failed: {exc}", file=sys.stderr)
        return 1
    print(text)
    if args.benchmark and not result["fingerprints_match"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
