"""Local PDF copies for highlighting, with synthetic files and no real viewer or network."""
import base64
import json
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


class FolderRemote:
    """A remote backed by a local folder, reporting hashes the way rclone lsjson does."""
    def __init__(self, folder, kinds=("md5",)):
        self.folder, self.kinds, self.puts, self.gets = Path(folder), kinds, [], []

    def list(self):
        return {p.name: {k: paper_pdf.HASHES[k](p.read_bytes()).hexdigest() for k in self.kinds}
                for p in self.folder.iterdir()}

    def get(self, name, dst):
        self.gets.append(name)
        Path(dst).write_bytes((self.folder / name).read_bytes())

    def put(self, src, name):
        self.puts.append(name)
        (self.folder / name).write_bytes(Path(src).read_bytes())


class PdfSyncTests(unittest.TestCase):
    """Two computers sharing one remote folder."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.a, self.b, cloud = root / "a", root / "b", root / "cloud"
        for d in (self.a, self.b, cloud):
            d.mkdir()
        self.remote = FolderRemote(cloud)
        self.name = "a" * 64 + ".pdf"

    def pdf(self, computer, content=None):
        file = computer / "pdfs" / self.name
        if content is None:
            return file.read_bytes() if file.exists() else None
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(content)
        # Move the clock forward so the cached hash is never reused for new content.
        later = file.stat().st_mtime_ns + 10**9
        os.utime(file, ns=(later, later))

    def test_new_copy_and_highlights_travel_both_ways(self):
        self.pdf(self.a, b"%PDF- original")
        self.assertEqual(paper_pdf.sync(self.a, self.remote), 0)
        paper_pdf.sync(self.b, self.remote)
        self.assertEqual(self.pdf(self.b), b"%PDF- original")
        self.pdf(self.b, b"%PDF- original + highlights on b")
        paper_pdf.sync(self.b, self.remote)
        paper_pdf.sync(self.a, self.remote)
        self.assertEqual(self.pdf(self.a), b"%PDF- original + highlights on b")
        self.remote.puts.clear(), self.remote.gets.clear()
        for computer in (self.a, self.b):
            self.assertEqual(paper_pdf.sync(computer, self.remote), 0)
        self.assertEqual((self.remote.puts, self.remote.gets), ([], []))

    def test_edits_on_both_computers_keep_every_version(self):
        self.pdf(self.a, b"%PDF- original")
        paper_pdf.sync(self.a, self.remote)
        paper_pdf.sync(self.b, self.remote)
        self.pdf(self.a, b"%PDF- highlights on a")
        self.pdf(self.b, b"%PDF- highlights on b")
        paper_pdf.sync(self.a, self.remote)
        self.assertEqual(paper_pdf.sync(self.b, self.remote), 1)
        self.assertEqual(self.pdf(self.b), b"%PDF- highlights on b")
        kept = list((self.b / "pdfs" / "conflicts").iterdir())
        self.assertEqual([p.read_bytes() for p in kept], [b"%PDF- highlights on a"])
        paper_pdf.sync(self.a, self.remote)
        self.assertEqual(self.pdf(self.a), b"%PDF- highlights on b")
        self.assertNotIn(self.name, {p.name for p in (self.b / "pdfs" / "conflicts").iterdir()})

    def test_never_deletes_and_ignores_foreign_or_invalid_files(self):
        self.pdf(self.a, b"%PDF- original")
        paper_pdf.sync(self.a, self.remote)
        (self.remote.folder / "notes.txt").write_text("other files are left alone")
        (self.remote.folder / self.name).unlink()
        paper_pdf.sync(self.a, self.remote)
        self.assertEqual(self.pdf(self.a), b"%PDF- original")
        self.assertEqual(self.remote.puts, [self.name, self.name])
        self.assertNotIn("notes.txt", {p.name for p in (self.a / "pdfs").iterdir()})
        (self.remote.folder / ("b" * 64 + ".pdf")).write_bytes(b"<html>not a pdf")
        with self.assertRaisesRegex(ValueError, "无效"):
            paper_pdf.sync(self.b, self.remote)
        self.assertFalse((self.b / "pdfs" / ("b" * 64 + ".pdf")).exists())
        self.assertEqual([p.name for p in (self.b / "pdfs").iterdir() if p.suffix == ".part"], [])

    def test_remote_without_a_supported_hash_is_refused(self):
        self.pdf(self.a, b"%PDF- original")
        paper_pdf.sync(self.a, self.remote)
        with self.assertRaisesRegex(ValueError, "校验"):
            paper_pdf.sync(self.b, FolderRemote(self.remote.folder, kinds=()))
        self.assertIsNone(self.pdf(self.b))
        self.assertEqual(paper_pdf.sync(self.b, FolderRemote(self.remote.folder, ("sha1",))), 0)
        self.assertEqual(self.pdf(self.b), b"%PDF- original")

    def test_rclone_listing_and_transfers(self):
        calls = []

        def rc(*args, timeout=100):
            calls.append((args, timeout))
            if args[0] == "lsjson":
                return json.dumps([{"Name": self.name, "IsDir": False, "Hashes": {"MD5": "x"}},
                                   {"Name": "sub", "IsDir": True}]).encode()
            return b""
        with patch.object(app, "rc", side_effect=rc):
            remote = app.PdfRemote("drive:ArxTerrace/pdfs")
            self.assertEqual(remote.list(), {self.name: {"md5": "x"}})
            remote.put("/tmp/x.pdf", self.name)
            remote.get(self.name, "/tmp/y.part")
        self.assertEqual(calls[1], (("copyto", "/tmp/x.pdf", f"drive:ArxTerrace/pdfs/{self.name}",
                                     "--ignore-times"), 600))
        missing = app.subprocess.CalledProcessError(3, "rclone")
        with patch.object(app, "rc", side_effect=missing):
            self.assertEqual(app.PdfRemote("drive:x").list(), {})


if __name__ == "__main__":
    unittest.main()
