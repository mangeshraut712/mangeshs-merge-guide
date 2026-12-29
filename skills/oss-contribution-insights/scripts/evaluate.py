"""Offline controlled comparison of trusted work_queue.py snapshots."""
import argparse
import importlib.util
import json
import statistics
import time
from pathlib import Path


def load(path):
    spec = importlib.util.spec_from_file_location("candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.plan


def compare(before, after, cases, repeats=7):
    if not cases or repeats < 3:
        raise ValueError("need cases and at least three ABBA cycles")
    variants = [load(before), load(after)]
    samples = [[], []]
    def run(plan):
        return [plan(case["report"], case["scope"], case["lane"]) for case in cases]
    outputs = [run(plan) for plan in variants]
    for _ in range(repeats):
        for i in (0, 1, 1, 0):
            start = time.perf_counter_ns()
            for _ in range(20):
                run(variants[i])
            samples[i].append((time.perf_counter_ns()-start)/20000)
    return dict(median_us=[statistics.median(s) for s in samples], samples_us=samples,
                outputs=outputs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["before", "after", "cases"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.before, args.after, json.loads(args.cases.read_text()))))
