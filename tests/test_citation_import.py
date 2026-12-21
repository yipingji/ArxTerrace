"""Test file previews, identity checks and one-event commits in an isolated library."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
import citation_import as citations


class CitationImportTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        data = Path(directory.name)
        self.events = data / "events"
        profile = patch.multiple(app, DATA=data, events=self.events, book=data / "papers.xlsx", OFFLINE=True,
                                 sync_info={"demo": True, "syncState": "offline"})
        profile.start()
        self.addCleanup(profile.stop)
        no_arxiv = patch.object(app, "fetch_arxiv", side_effect=AssertionError("unexpected network request"))
        no_arxiv.start()
        self.addCleanup(no_arxiv.stop)

    def test_preview_and_select_for_single_atomic_write(self):
        request = dict(format="csv", text=(
            "\ufeffTitle,DOI,URL,Abstract Note,Manual Tags,Notes,File Attachments\r\n"
            "Video KV Cache Compression,doi:10.1234/Sun,https://example.org/paper,"
            "We evaluate on VideoMME.,Reader tag; Oral,secret,/private/path\r\n"
            "Alternate title,https://doi.org/10.1234/sun,,,,,\r\n"
            "Skip me,,,,,,\r\n"
            ",10.1234/untitled,,,,,\r\n"
            "Other study,10.1234/paper2,,,,,\r\n"))
        preview = app.import_file(request)
        self.assertEqual([r["state"] for r in preview["rows"]], ["new", "duplicate", "new", "invalid", "new"])
        self.assertFalse(self.events.exists())
        self.assertFalse(preview["syncEnabled"])
        self.assertNotIn("secret", str(preview))
        result = app.import_file(dict(request, selected=[0, 4]))
        self.assertEqual(result["skipped"], 0)
        self.assertEqual(len(list(self.events.glob("*.json"))), 1)
        first, last = app.api()["items"]
        self.assertEqual(result["ids"], [first["id"], last["id"]])
        self.assertEqual(first["f"][11], "https://example.org/paper")
        self.assertEqual(first["sources"]["doi"], "10.1234/Sun")
        self.assertEqual(first["abstract"], "We evaluate on VideoMME.")
        self.assertIn("KV Cache 压缩", first["autoGroups"])
        self.assertIn("VideoMME", first["datasets"])
        self.assertIn("Reader tag", first["tags"])
        self.assertEqual(first["presentations"], ["Oral"])
        self.assertEqual(last["f"][11], "https://doi.org/10.1234/paper2")
        self.assertNotIn("/private/path", str(first))
        self.assertEqual(app.snapshot()[1], 0)

    def test_multiple_identifiers_and_same_title_across_formats(self):
        app.import_file(dict(format="bib", text="""@article{test, title={One study},
            url={https://example.org/paper}, eprint={2311.01111v3}, doi={10.1234/Study}}""", selected=[0]))
        self.assertFalse(app.import_paper("2311.01111v2")["created"])
        for field in ("UR  - https://arxiv.org/pdf/2311.01111v1.pdf",
                      "UR  - https://EXAMPLE.org/paper/#page2", "DO  - 10.1234/study",
                      "DO  - 10.48550/arXiv.2311.01111"):
            request = dict(format="ris", text=f"TY  - JOUR\nTI  - New name\n{field}\nER  -\n")
            self.assertEqual(app.import_file(request)["rows"][0]["state"], "existing")
        request = dict(format="csv", text="Title\n  ONE   study ")
        self.assertEqual(app.import_file(request)["rows"][0]["state"], "existing")
        self.assertEqual(len(app.library()), 1)

    def test_distinct_identifiers_with_the_same_title(self):
        req = dict(format="csv", text="Title,DOI\nReport,10.1234/a\nReport,10.1234/b\nREPORT,")
        self.assertEqual([r["state"] for r in app.import_file(req)["rows"]], ["new", "new", "duplicate"])
        self.assertEqual(len(app.import_file(dict(req, selected=[0, 1]))["ids"]), 2)
        self.assertEqual(len(app.library()), 2)

    def test_check_again_after_a_concurrent_add_preserving_personal_data(self):
        request = dict(format="ris", text="TY  - JOUR\nTI  - Saved\nER  -\n"
                       "TY  - JOUR\nTI  - Second\nDA  - 2024/2/3/\nER  -\n")
        self.assertEqual([row["state"] for row in app.import_file(request)["rows"]], ["new", "new"])
        app.save(dict(new=["Saved", ""], changes=dict(note="keep", star=True, state="已读", tags=["test"])))
        original = app.library()[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(app.import_file, [dict(request, selected=[0, 1])] * 2))
        self.assertCountEqual([result["skipped"] for result in results], [1, 2])
        old, new = app.library()
        self.assertEqual(old, original)
        self.assertEqual(new["f"][3], "2024-02-03")
        self.assertEqual(len(list(self.events.glob("*.json"))), 2)

    def test_reject_unknown_format_oversize_and_invalid_selection(self):
        for fmt, text in [("csv", "No title column"), ("bib", ""), ("xls", "test"), ("ris", "not RIS"),
                          ("csv", "Title\n" + "x\n" * (citations.MAX_ROWS + 1)),
                          ("csv", "Title\n" + "x" * citations.MAX_BYTES), ("csv", "Title\n\x00")]:
            with self.assertRaises(ValueError):
                app.import_file(dict(format=fmt, text=text))
        for selected in [None, [], [0, 0], True, [True], ["0"], [-1], [1]]:
            with self.assertRaises(ValueError):
                app.import_file(dict(format="csv", text="Title\nTest", selected=selected))
        self.assertFalse(self.events.exists())

    def test_no_local_or_credential_links_and_bad_rows_are_skipped(self):
        rows = citations.parse_file("csv", "Title,URL\nA,https://user:secret@example.org/\nB,file:///tmp/test.pdf\n"
                                    "C,javascript:alert(1)\nD,https://[bad\n")
        self.assertEqual([row["url"] for row in rows], [""] * 4)
        result = app.import_file(dict(format="bib", text="@misc{bad,year=2020}", selected=[0]))
        self.assertEqual(result, dict(ids=[], skipped=1))
        self.assertFalse(self.events.exists())
