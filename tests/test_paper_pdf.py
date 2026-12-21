"""Local PDF copies for highlighting, with synthetic files and no real viewer or network."""
import base64
import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import gpt
import paper_pdf
import paper_text
from test_deep_read import PAGES, completion

ARXIV = b"%PDF-1.7 synthetic arXiv copy"
UPLOAD = b"%PDF-1.4 synthetic upload"


def encoded(content):
    return base64.b64encode(content).decode()


class PdfTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = root = Path(folder.name)

        def start(patcher):
            obj = patcher.start()
            self.addCleanup(patcher.stop)
            return obj

        start(patch.multiple(app, DATA=root, events=root/"events", book=root/"papers.xlsx",
                             stamp=root/"stamp", OFFLINE=True, ROOT="", REMOTE="", BOOK_ID="",
                             sync_info=dict(status="offline", syncState="offline", lastSync=None),
                             wake=threading.Event()))
        self.download = start(patch.object(paper_text, "download", return_value=ARXIV))
        self.popen = start(patch.object(paper_pdf.subprocess, "Popen"))
        start(patch.object(paper_pdf.shutil, "which", return_value="/usr/bin/open"))
        self.arxiv = app.save(dict(new=["Cedar", "https://arxiv.org/abs/2403.01234v2"],
                                   changes=dict(note="private notes")))
        self.other = app.save(dict(new=["Separate title", "https://example.org/other"]))

    def file(self, key=None):
        return paper_pdf.path(self.root, key or self.arxiv)

    def test_download_keeps_a_private_copy_and_marks_the_paper(self):
        result = app.pdf_action(dict(id=self.arxiv, action="save"))
        self.assertEqual(result, dict(id=self.arxiv, hasPdf=True, size=len(ARXIV)))
        self.download.assert_called_once_with("https://arxiv.org/pdf/2403.01234v2")
        self.assertEqual(self.file().read_bytes(), ARXIV)
        self.assertEqual(stat.S_IMODE(self.file().stat().st_mode) & 0o077, 0)
        self.assertEqual([p.name for p in self.file().parent.iterdir()], [self.arxiv + ".pdf"])
        items = {p["id"]: p for p in app.api()["items"]}
        self.assertTrue(items[self.arxiv]["hasPdf"])
        self.assertNotIn("hasPdf", items[self.other])

    def test_existing_copy_with_highlights_is_only_replaced_on_request(self):
        app.pdf_action(dict(id=self.arxiv, action="save"))
        annotated = ARXIV + b" highlights"
        self.file().write_bytes(annotated)
        for req in (dict(action="save"), dict(action="save", pdf=encoded(UPLOAD))):
            with self.assertRaisesRegex(ValueError, "高亮"):
                app.pdf_action(dict(req, id=self.arxiv))
        self.assertEqual(self.file().read_bytes(), annotated)
        self.assertEqual(self.download.call_count, 1)
        app.pdf_action(dict(id=self.arxiv, action="save", pdf=encoded(UPLOAD), replace=True))
        self.assertEqual(self.file().read_bytes(), UPLOAD)

    def test_store_never_overwrites_a_copy_that_appears_meanwhile(self):
        self.file().parent.mkdir(parents=True)
        self.file().write_bytes(b"%PDF- annotated")
        with self.assertRaisesRegex(ValueError, "高亮"):
            paper_pdf.store(self.root, self.arxiv, UPLOAD)
        self.assertEqual(self.file().read_bytes(), b"%PDF- annotated")
        self.assertEqual(len(list(self.file().parent.iterdir())), 1)

    def test_rejects_invalid_uploads_and_requests_without_writing(self):
        bad = [dict(id=self.other, action="save"),
               dict(id=self.other, action="save", pdf=encoded(b"<html>not a pdf")),
               dict(id=self.other, action="save", pdf="!not-base64!"),
               dict(id=self.other, action="save", pdf=""),
               dict(id=self.other, action="save", pdf=encoded(UPLOAD), replace="yes"),
               dict(id=self.other, action="delete"),
               dict(id="../../etc/passwd", action="open"),
               dict(id=self.other, action="open")]
        for req in bad:
            with self.subTest(req=req), self.assertRaises(ValueError):
                app.pdf_action(req)
        with self.assertRaises(app.Conflict):
            app.pdf_action(dict(id="0" * 64, action="save", pdf=encoded(UPLOAD)))
        self.assertFalse((self.root / "pdfs").exists() and any((self.root / "pdfs").iterdir()))
        self.download.assert_not_called()
        self.popen.assert_not_called()

    def test_upload_without_arxiv_source_and_demo_never_downloads(self):
        app.pdf_action(dict(id=self.other, action="save", pdf=encoded(UPLOAD)))
        self.assertEqual(self.file(self.other).read_bytes(), UPLOAD)
        with patch.dict(app.sync_info, demo=True), self.assertRaisesRegex(ValueError, "演示库"):
            app.pdf_action(dict(id=self.arxiv, action="save"))
        self.download.assert_not_called()

    def test_opens_in_the_desktop_app_or_reveals_the_file(self):
        app.pdf_action(dict(id=self.arxiv, action="save"))
        target = str(self.file())
        cases = [("darwin", {}, "open", ["open", target]),
                 ("darwin", {"ARXTERRACE_PDF_APP": "Skim"}, "open", ["open", "-a", "Skim", target]),
                 ("darwin", {}, "reveal", ["open", "-R", target]),
                 ("linux", {}, "open", ["xdg-open", target]),
                 ("linux", {}, "reveal", ["xdg-open", str(self.file().parent)])]
        for platform, env, action, cmd in cases:
            with self.subTest(platform=platform, action=action, env=env):
                self.popen.reset_mock()
                with patch.object(paper_pdf.sys, "platform", platform), patch.dict(os.environ):
                    os.environ.pop("ARXTERRACE_PDF_APP", None)
                    os.environ.update(env)
                    app.pdf_action(dict(id=self.arxiv, action=action))
                self.assertEqual(self.popen.call_args.args[0], cmd)
                self.assertTrue(self.popen.call_args.kwargs["start_new_session"])
        with patch.object(paper_pdf.shutil, "which", return_value=None), \
                self.assertRaisesRegex(ValueError, "找不到"):
            app.pdf_action(dict(id=self.arxiv, action="open"))

    def test_deep_read_uses_the_saved_copy_instead_of_downloading(self):
        app.pdf_action(dict(id=self.arxiv, action="save"))
        with patch.object(gpt, "chat_enabled", return_value=True), \
                patch.object(gpt, "run_chat", return_value=completion(keywords=[])), \
                patch.object(paper_text, "read_pages", side_effect=AssertionError("downloaded")), \
                patch.object(paper_text, "extract_pages", return_value=PAGES) as extract:
            rev = app.snapshot()[0][self.arxiv]["rev"]
            report = app.read_paper(dict(id=self.arxiv, rev=rev))
        extract.assert_called_once_with(ARXIV)
        self.assertTrue(report["localCopy"])
        self.assertFalse(report["manual"])
        self.assertEqual(self.download.call_count, 1)


if __name__ == "__main__":
    unittest.main()
