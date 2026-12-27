"""Shared JSON shape helpers for collector snapshots, batch wrappers and triage rows."""


class InputError(RuntimeError):
    pass


def is_batch_wrapper(payload):
    return (
        isinstance(payload, dict)
        and isinstance(payload.get("snapshots"), list)
        and any(key in payload for key in ("jobs", "mode", "workers", "elapsed_seconds"))
    )


def is_collector_snapshot(payload):
    return (
        isinstance(payload, dict)
        and isinstance(payload.get("sections"), dict)
        and ("sampled_head_sha" in payload or "pr" in payload)
    )


def unwrap_snapshot(payload, error_cls=InputError):
    """Return one collector snapshot. A one-item batch unwraps; anything else fails closed."""
    if is_batch_wrapper(payload):
        snapshots = payload.get("snapshots") or []
        if len(snapshots) == 1 and isinstance(snapshots[0], dict):
            return snapshots[0]
        raise error_cls(
            f"Batch JSON contains {len(snapshots)} snapshots; pass one collector snapshot "
            "or extract snapshots[i] before running this helper"
        )
    return payload


def reject_batch(payload, error_cls, helper_name):
    if is_batch_wrapper(payload):
        raise error_cls(
            f"{helper_name} does not accept collect_pr_batch.py output directly; "
            "pass one snapshot, a triage report, or the helper's native JSON shape"
        )
    return payload


def triage_rows(payload):
    if isinstance(payload, dict) and isinstance(payload.get("pull_requests"), list):
        return payload["pull_requests"]
    return None
