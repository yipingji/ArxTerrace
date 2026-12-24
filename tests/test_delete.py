"""Deleting papers, and PDFs that follow papers in and out of the library."""
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import paper_pdf
import paper_text
from test_paper_pdf import ARXIV, FolderRemote

URL = "https://arxiv.org/abs/2403.01234"


class DeleteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = root = Path(folder.name) / "lib"
        self.trash = Path(folder.name) / "Trash"
        self.trash.mkdir()

        def start(patcher):
            obj = patcher.start()
            self.addCleanup(patcher.stop)
            return obj

        start(patch.multiple(app, DATA=root, events=root/"events", book=root/"papers.xlsx",
                             stamp=root/"stamp", OFFLINE=True, ROOT="", REMOTE="", BOOK_ID="",
                             sync_info=dict(status="offline", syncState="offline", lastSync=None),
                             wake=threading.Event(), pdf_queue=queue.Queue(), AUTO_PDF=True))
        self.download = start(patch.object(paper_text, "download", return_value=ARXIV))
        start(patch.object(paper_pdf, "_trash_dir", return_value=self.trash))
        self.key = app.save(dict(new=["Cedar", URL], changes=dict(note="private notes")))
        self.other = app.save(dict(new=["Other", "https://example.org/other"]))

    def ids(self):
        return {p["id"] for p in app.api()["items"]}

    def delete(self, *keys):
        papers = app.snapshot()[0]
        return app.save_batch([dict(id=k, rev=papers[k]["rev"], changes=dict(deleted=True)) for k in keys])

    def drain(self):
        """Run the background downloader on everything queued so far."""
        items = []
        while not app.pdf_queue.empty():
            items.append(app.pdf_queue.get_nowait())

        class Once:
            def get(self):
                if not items:
                    raise StopIteration
                return items.pop(0)
        with patch.object(app.time, "sleep"), patch.object(app, "pdf_queue", Once()):
            try:
                app.pdf_loop()
            except StopIteration:
                pass

    def test_new_arxiv_papers_download_in_the_background(self):
        self.drain()
        self.download.assert_called_once_with("https://arxiv.org/pdf/2403.01234")
        self.assertEqual(paper_pdf.find(self.root, self.key).read_bytes(), ARXIV)
        self.assertIsNone(paper_pdf.find(self.root, self.other))     # no arXiv source
        app.pdf_queue.put(self.key)
        self.drain()
        self.assertEqual(self.download.call_count, 1)                # never replaced

    def test_auto_download_can_be_turned_off_and_failures_are_ignored(self):
        with patch.object(app, "AUTO_PDF", False):
            app.save(dict(new=["Quiet", "https://arxiv.org/abs/2401.00001"]))
        self.assertEqual(app.pdf_queue.qsize(), 2)                    # only the setUp papers
        self.download.side_effect = ValueError("offline")
        with self.assertLogs(level="WARNING"):
            self.drain()
        self.assertIsNone(paper_pdf.find(self.root, self.key))

    def test_backfill_queues_only_papers_without_a_copy(self):
        self.drain()
        app.save(dict(new=["Later", "https://arxiv.org/abs/2401.00002"]))
        app.pdf_queue = queue.Queue()
        self.assertEqual(app.missing_pdfs(), dict(queued=1, papers=3))

    def test_deleting_hides_the_paper_and_moves_its_pdf_to_the_trash(self):
        self.drain()
        self.delete(self.key)
        self.assertEqual(self.ids(), {self.other})
        self.assertIsNone(paper_pdf.find(self.root, self.key))
        self.assertFalse((self.root / "pdfs" / self.key).exists())
        self.assertEqual([p.read_bytes() for p in self.trash.iterdir()], [ARXIV])
        self.assertEqual([p.name for p in self.trash.iterdir()], ["Cedar.pdf"])
        with self.assertRaises(app.Conflict):                        # cannot edit a deleted paper
            app.save(dict(id=self.key, rev="", changes=dict(star=True)))

    def test_undo_restores_notes_and_downloads_the_pdf_again(self):
        self.delete(self.key, self.other)
        self.assertEqual(self.ids(), set())
        app.save_batch([dict(id=k, changes=dict(deleted=False)) for k in (self.key, self.other)])
        self.assertEqual(self.ids(), {self.key, self.other})
        self.assertEqual(app.snapshot()[0][self.key]["note"], "private notes")
        self.assertIn(self.key, list(app.pdf_queue.queue))

    def test_adding_a_deleted_paper_again_brings_it_back(self):
        self.delete(self.key)
        again = app.save(dict(new=["Cedar", URL]))
        self.assertEqual(again, self.key)
        self.assertIn(self.key, self.ids())

    def test_deletion_cannot_be_combined_or_faked(self):
        rev = app.snapshot()[0][self.key]["rev"]
        for changes in (dict(deleted=True, star=True), dict(deleted="yes")):
            with self.assertRaises(ValueError):
                app.save(dict(id=self.key, rev=rev, changes=changes))
        with self.assertRaises(app.Conflict):                        # restoring a live paper
            app.save(dict(id=self.key, changes=dict(deleted=False)))
        self.assertIn(self.key, self.ids())


class DeleteSyncTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.a, self.b, cloud = root / "a", root / "b", root / "cloud"
        for d in (self.a, self.b, cloud):
            d.mkdir()
        self.remote = FolderRemote(cloud)
        self.remote.deletes = []
        self.remote.delete = lambda name: (self.remote.deletes.append(name),
                                           (cloud / name).unlink())
        self.key = "c" * 64
        patcher = patch.object(paper_pdf, "_trash_dir", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_deleted_papers_leave_every_computer_and_the_remote(self):
        file = self.a / "pdfs" / self.key / "Cedar.pdf"
        file.parent.mkdir(parents=True)
        file.write_bytes(b"%PDF- highlighted")
        paper_pdf.sync(self.a, self.remote)
        paper_pdf.sync(self.b, self.remote)
        self.assertIsNotNone(paper_pdf.find(self.b, self.key))
        paper_pdf.sync(self.a, self.remote, deleted={self.key})
        self.assertEqual(self.remote.deletes, [self.key + ".pdf"])
        self.assertIsNone(paper_pdf.find(self.a, self.key))
        paper_pdf.sync(self.b, self.remote, deleted={self.key})
        self.assertIsNone(paper_pdf.find(self.b, self.key))
        self.assertFalse((self.b / "pdfs" / self.key).exists())
        self.assertEqual(list(self.remote.folder.iterdir()), [])
        manifest = (self.b / "pdfs" / paper_pdf.MANIFEST).read_text()
        self.assertNotIn(self.key, manifest)

    def test_rclone_delete_uses_deletefile(self):
        with patch.object(app, "rc") as rc:
            app.PdfRemote("drive:ArxTerrace/pdfs").delete(self.key + ".pdf")
        rc.assert_called_once_with("deletefile", f"drive:ArxTerrace/pdfs/{self.key}.pdf")


if __name__ == "__main__":
    unittest.main()
