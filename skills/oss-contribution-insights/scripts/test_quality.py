import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from quality import matrix, outcomes, reserve
from test_work_queue import plan, pr
from test_upstream import receipt, gate


class Quality(unittest.TestCase):
    def test_cross_lane(self):
        report = dict(pull_requests=[pr("other/a", critical=True), pr("org/b")])
        self.assertEqual(plan(report, dict(author="org", active=["OTHER/A"]), "owned")["batch"], [])

    def test_self(self):
        for value in [" X ", "x", " X"]:
            item = receipt()
            item["rounds"][0][0]["reviewer"] = value
            with self.assertRaises(ValueError):
                gate(item)

    def test_exact(self):
        sha = "a"*40
        spec = dict(head=sha, platforms=["linux", "mac", "win"])
        good = dict(head=sha, result="success", executed=1, log="run")
        runs = {k: good.copy() for k in spec["platforms"]}
        data = dict(tested=sha, platform_runs=runs)
        matrix(spec, data)
        for bad in [dict(head="a"*7), dict(head="b"*40), dict(executed=0),
                    dict(result="skipped"), dict(log=" ")]:
            runs["win"] = dict(good, **bad)
            with self.assertRaises(ValueError):
                matrix(spec, data)
        del runs["win"]
        with self.assertRaises(ValueError):
            matrix(spec, data)

    def test_race(self):
        # Two planners read the same empty scope before either may acquire the slot.
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder)/"queue"
            barrier = Barrier(2, timeout=5)
            def worker(owner):
                picks = plan(dict(pull_requests=[pr("org/a")]), dict(author="org"), "owned")["batch"]
                barrier.wait()
                try:
                    reserve(db, picks, owner)
                    return True
                except sqlite3.IntegrityError:
                    return False
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sorted(pool.map(worker, ["one", "two"])), [False, True])

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder)/"queue"
            jobs = [dict(repository="org/"+x, critical=False) for x in "abcd"]
            reserve(db, jobs[:2], "me")
            for bad in [jobs[2:], [dict(jobs[2], critical=True)], [dict(jobs[2], repository="aws/x")]]:
                with self.assertRaises(ValueError):
                    reserve(db, bad, "other", paused_owner_prefixes=["aws"])
            with self.assertRaises(ValueError):
                reserve(db, jobs[:1], "other", True)
            self.assertEqual(reserve(db, jobs[:2], "me", True)["active"], [])

    def test_cohort(self):
        row = dict(pr="https://github.com/org/tool/pull/1", evidence="logs", decision="accepted",
                   first_ci=True, rework=False, reverted=False, minutes=20, agent_usd=1)
        rows = [row, dict(row, pr=row["pr"]+"2", decision="declined", first_ci=False),
                dict(row, pr=row["pr"]+"3", decision="pending", first_ci=None, agent_usd=None)]
        data = dict(changes=rows, as_of="snapshot", roster=[], prevented=[], account=dict(id=99, login="tester"))
        stats = outcomes(data)
        self.assertEqual(stats["acceptance"]["fraction"], .5)
        self.assertEqual(stats["ci_first_pass"]["fraction"], .5)
        self.assertEqual(stats["revert"]["known"], 1)
        self.assertEqual(stats["minutes_per_acceptance"], 60)
        self.assertIsNone(stats["agent_usd_per_acceptance"])
        rows.append(row)
        with self.assertRaises(ValueError):
            outcomes(data)

    def test_group_failure(self):
        from quality import isolate
        self.assertEqual(isolate([1, 2, 3], lambda group: 2 not in group),
                         dict(retry=[2], cleared=[1, 3]))
        self.assertEqual(isolate([1, 2], lambda group: len(group) == 1),
                         dict(retry=[1, 2], cleared=[]))
        self.assertEqual(isolate([1, 2, 3], lambda group: None),
                         dict(retry=[1, 2, 3], cleared=[]))
        with self.assertRaises(ValueError):
            isolate([1, 2, 3, 4], lambda group: True)
