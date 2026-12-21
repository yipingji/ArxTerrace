"""Exercise both Drive modes with temporary libraries and a fake rclone transport."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

ROOT = "test:Research/文献"
SHEET = dict(root=ROOT, filename="文章.xlsx", book_id="test-id")


class DriveSettingsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.path = self.data / "drive.json"
        guard = patch("subprocess.run", side_effect=AssertionError("Tests must never call rclone"))
        guard.start()
        self.addCleanup(guard.stop)

    def load(self, config=None, offline=False, pdf_sync=False):
        if config is not None:
            self.path.write_text(json.dumps(config), encoding="utf-8")
        # Exercise the real startup path without reloading the shared app module.
        spec = importlib.util.spec_from_file_location("isolated_arxterrace", Path(__file__).resolve().parents[1] / "app.py")
        app = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, ARXTERRACE_DATA_DIR=str(self.data), ARXTERRACE_NO_SYNC=str(int(offline)),
                        ARXTERRACE_PORT="0", ARXTERRACE_PDF_SYNC="1" if pdf_sync else "0"):
            spec.loader.exec_module(app)
        self.assertEqual(app.DATA, self.data.resolve())
        app.rc = Mock()
        return app

    def test_pdfs_sit_next_to_the_records_unless_disabled(self):
        self.assertEqual(self.load({"root": ROOT}, pdf_sync=True).PDF_REMOTE, ROOT + "/ArxTerrace/pdfs")
        self.assertEqual(self.load(SHEET, pdf_sync=True).PDF_REMOTE, ROOT + "/文献管理/pdfs")
        self.assertEqual(self.load({"root": ROOT}).PDF_REMOTE, "")
        self.path.unlink()
        self.assertEqual(self.load(None, pdf_sync=True).PDF_REMOTE, "")

    def test_missing_config_and_forced_offline(self):
        for config in [None, {"root": ROOT}, SHEET]:
            app = self.load(config, offline=config is not None)
            self.assertTrue(app.OFFLINE)
            self.assertEqual(app.sync_info["syncState"], "offline")
            app.request_sync()
            app.sync_once()
            self.assertFalse(app.wake.is_set())
            app.rc.assert_not_called()

    def test_invalid_configuration_never_falls_back_to_standalone(self):
        app = self.load()
        bad = [
            {}, [], dict(root=ROOT, book_id="test-id"), dict(root=ROOT, filename="x.xlsx"),
            dict(book_id="id", filename="file.xlsx"), dict(root=ROOT, bookid="typo"),
            dict(SHEET, book_id=" "), dict(SHEET, filename=None), dict(SHEET, filename="bad.xls"),
            dict(SHEET, filename="../papers.xlsx"), dict(SHEET, filename="a\\b.xlsx"),
        ]
        for target in ["", 42, ":drive:bucket", "https://example.org", "local/path", "-flag:path",
                       "/tmp/file:name", "test:papers/../other", "test:\nother"]:
            bad.append(dict(root=target))
        for config in bad:
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.path.write_text(json.dumps(config), encoding="utf-8")
                app.drive_settings(self.path)
        self.path.write_text('{"root":"one:papers","root":"two:papers"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            app.drive_settings(self.path)

    def test_standalone_upload_ignores_foreign_workbooks_and_legacy_records(self):
        app = self.load({"root": ROOT + "/"})
        self.assertFalse(app.OFFLINE)
        self.assertEqual(app.REMOTE, ROOT + "/ArxTerrace/events")
        self.assertFalse(app.BOOK_ID)
        app.rc.return_value = json.dumps([
            dict(Name="文献管理", IsDir=True), dict(Name="papers.xlsx", ID="foreign"),
        ])
        app.sync_once()
        app.rc.assert_called_once_with("lsjson", ROOT)
        self.assertFalse(app.book.exists())
        app.rc.reset_mock()
        app.save({"new": ["Example paper", "https://example.org/p"]})
        self.assertTrue(app.wake.is_set())
        app.sync_once()
        self.assertEqual(app.rc.call_args_list, [
            call("lsjson", ROOT),
            call("copy", app.events, app.REMOTE, "--include", "/*.json", "--immutable", "--checksum"),
        ])

    def test_standalone_pull_can_build_a_new_library(self):
        app = self.load({"root": ROOT})
        fields = ["", "Remote paper"] + [""] * 11
        event = dict(id=app.paper_id(fields), f=fields, changes={"tags": ["new"]})
        filename = "1700000000000000000-" + "a" * 32 + ".json"

        def transport(*args):
            if args == ("lsjson", ROOT):
                return json.dumps([dict(Name="ArxTerrace", IsDir=True), dict(Name="文献管理", IsDir=True)])
            if args == ("lsjson", ROOT + "/ArxTerrace"):
                return json.dumps([dict(Name="events", IsDir=True)])
            self.assertEqual(args[0], "copy")
            if args[1] == app.REMOTE:
                (Path(args[2]) / filename).write_text(json.dumps(event))
                self.assertEqual(args[3:5], ("--compare-dest", app.events))
            else:
                self.assertEqual(args[1:3], (app.events, app.REMOTE))
            self.assertIn("--immutable", args)

        app.rc.side_effect = transport
        app.sync_once()
        self.assertEqual(app.library()[0]["tags"], ["new"])
        self.assertFalse(app.book.exists())
        self.assertFalse(app.stamp.exists())

    def test_standalone_blocks_ambiguous_or_wrong_type_folders(self):
        app = self.load({"root": ROOT})
        app.save({"new": ["Example", ""]})
        parent = dict(Name="ArxTerrace", IsDir=True)
        leaf = dict(Name="events", IsDir=True)
        for listings in [
            [[parent, parent]], [[dict(parent, IsDir=False)]],
            [[parent], [leaf, leaf]], [[parent], [dict(leaf, IsDir=False)]],
        ]:
            with self.subTest(listings=listings), self.assertRaises(ValueError):
                app.rc.side_effect = [json.dumps(entries) for entries in listings]
                app.sync_once()
        self.assertTrue(all(c.args[0] == "lsjson" for c in app.rc.call_args_list))

    def test_existing_sheet_cache_cannot_be_uploaded_as_standalone(self):
        app = self.load({"root": ROOT})
        app.stamp.write_text("prior workbook sync")
        with self.assertRaises(ValueError):
            app.sync_once()
        app.rc.assert_not_called()

    def test_sheet_still_requires_unique_filename_and_correct_id(self):
        app = self.load(SHEET)
        self.assertFalse(app.OFFLINE)
        self.assertEqual(app.REMOTE, ROOT + "/文献管理/记录")
        self.assertEqual(app.book.name, SHEET["filename"])
        app.refresh_book = Mock()
        source = dict(Name=SHEET["filename"], ID=SHEET["book_id"], ModTime="now")
        for listing in [[], [source, source], [dict(source, ID="foreign")], [dict(source, IsDir=True)]]:
            app.rc.return_value = json.dumps(listing)
            with self.assertRaises(ValueError):
                app.sync_once()
        app.refresh_book.assert_not_called()
        app.rc.return_value = json.dumps([source, dict(Name="ArxTerrace", IsDir=True)])
        app.sync_once()
        app.refresh_book.assert_called_once_with(source)
        self.assertEqual(app.rc.call_args_list, [call("lsjson", ROOT)] * 5)
