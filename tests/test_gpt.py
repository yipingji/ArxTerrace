"""Mock every CLI process. No login, network, credentials or real papers needed."""
import copy
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import gpt


def result(text, code=0):
    return subprocess.CompletedProcess([], code, text)


LOGIN = result("Logged in using ChatGPT\n")


def completion(answer="结果见 [1]。", suggestions=None):
    return result(json.dumps({"answer": answer, "suggestions": [] if suggestions is None else suggestions}))


class ChatTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"OPENAI_API_KEY": "fake-key", "CODEX_API_KEY": "fake-key",
                                       "OPENAI_BASE_URL": "private", "HOME": "/fake/user"}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        cli = patch("gpt.shutil.which", return_value="/fake/codex")
        self.which = cli.start()
        self.addCleanup(cli.stop)
        process = patch("gpt.subprocess.run", side_effect=[LOGIN, completion()])
        self.run = process.start()
        self.addCleanup(process.stop)
        self.items = [
            {"id": "local-id", "tags": ["测试词"], "note": "private-note", "star": True,
             "f": ["原始序号", "标题甲", "作者甲", "日期甲", "来源甲", "纯文本", "量化", "免训练",
                   "结果甲", "RULER", "private-relevance", "https://private.example/", "批次甲"],
             "categories": ["量化"], "groups": ["方向甲"], "models": ["模型甲"],
             "autoGroups": ["private-auto-group"], "autoModels": ["private-auto-model"],
             "suggestedCategories": ["private-suggested-method"], "dismissed": ["hidden-tag"]},
            {"id": "other-id", "f": ["", "标题乙"] + [""] * 11},
        ]
        self.req = {"ids": ["local-id"], "messages": [{"role": "user", "content": "什么方法？"}]}

    def test_only_selected_fields_and_chat_sent_via_stdin(self):
        self.req["messages"].extend([
            {"role": "assistant", "content": "量化 [1]。"},
            {"role": "user", "content": "适合什么基准？", "extra": "private-extra"},
        ])
        original = copy.deepcopy((self.req, self.items))
        self.assertEqual(gpt.ask(self.req, self.items), {"answer": "结果见 [1]。", "suggestions": []})
        self.assertEqual((self.req, self.items), original)
        login, exec_call = self.run.call_args_list
        self.assertEqual(login.args[0], ["/fake/codex", "login", "status"])
        self.assertNotIn("input", login.kwargs)
        for call in [login, exec_call]:
            self.assertEqual(call.kwargs["env"], {"HOME": "/fake/user"})
            self.assertNotIn("标题甲", str(call.args))
            self.assertGreater(call.kwargs["timeout"], 0)
            self.assertFalse(call.kwargs.get("shell"))
        body = json.loads(exec_call.kwargs["input"])
        self.assertEqual(body["papers"], [{
            "序号": 1, "标题": "标题甲", "作者": "作者甲", "日期": "日期甲", "来源": "来源甲",
            "模态": "纯文本", "方法": "量化", "训练": "免训练", "论文自报结果": "结果甲",
            "基准": "RULER", "研究方向": ["方向甲"], "模型标签": ["模型甲"],
            "方法标签": ["量化"], "数据集": [], "关键词": ["测试词"],
        }])
        self.assertEqual(body["messages"], [
            {"role": m["role"], "content": m["content"]} for m in self.req["messages"]
        ])
        for secret in ("fake-key", "标题乙", "local-id", "private", "hidden-tag", "原始序号", "批次甲"):
            self.assertNotIn(secret, str(self.run.call_args_list))

    def test_dataset_labels_are_distinct_from_keywords_and_scoped_to_selection(self):
        self.items[0].update(datasets=["  RULER ", "ruler", "LongBench v2", "LONGbench  V2", ""],
                             tags=["Ruler", "Longbench v2", "LoRA", "LORA", "测试词"])
        self.items[1].update(datasets=["private-other-dataset"])
        before = copy.deepcopy(self.items)
        gpt.ask(self.req, self.items)
        prompt = self.run.call_args.kwargs["input"]
        p = json.loads(prompt)["papers"][0]
        self.assertEqual(p["数据集"], ["RULER", "LongBench v2"])
        self.assertEqual(p["关键词"], ["LoRA", "测试词"])
        self.assertNotIn("private-other-dataset", prompt)
        self.assertEqual(self.items, before)

    def test_dismissed_keywords_and_datasets_stay_blocked_per_paper(self):
        self.items[0].update(datasets=["RULER"], dismissed=["hidden-tag", "Hidden Dataset"])
        self.items[1].update(datasets=[], autoDatasets=["private-inactive"], dismissed=["Other Tag"])
        self.req["ids"].append("other-id")
        self.run.side_effect = [LOGIN, completion(suggestions=[
            {"index": 1, "tags": ["HIDDEN-TAG", "hidden  dataset ", "ruler", "ＲＵＬＥＲ", "LoRA"]},
            {"index": 1, "tags": ["hidden-tag", " LoRa "]},
            {"index": 2, "tags": ["Other Tag", "hidden-tag"]},
        ])]
        self.assertEqual(gpt.ask(self.req, self.items)["suggestions"], [
            {"id": "local-id", "tags": ["LoRA"]}, {"id": "other-id", "tags": ["hidden-tag"]},
        ])
        prompt = self.run.call_args.kwargs["input"]
        for local_only in ("hidden-tag", "Hidden Dataset", "Other Tag", "private-inactive"):
            self.assertNotIn(local_only, prompt)

    def test_comparison_uses_active_facets_and_excludes_old_relevance(self):
        self.items[0].update(categories=[], relevance="旧相关性")
        self.items[1].update(groups=[], models=[], autoGroups=["方向乙"], autoModels=["模型乙"],
                             suggestedCategories=["合并"])
        self.req["ids"].append("other-id")
        self.req["messages"][0]["content"] = "两篇论文方法有何异同？是否互相引用？"
        gpt.ask(self.req, self.items)
        prompt = self.run.call_args.kwargs["input"]
        a, b = json.loads(prompt)["papers"]
        self.assertEqual(a["方法标签"], [])
        self.assertEqual(b["研究方向"], ["方向乙"])
        self.assertEqual(b["模型标签"], ["模型乙"])
        self.assertEqual(b["方法标签"], ["合并"])
        self.assertNotIn("相关性", prompt)
        self.assertNotIn("private-relevance", prompt)
        command = self.run.call_args.args[0]
        rules = next(x for x in command if x.startswith("developer_instructions="))
        for term in ("选中的论文", "可比", "证据", "推断", "引用关系", "具体差异", "默认返回空数组"):
            self.assertIn(term, rules)
        self.assertIn('model_reasoning_effort="low"', command)

    def test_model_and_effort_come_from_validated_settings(self):
        with patch.dict(os.environ, ARXTERRACE_MODEL="gpt-5.5", ARXTERRACE_CHAT_EFFORT="HIGH"):
            gpt.ask(self.req, self.items)
        command = self.run.call_args.args[0]
        self.assertIn('model="gpt-5.5"', command)
        self.assertIn('model_reasoning_effort="high"', command)
        self.assertNotIn("ARXTERRACE_MODEL", str(self.run.call_args.kwargs["env"]))
        for name, value, default in [("ARXTERRACE_MODEL", "x; rm -rf /", ""),
                                     ("ARXTERRACE_MODEL", "-c evil=1", ""),
                                     ("ARXTERRACE_READ_EFFORT", "maximum", "medium"),
                                     ("ARXTERRACE_READ_EFFORT", "", "medium")]:
            with patch.dict(os.environ, {name: value}):
                self.assertEqual(gpt.setting(name, default), default)

    def test_isolated_exec_in_empty_directory(self):
        def cli(cmd, **kw):
            cwd = Path(kw["cwd"])
            self.assertEqual(list(cwd.iterdir()), [])
            if cmd[1] == "login":
                return LOGIN
            self.assertEqual(cmd[:2], ["/fake/codex", "exec"])
            self.assertEqual(cmd[-1], "-")
            self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")
            schema = Path(cmd[cmd.index("--output-schema") + 1])
            self.assertEqual(json.loads(schema.read_text()), gpt.SCHEMA)
            for arg in ("--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
                        'forced_login_method="chatgpt"', 'web_search="disabled"', 'approval_policy="never"'):
                self.assertIn(arg, cmd)
            disabled = {cmd[i + 1] for i, arg in enumerate(cmd) if arg == "--disable"}
            self.assertLessEqual({"shell_tool", "plugins", "apps", "hooks", "multi_agent", "browser_use",
                                  "multi_agent_v2", "computer_use", "image_generation", "code_mode"}, disabled)
            return completion()

        self.run.side_effect = cli
        gpt.ask(self.req, self.items)
        self.assertFalse(Path(self.run.call_args.kwargs["cwd"]).parent.exists())

    def test_suggestions_use_selection_order_and_bounded_strings(self):
        self.req["ids"].insert(0, "other-id")
        self.run.side_effect = [LOGIN, completion(suggestions=[
            {"index": 2, "tags": ["  LoRA ", "lora", "测试词", "", None, 1, "x" * 61, "a"]},
            {"index": 1, "tags": ["KV cache"]},
            {"index": 2, "tags": ["A", "b", "c", "d", "e"]},
            *({"index": n, "tags": ["invalid"]} for n in (0, -1, 3, "1", True)),
        ])]
        self.assertEqual(gpt.ask(self.req, self.items)["suggestions"], [
            {"id": "local-id", "tags": ["LoRA", "a", "b"]},
            {"id": "other-id", "tags": ["KV cache"]},
        ])

    def test_identical_question_requires_a_fresh_chatgpt_login_check(self):
        self.run.side_effect = [LOGIN, completion(), result("Not logged in", 1)]
        self.assertEqual(gpt.ask(self.req, self.items)["answer"], "结果见 [1]。")
        with self.assertRaisesRegex(ValueError, "ChatGPT"):
            gpt.ask(self.req, self.items)
        self.assertEqual(self.run.call_args.args[0][1:], ["login", "status"])

    def test_input_errors_never_run_cli(self):
        user = self.req["messages"][0]
        for ids in (None, [], "local-id", [1], ["absent"], ["local-id"] * 2, ["local-id"] * 13):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                gpt.ask(dict(self.req, ids=ids), self.items)
        for messages in (None, [], [user, user], [user] * 13, [user] * 3, [None],
                         [dict(user, role="system")], [dict(user, content="")],
                         [dict(user, content=1)], [dict(user, content="x" * 10001)]):
            with self.subTest(messages=messages), self.assertRaises(ValueError):
                gpt.ask(dict(self.req, messages=messages), self.items)
        self.items[0]["f"][6] = "长" * 50001
        with self.assertRaises(ValueError):
            gpt.ask(self.req, self.items)
        self.run.assert_not_called()

    def test_missing_cli_or_non_chatgpt_login(self):
        self.which.return_value = None
        self.assertFalse(gpt.chat_enabled())
        with self.assertRaisesRegex(ValueError, "未找到"):
            gpt.ask(self.req, self.items)
        self.run.assert_not_called()
        self.which.return_value = "/fake/codex"
        for invalid in [result("Logged in using an API key"), result("Not logged in", 1),
                        result("Logged in using ChatGPT", 1)]:
            self.run.reset_mock()
            self.run.side_effect = [invalid]
            with self.assertRaisesRegex(ValueError, "ChatGPT"):
                gpt.ask(self.req, self.items)
            self.run.assert_called_once()

    def test_failures_sanitized_and_lock_released(self):
        for error, message in [(result("fake-key", 1), "请求"), (OSError("fake-key"), "调用"),
                               (subprocess.TimeoutExpired(["fake-key"], 2), "超时")]:
            self.run.side_effect = [LOGIN, error]
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, message) as exc:
                gpt.ask(self.req, self.items)
            self.assertNotIn("fake-key", str(exc.exception))
            self.assertFalse(Path(self.run.call_args.kwargs["cwd"]).parent.exists())
        self.run.reset_mock()
        with gpt.BUSY, self.assertRaisesRegex(ValueError, "稍后"):
            gpt.ask(self.req, self.items)
        self.run.assert_not_called()

    def test_malformed_or_refused_response(self):
        for reply in (result("{}"), result("invalid"), completion("  "), completion(123),
                      result('{"answer":"a","suggestions":"bad"}'), completion(suggestions=[{}])):
            self.run.side_effect = [LOGIN, reply]
            with self.subTest(reply=reply), self.assertRaisesRegex(ValueError, "完整答复"):
                gpt.ask(self.req, self.items)


if __name__ == "__main__":
    unittest.main()
