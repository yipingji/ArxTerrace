import copy
import unittest

from keywords import enrich


def paper(title="", method="", modality="", benchmarks="", relation="", **extras):
    f = [""] * 13
    f[1], f[5], f[6], f[9], f[10] = title, modality, method, benchmarks, relation
    return {"f": f, **extras}


class KeywordTests(unittest.TestCase):
    def test_reading_metadata(self):
        item = paper("Latent Compaction with Test-Time Training", "学习式压缩：从全缓存模型蒸馏",
                     "纯文本（长推理）", "RULER、LongBench（Qwen3-4B）", "高：主要对照")
        result = enrich(item)
        self.assertEqual(result["suggestedCategories"], ["学习式压缩"])
        self.assertEqual(result["suggestedTags"],
                         ["测试时训练", "蒸馏", "长推理", "RULER", "LongBench", "Qwen3"])
        self.assertEqual(result["modality"], "纯文本")
        self.assertNotIn("relevance", result)

    def test_multi_method(self):
        result = enrich(paper("Low‑Rank KV Compression", "量化加驱逐",
                              "视频生成（自回归扩散）", relation="低中：一个例子"))
        self.assertCountEqual(result["suggestedCategories"],
                              ["量化与编码", "驱逐与剪枝", "低秩分解"])
        self.assertEqual(result["modality"], "视频生成")
        self.assertNotIn("relevance", result)

    def test_no_borrowed_methods(self):
        result = enrich(paper("Behavior-Preserving KV Cache Compression", "驱逐",
                              benchmarks="长上下文检索、推理", relation="中高：可与量化和 LoRA 结合"))
        self.assertEqual(result["suggestedCategories"], ["驱逐与剪枝"])
        self.assertNotIn("LoRA", result["suggestedTags"])

    def test_manual_choices_remain_with_caller(self):
        item = paper("KV Cache Pruning", "剪枝", note="使用LoRA训练 #再读 #再读",
                     dismissed=["LoRA"], tags=["再读"], categories=["驱逐与剪枝"])
        original = copy.deepcopy(item)
        result = enrich(item)
        self.assertEqual(result["suggestedTags"], ["再读", "LoRA"])
        self.assertEqual(result["suggestedCategories"], ["驱逐与剪枝"])
        self.assertEqual(item, original)
        result["suggestedTags"].clear()
        self.assertEqual(enrich(item)["suggestedTags"], ["再读", "LoRA"])
        item["note"] = "改试 qlora"
        self.assertEqual(enrich(item)["suggestedTags"], ["QLoRA"])

    def test_specific_names_wins_over_substrings(self):
        item = paper("Improving VLLM quality", benchmarks="MATH500、MATH-500、Qwen3-Omni、MMLU-Pro")
        self.assertEqual(enrich(item)["suggestedTags"], ["MATH-500", "Qwen3-Omni", "MMLU-Pro"])

    def test_yoco_family(self):
        yoco = enrich(paper("You Only Cache Once: Decoder-Decoder Architectures for Language Models"))
        self.assertIn("YOCO", yoco["suggestedTags"])
        self.assertIn("跨层 KV 共享", yoco["suggestedCategories"])
        cla = enrich(paper("Reducing Transformer Key-Value Cache Size with Cross-Layer Attention"))
        self.assertIn("跨层 KV 共享", cla["suggestedCategories"])
        self.assertNotIn("YOCO", cla["suggestedTags"])

    def test_unknown_data(self):
        self.assertEqual(enrich({}), {
            "suggestedCategories": [], "suggestedTags": [],
            "modality": "未标注",
        })
        self.assertEqual(enrich(paper("DemoKV: A novel idea"))["suggestedTags"], ["DemoKV"])

    def test_abstract_selects_contribution_not_baselines(self):
        item = paper("A compact representation", abstract=(
            "Prior methods use LoRA and pruning. Unlike token eviction, we propose a training-free "
            "low-rank approximation for the KV cache of large language models. "
            "Our method achieves better accuracy than vector quantization. "
            "We compare against YOCO and sparse attention on RULER."))
        result = enrich(item)
        self.assertEqual(result["suggestedCategories"], ["低秩分解"])
        self.assertEqual(result["suggestedTags"], ["低秩", "免训练"])
        self.assertEqual(result["modality"], "纯文本")

    def test_abstract_change_refreshes_suggestions(self):
        item = paper("A compact representation", abstract=(
            "We propose query-aware token pruning for vision-language models, without quantization. "
            "Our method uses a sliding window."))
        self.assertEqual(enrich(item)["suggestedTags"], ["查询感知", "剪枝", "滑动窗口"])
        self.assertEqual(enrich(item)["suggestedCategories"], ["驱逐与剪枝"])
        self.assertEqual(enrich(item)["modality"], "视觉语言")
        item["abstract"] = "We share KV heads across multiple layers to reduce memory usage."
        self.assertEqual(enrich(item)["suggestedCategories"], ["跨层 KV 共享"])
        self.assertEqual(enrich(item)["suggestedTags"], ["跨层 KV 共享"])
        item["abstract"] = ""
        self.assertEqual(enrich(item)["suggestedCategories"], [])

    def test_manual_method_and_modality_override_abstract(self):
        item = paper("Study", method="低秩", modality="纯文本")
        expected = enrich(item)
        item["abstract"] = "We propose vector quantization for speech models."
        self.assertEqual(enrich(item), expected)
