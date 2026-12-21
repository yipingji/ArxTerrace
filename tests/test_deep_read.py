"""Paper report tests with only synthetic pages, local temp files and a fake GPT."""
import base64
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import deep_read
import gpt
import paper_text


PAGE = "We introduce gated residual mixing with\nmask routing for online inference."
PAGES = ["Synthetic paper body. Not for local storage.", "", PAGE]
QUOTE = "gated residual mixing with mask routing"


def keyword(tag="Mask routing", page=3, quote=QUOTE):
    return dict(tag=tag, page=page, quote=quote)


def completion(**overrides):
    report = {k: k + " [p.3]" for k in deep_read.SECTIONS}
    report.update(samePaper=True, keywords=[keyword()])
    report.update(overrides)
    return json.dumps(report)


class AnalysisTests(unittest.TestCase):
    def test_grounding_checks_page_text_exclusions_and_normalized_duplicates(self):
        paper = dict(tags=["Existing"], dismissed=["Never again"], datasets=["CustomSet"])
        candidates = [
            None, {}, keyword("width", True), keyword("bad", "3"), keyword("bad", 42),
            keyword("wrong page", 1), keyword("absent", quote="This is not in the paper"),
            keyword("short", quote="gated"), keyword("x"*61), keyword("<script>"),
            keyword("Ｅxisting"), keyword("Never   AGAIN"), keyword("customset"), keyword("RULER"),
            keyword(), keyword("mask ROUTING"), keyword("Residual mixing", quote="residual mixing"),
        ]
        result = deep_read.grounded_keywords(candidates, {1: PAGES[0], 3: PAGE}, paper)
        self.assertEqual(result, [keyword(), keyword("Residual mixing", quote="residual mixing")])
        self.assertEqual(len(deep_read.grounded_keywords(
            [keyword(f"feature {i}") for i in range(10)], {3: PAGE}, paper)), 5)

    def test_long_paper_keeps_page_numbers_and_rejects_unseen_quotes(self):
        pages = ["first page", ""] + ["x" * 1100] * 600 + ["last page " + "x" * 2000 + QUOTE]
        last = len(pages)
        reply = completion(method=f"first [p.1] last [p.{last}] missing [p.2]",
                           keywords=[keyword(page=last)])
        with patch.object(gpt, "run_chat", return_value=reply) as chat:
            result = deep_read.analyze({"f": ["", "Synthetic"]}, pages)
        payload = json.loads(chat.call_args.args[0])
        selected = payload["pages"]
        self.assertTrue(payload["partial"] and result["partial"])
        self.assertEqual(result["pagesRead"], len(selected))
        self.assertEqual(result["pageCount"], last)
        self.assertLessEqual(sum(map(len, selected.values())), deep_read.TEXT_LIMIT)
        self.assertLessEqual(len(selected), 500)
        self.assertEqual(selected["1"], "first page")
        self.assertNotIn("2", selected)
        self.assertTrue(selected[str(last)].startswith("last page"))
        self.assertNotIn(QUOTE, selected[str(last)])
        self.assertEqual(result["keywords"], [])
        self.assertIn(f"[p.{last}]", result["sections"]["method"])
        self.assertNotIn("[p.2]", result["sections"]["method"])

    def test_no_submission_without_text_and_no_incomplete_report(self):
        paper = {"f": ["", "Synthetic"]}
        with patch.object(gpt, "run_chat") as chat:
            with self.assertRaises(ValueError):
                deep_read.analyze(paper, ["", " \n "])
            chat.assert_not_called()
            for raw in ("bad json", "[]", "{}", completion(method="   "),
                        completion(results="1" * 12001), completion(keywords="text")):
                chat.return_value = raw
                with self.assertRaises(ValueError):
                    deep_read.analyze(paper, PAGES)


class LibraryTests(unittest.TestCase):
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
        start(patch.object(app.subprocess, "run", side_effect=AssertionError("unexpected process")))
        self.enabled = start(patch.object(gpt, "chat_enabled", return_value=True))
        self.chat = start(patch.object(gpt, "run_chat", return_value=completion()))
        self.read = start(patch.object(paper_text, "read_pages", return_value=PAGES))
        self.extract = start(patch.object(paper_text, "extract_pages", return_value=PAGES))
        self.selected = app.save(dict(new=["Cedar", "https://arxiv.org/abs/2403.01234v2"],
                                      changes=dict(tags=["existing"], datasets=["CustomSet"],
                                                   dismissed=["removed"], note="private notes",
                                                   state="在读", star=True)))
        self.other = app.save(dict(new=["Separate title", "https://example.org/other"],
                                   changes=dict(tags=["other label"], note="unrelated notes")))

    def request(self, key=None, **options):
        key = key or self.selected
        return dict(id=key, rev=app.snapshot()[0][key]["rev"], **options)

    def test_scope_and_evidence_for_automatic_keywords(self):
        before = app.snapshot()[0]
        self.chat.return_value = completion(keywords=[
            keyword("existing"), keyword("removed"), keyword("customset"), keyword("RULER"),
            keyword("mistake", 1), keyword(), keyword("MASK ROUTING")])
        result = app.read_paper(self.request())
        self.read.assert_called_once_with("https://arxiv.org/pdf/2403.01234v2")
        self.extract.assert_not_called()
        self.assertFalse(result["partial"] or result["cached"] or result["manual"])
        self.assertEqual((result["pageCount"], result["pagesRead"]), (3, 2))
        self.assertEqual(result["added"], ["Mask routing"])
        self.assertEqual(result["keywords"], [keyword()])
        self.assertEqual(set(result["sections"]), set(deep_read.SECTIONS))
        self.assertEqual(result["id"], self.selected)
        prompt = json.loads(self.chat.call_args.args[0])
        self.assertEqual(prompt, dict(title="Cedar", existing=["existing"], partial=False,
                                     pages={"1": PAGES[0], "3": PAGES[2]}))
        self.assertEqual(self.chat.call_args.kwargs["schema"], deep_read.SCHEMA)
        self.assertEqual(self.chat.call_args.kwargs["instructions"], deep_read.INSTRUCTIONS)
        self.assertEqual(result["language"], "zh")
        after = app.snapshot()[0]
        self.assertEqual(after[self.other], before[self.other])
        old, updated = before[self.selected], after[self.selected]
        self.assertEqual(updated["tags"], old["tags"] + result["added"])
        for field in ("f", "note", "state", "star", "modified", "datasets", "dismissed"):
            self.assertEqual(updated[field], old[field])
        # Original body stays out of the local report and shared Drive events.
        for path in self.root.rglob("*.json"):
            self.assertNotIn(PAGES[0], path.read_text())
        for path in app.events.glob("*.json"):
            self.assertNotIn(QUOTE, path.read_text())

    def test_cache_never_restores_removed_label_or_requires_login(self):
        original = app.read_paper(self.request())
        app.save({**self.request(), "changes": {"tags": ["existing", "CustomSet"]}})
        self.enabled.return_value = False
        before = app.snapshot()
        result = app.read_paper(self.request(cachedOnly=True))
        self.assertTrue(result["cached"])
        self.assertEqual(result["sections"], original["sections"])
        self.assertEqual(result["added"], [])
        self.assertEqual(app.snapshot(), before)
        self.enabled.return_value = True
        refreshed = app.read_paper(self.request(refresh=True))
        self.assertFalse(refreshed["cached"])
        self.assertEqual(refreshed["keywords"], [])
        self.assertEqual(app.snapshot(), before)
        self.assertEqual(self.chat.call_count, 2)
        self.assertEqual(self.read.call_count, 2)

    def test_legacy_report_keeps_original_language_until_explicit_regeneration(self):
        self.chat.return_value = completion(summary="旧报告 [p.3]")
        app.read_paper(self.request())
        path = self.root / "readings" / (self.selected + ".json")
        old = json.loads(path.read_text())
        del old["language"]
        deep_read.store(path, old)
        before = app.snapshot()
        cached = app.read_paper(self.request(cachedOnly=True, language="en"))
        self.assertEqual(cached["language"], "zh")
        self.assertEqual(cached["instructions"], deep_read.INSTRUCTIONS)
        self.assertTrue(cached["cached"])
        self.assertEqual(cached["sections"]["summary"], "旧报告 [p.3]")
        self.assertEqual(cached["added"], [])
        self.assertEqual(json.loads(path.read_text()), old)
        self.assertEqual(app.snapshot(), before)
        self.assertEqual(self.chat.call_count, 1)

        self.chat.return_value = completion(summary="New report [p.3] [p.2]")
        fresh = app.read_paper(self.request(refresh=True, language="en"))
        self.assertFalse(fresh["cached"])
        self.assertEqual(fresh["sections"]["summary"], "New report [p.3] (unverified page)")
        self.assertEqual(fresh["language"], "en")
        self.assertEqual(json.loads(path.read_text())["language"], "en")
        self.assertEqual(fresh["instructions"], self.chat.call_args.kwargs["instructions"])
        self.assertIn("in English", fresh["instructions"])
        self.assertEqual(fresh["added"], [])
        self.assertEqual(app.snapshot(), before)

        self.enabled.return_value = False
        saved = app.read_paper(self.request(language="zh"))
        self.assertTrue(saved["cached"])
        self.assertEqual(saved["language"], "en")
        self.assertEqual(saved["sections"], fresh["sections"])
        self.assertEqual(saved["instructions"], fresh["instructions"])
        self.assertEqual(saved["added"], [])
        self.assertEqual(self.chat.call_count, 2)
        self.assertEqual(self.read.call_count, 2)

    def test_rejects_unsupported_language_before_fetch(self):
        for language in ("en-GB", None, "invalid", {"prompt": "custom"}):
            with self.subTest(language=language), self.assertRaisesRegex(ValueError, "精读语言"):
                app.read_paper(self.request(language=language))
        self.read.assert_not_called()
        self.chat.assert_not_called()

    def test_opening_missing_or_stale_report_does_not_send_paper(self):
        req = self.request(cachedOnly=True)
        with self.assertRaisesRegex(ValueError, "已失效"):
            app.read_paper(req)
        path = self.root / "readings" / (self.selected + ".json")
        deep_read.store(path, dict(title="old title", sections={}, keywords=[]))
        with self.assertRaisesRegex(ValueError, "已失效"):
            app.read_paper(req)
        self.chat.assert_not_called()
        self.read.assert_not_called()

    def test_wrong_id_stale_request_and_busy_lock_stop_before_fetch(self):
        req = self.request()
        for bad in ({}, dict(req, id="../x"), dict(req, refresh="yes"),
                    dict(req, id="a" * 64), dict(req, rev="changed")):
            with self.assertRaises(ValueError):
                app.read_paper(bad)
        with deep_read.READING, self.assertRaises(ValueError):
            app.read_paper(req)
        self.read.assert_not_called()
        self.chat.assert_not_called()

    def test_edit_during_inference_is_preserved(self):
        req = self.request()
        before = app.snapshot()[0]

        def edit_during_generation(*args, **kwargs):
            self.assertFalse(app.lock.locked())
            app.save({**req, "changes": {"note": "newer edit"}})
            return completion()

        self.chat.side_effect = edit_during_generation
        result = app.read_paper(req)
        self.assertTrue(result["warning"])
        self.assertEqual(result["added"], [])
        after = app.snapshot()[0]
        self.assertEqual(after[self.selected]["note"], "newer edit")
        self.assertEqual(after[self.selected]["tags"], before[self.selected]["tags"])
        self.assertEqual(after[self.other], before[self.other])

    def test_mismatched_upload_does_not_write_tags_or_report(self):
        before = app.snapshot()
        self.chat.return_value = completion(samePaper=False)
        upload = base64.b64encode(b"%PDF-other").decode()
        with self.assertRaisesRegex(ValueError, "核对题名"):
            app.read_paper(self.request(pdf=upload))
        self.assertEqual(app.snapshot(), before)
        self.assertFalse((self.root / "readings").exists())

    def test_manual_pdf_and_failed_refresh_preserve_the_last_good_report(self):
        req = self.request(self.other)
        for bad in (req, dict(req, pdf="!not-base64!"), dict(req, pdf="")):
            with self.assertRaises(ValueError):
                app.read_paper(bad)
        self.chat.assert_not_called()
        self.extract.assert_not_called()
        raw = b"%PDF-synthetic"
        upload = base64.b64encode(raw).decode()
        original = app.read_paper(dict(req, pdf=upload, language="en"))
        self.assertTrue(original["manual"])
        self.assertEqual(original["language"], "en")
        self.extract.assert_called_once_with(raw)
        self.chat.return_value = "{}"
        with self.assertRaises(ValueError):
            app.read_paper(self.request(self.other, pdf=upload))
        saved = app.read_paper(self.request(self.other))
        self.assertTrue(saved["cached"])
        self.assertEqual(saved["language"], "en")
        self.assertEqual(saved["sections"], original["sections"])
        self.read.assert_not_called()
