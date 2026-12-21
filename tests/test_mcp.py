"""Exercise real MCP subprocesses and a real, isolated, offline app server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import app


def call(name, **kwargs):
    return dict(method="tools/call", params=dict(name=name, arguments=kwargs))


class MCPTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        settings = patch.multiple(
            app, DATA=data, book=data / app.book.name, events=data / "events", stamp=data / "stamp",
            sync_info=dict(status="仅保存在本机", syncState="offline", lastSync=None),
            OFFLINE=True, wake=threading.Event(),
        )
        settings.start()
        self.addCleanup(settings.stop)
        self.key = app.save(dict(new=["KV Cache 量化", "https://example.org/test"],
                                 changes=dict(state="在读", note="#机密", tags=["Prefill"],
                                              dismissed=["屏蔽词"])))
        self.ref = dict(id=self.key, revision=app.library()[0]["rev"])

        class QuietHandler(app.Handler):
            def log_message(self, *args):
                pass

        self.server = app.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def exchange(self, *messages, write=False):
        cmd = [sys.executable, str(app.BASE / "mcp_server.py")]
        if write:
            cmd.append("--allow-write")
        init = dict(protocolVersion="2025-11-25", capabilities={}, clientInfo=dict(name="test", version="1"))
        requests = [dict(jsonrpc="2.0", method="initialize", id=0, params=init),
                    dict(jsonrpc="2.0", method="notifications/initialized")]
        requests.extend(dict(jsonrpc="2.0", id=i, **m) for i, m in enumerate(messages, 1))
        env = dict(os.environ, ARXTERRACE_PORT=str(self.server.server_port), ARXTERRACE_NO_SYNC="1",
                   ARXTERRACE_DATA_DIR=str(app.DATA))
        proc = subprocess.run(cmd, env=env, capture_output=True, check=True, timeout=10,
                              input="".join(json.dumps(m) + "\n" for m in requests).encode())
        replies = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([m["id"] for m in replies], list(range(len(messages) + 1)))
        self.assertEqual(replies[0]["result"]["protocolVersion"], init["protocolVersion"])
        self.assertTrue(all(m["jsonrpc"] == "2.0" for m in replies))
        return replies[1:]

    def test_read_only(self):
        listing, search, detail, counts, hidden, denied = self.exchange(
            dict(method="tools/list"), call("search_papers", query="cache prefill"),
            call("get_paper", id=self.key), call("list_categories"),
            call("search_papers", query="机密"), call("append_tags", **self.ref, tags=["X"]))
        self.assertEqual(len(listing["result"]["tools"]), 3)
        self.assertEqual(search["result"]["structuredContent"]["papers"][0]["id"], self.key)
        self.assertNotIn("机密", str(detail))
        self.assertEqual(counts["result"]["structuredContent"]["categories"][0]["count"], 1)
        self.assertEqual(hidden["result"]["structuredContent"]["total"], 0)
        self.assertEqual(denied["error"]["code"], -32602)
        self.assertEqual(app.library()[0]["rev"], self.ref["revision"])

    def test_project_column_excluded_but_title_searchable(self):
        papers = [
            dict(id="a" * 64, f=["", "A"] + [""] * 8 + ["高：与 Example-Cache 对比", "", ""],
                 relevance="高"),
            dict(id="b" * 64, f=["", "Example-Cache: Study"] + [""] * 11),
        ]
        with patch.object(app, "api", return_value={"items": papers}):
            listed, search, detail = self.exchange(
                call("search_papers"), call("search_papers", query="Example-Cache"),
                call("get_paper", id=papers[0]["id"]))
        matches = search["result"]["structuredContent"]["papers"]
        self.assertEqual([p["title"] for p in matches], ["Example-Cache: Study"])
        for reply in (listed, search, detail):
            self.assertNotIn("relevance", str(reply))
            self.assertNotIn("privateRelevance", str(reply))
            self.assertNotIn("与 Example-Cache 对比", str(reply))

    def test_search_includes_abstract_but_only_detail_returns_it(self):
        papers = [
            dict(id="a" * 64, f=["", "A"] + [""] * 11, abstract="Residual reconstruction"),
            dict(id="b" * 64, f=["", "B"] + [""] * 11),
        ]
        with patch.object(app, "api", return_value={"items": papers}):
            search, detail, empty, denied = self.exchange(
                call("search_papers", query="residual"),
                call("get_paper", id=papers[0]["id"]), call("get_paper", id=papers[1]["id"]),
                call("import", source="1706.03762"), write=True)
        matches = search["result"]["structuredContent"]["papers"]
        self.assertEqual([p["title"] for p in matches], ["A"])
        self.assertNotIn("abstract", matches[0])
        self.assertEqual(detail["result"]["structuredContent"]["abstract"], papers[0]["abstract"])
        self.assertEqual(empty["result"]["structuredContent"]["abstract"], "")
        self.assertEqual(denied["error"]["code"], -32602)

    def test_dataset_search_and_counts(self):
        papers = [
            dict(id="a" * 64, f=["", "A"] + [""] * 11, models=["LLM"], tags=["检索", "longbench v2", "RULER"],
                 datasets=["LongBench v2", "RULER", "ruler"]),
            dict(id="b" * 64, f=["", "B"] + [""] * 11, tags=["LongBench", "ruler"], datasets=["LongBench", "ruler"]),
            dict(id="c" * 64, f=["", "C"] + [""] * 11, tags=["LongBench"]),
        ]
        with patch.object(app, "api", return_value={"items": papers}):
            loose, exact, mixed, detail, counts, invalid = self.exchange(
                call("search_papers", query="longbench"),
                call("search_papers", dataset="longbench"),
                call("search_papers", query="检索", dataset="LongBench v2", model="llm"),
                call("get_paper", id=papers[0]["id"]), call("list_categories"),
                call("search_papers", dataset=["longbench"]))
        self.assertEqual(loose["result"]["structuredContent"]["total"], 3)
        self.assertEqual([p["title"] for p in exact["result"]["structuredContent"]["papers"]], ["B"])
        for p in [mixed["result"]["structuredContent"]["papers"][0], detail["result"]["structuredContent"]]:
            self.assertEqual(p["datasets"], ["LongBench v2", "RULER"])
            self.assertEqual(p["tags"], ["检索"])
        self.assertEqual({d["name"]: d["count"] for d in counts["result"]["structuredContent"]["datasets"]},
                         {"RULER": 2, "LongBench": 1, "LongBench v2": 1})
        self.assertTrue(invalid["result"]["isError"])

    def test_dataset_only_is_displayed_separately_and_not_readded(self):
        paper = dict(id=self.key, rev=self.ref["revision"], f=["", "A"] + [""] * 11,
                     tags=["LongBench"], datasets=["LongBench"])
        with patch.object(app, "api", return_value={"items": [paper]}):
            detail, duplicate = self.exchange(
                call("get_paper", id=self.key), call("append_tags", **self.ref, tags=["longbench"]),
                write=True)
        result = detail["result"]["structuredContent"]
        self.assertEqual(result["datasets"], ["LongBench"])
        self.assertEqual(result["tags"], [])
        self.assertEqual(duplicate["result"]["structuredContent"]["added"], [])
        self.assertEqual(app.library()[0]["rev"], self.ref["revision"])

    def test_append(self):
        old = app.api()["items"][0]["suggestedCategories"]
        listing, first, stale, latest = self.exchange(
            dict(method="tools/list"), call("append_tags", **self.ref, tags=["prefill", "KV", "kv"]),
            call("append_categories", **self.ref, categories=["系统"]),
            call("get_paper", id=self.key), write=True)
        self.assertEqual(len(listing["result"]["tools"]), 5)
        self.assertEqual(first["result"]["structuredContent"]["added"], ["KV"])
        self.assertTrue(stale["result"]["isError"])
        rev = latest["result"]["structuredContent"]["revision"]
        self.exchange(call("append_categories", id=self.key, revision=rev, categories=["新增"]), write=True)
        paper = app.library()[0]
        self.assertEqual(paper["categories"], old + ["新增"])
        self.assertEqual(paper["tags"], ["Prefill", "KV"])
        self.assertEqual(paper["state"], "在读")
        self.assertEqual(paper["note"], "#机密")

    def test_first_edit_of_imported_paper(self):
        fields = ["", "首次编辑"] + [""] * 11
        key = app.paper_id(fields)
        app.book.touch()
        with patch.object(app, "read", side_effect=lambda _: {key: dict(id=key, f=fields)}):
            before, saved, after = self.exchange(
                call("get_paper", id=key), call("append_tags", id=key, revision="0", tags=["测试"]),
                call("get_paper", id=key), write=True)
        self.assertEqual(before["result"]["structuredContent"]["revision"], "0")
        self.assertEqual(saved["result"]["structuredContent"]["added"], ["测试"])
        self.assertNotEqual(after["result"]["structuredContent"]["revision"], "0")

    def test_no_bypass(self):
        results = self.exchange(
            call("append_tags", **self.ref, tags=["X"], note="覆盖"),
            call("append_tags", **self.ref, tags=["X", "屏蔽词"]),
            call("append_tags", **self.ref, tags="X"),
            call("append_tags", id=self.key, tags=["X"]),
            call("append_categories", **self.ref, categories=[" "]),
            call("search_papers", limit=True), write=True)
        for reply in results:
            self.assertTrue(reply["result"]["isError"])
        self.assertEqual(app.library()[0]["rev"], self.ref["revision"])
