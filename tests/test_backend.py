"""Backend tests are isolated from the user's library and never access Google Drive."""
import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import app


def workbook(path, date="45000", author="原作者"):
    sheet = f"""
      <worksheet><sheetData>
      <row><c r="B1" t="inlineStr"><is><t>论文</t></is></c>
           <c r="L1" t="inlineStr"><is><t>链接</t></is></c></row>
      <row><c r="A2"><v>1</v></c><c r="B2" t="s"><v>0</v></c>
           <c r="C2" t="inlineStr"><is><t>{author}</t></is></c>
           <c r="D2"><v>{date}</v></c>
           <c r="L2" t="inlineStr"><is><t>https://example.org/a</t></is></c>
           <c r="AA2"><v>invalid</v></c></row></sheetData></worksheet>
    """
    with ZipFile(path, "w") as z:
        z.writestr("xl/sharedStrings.xml", "<sst><si><t>LoRA</t></si></sst>")
        z.writestr("xl/worksheets/sheet1.xml", sheet)


class BackendTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        data = Path(work.name)
        settings = patch.multiple(
            app, DATA=data, book=data / "papers.xlsx", events=data / "events", stamp=data / "stamp",
            ROOT="test:papers", BOOK_ID="test-id", REMOTE="test:papers/文献管理/记录",
            sync_info=dict(status="仅保存在本机", syncState="offline", lastSync=None),
            OFFLINE=True, wake=threading.Event(),
        )
        settings.start()
        self.addCleanup(settings.stop)
        # Catch any unintended attempt to use rclone in the tests.
        guard = patch.object(app.subprocess, "run", side_effect=AssertionError("unexpected command"))
        guard.start()
        self.addCleanup(guard.stop)
        workbook(app.book)
        p = app.library()[0]
        self.a, self.rev = p["id"], p["rev"]

    def test_original_columns_and_computed_suggestions(self):
        p = app.api()["items"][0]
        self.assertEqual(p["f"][:4], ["1", "LoRA", "原作者", "2023-03-15"])
        self.assertNotIn("categories", p)
        self.assertIn("suggestedTags", p)
        fields = p["f"].copy()
        fields[0], fields[1] = "2", "手动标题"
        app.save(dict(id=self.a, rev=self.rev, changes={"f": fields, "categories": []}))
        workbook(app.book, author="更新的作者")
        p = app.library()[0]
        self.assertEqual(p["f"][:3], ["1", "手动标题", "更新的作者"])
        self.assertEqual(p["categories"], [])
        self.assertNotIn("suggestedTags", p)
        self.assertEqual(app.read(app.book)[self.a]["f"][1], "LoRA")

    def test_import_uses_metadata_and_one_event_even_if_submitted_twice(self):
        abstract = ("We propose token pruning for KV cache compression in video understanding "
                    "with vision-language models. We evaluate on VideoMME and RULER-4K.")
        info = dict(title="ExampleKV: Compact Inference", authors="Alex A, Blake B",
                    date="2024-03-17", abstract=abstract)
        url = "https://arxiv.org/abs/2403.01234"
        with patch.object(app, "fetch_arxiv", return_value=info) as fetch:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(app.import_paper, [
                    "https://arxiv.org/pdf/2403.01234v2.pdf#page=3", "arXiv:2403.01234"]))
            fetch.assert_called_once_with("2403.01234")
        self.assertEqual(results[0]["id"], results[1]["id"])
        self.assertCountEqual([r["created"] for r in results], [True, False])
        self.assertEqual(len(list(app.events.glob("*.json"))), 1)
        p = app.api()["items"][-1]
        self.assertEqual(p["id"], results[0]["id"])
        self.assertEqual(p["f"][1:4], [info["title"], info["authors"], info["date"]])
        self.assertEqual(p["f"][11], url)
        self.assertEqual(p["abstract"], abstract)
        self.assertEqual(p["f"][6], "")
        self.assertCountEqual(p["datasets"], ["VideoMME", "RULER"])
        self.assertIn("剪枝", p["tags"])
        self.assertIn("KV Cache 压缩", p["autoGroups"])
        self.assertIn("VLM", p["autoModels"])
        self.assertIn("视频理解", p["autoModels"])
        self.assertEqual(app.snapshot()[0][p["id"]]["tags"], p["tags"])
        with self.assertRaises(app.Conflict):
            app.save(dict(new=["other title", url + "v1"]))

    def test_import_existing_unusual_url_needs_no_network_and_preserves_user_data(self):
        key = app.save(dict(new=["Manual title", "https://arxiv.org/pdf/2403.01234v1.pdf"],
                            changes=dict(star=True, note="My own note", state="已读", tags=["保留"])))
        before = app.library()
        with patch.object(app, "fetch_arxiv") as fetch:
            result = app.import_paper("2403.01234")
            self.assertEqual(result, dict(id=key, created=False, title="Manual title"))
            self.assertEqual(app.library(), before)
            fetch.assert_not_called()

    def test_import_failure_does_not_save_incomplete_rows(self):
        with patch.object(app, "fetch_arxiv", side_effect=ValueError("网络错误")) as fetch:
            for source in ("https://example.com", ["2403.01234"], "", None):
                with self.assertRaises(ValueError):
                    app.import_paper(source)
            fetch.assert_not_called()
            with self.assertRaisesRegex(ValueError, "网络错误"):
                app.import_paper("2403.01234")
        with self.assertRaisesRegex(ValueError, "批次内存在重复"):
            app.save_batch([dict(new=["First", "https://arxiv.org/abs/2403.01234v1"]),
                            dict(new=["Second", "https://arxiv.org/pdf/2403.01234"])])
        self.assertEqual(list(app.events.glob("*.json")), [])
        self.assertEqual(len(app.api()["items"]), 1)

    def test_import_checks_again_when_library_changes_during_fetch(self):
        def fetch(identifier):
            app.save(dict(new=["Synced", "https://arxiv.org/abs/" + identifier + "v3"]))
            return dict(title="Fetched", authors="Alice", date="2024-03-01", abstract="Abstract")

        with patch.object(app, "fetch_arxiv", side_effect=fetch):
            result = app.import_paper("2403.01234")
        self.assertEqual(result["title"], "Synced")
        self.assertFalse(result["created"])
        self.assertEqual(len(list(app.events.glob("*.json"))), 1)

    def test_backfill_keeps_edits_and_recency_and_supports_secondary_id(self):
        app.save(dict(id=self.a, rev=self.rev, changes=dict(
            tags=["我的词", "LoRA"], dismissed=["RULER"], datasets=["Manual"],
            note="我的笔记", star=True, state="在读")))
        p = app.api()["items"][0]
        evidence = dict(abstract="https://example.org/a", arxiv="2403.01234",
                        datasets="https://arxiv.org/pdf/2403.01234#page=3", pages="3")
        req = dict(id=self.a, rev=p["rev"], backfill=True, changes=dict(
            abstract="We test GSM8K.", sources=evidence, datasets=["RULER", "GSM8K"]))
        app.save(req)
        updated = app.api()["items"][0]
        self.assertEqual(updated["sources"], evidence)
        self.assertEqual(updated["datasets"], ["Manual", "GSM8K"])
        self.assertEqual(updated["tags"], [*p["tags"], "GSM8K"])
        for k in ("modified", "star", "note", "state", "dismissed", "f"):
            self.assertEqual(updated[k], p[k])
        with patch.object(app, "fetch_arxiv") as fetch:
            self.assertFalse(app.import_paper("2403.01234v2")["created"])
            fetch.assert_not_called()
        with self.assertRaises(app.Conflict):
            app.save(dict(req, rev=updated["rev"]))
        with self.assertRaises(app.Conflict):
            app.save(dict(id=self.a, rev=updated["rev"], backfill=True,
                          changes={"sources": {"abstract": "https://example.org/different"}}))
        with self.assertRaises(ValueError):
            app.save(dict(id=self.a, rev=updated["rev"], changes=dict(
                sources={"abstract": "javascript:bad()"})))
        app.save(dict(id=self.a, rev=updated["rev"], backfill=True,
                      changes={"sources": {"note": "表 3"}}))
        self.assertEqual(app.api()["items"][0]["sources"], dict(evidence, note="表 3"))

    def test_autotag_backfill_preserves_preferences_and_recency(self):
        self.assertEqual(app.api()["items"][0]["tags"], ["LoRA"])
        app.save(dict(id=self.a, rev=self.rev, changes=dict(note="#私人", star=True, state="在读")))
        old = app.library()[0]
        app.save(dict(id=self.a, rev=old["rev"], autotag=True))
        p = app.library()[0]
        self.assertEqual(p["tags"], ["LoRA"])
        self.assertEqual(p["modified"], old["modified"])
        for key in ("f", "state", "star", "note"):
            self.assertEqual(p[key], old[key])
        self.assertEqual(app.prepare(dict(id=self.a, rev=p["rev"], autotag=True),
                                     app.snapshot()[0])["changes"], {})

    def test_datasets_are_searchable_tags_and_removal_survives_edits(self):
        f = [""] * 13
        f[1], f[9] = "LoRA test", "LongBench v2、RULER-4K、ARC-C/E"
        key = app.save(dict(new=[f[1], ""], changes=dict(
            f=f, tags=["custom", "CUSTOM"], datasets=["Manual"], dismissed=["arc-easy"])))
        p = app.snapshot()[0][key]
        self.assertEqual(p["datasets"], ["Manual", "LongBench v2", "RULER", "ARC-Challenge"])
        self.assertCountEqual(p["tags"], ["custom", "LoRA", *p["datasets"]])
        app.save(dict(id=key, rev=p["rev"], changes=dict(
            datasets=["Manual", "LongBench v2", "ARC-Challenge"])))
        p = app.snapshot()[0][key]
        self.assertNotIn("RULER", p["tags"])
        self.assertIn("RULER", p["dismissed"])
        f[9] = "RULER-8192、ARC-C/E、GSM8K"
        app.save(dict(id=key, rev=p["rev"], changes=dict(f=f)))
        p = app.api()["items"][-1]
        self.assertCountEqual(p["datasets"], ["Manual", "GSM8K", "ARC-Challenge"])
        self.assertNotIn("LongBench v2", p["tags"])
        self.assertNotIn("RULER", p["tags"])
        app.save(dict(id=key, rev=p["rev"], changes=dict(datasets=[*p["datasets"], "RULER"])))
        p = app.api()["items"][-1]
        self.assertIn("RULER", p["datasets"])
        self.assertNotIn("RULER", p["dismissed"])
        self.assertEqual(p["tags"].count("RULER"), 1)
        with self.assertRaises(ValueError):
            app.save(dict(id=key, rev=p["rev"], changes=dict(datasets="bad")))

    def test_drive_update_invalidates_old_revision_with_or_without_events(self):
        p = app.library()[0]
        for author in ("作者 A", "作者 B"):
            fields = p["f"].copy()
            fields[1] = "旧表单"
            workbook(app.book, author=author)
            with self.assertRaises(app.Conflict):
                app.save(dict(id=self.a, rev=p["rev"], changes={"f": fields}))
            current = app.library()[0]
            self.assertEqual(current["f"][2], author)
            app.save(dict(id=self.a, rev=current["rev"], changes={"note": author}))
            p = app.library()[0]

    def test_group_override_and_restore(self):
        initial = app.api()["items"][0]
        self.assertIn("autoGroup", initial)
        with self.assertRaises(ValueError):
            app.save(dict(id=self.a, rev=self.rev, changes={"group": []}))
        app.save(dict(id=self.a, rev=self.rev, changes={"group": "  收藏夹 A "}))
        saved = app.api()["items"][0]
        self.assertEqual(saved["group"], "收藏夹 A")
        self.assertEqual(saved["autoGroup"], initial["autoGroup"])
        app.save(dict(id=self.a, rev=saved["rev"], changes={"group": ""}))
        auto = app.api()["items"][0]
        self.assertEqual(auto["group"], "")
        self.assertNotIn("autoGroup", app.library()[0])

    def test_static_asset_allowlist(self):
        self.assertEqual(app.ASSETS["/graph.js"], ("graph.js", "text/javascript"))
        self.assertEqual({url for url in app.ASSETS if url.startswith("/covers/")},
                         {f"/covers/{i}.webp" for i in range(1, 8)})

    def test_batch_is_atomic_and_rejects_stale_write(self):
        b = app.save({"new": ["New", ""]})
        stale = dict(id=b, changes={"note": "stale"})
        a = dict(id=self.a, rev=self.rev, changes={"categories": ["量化", "量化"], "star": True})
        with self.assertRaises(app.Conflict):
            app.save_batch([a, stale])
        self.assertNotIn("categories", app.library()[0])
        stale["rev"] = app.snapshot()[0][b]["rev"]
        self.assertEqual(app.save_batch([a, stale]), [self.a, b])
        self.assertEqual(len(list(app.events.glob("*.json"))), 2)
        self.assertEqual(app.library()[0]["categories"], ["量化"])
        with self.assertRaises(app.Conflict):
            app.save(stale)

    def test_offline_custom_fields_and_validation(self):
        app.book.unlink()
        custom = ["", "New", "Author"] + [""] * 8 + ["https://example.org/b", "本地添加"]
        request = dict(new=["New", custom[11]],
                       changes=dict(f=custom, tags=["a", "b"], state="已读", dismissed=["RULER"]))
        b = app.save(request)
        self.assertEqual(app.snapshot()[0][b]["f"], custom)
        self.assertEqual(app.library()[0]["dismissed"], ["RULER"])
        self.assertFalse(app.wake.is_set())
        app.sync_once()
        with self.assertRaises(app.Conflict):
            app.save(request)
        for e in [{"new": ["Title", "javascript:alert()"]},
                  {"new": ["", ""]}, {"new": ["test", ""], "changes": {"tags": "a"}}]:
            with self.assertRaises(ValueError):
                app.save(e)

    def test_concurrent_notes_and_keywords(self):
        p = app.library()[0]
        for i in ("a", "b"):
            event = dict(id=self.a, f=p["f"], before=dict(note="", tags=[]),
                         changes=dict(note=i, tags=[i]))
            app.events.mkdir(exist_ok=True)
            (app.events / ("1700000000000000000-" + i * 32 + ".json")).write_text(json.dumps(event))
        p = app.library()[0]
        self.assertEqual(set(p["tags"]), {"a", "b"})
        self.assertIn("a", p["note"])
        self.assertIn("b", p["note"])
        app.save(dict(id=self.a, rev=p["rev"], changes=dict(note="汇总", tags=["b"])))
        p = app.library()[0]
        self.assertEqual(p["note"], "汇总")
        self.assertEqual(p["tags"], ["b"])

    def test_remote_folder_missing_does_not_create_it_without_local_edits(self):
        metadata = dict(Name=app.book.name, ID=app.BOOK_ID, ModTime="now")
        app.stamp.write_text("now")
        with patch.object(app, "OFFLINE", False), patch.object(app, "rc", return_value=json.dumps([metadata])) as rc:
            app.sync_once()
            rc.assert_called_once_with("lsjson", app.ROOT)
            app.save(dict(id=self.a, rev=self.rev, changes=dict(star=True)))
            self.assertTrue(app.wake.is_set())
            app.sync_once()
            self.assertEqual(rc.call_args.args[:3], ("copy", app.events, app.REMOTE))
            self.assertIn("--immutable", rc.call_args.args)

    def test_remote_edits_are_validated_before_import(self):
        metadata = dict(Name=app.book.name, ID=app.BOOK_ID, ModTime="now")
        folder = dict(Name="文献管理", IsDir=True)
        app.stamp.write_text("now")
        incoming = "1700000000000000000-" + "a" * 32 + ".json"
        payload = dict(id=self.a, f=app.library()[0]["f"], changes={"tags": ["压缩"]})

        def copy(*args):
            if args[:2] == ("lsjson", app.ROOT):
                return json.dumps([metadata, folder])
            if args[0] == "lsjson":
                return json.dumps([dict(Name="记录", IsDir=True)])
            if args[1] == app.REMOTE:
                (Path(args[2]) / incoming).write_text(json.dumps(payload))
            else:
                self.assertEqual(args[:3], ("copy", app.events, app.REMOTE))
                self.assertIn("--immutable", args)

        with patch.object(app, "OFFLINE", False), patch.object(app, "rc", side_effect=copy):
            app.sync_once()
            self.assertEqual(app.library()[0]["modified"], "1700000000000000000")
            payload["changes"] = {"tags": ["另一个版本"]}
            with self.assertRaises(app.Conflict):
                app.sync_once()
            payload["changes"] = {"tags": 1}
            with self.assertRaises(ValueError):
                app.sync_once()
            self.assertEqual(app.library()[0]["tags"], ["压缩"])

    def test_corrupt_export_keeps_cache_and_foreign_folder_cannot_receive_changes(self):
        source = dict(Name=app.book.name, ID=app.BOOK_ID, ModTime="now")
        original = app.book.read_bytes()
        with patch.object(app, "OFFLINE", False), patch.object(app, "rc") as rc:
            rc.return_value = json.dumps([source])
            with self.assertRaises(FileNotFoundError):
                app.sync_once()
            self.assertEqual(app.book.read_bytes(), original)
            rc.reset_mock()
            source["ID"] = "unexpected"
            rc.return_value = json.dumps([source])
            with self.assertRaises(ValueError):
                app.sync_once()
            rc.assert_called_once_with("lsjson", app.ROOT)

    def test_isolate_corrupt_local_records(self):
        app.events.mkdir()
        (app.events / "broken.json").write_text("garbage")
        self.assertEqual(app.api()["syncState"], "error")
        self.assertEqual(len(app.library()), 1)
        with self.assertRaises(app.Conflict):
            app.save(dict(id=self.a, rev=self.rev, changes=dict(star=True)))

    def test_http_contract(self):
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02})
            thread.start()
            try:
                origin = f"http://127.0.0.1:{server.server_port}"

                def request(method, path, data=None, source=origin, profile=None):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)
                    try:
                        headers = {"Origin": source}
                        if profile:
                            headers["X-ArxTerrace-Library"] = profile
                        conn.request(method, path, json.dumps(data), headers)
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                req = dict(id=self.a, rev=self.rev, changes={"star": True})
                profile = request("GET", "/api")[1]["libraryId"]
                self.assertEqual(request("GET", "/settings")[1]["directory"], str(app.DATA))
                prefs = dict(name="My library", startPage="list", sort="title", rules="Adapters = LoRA")
                self.assertEqual(request("POST", "/settings", prefs, "http://untrusted.invalid")[0], 403)
                self.assertEqual(request("POST", "/settings", prefs, profile="another-library")[0], 409)
                self.assertEqual(request("POST", "/save", req, profile="another-library")[0], 409)
                self.assertFalse((app.DATA / "settings.json").exists())
                self.assertEqual(request("POST", "/settings", prefs, profile=profile), (200, prefs))
                self.assertFalse(app.wake.is_set())
                self.assertFalse(any(app.events.glob("*.json")))
                self.assertEqual(request("GET", "/api")[1]["items"][0]["autoGroups"][0], "Adapters")
                with patch("app.fetch_arxiv") as fetch:
                    arxiv = dict(source="2403.01234")
                    self.assertEqual(request("POST", "/import", arxiv, profile="another-library")[0], 409)
                    self.assertEqual(request("POST", "/import", arxiv, "http://untrusted.invalid")[0], 403)
                    self.assertEqual(request("POST", "/import", {})[0], 400)
                    fetch.assert_not_called()
                    fetch.return_value = dict(title="Title", authors="Author", date="2024-03-01",
                                              abstract="An abstract.")
                    status, result = request("POST", "/import", arxiv)
                    self.assertEqual(status, 200)
                    self.assertTrue(result["created"])
                    self.assertEqual(request("POST", "/import", arxiv), (200, dict(result, created=False)))
                    fetch.assert_called_once()
                bibliography = dict(format="csv", text="Title\nExample")
                self.assertEqual(request("POST", "/import-file", bibliography, profile="wrong")[0], 409)
                self.assertEqual(request("POST", "/import-file", bibliography, "http://outside.invalid")[0], 403)
                self.assertEqual(request("POST", "/import-file", bibliography)[1]["rows"][0]["state"], "new")
                self.assertEqual(request("GET", "/covers/8.webp")[0], 404)
                self.assertEqual(request("GET", "/covers/../app.py")[0], 404)
                self.assertEqual(request("POST", "/save", req, "http://untrusted.invalid")[0], 403)
                self.assertEqual(request("POST", "/save", req), (200, self.a))
                self.assertEqual(request("POST", "/save", req)[0], 409)
                p = request("GET", "/api")[1]["items"][0]
                req["rev"] = p["rev"]
                self.assertEqual(request("POST", "/batch", dict(items=[req])), (200, [self.a]))
                self.assertEqual(request("POST", "/sync")[1]["syncState"], "offline")
                with patch("gpt.ask", return_value={"answer": "OK"}) as ask:
                    self.assertEqual(request("POST", "/chat", {}, "http://outside.invalid")[0], 403)
                    ask.assert_not_called()
                    self.assertEqual(request("POST", "/chat", {}), (200, {"answer": "OK"}))
                    ask.side_effect = ValueError("无效请求")
                    self.assertEqual(request("POST", "/chat", {}), (400, "无效请求"))
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
