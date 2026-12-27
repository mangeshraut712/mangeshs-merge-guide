#!/usr/bin/env python3
"""Measure CI queue wait versus execution time and separate gates, infra faults and test failures."""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from helper_io import unwrap_snapshot

INFRA_CONCLUSIONS = {"startup_failure", "cancelled"}
TEST_CONCLUSIONS = {"failure", "timed_out"}
GATE_CONCLUSIONS = {"action_required"}


class BottleneckError(RuntimeError):
    pass


def _time(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _seconds(start, end):
    if start is None or end is None:
        return None
    delta = (end - start).total_seconds()
    return delta if delta >= 0 else None


def _completed_time(record):
    completed = _time(record.get("completed_at"))
    if completed is not None:
        return completed
    status = str(record.get("status") or "").strip().lower()
    conclusion = record.get("conclusion")
    finished = status == "completed" or (conclusion not in {None, ""} and status not in {"queued", "in_progress", "waiting", "pending", "requested"})
    if finished:
        return _time(record.get("updated_at"))
    return None


def _jobs(record):
    jobs = record.get("jobs")
    if jobs is None:
        return None
    if isinstance(jobs, dict):
        jobs = jobs.get("jobs") or jobs.get("nodes") or []
    if not isinstance(jobs, list):
        return None
    return [job for job in jobs if isinstance(job, dict)]


def _missing_step_evidence(steps):
    return not isinstance(steps, list) or not steps


def classify_failure(record):
    conclusion = str(record.get("conclusion") or "").lower()
    status = str(record.get("status") or "").lower()
    jobs = _jobs(record)
    job_count = record.get("job_count")
    if job_count is None and jobs is not None:
        job_count = len(jobs)
    if conclusion in GATE_CONCLUSIONS or status in {"waiting", "action_required", "pending"} and conclusion in {"", "action_required"}:
        if conclusion == "action_required" or status in {"waiting", "action_required"}:
            return "fork_approval"
    if conclusion == "failure" and job_count == 0:
        return "zero_job_failure"
    if conclusion in INFRA_CONCLUSIONS:
        return "infra_failure"
    looks_like_job = any(key in record for key in ("runner_name", "runner_id", "steps", "run_id"))
    if looks_like_job and jobs is None:
        runner = record.get("runner_name") or record.get("runner_id")
        started = record.get("started_at")
        steps = record.get("steps")
        if conclusion in INFRA_CONCLUSIONS or (
            conclusion in TEST_CONCLUSIONS and not runner and not started
        ):
            return "infra_failure"
        if conclusion in TEST_CONCLUSIONS and _missing_step_evidence(steps):
            return "unknown"
        if conclusion in TEST_CONCLUSIONS:
            return "test_failure"
    if jobs:
        infra_jobs = []
        test_jobs = []
        for job in jobs:
            job_conclusion = str(job.get("conclusion") or "").lower()
            runner = job.get("runner_name") or job.get("runner_id")
            steps = job.get("steps")
            started = job.get("started_at")
            if job_conclusion in INFRA_CONCLUSIONS or (
                job_conclusion in TEST_CONCLUSIONS and not runner and not started
            ):
                infra_jobs.append(job)
            elif job_conclusion in TEST_CONCLUSIONS and _missing_step_evidence(steps):
                continue
            elif job_conclusion in TEST_CONCLUSIONS:
                test_jobs.append(job)
        if infra_jobs and not test_jobs:
            return "infra_failure"
        if test_jobs:
            return "test_failure"
        if any(
            str(job.get("conclusion") or "").lower() in TEST_CONCLUSIONS
            and _missing_step_evidence(job.get("steps"))
            for job in jobs
        ):
            return "unknown"
    if conclusion in TEST_CONCLUSIONS:
        # A failed run with no job evidence cannot be called a test failure.
        return "unknown"
    if conclusion in {"success", "neutral", "skipped"}:
        return "none"
    if not conclusion:
        return "unknown"
    return "unknown"


def analyze_record(record):
    if not isinstance(record, dict):
        raise BottleneckError("Each run or job must be an object")
    created = _time(record.get("created_at"))
    started = _time(record.get("started_at") or record.get("run_started_at"))
    completed = _completed_time(record)
    queue_wait = _seconds(created, started)
    execution = _seconds(started, completed)
    failure_kind = classify_failure(record)
    bound = "unknown"
    if queue_wait is not None and execution is not None:
        if queue_wait > execution:
            bound = "queue_bound"
        elif execution > queue_wait:
            bound = "execution_bound"
        else:
            bound = "balanced"
    jobs = _jobs(record) or []
    job_rows = []
    for job in jobs:
        job_created = _time(job.get("created_at")) or created
        job_started = _time(job.get("started_at"))
        job_completed = _completed_time(job)
        job_rows.append({
            "name": job.get("name"),
            "queue_wait_seconds": _seconds(job_created, job_started),
            "execution_seconds": _seconds(job_started, job_completed),
            "failure_kind": classify_failure({**job, "jobs": [job], "job_count": 1}),
        })
    return {
        "name": record.get("name") or record.get("id"),
        "conclusion": record.get("conclusion"),
        "queue_wait_seconds": queue_wait,
        "execution_seconds": execution,
        "bound": bound,
        "failure_kind": failure_kind,
        "jobs": job_rows,
    }


RELEVANT_EVENTS = {"pull_request", "pull_request_target", "pull_request_review"}


def _looks_like_run(record):
    return isinstance(record, dict) and any(
        key in record for key in ("conclusion", "status", "created_at", "started_at", "run_started_at", "workflow_id", "jobs")
    )


def filter_runs(records, head_sha=None, pr_number=None, snapshot_scope=False):
    filtered = []
    for record in records:
        if not isinstance(record, dict):
            raise BottleneckError("Each run or job must be an object")
        if snapshot_scope:
            run_head = record.get("head_sha")
            if head_sha and isinstance(run_head, str) and run_head.lower() != head_sha.lower():
                continue
            event = str(record.get("event") or "").strip().lower()
            if event and event not in RELEVANT_EVENTS and record.get("workflow_id") is not None:
                continue
            related = record.get("pull_requests") or []
            if pr_number and related and not any(
                isinstance(item, dict) and item.get("number") == pr_number for item in related
            ):
                continue
        filtered.append(record)
    return filtered


def analyze(payload, head_sha=None, pr_number=None):
    payload = unwrap_snapshot(payload, BottleneckError)
    snapshot_scope = False
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict) and isinstance(payload.get("sections"), dict):
        runs = payload["sections"].get("workflow_runs")
        if not isinstance(runs, list):
            raise BottleneckError("Snapshot has no workflow_runs list")
        records = runs
        head_sha = head_sha or payload.get("sampled_head_sha")
        pr_number = pr_number or payload.get("number")
        snapshot_scope = True
    elif isinstance(payload, dict) and isinstance(payload.get("workflow_runs"), list):
        records = payload["workflow_runs"]
    elif isinstance(payload, dict) and isinstance(payload.get("runs"), list):
        records = payload["runs"]
    elif isinstance(payload, dict) and _looks_like_run(payload):
        records = [payload]
    elif isinstance(payload, dict):
        raise BottleneckError("Expected a run object, a list of runs, workflow_runs, or a collector snapshot")
    else:
        raise BottleneckError("Expected a run object, a list of runs, or workflow_runs")
    records = filter_runs(records, head_sha=head_sha, pr_number=pr_number, snapshot_scope=snapshot_scope)
    rows = [analyze_record(record) for record in records]
    counts = {
        "queue_bound": sum(row["bound"] == "queue_bound" for row in rows),
        "execution_bound": sum(row["bound"] == "execution_bound" for row in rows),
        "fork_approval": sum(row["failure_kind"] == "fork_approval" for row in rows),
        "zero_job_failure": sum(row["failure_kind"] == "zero_job_failure" for row in rows),
        "infra_failure": sum(row["failure_kind"] == "infra_failure" for row in rows),
        "test_failure": sum(row["failure_kind"] == "test_failure" for row in rows),
    }
    return {"schema_version": 1, "counts": counts, "runs": rows}


def render(report):
    lines = [
        f"CI bottleneck: {len(report['runs'])} runs",
        (
            f"queue-bound {report['counts']['queue_bound']}, "
            f"execution-bound {report['counts']['execution_bound']}, "
            f"fork approval {report['counts']['fork_approval']}, "
            f"zero-job {report['counts']['zero_job_failure']}, "
            f"infra {report['counts']['infra_failure']}, "
            f"test failures {report['counts']['test_failure']}"
        ),
    ]
    for row in report["runs"]:
        queue = "unknown" if row["queue_wait_seconds"] is None else f"{row['queue_wait_seconds']:.1f}s"
        execution = "unknown" if row["execution_seconds"] is None else f"{row['execution_seconds']:.1f}s"
        lines.append(
            f"  {row['name']}: {row['bound']}, {row['failure_kind']}, "
            f"queue {queue}, execution {execution}"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="JSON workflow runs, jobs, or a collector snapshot")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
        report = analyze(payload)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, BottleneckError) as exc:
        print(f"Bottleneck analysis failed: {exc}", file=sys.stderr)
        return 1
    print(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
