import unittest
from upstream import gate, progress as summarize


def progress(rows):
    return summarize(rows, {"login": "tester", "id": 99})


def receipt():
    heads = dict(X="abc", Y="def")
    return dict(base="mainsha", brief="issue and criteria digest", winner="X", tested="abc",
                runs=[dict(label=k, head=v, tree=k, agent=k, base="mainsha", brief="issue and criteria digest",
                           red="baseline.log", green="fix.log") for k, v in heads.items()],
                rounds=[[dict(reviewer=i, heads=heads.copy(), bugs=[], approve="X", unresolved=False)
                         for i in ("A", "B")]], rules="guide", overlap="search", neighbor="log",
                tests="log", lint="log", build="log", ci="local equivalent", selection="smaller")


class Evidence(unittest.TestCase):
    def test_review(self):
        gate(receipt())
        for change in [
            lambda x: x["runs"].pop(),
            lambda x: x["runs"][0].update(tree="Y"),
            lambda x: x["runs"][0].update(brief="different"),
            lambda x: x["runs"][0].update(red=""),
            lambda x: x.update(tested="old"),
            lambda x: x.update(rounds=x["rounds"] * 3),
            lambda x: x["rounds"][0].pop(),
            lambda x: x["rounds"][0][0].update(reviewer="Y"),
            lambda x: x["rounds"][0][0].update(bugs=[dict(command="", expected="a", actual="b")]),
            lambda x: x["rounds"][0][0]["heads"].pop("Y"),
            lambda x: x["rounds"][0][0]["heads"].update(X="old"),
            lambda x: x["rounds"][0][0].update(unresolved=True),
            lambda x: x.update(ci="")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                data = receipt()
                change(data)
                gate(data)

    def test_credit(self):
        url = "https://api.github.com/repos/org/tool"
        repo = dict(id=1, full_name="Org/Tool", url=url, fork=False, owner=dict(id=42))
        user = dict(id=99, login="tester")
        row = dict(repo=repo, observed="UTC snapshot", source=url+"/contributors?per_page=100&page=1",
                   page=1, contributors=[], pr=dict(merged_at="timestamp", user=user, number=3,
                   base=dict(repo=repo), html_url="https://github.com/org/tool/pull/3"))
        self.assertEqual(progress([row]), dict(merged_prs=1, verified_external_ids=[], verified=0))
        row["contributors"] = [user]
        self.assertEqual(progress([row, row])["verified"], 1)
        self.assertEqual(progress([row, row])["merged_prs"], 1)
        for extra in (dict(fork=True), dict(owner=user)):
            self.assertEqual(progress([dict(row, repo=dict(repo, **extra))])["verified"], 0)
        with self.assertRaises(ValueError):
            progress([dict(row, source="wrong")])
        with self.assertRaises(ValueError):
            progress([dict(row, pr=dict(row["pr"], number=5))])
        with self.assertRaises(ValueError):
            progress([row, dict(row, repo=dict(repo, id=2), pr=None)])

    def test_review_replays(self):
        data = receipt()
        data["runs"][1]["head"] = "abc"
        for review in data["rounds"][0]:
            review["heads"]["Y"] = "abc"
        with self.assertRaises(ValueError):
            gate(data)
        for field in ("red", "unresolved"):
            data = receipt()
            if field == "red":
                data["runs"][0]["red"] = " "
            else:
                data["rounds"][0][0]["unresolved"] = ""
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate(data)
