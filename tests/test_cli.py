import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

import arxterrace


def response(obj):
    return io.BytesIO(json.dumps(obj).encode())


class CliTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("arxterrace.build_opener")
        self.http = patcher.start().return_value.open
        self.addCleanup(patcher.stop)
        self.paper = {
            "id": "a" * 64,
            "rev": "v2",
            "f": ["1", "Cache Study"] + [""] * 9 + ["https://example.com/p", ""],
            "tags": ["RULER"],
            "datasets": ["RULER"],
            "note": "个人笔记",
            "state": "在读",
            "dismissed": ["Prefill", "剪枝"],
            "suggestedCategories": ["驱逐"],
        }
        other = {"id": "a" * 10 + "b" * 54, "f": ["", "Other"] + [""] * 11}
        self.api = {"items": [self.paper, other]}
        self.http.side_effect = [response(self.api)]

    def cli(self, *args, expected=0):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(arxterrace.main(args), expected, out.getvalue())
        return out.getvalue()

    def test_search_prefix_unique_across_whole_library(self):
        output = self.cli("search", "cache", "驱逐")
        self.assertEqual(output.split("\t")[0], "a" * 11)
        self.assertIn("https://example.com/p", output)
        self.assertNotIn("个人笔记", output)
        self.assertEqual(self.http.call_args.kwargs["timeout"], 10)

    def test_abstract_search(self):
        self.paper["abstract"] = "Online residual reconstruction via a sparse basis."
        self.http.side_effect = [response(self.api)]
        output = self.cli("search", "Residual", "驱逐")
        self.assertIn("Cache Study", output)
        self.assertNotIn("Other", output)

    @patch.dict(os.environ, ARXTERRACE_PORT="26000")
    def test_add_arxiv_or_report_duplicate(self):
        for created, source, message in [
            (True, "1706.03762", "已收录"),
            (False, "https://arxiv.org/abs/1706.03762", "已存在"),
        ]:
            with self.subTest(source=source):
                self.http.reset_mock()
                self.http.side_effect = [response(dict(id=self.paper["id"], title="New Study", created=created))]
                output = self.cli("add", " " + source + " ")
                self.assertIn(message, output)
                self.assertEqual(len(output.splitlines()), 1)
                self.assertIn("New Study", output)
                self.assertIn(self.paper["id"], output)
                self.assertEqual(self.http.call_count, 1)
                req = self.http.call_args.args[0]
                self.assertEqual(req.get_method(), "POST")
                self.assertEqual(req.full_url, "http://127.0.0.1:26000/import")
                self.assertEqual(req.get_header("Origin"), "http://127.0.0.1:26000")
                self.assertEqual(json.loads(req.data), {"source": source})
                self.assertEqual(self.http.call_args.kwargs["timeout"], 35)

    def test_add_avoids_unconfirmed_success_and_automatic_retries(self):
        self.assertIn("请提供", self.cli("add", " ", expected=1))
        self.http.assert_not_called()
        self.http.side_effect = [TimeoutError(), response({"created": True})]
        self.assertIn("超时", self.cli("add", "1706.03762", expected=1))
        self.assertIn("无法确认", self.cli("add", "1706.03762", expected=1))
        self.assertEqual(self.http.call_count, 2)

    def test_add_batch_keeps_input_order_and_counts_duplicates(self):
        first = dict(id="a" * 64, title="Study A", created=True)
        second = dict(id="b" * 64, title="Study B", created=True)
        self.http.side_effect = [response(first), response(second), response(dict(first, created=False))]
        url = "https://arxiv.org/abs/2405.05254"
        output = self.cli("add", "1706.03762", f"  {url}\r\n\n 1706.03762  \n")
        self.assertEqual(output.splitlines()[-1], "批量收录完成，新增 2 篇，重复 1 篇，失败 0 篇。")
        self.assertIn("已存在，未重复收录\tStudy A", output)
        requests = [call.args[0] for call in self.http.call_args_list]
        self.assertTrue(all(req.full_url.endswith("/import") for req in requests))
        self.assertEqual([json.loads(req.data)["source"] for req in requests],
                         ["1706.03762", url, "1706.03762"])

    def test_add_multiline_continues_after_bad_input_and_timeout(self):
        self.http.side_effect = [
            HTTPError("mock", 400, "Bad Request", {}, response("编号无效")),
            TimeoutError(),
            response(dict(id="c" * 64, title="Last Study", created=True)),
        ]
        output = self.cli("add", "invalid\n1706.03762\n2405.05254", expected=1)
        self.assertIn("收录失败\tinvalid\t服务返回 400，编号无效", output)
        self.assertIn("收录失败\t1706.03762\t收录请求超时", output)
        self.assertIn("已收录\tLast Study", output)
        self.assertIn("新增 1 篇，重复 0 篇，失败 2 篇", output)
        self.assertEqual(self.http.call_count, 3)

    def test_dataset_is_searchable_and_separate_from_keywords(self):
        self.paper.update(tags=["校准", "LongBench v2", "ruler"], datasets=["LongBench v2", "RULER"], models=["LLM"])
        self.api["items"][1].update(tags=["RULER", "LongBench"], datasets=["LongBench"], models=["LLM"])
        self.http.side_effect = [response(self.api) for _ in range(4)]
        self.assertIn("Other", self.cli("search", "LongBench"))
        output = self.cli("search", "校准", "--model", "llm", "--dataset", "longbench v2")
        self.assertIn("关键词 校准\t", output)
        self.assertIn("数据集 LongBench v2、RULER", output)
        self.assertNotIn("Cache Study", self.cli("search", "--dataset", "LongBench"))
        self.assertNotIn("Other", self.cli("search", "--dataset", "ruler"))

    def test_dataset_only_is_shown_once_and_already_known(self):
        self.http.side_effect = [response(self.api), response(self.api)]
        output = self.cli("search", "ruler")
        self.assertIn("关键词 —", output)
        self.assertEqual(output.count("RULER"), 1)
        self.assertIn("无需保存", self.cli("tag", "a" * 11, "ruler"))
        self.assertEqual(self.http.call_count, 2)

    def test_ignore_project_column_but_preserve_title_and_tags(self):
        self.paper["f"][10] = "高：与 Example-Cache 对比"
        other = self.api["items"][1]
        other["f"][1] = "Example-Cache: Study"
        self.http.side_effect = [response(self.api)]
        output = self.cli("search", "Example-Cache")
        self.assertNotIn("Cache Study", output)
        self.assertIn("Example-Cache: Study", output)
        self.paper["tags"].append("Example-Cache")
        self.http.side_effect = [response(self.api)]
        self.assertIn("Cache Study", self.cli("search", "Example-Cache"))

    @patch.dict(os.environ, ARXTERRACE_PORT="26000")
    def test_append_preserves_state_and_uses_revision(self):
        self.http.side_effect = [response(self.api), response(self.paper["id"])]
        self.cli("tag", "A" * 11, "ruler", " prefill ", "KV cache", "PREFILL")
        get, post = [call.args[0] for call in self.http.call_args_list]
        self.assertEqual([call.kwargs["timeout"] for call in self.http.call_args_list], [10, 10])
        self.assertEqual(get.full_url, "http://127.0.0.1:26000/api")
        self.assertEqual(post.full_url, "http://127.0.0.1:26000/save")
        self.assertEqual(post.get_header("Origin"), "http://127.0.0.1:26000")
        self.assertEqual(json.loads(post.data), {
            "id": self.paper["id"], "rev": "v2",
            "changes": {"tags": ["RULER", "prefill", "KV cache"], "dismissed": ["剪枝"]},
        })

    def test_safe_no_op(self):
        for args, code in [
            (["a" * 10, "新词"], 1), (["c" * 10, "新词"], 1),
            (["a" * 11, "ruler"], 0), (["a" * 11, "新词", "--dry-run"], 0),
        ]:
            with self.subTest(args=args):
                self.http.side_effect = [response(self.api)]
                self.http.reset_mock()
                self.cli("tag", *args, expected=code)
                self.assertEqual(self.http.call_count, 1)

    def test_conflict_no_retry(self):
        conflict = HTTPError("mock", 409, "Conflict", {}, response("记录已更新"))
        self.http.side_effect = [response(self.api), conflict]
        output = self.cli("tag", "a" * 11, "新词", expected=1)
        self.assertIn("记录已更新", output)
        self.assertEqual(self.http.call_count, 2)
