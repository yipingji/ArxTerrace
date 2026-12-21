"""Venue labels from author statements and DBLP, with no network access."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import venues
from arxiv_import import _metadata


class TextTests(unittest.TestCase):
    def test_affirmative_statements_become_short_labels(self):
        cases = {
            "Accepted at ICLR 2025 (oral)": "ICLR 2025",
            "NeurIPS'24 camera ready": "NeurIPS 2024",
            "Published at NIPS 2017": "NeurIPS 2017",
            "Findings of EMNLP 2024": "EMNLP 2024 Findings",
            "ICML 2024 Workshop on Efficient Systems": "ICML 2024 Workshop",
            "Published in Transactions on Machine Learning Research (01/2025)": "TMLR 2025",
            "In the 2023 Conference on Neural Information Processing Systems": "NeurIPS 2023",
            "Code: https://github.com/example; ACL 2024 main conference": "ACL 2024",
            "CVPR 2024 Highlight": "CVPR 2024",
        }
        for text, expected in cases.items():
            self.assertEqual(venues.from_text(text), expected, text)

    def test_unpublished_or_ambiguous_statements_are_ignored(self):
        for text in ["", None, "Submitted to ICML 2025", "Under review at ICLR 2026", "10 pages, 3 figures",
                     "the acl anthology 2023", "Extended version of our ICML 2023 paper", "ICLR 2025?",
                     "We evaluate on ICLR reviews", "Preprint. Accepted at NeurIPS"]:
            self.assertEqual(venues.from_text(text), "", text)

    def test_labels_for_display(self):
        self.assertEqual(venues.label("arXiv 预印本"), "")
        self.assertEqual(venues.label(""), "")
        self.assertEqual(venues.label("Accepted to ICLR 2026 as an Oral presentation"), "ICLR 2026")
        self.assertEqual(venues.label("Nature Machine Intelligence"), "Nature Machine Intelligence")
        self.assertEqual(venues.label("x" * 41), "")

    def test_journal_reference_on_arxiv(self):
        page = """<html><head><meta name="citation_title" content="Gated Mixing">
        <meta name="citation_arxiv_id" content="2401.00001"><meta name="citation_date" content="2024/01/01">
        <meta name="citation_author" content="Demo, Test"><meta name="citation_abstract" content="x">
        </head><body><td class="tablecell comments">12 pages</td>
        <td class="tablecell jref">Transactions on Machine Learning Research, 2024</td></body></html>"""
        self.assertEqual(_metadata("2401.00001", page.encode())["venue"], "TMLR 2024")


class Response:
    def __init__(self, status, body):
        self.status, self.body = status, body

    def read(self, limit):
        return self.body


def dblp(*hits, status=200):
    body = json.dumps({"result": {"hits": {"hit": [{"info": h} for h in hits]}}}).encode()

    class Connection:
        requests = []

        def __init__(self, host, timeout):
            assert host == "dblp.org"

        def request(self, method, path, headers):
            Connection.requests.append(path)

        def getresponse(self):
            return Response(status, body)

        def close(self):
            pass
    return Connection


class DblpTests(unittest.TestCase):
    def setUp(self):
        sleep = patch.object(venues.time, "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def lookup(self, connection, title="Gated Residual Mixing"):
        with patch.object(venues, "HTTPSConnection", connection):
            return venues.from_dblp(title)

    def test_exact_title_published_version_wins_over_corr(self):
        conn = dblp(dict(title="Gated Residual Mixing.", venue="CoRR", year="2024", type="Informal Publications"),
                    dict(title="Gated Residual Mixing for Vision.", venue="CVPR", year="2024",
                         type="Conference and Workshop Papers"),
                    dict(title="Gated residual mixing.", venue="ACL (1)", year="2024",
                         type="Conference and Workshop Papers"))
        self.assertEqual(self.lookup(conn), "ACL 2024")
        self.assertIn("q=Gated+Residual+Mixing", conn.requests[0])

    def test_journals_findings_and_lists(self):
        cases = [("Trans. Mach. Learn. Res.", "Journal Articles", "TMLR 2025"),
                 ("EMNLP (Findings)", "Conference and Workshop Papers", "EMNLP 2025 Findings"),
                 (["NeurIPS", "Other"], "Conference and Workshop Papers", "NeurIPS 2025")]
        for venue, kind, expected in cases:
            conn = dblp(dict(title="Gated Residual Mixing", venue=venue, year="2025", type=kind))
            self.assertEqual(self.lookup(conn), expected)

    def test_failures_never_raise(self):
        self.assertEqual(self.lookup(dblp(status=503)), "")
        self.assertEqual(self.lookup(dblp(dict(title="Gated Residual Mixing", venue="CoRR", year="2024",
                                               type="Informal Publications"))), "")

        class Broken:
            def __init__(self, *args, **kwargs):
                raise OSError("offline")
        self.assertEqual(self.lookup(Broken), "")
        self.assertEqual(self.lookup(dblp(), title="  "), "")


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        patcher = patch.multiple(app, DATA=root, events=root / "events", book=root / "papers.xlsx",
                                 stamp=root / "stamp", OFFLINE=True, ROOT="", REMOTE="", BOOK_ID="",
                                 sync_info=dict(status="offline", syncState="offline", lastSync=None),
                                 wake=threading.Event())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.arxiv = app.save(dict(new=["Cedar", "https://arxiv.org/abs/2403.01234v2"],
                                   changes=dict(note="private notes", state="在读")))
        self.manual = app.save(dict(new=["Other", "https://example.org/other"]))

    def request(self, key, **options):
        return dict(id=key, rev=app.snapshot()[0][key]["rev"], **options)

    def test_fills_preprints_and_keeps_other_fields(self):
        with patch.object(app, "fetch_arxiv", return_value=dict(venue="")) as arxiv, \
                patch.object(venues, "from_dblp", return_value="ICLR 2025") as lookup:
            result = app.find_venue(self.request(self.arxiv))
        arxiv.assert_called_once_with("2403.01234")
        lookup.assert_called_once_with("Cedar")
        self.assertEqual((result["venue"], result["changed"]), ("ICLR 2025", True))
        paper = app.snapshot()[0][self.arxiv]
        self.assertEqual((paper["f"][4], paper["note"], paper["state"]), ("ICLR 2025", "private notes", "在读"))
        item = next(p for p in app.api()["items"] if p["id"] == self.arxiv)
        self.assertEqual(item["venue"], "ICLR 2025")

    def test_author_statement_beats_dblp_and_manual_venue_is_kept(self):
        with patch.object(app, "fetch_arxiv", return_value=dict(venue="Accepted to ICML 2024 as an oral")), \
                patch.object(venues, "from_dblp", side_effect=AssertionError("not needed")):
            app.find_venue(self.request(self.arxiv))
        self.assertIn("Oral", next(p for p in app.api()["items"] if p["id"] == self.arxiv)["presentations"])
        with patch.object(app, "fetch_arxiv", side_effect=AssertionError("kept")):
            result = app.find_venue(self.request(self.arxiv))
        self.assertEqual((result["venue"], result["changed"]), ("ICML 2024", False))

    def test_nothing_found_or_stale_request_changes_nothing(self):
        before = app.snapshot()[0]
        with patch.object(venues, "from_dblp", return_value=""):
            self.assertFalse(app.find_venue(self.request(self.manual))["changed"])
        stale = self.request(self.manual)
        app.save(dict(stale, changes=dict(note="newer")))
        with self.assertRaises(app.Conflict):
            app.find_venue(stale)
        for bad in (dict(id="x", rev="1"), dict(self.request(self.manual), force="yes")):
            with self.assertRaises(ValueError):
                app.find_venue(bad)
        self.assertEqual(app.snapshot()[0][self.arxiv], before[self.arxiv])

    def test_import_asks_dblp_only_when_arxiv_has_no_venue(self):
        info = dict(title="Fresh", authors="A", date="2024-01-01", abstract="x")
        with patch.object(app, "fetch_arxiv", return_value=dict(info)), \
                patch.object(venues, "from_dblp", return_value="NeurIPS 2024") as lookup:
            key = app.import_paper("2405.00001")["id"]
        lookup.assert_called_once_with("Fresh")
        self.assertEqual(app.snapshot()[0][key]["f"][4], "NeurIPS 2024")
        with patch.object(app, "fetch_arxiv", return_value=dict(info, venue="CVPR 2024")), \
                patch.object(venues, "from_dblp", side_effect=AssertionError("not needed")):
            key = app.import_paper("2405.00002")["id"]
        self.assertEqual(app.snapshot()[0][key]["f"][4], "CVPR 2024")


if __name__ == "__main__":
    unittest.main()
