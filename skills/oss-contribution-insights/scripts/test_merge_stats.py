"""Offline tests for merge_stats; synthetic search pages, no network calls."""
import contextlib
import importlib.util
import io
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("stats", Path(__file__).with_name("merge_stats.py"))
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


def item(repo, number, created, merged, comments=0):
    return {"repository_url": f"https://api.github.com/repos/{repo}", "number": number, "comments": comments,
            "created_at": created, "pull_request": {"merged_at": merged}}


ITEMS = [
    item("a/x", 1, "2026-11-01T00:00:00Z", "2026-11-01T12:00:00Z", 1),
    item("a/x", 2, "2026-11-02T00:00:00Z", "2026-11-05T00:00:00Z", 2),
    item("b/y", 3, "2026-11-01T00:00:00Z", "2026-11-11T00:00:00Z", 6),
    item("skip/z", 4, "2026-11-01T00:00:00Z", "2026-11-02T00:00:00Z"),
]


class SummaryTests(unittest.TestCase):
    def test_summarizes_merge_times_repos_and_discussion(self):
        s = stats.summarize(ITEMS, exclude_owners={"skip"})
        self.assertEqual(s["merged"], 3)
        self.assertEqual(s["repositories"], 2)
        self.assertEqual(s["days_to_merge"]["median"], 3.0)
        self.assertEqual(s["days_to_merge"]["max"], 10.0)
        self.assertEqual(s["merged_within"], {"1": 1, "7": 2, "30": 3})
        self.assertEqual(s["repositories_with_one_merge"], 1)
        self.assertEqual(s["by_comment_count"]["0-2"]["count"], 2)
        self.assertEqual(s["by_comment_count"]["3+"]["median_days"], 10.0)

    def test_owner_exclusions_are_case_insensitive(self):
        s = stats.summarize([item("Skip/Repo", 9, "2026-11-01T00:00:00Z", "2026-11-02T00:00:00Z")], {"skip"})
        self.assertEqual(s["merged"], 0)

    def test_open_prs_older_than_every_merge_are_counted(self):
        s = stats.summarize(ITEMS, exclude_owners=set(), open_items=[
            {"created_at": "2026-10-01T00:00:00Z"}, {"created_at": "2026-11-27T00:00:00Z"}], now="2026-11-28T00:00:00Z")
        self.assertEqual(s["open"], 2)
        self.assertEqual(s["open_older_than_slowest_merge"], 1)

    def test_open_prs_without_any_merge_do_not_print_none(self):
        s = stats.summarize([], exclude_owners=set(), open_items=[
            {"created_at": "2026-11-01T00:00:00Z", "repository_url": "https://api.github.com/repos/o/r", "number": 1}],
            now="2026-11-28T00:00:00Z")
        text = stats.render(s)
        self.assertNotIn("None", text)
        self.assertIn("Open now: 1.", text)


class SearchTests(unittest.TestCase):
    def assert_since_rejected(self, date, message):
        stderr = io.StringIO()
        with patch.object(stats, "search", return_value=[]) as search:
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    stats.main(["--author", "me", "--since", date])
            self.assertEqual(error.exception.code, 2)
            self.assertIn(message, stderr.getvalue())
            search.assert_not_called()

    def test_empty_or_malformed_since_does_not_trigger_unbounded_search(self):
        for date in ("", "20260203", "2026-2-03"):
            with self.subTest(date=date):
                self.assert_since_rejected(date, "--since must be YYYY-MM-DD")

    def test_invalid_calendar_dates_fail_before_search(self):
        for date in ("2026-02-29", "2026-04-31", "2026-13-01"):
            with self.subTest(date=date):
                self.assert_since_rejected(date, "--since must be a valid calendar date")

    def test_leap_day_scopes_both_searches(self):
        with patch.object(stats, "search", return_value=[]) as search, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(stats.main(["--author", "me", "--since", "2024-02-29"]), 0)
        self.assertEqual(search.call_count, 2)
        for call in search.call_args_list:
            self.assertIn("created:>=2024-02-29", call.args[0])


    def test_pages_through_read_only_search(self):
        calls = []

        def fake(command, **kwargs):
            calls.append(command)
            body = {"total_count": 3, "items": ITEMS[:2] if len(calls) == 1 else ITEMS[2:3]}
            return subprocess.CompletedProcess(command, 0, json.dumps(body), "")

        with patch.object(stats.subprocess, "run", side_effect=fake):
            found = stats.search("is:pr is:merged author:me")
        self.assertEqual(len(found), 3)
        self.assertEqual(calls[0][:6], ["gh", "api", "--hostname", "github.com", "--method", "GET"])
        self.assertIn("page=2", calls[1])

    def test_duplicate_identity_across_pages_is_not_complete(self):
        pages = [{"total_count": 3, "items": ITEMS[:2]},
                 {"total_count": 3, "items": [ITEMS[1]]}]
        with patch.object(stats.subprocess, "run", side_effect=[subprocess.CompletedProcess(["gh"], 0, json.dumps(p), "") for p in pages]):
            with self.assertRaisesRegex(stats.StatsError, "duplicate"):
                stats.search("q")

    def test_changed_total_during_pagination_is_not_complete(self):
        pages = [{"total_count": 3, "items": ITEMS[:2]},
                 {"total_count": 2, "items": []}]
        with patch.object(stats.subprocess, "run", side_effect=[subprocess.CompletedProcess(["gh"], 0, json.dumps(p), "") for p in pages]):
            with self.assertRaisesRegex(stats.StatsError, "changed"):
                stats.search("q")

    def test_incomplete_results_are_refused(self):
        body = json.dumps({"total_count": 5, "incomplete_results": True, "items": ITEMS[:2]})
        with patch.object(stats.subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 0, body, "")):
            with self.assertRaisesRegex(stats.StatsError, "incomplete"):
                stats.search("q")

    def test_an_empty_page_before_the_total_is_refused(self):
        pages = [{"total_count": 3, "items": ITEMS[:2]}, {"total_count": 3, "items": []}]
        with patch.object(stats.subprocess, "run", side_effect=[subprocess.CompletedProcess(["gh"], 0, json.dumps(p), "") for p in pages]):
            with self.assertRaisesRegex(stats.StatsError, "2 of 3"):
                stats.search("q")

    def test_output_is_decoded_as_utf8(self):
        body = json.dumps({"total_count": 0, "items": []})
        with patch.object(stats.subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 0, body, "")) as run:
            stats.search("q")
        self.assertEqual(run.call_args.kwargs.get("encoding"), "utf-8")

    def test_missing_gh_is_explained(self):
        with patch.object(stats.subprocess, "run", side_effect=FileNotFoundError("gh")):
            with self.assertRaisesRegex(stats.StatsError, "cli.github.com"):
                stats.search("q")

    def test_search_cap_is_reported(self):
        body = json.dumps({"total_count": 1500, "items": []})
        with patch.object(stats.subprocess, "run", return_value=subprocess.CompletedProcess(["gh"], 0, body, "")):
            with self.assertRaisesRegex(stats.StatsError, "1000"):
                stats.search("q")


class CliTests(unittest.TestCase):
    def test_lists_the_open_prs_older_than_the_slowest_merge(self):
        out = io.StringIO()
        old = [{"created_at": "2026-01-01T00:00:00Z", "repository_url": "https://api.github.com/repos/c/old", "number": 9},
               {"created_at": "2026-11-27T00:00:00Z", "repository_url": "https://api.github.com/repos/c/new", "number": 5}]
        real_datetime = stats.dt.datetime

        class FixedDateTime(real_datetime):
            @classmethod
            def now(cls, tz=None):
                return real_datetime(2026, 11, 28, tzinfo=stats.dt.timezone.utc)

        with patch.object(stats, "search", side_effect=[ITEMS, old]), patch.object(stats.dt, "datetime", FixedDateTime), contextlib.redirect_stdout(out):
            stats.main(["--author", "me", "--exclude-owner", "skip"])
        text = out.getvalue()
        self.assertIn("c/old#9", text)
        self.assertNotIn("c/new#5", text)
        self.assertIn(str(Path(stats.__file__).with_name("open_pr_triage.py")), text)

    def test_prints_summary(self):
        out = io.StringIO()
        with patch.object(stats, "search", side_effect=[ITEMS, []]), contextlib.redirect_stdout(out):
            self.assertEqual(stats.main(["--author", "me", "--exclude-owner", "skip"]), 0)
        self.assertIn("3 merged PRs in 2 repositories", out.getvalue())


if __name__ == "__main__":
    unittest.main()
