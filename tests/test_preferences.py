"""Per-library settings and classification rules, exclusively in temporary directories."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import preferences as prefs


class LibrarySettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.base = self.root / "app"
        self.home = self.root / "home"
        self.xdg = self.root / "local-data"
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_DATA_HOME": str(self.xdg)}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_xdg_and_home_fallback_do_not_create_directories(self):
        self.assertEqual(prefs.library_path(self.base), self.xdg / "arxterrace")
        for setting in ("", "relative/path", None):
            with self.subTest(xdg=setting):
                if setting is None:
                    os.environ.pop("XDG_DATA_HOME", None)
                else:
                    os.environ["XDG_DATA_HOME"] = setting
                location = prefs.library_path(self.base)
                self.assertEqual(location, self.home / ".local/share/arxterrace")
                self.assertEqual(prefs.read_settings(location), prefs.DEFAULTS)
                self.assertFalse(location.exists())

    def test_explicit_profile_beats_legacy_and_xdg(self):
        legacy = self.base / "data"
        legacy.mkdir(parents=True)
        (legacy / "drive.json").write_text("{}")
        os.environ["DUET_DATA_DIR"] = "~/old-profile"
        self.assertEqual(prefs.library_path(self.base), legacy)
        os.environ["ARXTERRACE_DATA_DIR"] = str(self.root / "a/../new-profile")
        self.assertEqual(prefs.library_path(self.base), self.root / "new-profile")

    def test_legacy_library_requires_evidence_of_user_data(self):
        legacy = self.base / "data"
        (legacy / "events").mkdir(parents=True)
        (legacy / "events/unfinished.tmp").touch()
        self.assertEqual(prefs.library_path(self.base), self.xdg / "arxterrace")
        for filename in ("drive.json", "settings.json", "previous.xlsx", "events/edit.json"):
            with self.subTest(filename=filename):
                file = legacy / filename
                file.touch()
                self.assertEqual(prefs.library_path(self.base), legacy)
                with patch.object(prefs.os, "getuid", return_value=legacy.stat().st_uid + 1):
                    self.assertEqual(prefs.library_path(self.base), self.xdg / "arxterrace")
                file.unlink()

    def test_settings_are_independent_per_profile(self):
        first, second = self.root / "a", self.root / "b"
        defaults = prefs.read_settings(first)
        defaults["name"] = "unsaved"
        self.assertEqual(prefs.read_settings(second)["name"], "")
        a = dict(name="视觉", startPage="graph", sort="date", rules="视频 = video")
        b = dict(name="检索", startPage="list", sort="recent", rules="问答 = RAG")
        for directory, options in ((first, a), (second, b)):
            with patch.dict(os.environ, ARXTERRACE_DATA_DIR=str(directory)):
                profile = prefs.library_path(self.base)
                self.assertEqual(prefs.save_settings(profile, options), options)
                self.assertEqual(list(profile.iterdir()), [profile / "settings.json"])
        self.assertEqual(prefs.read_settings(first), a)
        self.assertEqual(prefs.read_settings(second), b)
        prefs.save_settings(first, prefs.DEFAULTS)
        self.assertEqual(prefs.read_settings(second), b)

    def test_validate_and_trim_without_modifying_the_source(self):
        raw = dict(name="  我的图书馆  ", startPage=" list ", sort="title ", rules="\n  评估 = 评测、评估 \n")
        self.assertEqual(prefs.validate_settings(raw), dict(
            name="我的图书馆", startPage="list", sort="title", rules="评估 = 评测、评估"))
        self.assertEqual(raw["name"], "  我的图书馆  ")
        for field, value in (
            ("name", "文" * 49), ("name", "line\nbreak"), ("sort", "random"),
            ("startPage", "admin"), ("rules", "方向=" + "x" * 4096), ("rules", None),
        ):
            with self.subTest(field=field, length=len(str(value))), self.assertRaises(ValueError):
                prefs.validate_settings({**prefs.DEFAULTS, field: value})
        for invalid in (False, [], {}, dict(prefs.DEFAULTS, extra="bad")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                prefs.validate_settings(invalid)

    def test_atomic_update_preserves_previous_file_if_write_fails(self):
        directory = self.root / "profile"
        initial = dict(prefs.DEFAULTS, name="之前")
        prefs.save_settings(directory, initial)
        destination = directory / "settings.json"
        saved = destination.read_bytes()
        with self.assertRaises(ValueError):
            prefs.save_settings(directory, dict(initial, rules="无效规则"))
        self.assertEqual(destination.read_bytes(), saved)
        with patch.object(prefs.os, "fsync", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                prefs.save_settings(directory, dict(initial, name="被中断的写入"))
        self.assertEqual(destination.read_bytes(), saved)
        self.assertEqual(list(directory.iterdir()), [destination])
        updated = dict(initial, name="之后")
        with destination.open(encoding="utf-8") as old_handle:
            prefs.save_settings(directory, updated)
            # An already-open file descriptor still sees the original complete document.
            self.assertEqual(json.load(old_handle), initial)
            self.assertEqual(prefs.read_settings(directory), updated)
        self.assertEqual(list(directory.iterdir()), [destination])


class ClassificationRuleTests(unittest.TestCase):
    @staticmethod
    def paper(title="", **extra):
        fields = [""] * 13
        fields[1] = title
        return {"f": fields, "autoGroups": ["其他"], **extra}

    def test_multilingual_match_order_and_preservation_of_manual_fields(self):
        rules = prefs.parse_rules("检索 = retrieval， RAG\n\n视觉 = vision, 视频、图像\n方法 = LoRA")
        paper = self.paper("图像与ＲＡＧ实验", abstract="We use LoRA", tags=["vision"],
                           autoGroups=["视觉", "量化", "其他"], groups=["手动分类"])
        expected = copy.deepcopy(paper)
        expected["autoGroups"] = ["检索", "视觉", "方法", "量化"]
        prefs.apply_rules(paper, rules)
        prefs.apply_rules(paper, rules)
        self.assertEqual(paper, expected)

    def test_abbreviation_boundaries(self):
        rules = prefs.parse_rules("检索 = RAG")
        for title in ("RAG", "rag-based", "应用RAG研究", "测试（Rag）"):
            with self.subTest(title=title):
                paper = self.paper(title)
                prefs.apply_rules(paper, rules)
                self.assertEqual(paper["autoGroups"], ["检索"])
        for title in ("storage", "RAG2", "RAGs", "xrag", "paragraph"):
            with self.subTest(title=title):
                paper = self.paper(title)
                prefs.apply_rules(paper, rules)
                self.assertEqual(paper["autoGroups"], ["其他"])

    def test_regex_metacharacters_are_literal(self):
        rules = prefs.parse_rules("代码 = C++、a.b、[KV]、foo.*bar")
        for title, expected in (
            ("C++", "代码"), ("a.b", "代码"), ("[KV]", "代码"), ("foo.*bar", "代码"),
            ("C", "其他"), ("axb", "其他"), ("K", "其他"), ("fooANYbar", "其他"),
        ):
            with self.subTest(title=title):
                paper = self.paper(title)
                prefs.apply_rules(paper, rules)
                self.assertEqual(paper["autoGroups"], [expected])

    def test_only_public_subject_fields_inform_classification(self):
        rules = prefs.parse_rules("检索 = retrieval")
        for source in (1, 5, 6, 9, "abstract", "tags"):
            with self.subTest(source=source):
                paper = self.paper()
                if isinstance(source, int):
                    paper["f"][source] = "retrieval"
                else:
                    paper[source] = ["retrieval"] if source == "tags" else "retrieval"
                prefs.apply_rules(paper, rules)
                self.assertEqual(paper["autoGroups"], ["检索"])
        paper = self.paper(note="retrieval", dismissed=["retrieval"], groups=["retrieval"])
        for index in (0, 2, 3, 4, 7, 8, 10, 11, 12):
            paper["f"][index] = "retrieval"
        original = copy.deepcopy(paper)
        prefs.apply_rules(paper, rules)
        self.assertEqual(paper, original)

    def test_reject_bad_rules_and_excessive_limits(self):
        self.assertEqual(prefs.parse_rules("  \n\t"), {})
        for bad in ("无等号", "= RAG", "其他=RAG", "空= ，、", "a=x\nＡ=y",
                    "a" * 51 + "=x", "a=" + "x" * 101, "a=" + ",".join(["x"] * 21),
                    "\n".join(f"方向{i}=test" for i in range(31))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                prefs.parse_rules(bad)
        with self.assertRaisesRegex(ValueError, "第 3 行"):
            prefs.parse_rules("正确 = value\n\n错误")
