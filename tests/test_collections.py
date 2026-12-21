import io
import unittest
from contextlib import redirect_stdout

from paper_facets import classify, facets
import arxterrace
import mcp_server


def paper(title, modality="", method="", **kwargs):
    fields = [""] * 13
    fields[1], fields[5], fields[6] = title, modality, method
    p = dict(id="a" * 64, f=fields, **kwargs)
    p.update(facets(p))
    return p


class FacetTest(unittest.TestCase):
    def test_abstract_models_and_topics_ignore_baselines(self):
        p = paper("The new compressor", abstract=(
            "Large language models (LLMs) face a growing key-value (KV) cache. "
            "Existing methods apply token pruning to compress video in VLMs. "
            "We introduce a low-rank method to reduce memory overhead. "
            "Compared to a multi-agent framework, our method is faster."))
        self.assertEqual(p["autoGroups"], ["KV Cache 压缩", "量化与低秩"])
        self.assertEqual(p["autoModels"], ["LLM"])
        p["abstract"] = "We propose sparse attention for streaming video understanding."
        self.assertEqual(facets(p), dict(autoGroups=["多模态"], autoModels=["VLM", "视频理解", "多模态"]))

    def test_manual_method_wins_but_empty_target_may_be_inferred(self):
        p = paper("A new approach", method="跨层 KV 共享",
                  abstract="We present a vector quantization algorithm for vision-language models.")
        self.assertEqual(p["autoGroups"], ["KV Cache 压缩", "多模态"])
        self.assertEqual(p["autoModels"], ["VLM", "多模态"])

    def test_common_subject_keeps_all_models(self):
        for title, modality, model in [
            ("KV Cache Compression", "纯文本", "LLM"),
            ("KV-Cache Compression for VLMs", "", "VLM"),
            ("KV Cache Compression for LLMs and VLMs", "", "LLM"),
            ("视觉语言模型的 KV 缓存压缩", "", "VLM"),
        ]:
            p = paper(title, modality)
            self.assertIn("KV Cache 压缩", p["autoGroups"])
            self.assertIn(model, p["autoModels"])
            self.assertEqual(classify(p), p["autoGroups"][0])
        joint = paper("KV Cache Compression for LLMs and VLMs")
        self.assertTrue({"LLM", "VLM"} <= set(joint["autoModels"]))

    def test_multi_topic_paper(self):
        p = paper("CommitKV: KV Cache Compression for Multimodal Agents",
                  "多模态智能体（视觉-语言加工具调用）", "低秩量化")
        self.assertEqual(p["autoGroups"], ["KV Cache 压缩", "量化与低秩", "多模态", "智能体"])
        self.assertEqual(p["autoModels"], ["VLM", "多模态"])

    def test_video_generation_is_not_video_qa(self):
        generated = paper("KV Cache for Video Diffusion")
        self.assertEqual(generated["autoModels"], ["视频生成", "多模态"])
        qa = paper("Long Streaming Video QA", "视频理解", "压缩历史 KV")
        self.assertEqual(qa["autoModels"], ["VLM", "视频理解", "多模态"])
        for label in ("语音", "图像", "视频生成"):
            self.assertIn("多模态", paper("示例", label)["autoGroups"])

    def test_context_is_not_enough(self):
        p = paper("RNNs with Growing Memory", "纯文本", "循环状态缓存", note="KV Cache for VLM")
        p["f"][10] = "对比 KV Cache 压缩"
        self.assertEqual(facets(p), dict(autoGroups=["记忆与状态"], autoModels=["其他"]))
        self.assertNotIn("LLM", paper("Sequence task", "纯文本")["autoModels"])
        self.assertNotIn("VLM", paper("Optimize vLLM inference")["autoModels"])

    def test_cli_and_mcp_use_effective_facets(self):
        p = paper("KV Cache Compression for LLMs", groups=["精读"], models=["VLM"])
        self.assertEqual(p["autoGroups"], ["KV Cache 压缩"])
        self.assertEqual(p["autoModels"], ["LLM"])
        self.assertEqual(mcp_server.search([p], group="KV Cache 压缩")["total"], 0)
        self.assertEqual(mcp_server.search([p], query="LLM")["total"], 0)
        found = mcp_server.search([p], group="精读", model="vlm")["papers"]
        self.assertEqual(found[0]["models"], ["VLM"])
        with redirect_stdout(io.StringIO()) as output:
            arxterrace.search([p], ["精读", "vlm"])
        self.assertIn("精读\tVLM", output.getvalue())
        p.update(groups=[], models=[])
        self.assertEqual(mcp_server.search([p], group="KV Cache 压缩", model="llm")["total"], 1)
