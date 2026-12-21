"""Offline, independent topic and model facets inferred from paper metadata."""
from functools import lru_cache
import re
from unicodedata import normalize

from keywords import abstract_signals, enrich


def facets(p):
    """Infer suggestions only. User assignments remain separate and take precedence in the UI."""
    f = list(p.get("f", [])) + [""] * 13
    methods = p.get("suggestedCategories")
    if methods is None:
        methods = enrich(p)["suggestedCategories"]
    method = f[6]
    if p.get("abstract"):
        description, topics = abstract_signals(p["abstract"])
        # Preserve a curated method, and use model-family cues from the abstract
        # only when the corresponding spreadsheet column is unfilled.
        method = " ".join((method.strip() or description, topics if not f[5] else ""))
    groups, models = _infer(f[1], f[5] or p.get("modality", ""), method, f[9], tuple(methods))
    return dict(autoGroups=list(groups), autoModels=list(models))


def classify(p):
    """Legacy card color. A paper is also searchable under all its other groups."""
    return facets(p)["autoGroups"][0]


@lru_cache(maxsize=1024)
def _infer(title, modality, method, benchmarks, methods):
    def clean(s):
        return re.sub(r"[‐‑–—−]", "-", normalize("NFKC", s)).casefold()

    def has(pattern, value):
        return bool(re.search(pattern, value, re.ASCII))

    visual_llm = bool(re.search(r"\bVLLMs?\b", title, re.ASCII))
    title, modality, method, benchmarks = map(clean, (title, modality, method, benchmarks))
    text = " ".join((title, modality, method))
    methods = set(methods)
    quant = bool({"量化与编码", "低秩分解"} & methods)
    # A comparison or a note containing "KV" is not evidence of subject matter.
    # Cover e.g. AnchorKV, KVzip, key/value caching, Chinese KV spellings and prefix caching.
    kv = (has(r"\bkv|kv\b|k/v|key[ /-]*value[ -]+cach|键值(?:对)?缓存|prefix cache compression", text)
          or (quant and has(r"kv[ -]?cache|kv 缓存", benchmarks)))
    agent = "智能体" in methods or has(r"智能体|\bagentic\b|\bagents?\b", text)
    memory = "记忆与状态" in methods or has(r"循环网络|状态空间|recurrent network|\brnns?\b", text)
    analysis = bool({"分析与评测", "训练与引导"} & methods) or has(r"test-time training|测试时训练", text)

    video_gen = has(r"视频生成|视频扩散|视频世界模型|video[ -](?:generation|diffusion|world model|synthesis)", text)
    video_qa = has(r"视频理解|视频问答|video(?: stream)?[ -](?:understanding|qa|question answering)", text)
    speech = has(r"语音|音频|\b(?:audio|speech)\b", text)
    image = has(r"图像|图片|多图|\bimages?\b", text)
    vlm = has(r"视觉[ 与-]?语言|\bvlms?\b|vision[ -]+language|visual[ -]+language|视觉 token|visual tokens?", text)
    # Video QA and streaming video comprehension use the vision-language stack.
    # Autoregressive video generation alone is not evidence of a VLM.
    vlm = vlm or video_qa or visual_llm
    multi = (vlm or video_gen or speech or image or
             has(r"多模态|全模态|视频|\bvideo\b|multi[ -]?modal|\bmllms?\b|omni-llm", text))
    llm = has(r"\bllms?\b|大语言模型|大型语言模型|\blarge[ -]language[ -]models?\b", text)
    if not multi:
        # Text alone also includes classical sequence models and non-language tasks.
        llm = (llm or has(r"\blanguage[ -]models?\b|语言模型|\b(?:qwen|llama|mistral)\d*|长推理", text)
               or has(r"\b(?:longbench|ruler|mmlu|qwen\d*|llama|aime|gsm8k|scbench|niah)\b", benchmarks)
               or ("纯文本" in modality and (kv or agent or has(r"问答|长上下文|推理服务", text))))

    groups = tuple(name for name, hit in [
        ("KV Cache 压缩", kv), ("量化与低秩", quant), ("多模态", multi),
        ("记忆与状态", memory), ("智能体", agent), ("训练与分析", analysis),
    ] if hit)
    models = tuple(name for name, hit in [
        ("LLM", llm), ("VLM", vlm), ("视频理解", video_qa), ("视频生成", video_gen),
        ("语音", speech), ("图像", image), ("多模态", multi),
    ] if hit)
    return groups or ("其他",), models or ("其他",)
