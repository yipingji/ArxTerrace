"""Citation counts with a fake Semantic Scholar and a temporary library."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import citation_counts as cc


class FakeScholar:
    """Answers batch and title-match requests like the Semantic Scholar Graph API."""
    def __init__(self, counts=None, titles=None, status=200):
        self.counts, self.titles, self.status, self.calls = counts or {}, titles or {}, status, []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.status != 200:
            return None
        if path.startswith("/graph/v1/paper/batch"):
            return [None if i not in self.counts else {"paperId": "x", "citationCount": self.counts[i]}
                    for i in body["ids"]]
        title = path.split("query=")[1].split("&")[0].replace("+", " ")
        from urllib.parse import unquote
        title = unquote(title)
        if title in self.titles:
            return {"data": [{"title": title + ".", "citationCount": self.titles[title]}]}
        return {}


def paper(key, title, doi=""):
    return {"id": key, "f": ["", title] + [""] * 11, "sources": {"doi": doi} if doi else {}}


class CountTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        sleep = patch.object(cc.time, "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)
        self.papers = [paper("a", "Attention Sinks"), paper("b", "Finch", doi="10.1162/tacl"),
                       paper("c", "Unknown Workshop Note"), paper("d", "Same arXiv twice")]
        self.ids = {"a": "2309.17453", "d": "2309.17453"}

    def test_one_batch_for_ids_and_title_match_for_the_rest(self):
        fake = FakeScholar({"ARXIV:2309.17453": 1500, "DOI:10.1162/tacl": 40}, {})
        with patch.object(cc, "_request", fake):
            self.assertEqual(cc.refresh(self.dir, self.papers, self.ids, now=1000), 3)
        batches = [c for c in fake.calls if c[1].startswith("/graph/v1/paper/batch")]
        self.assertEqual(len(batches), 1)
        self.assertEqual(batches[0][2], {"ids": ["ARXIV:2309.17453", "DOI:10.1162/tacl"]})
        cache = cc.read(self.dir)
        self.assertEqual({k: v["count"] for k, v in cache.items()}, {"a": 1500, "b": 40, "c": None, "d": 1500})

    def test_fresh_counts_are_reused_and_old_counts_survive_failures(self):
        with patch.object(cc, "_request", FakeScholar({"ARXIV:2309.17453": 10}, {"Finch": 5})):
            cc.refresh(self.dir, self.papers, self.ids, now=1000)
        quiet = FakeScholar()
        with patch.object(cc, "_request", quiet):
            cc.refresh(self.dir, self.papers, self.ids, now=1000 + 3600)
        self.assertEqual(quiet.calls, [])
        with patch.object(cc, "_request", FakeScholar(status=429)):
            cc.refresh(self.dir, self.papers, self.ids, now=1000 + cc.MAX_AGE + 1)
        self.assertEqual(cc.read(self.dir)["a"]["count"], 10)
        with patch.object(cc, "_request", FakeScholar({}, {})):
            cc.refresh(self.dir, self.papers, self.ids, force=True, now=5)
        self.assertEqual(cc.read(self.dir)["a"]["count"], 10, "a later miss keeps a known count")

    def test_corrupt_cache_is_ignored(self):
        (self.dir / cc.FILE).write_text("{not json")
        self.assertEqual(cc.read(self.dir), {})
        (self.dir / cc.FILE).write_text(json.dumps({"a": {"count": "many", "updated": 1}, "b": {"count": 3, "updated": 1}}))
        self.assertEqual(cc.read(self.dir), {"b": {"count": 3, "updated": 1}})


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = root = Path(folder.name)
        patcher = patch.multiple(app, DATA=root, events=root / "events", book=root / "papers.xlsx",
                                 stamp=root / "stamp", OFFLINE=True, ROOT="", REMOTE="", BOOK_ID="",
                                 sync_info=dict(status="offline", syncState="offline", lastSync=None),
                                 wake=threading.Event())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.key = app.save(dict(new=["Cedar", "https://arxiv.org/abs/2403.01234v2"]))
        before = list((root / "events").iterdir())
        self.events = len(before)

    def test_counts_show_in_the_api_without_touching_synced_records(self):
        fake = FakeScholar({"ARXIV:2403.01234": 42})
        with patch.object(cc, "_request", fake):
            self.assertEqual(app.refresh_citations(), dict(papers=1, counted=1))
        item = app.api()["items"][0]
        self.assertEqual(item["citations"], 42)
        self.assertEqual(len(list((self.root / "events").iterdir())), self.events)
        self.assertTrue((self.root / cc.FILE).is_file())

    def test_refreshes_do_not_overlap(self):
        app.citing.acquire()
        try:
            with self.assertRaisesRegex(ValueError, "正在更新"):
                app.refresh_citations()
        finally:
            app.citing.release()


if __name__ == "__main__":
    unittest.main()
