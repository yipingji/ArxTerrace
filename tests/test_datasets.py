import unittest

from paper_datasets import extract_datasets


def fields(benchmarks="", training="", results=""):
    f = [""] * 13
    f[9], f[7], f[8] = benchmarks, training, results
    return f


class DatasetTests(unittest.TestCase):
    def test_new_benchmarks_keep_variants_and_punctuation(self):
        f = fields("MMBench-Video, VideoMME, V*Bench, VBench-Long, MovieGen Benchmark, "
                   "HumanEval+, PIE-Bench++, BrowseComp-Plus and GPQA-D.")
        self.assertEqual(extract_datasets(f), [
            "MMBench-Video", "VideoMME", "V*Bench", "VBench-Long", "MovieGenBench",
            "HumanEval+", "PIE-Bench++", "BrowseComp-Plus", "GPQA Diamond"])
        self.assertEqual(extract_datasets(fields("A spiral, VVVBench and ordinary math.")), [])

    def test_context_lengths_and_versions(self):
        f = fields("RULER-4K、RULER-8192、RULER 4K/16K、LongBench v2、LongBench、LongBenchV2")
        self.assertEqual(extract_datasets(f), ["RULER", "LongBench v2", "LongBench"])
        f = fields("MRCR-v2、RULER‑v2、GraphWalks、LongPPL、AgentPPL")
        self.assertEqual(extract_datasets(f), ["MRCR v2", "RULER v2", "GraphWalks"])

    def test_aliases_and_splits(self):
        f = fields("Needle-in-a-Haystack、ARC-C/E、OBQA、PIQA、WinoGrande、SciQ、OpenBookQA、NIAH")
        self.assertEqual(extract_datasets(f), [
            "NIAH", "ARC-Challenge", "ARC-Easy", "OpenBookQA", "PIQA", "WinoGrande", "SciQ",
        ])
        self.assertEqual(extract_datasets(fields("ARC")), ["ARC"])
        self.assertEqual(extract_datasets(fields("ARC-E / C；ARC-Easy")),
                         ["ARC-Easy", "ARC-Challenge"])
        f = fields("AIME 2024/2025、AIME24、AIME-2025、MATH500、MATH-500、GSM8K")
        self.assertEqual(extract_datasets(f), ["AIME", "MATH-500", "GSM8K"])

    def test_embedded_lists_and_variant_names(self):
        f = fields("RA-QA（Natural Questions、TriviaQA、PopQA、ASQA、HotpotQA）、RULER-4K")
        self.assertEqual(extract_datasets(f), [
            "Natural Questions", "TriviaQA", "PopQA", "ASQA", "HotpotQA", "RULER",
        ])
        f = fields("MMLongBench-Doc、TinyMMLU、MMLU-Pro、System-IFEval、∞Bench、SWE-bench Lite")
        self.assertEqual(extract_datasets(f), [
            "MMLongBench-Doc", "TinyMMLU", "MMLU-Pro", "System-IFEval", "∞Bench", "SWE-bench Lite",
        ])

    def test_training_corpus_is_additional_and_deduplicated(self):
        f = fields("HellaSwag、OpenBookQA、ARC-Easy", "1.1B 模型在 SlimPajama 的 100B token 子集上从头训练。")
        self.assertEqual(extract_datasets(f), ["HellaSwag", "OpenBookQA", "ARC-Easy", "SlimPajama"])
        self.assertEqual(extract_datasets(fields("FineWeb", "训练在 FineWeb，RULER 用于对照")), ["FineWeb"])

    def test_results_only_when_no_benchmark_name(self):
        f = fields("5 个自回归模型", results="存储降 14.46~21.13×，VBench 掉 <1%")
        self.assertEqual(extract_datasets(f), ["VBench"])
        f = fields("VideoMME-Long", results="VideoMME 长视频 +2.4 个百分点")
        self.assertEqual(extract_datasets(f), ["VideoMME-Long"])
        self.assertEqual(extract_datasets(fields(results="未评测 RULER")), [])

    def test_ignore_models_methods_metrics_and_non_benchmark_text(self):
        f = fields("长文本理解、对话、数学、检索、ICL、PPL、CLIP、VQAScore、vLLM、Self Forcing、LongLive、"
                   "Qwen3、Qwen2.5-Omni、RAG、F1、EHR、召回率、ARC-AGI、quality drop、length limit")
        f[1] = f[6] = f[10] = "RULER / VBench / LongBench"
        copy = list(f)
        self.assertEqual(extract_datasets(f), [])
        self.assertEqual(f, copy)
        self.assertEqual(extract_datasets([]), [])
        self.assertEqual(extract_datasets(fields("摘要未列名")), [])
