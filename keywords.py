"""Offline suggestions from the paper's own metadata and reading notes."""

import re
from functools import lru_cache
from unicodedata import normalize


_DASHES = str.maketrans("‐‑–—−", "-----")


def _text(value):
    return normalize("NFKC", value or "").translate(_DASHES)


# Match the title and method only. The comparison column often names a
# competing method, and the evaluation column often names unrelated tasks.
_METHODS = [
    ("跨层 KV 共享", r"跨层.{0,8}(?:共享|复用|融合)|跨层.{0,6}KV|层间.{0,5}共享|cross[ -]layer (?:attention|(?:kv|key.value) (?:sharing|compression))|multi.layer key.value heads|\bYOCO\b|you only cache once"),
    ("驱逐与剪枝", r"驱逐|剪枝|删去冗余|保留 top-?k|evict|pruning|token selection"),
    ("合并与聚合", r"合并式|^合并|自适应合并|锚点合并|合并(?:视觉|视频|音频| ?token)|池化|融合 V|信息并入|(?:token|cache|kv) merg|pooling"),
    ("学习式压缩", r"学习式|训练期方法|学习索引器|学习压缩|可学习正交基|自蒸馏|learn(?:ed|able) .{0,20}(?:compress|evict)|test-time training"),
    ("量化与编码", r"量化|残差编码|变换编码|熵编码|HEVC|FP4|quantiz|quantis|low-bit|\d+-bit|residual coding"),
    ("低秩分解", r"低秩|SVD|low[ -]rank|rank allocation"),
    ("检索与稀疏注意力", r"检索|稀疏注意力|证据索引|向量搜索|retriev|sparse attention|\bRAG\b"),
    ("校准与补偿", r"补偿|回填|残差修正|注意力校准|Attention Matching|calibration|compensation"),
    ("记忆与状态", r"记忆管理|(?:外部|显式|潜|视觉|权重|分段|智能体|长期|关联)记忆|历史 KV 库|循环(?:状态|压缩|网络)|快权重|线性注意力|状态空间|delta rule|memor(?:y|ies)\b(?! management)|fast[ -]weights?|linear attention|\bRNNs?\b"),
    ("系统与架构", r"^系统:|架构层面|分页|重算|重构内核|融合解量化|推理服务|GPU KV|PagedAttention|offload|\bserving\b|recompute"),
    ("智能体", r"智能体|\bagents?\b|agentic|自编排|工具调用"),
    ("分析与评测", r"分析|评测|综述|可解释性|理论|audit|survey|benchmark|theoretic|analysis|interpretability"),
    ("训练与引导", r"重参数化|推理引导|强化学习|GRPO|训练期方法|微调|\bRL\b|fine[ -]?tuning|reinforcement learning|prefix-tuning|steering"),
]

# Ordered aliases supply stable labels even if the note and paper use
# different languages or spellings for the same concept.
_CONCEPTS = [
    ("YOCO", r"YOCO|You Only Cache Once"),
    ("跨层 KV 共享", r"跨层 ?KV ?共享|cross[ -]layer KV sharing|KV sharing across layers|cross-layer attention"),
    ("测试时训练", r"测试时训练|test[ -]time training|TTT"),
    ("蒸馏", r"蒸馏|distill(?:ation)?"),
    ("锚点", r"锚点|anchors?|anchored"),
    ("残差", r"残差|residuals?"),
    ("密度估计", r"密度度量|density[ -]guided"),
    ("多跳问答", r"多跳问答|multi[ -]hop"),
    ("信息回填", r"信息回填|信息并入"),
    ("文档检索", r"文档检索|document retrieval"),
    ("稀疏检索", r"稀疏检索|sparse retrieval"),
    ("注意力稀释", r"注意力稀释|attention dilution"),
    ("注意力头", r"注意力头|attention heads?"),
    ("线性探针", r"线性探针|linear probes?"),
    ("极小极大风险", r"极小极大|minimax"),
    ("稀疏近似", r"稀疏近似|sparse approximation"),
    ("文档专属 KV", r"专属 KV|document-specific KV"),
    ("重建", r"重建|reconstruction"),
    ("注意力匹配", r"attention matching|注意力匹配"),
    ("长推理", r"长推理|long CoT|long reasoning"),
    ("KL 散度", r"KL(?: divergence)?|KL 散度"),
    ("语义检索", r"语义检索|semantic[ -]retrieval"),
    ("分层预算", r"各层预算|层预算|分层预算|layer-wise budget"),
    ("低秩", r"低秩|low[ -]rank"),
    ("向量量化", r"向量量化|vector quantiz(?:ation|er)"),
    ("稀疏注意力", r"稀疏注意力|sparse attention"),
    ("变换编码", r"变换编码|transform coding"),
    ("比特分配", r"分配.{0,3}比特|bit[ -]allocation"),
    ("低比特", r"低比特|low[ -]bit|[124]-bit"),
    ("推理解码", r"解码(?!器)|decode[ -]time"),
    ("CoT", r"CoT|chain[ -]of[ -]thought|思维链"),
    ("视觉 token", r"视觉 ?token|visual tokens?"),
    ("关键帧", r"关键帧|key ?frames?"),
    ("多粒度压缩", r"多粒度压缩|multi[ -]grained"),
    ("流式视频", r"流式.{0,5}视频|视频理解\(流式|streaming video|video stream|online video"),
    ("自回归", r"自回归|autoregressive"),
    ("扩散模型", r"扩散|diffusion"),
    ("冗余度", r"冗余|redundancy"),
    ("池化", r"池化|pooling"),
    ("查询无关", r"query[ -]agnostic|查询无关|问题出现前"),
    ("查询感知", r"query[ -]aware|查询感知"),
    ("分块压缩", r"分块压缩|chunked"),
    ("跨层复用", r"跨层复用|cross-layer sharing"),
    ("证据链", r"证据链|evidence chains?"),
    ("代理查询", r"代理查询|surrogate quer(?:y|ies)"),
    ("观察窗口", r"观察窗口|observation window"),
    ("聚类", r"聚类|clustering"),
    ("门控", r"门控|gated|gating"),
    ("动态检索", r"动态检索|dynamic retrieval"),
    ("超网络", r"超网络|hypernetworks?"),
    ("岭回归", r"岭回归|ridge regression"),
    ("长期记忆", r"长期记忆|长程记忆|long[ -]term memory"),
    ("快权重", r"快权重|fast[ -]weights?"),
    ("线性注意力", r"线性注意力|linear attention"),
    ("循环记忆", r"循环压缩|循环状态|recurrent memory"),
    ("稀疏寻址", r"寻址|稀疏地址|稀疏读写|selectively addressable"),
    ("强化学习", r"强化学习|RL|reinforcement learning|GRPO"),
    ("工具调用", r"工具调用|工具核查|摘要工具|tool use|tool calling"),
    ("多智能体", r"多智能体|multi[ -]agent"),
    ("泛化", r"泛化|generalization"),
    ("可解释性", r"可解释性|interpretability"),
    ("安全性", r"安全|safety|safe"),
    ("免训练", r"免训练|免重训|training[ -]free"),
]

# Keep canonical casing and match longer names first (e.g. MMLU-Pro).
_NAMES = """
LoRA|QLoRA|SVD|HEVC|ASR|FP4|MLA|MoE|RoPE|CSA2|QJL|Perceiver|PagedAttention|vLLM|SGLang
Delta Rule|Gated DeltaNet|kNN|GRPO|DAPO|MLP|RAG|Prefix-Tuning|ICL|FlashAttention|GQA
Qwen3-Omni|Qwen2.5-Omni|Qwen3|Qwen2.5|MiniCPM|Gemma3|DeepSeek-V4.1-Flash|Llama|Mistral
LongBench v2|LongBench|RULER|Phonebook Lookup|HELMET|SCBench|NIAH|MATH-500|GSM8K
HotpotQA|2WikiMultiHopQA|MuSiQue|SQuAD|QASPER|MTOB|LongHealth|QuALITY|TinyMMLU|MMLU-Pro
MMLU|IFEval|FineWeb|AIME|ChartQA|DocVQA|VizWiz|TextVQA|TextCaps|COCO|Video-TT|RVS-Ego
OpenASR|KVPress Benchmark|VBench|AndroTMem-Bench|MMLongBench-Doc|∞Bench|MemoryAgentBench
LoCoMo|WikiText-103|HaluEval|ICIR-MCQ|Speech Commands|Path-X|MerRec|EHR|GAIA|SWE-bench Lite
CG-Bench|LVBench|VideoMME-Long|OVO-Bench|StreamingBench|CIFAR-10|TCGA-HNSCC|CLIP|VQAScore
"""
_CANONICAL = {name.casefold(): name for name in _NAMES.strip().replace("\n", "|").split("|")}
_CANONICAL["math500"] = "MATH-500"


def _bounded(pattern):
    # Unlike \b, these boundaries work in e.g. "使用LoRA训练".
    return re.compile(r"(?<![a-z0-9])(?:" + pattern + r")(?![a-z0-9])", re.I | re.ASCII)


_NAME_PATTERN = _bounded("|".join(map(re.escape, sorted(_CANONICAL, key=len, reverse=True))))
_KEYWORDS = [(name, _bounded(pattern)) for name, pattern in _CONCEPTS]
_CATEGORIES = [(name, re.compile(pattern, re.I | re.M | re.ASCII)) for name, pattern in _METHODS]

# Treat background and comparisons as distinct from the paper's own claims.
# Only use background to identify the problem or target model family.
_CLAIM = re.compile(
    r"\b(?:we (?:propose|introduce|present|develop|design|construct|use|leverage|extend|"
    r"exploit|combine|apply|compress|quantize|prune|learn|devise|adopt|formulate)"
    r"|our (?:approach|method|framework|model|system|algorithm|architecture|solution|strategy)"
    r"|this (?:paper|work|study) (?:introduces|proposes|presents|develops|explores))\b", re.I)
_BACKGROUND = re.compile(
    r"\b(?:prior|previous|existing|traditional|conventional|earlier|other) "
    r"(?:\w+[- ]){0,3}(?:work|approaches?|methods?|models?|techniques?|strategies|solutions?)\b"
    r"|^(?:unlike|while|although|recent|most|many|compared|in contrast|experiments?|results?|"
    r"evaluations?|on (?:the |\d)|we (?:evaluate|compare|show|demonstrate|test))\b", re.I)
_COMPARISON = re.compile(
    r"\b(?:unlike|(?:as )?compared (?:with|to)|in contrast (?:with|to)|instead of|rather than|"
    r"without|avoids?|eliminates? the need for|does not|do not|requires? no|outperforms?|"
    r"surpasses?|beats?|vs|versus|against|superior to|better(?: \w+){0,3} than|whereas|"
    r"(?:previous|prior|existing) (?:\w+[- ]){0,3}(?:methods?|approaches?|work))\b", re.I)
_TOPICS = [
    ("KV cache", r"\bkv[ -]?cach|\bkey[ /-]*value(?: \(kv\))?[ -]cach"),
    ("VLM", r"\bl?vlms?\b|vision[ -]language|visual[ -]language|visual tokens?|\bqwen[\d.]*-vl\b"),
    ("multimodal", r"\bmllms?\b|multi[ -]?modal"),
    ("video generation", r"video (?:generation|synthesis|diffusion)"),
    ("video understanding", r"video (?:understanding|qa|question answering)"),
    ("audio", r"\b(?:speech|audio)\b"),
    ("image", r"\bimages?\b"),
    ("LLM", r"\bllms?\b|\blarge[ -]language models?\b"),
]
_ABSTRACT_TAGS = [
    ("驱逐", _bounded(r"(?:token |kv |cache )?eviction")),
    ("剪枝", _bounded(r"(?:token |kv |cache )?pruning")),
    ("token 合并", _bounded(r"token merging")),
    ("滑动窗口", _bounded(r"sliding[ -]window")),
    ("Attention Sink", _bounded(r"attention sinks?")),
    ("GQA", _bounded(r"grouped[ -]query attention")),
    ("MQA", _bounded(r"multi[ -]query attention")),
    ("KV 量化", _bounded(r"(?:kv|key[ -]value)(?:[ -]cache)? quanti[sz]ation|"
                         r"quanti[sz](?:es?|ing) (?:the )?kv(?:s| cache)?")),
]
_SHARING = re.compile(
    r"\b(?:shar(?:e[sd]?|ing)|reus(?:e[sd]?|ing))\b.{0,30}(?:kv|key[ -]value|keys and values)"
    r".{0,25}(?:between|across|among) .{0,20}layers?\b|"
    r"\b(?:kv|key[ -]value|keys and values).{0,25}(?:shar(?:ed|ing)|reused) "
    r"(?:between|across|among) .{0,20}layers?\b", re.I)


@lru_cache(maxsize=256)
def abstract_signals(abstract):
    """Extract contribution clauses and a small set of explicit model/topic cues."""
    claims, context = [], []
    text = " ".join(_text(abstract).split())
    for sentence in re.split(r"(?<=[.!?;])\s+", text):
        sentence = re.sub(r"^(?:unlike|in contrast to|compared (?:to|with)|rather than) [^,]+,\s*",
                          "", sentence, flags=re.I)
        claim = _CLAIM.search(sentence)
        if claim:
            prefix = sentence[:claim.start()]
            if prefix and not _BACKGROUND.search(prefix) and not _COMPARISON.search(prefix):
                context.append(prefix)
            sentence = sentence[claim.start():]
        elif _BACKGROUND.search(sentence):
            continue
        sentence = _COMPARISON.split(sentence, maxsplit=1)[0]
        context.append(sentence)
        if claim or re.search(r"\b(?:uses|leverages|introduces|performs|shares|combines|"
                              r"employs|compresses|quantizes|evicts|merges|prunes|is based on)\b", sentence, re.I):
            claims.append(sentence)
    # Accommodate short, descriptive abstracts lacking "we propose".
    description = "\n".join(claims or context[:1])
    if _SHARING.search(description):
        description += "\ncross-layer KV sharing"
    # Memory footprint is a resource, not an explicit memory mechanism.
    description = re.sub(r"\b(?:GPU |KV cache |cache )memory\b|\bmemory(?=[ -](?:usage|efficien|"
                         r"cost|overhead|bandwidth|footprint|bottleneck|consumption|requirement|"
                         r"saving|budget|reduction|by \d))",
                         "storage", description, flags=re.I)
    focus = " ".join(context)
    topics = [label for label, pattern in _TOPICS if re.search(pattern, focus, re.I)]
    return description, " ".join(topics)


def _modality(label):
    for value, pattern in (
        ("视觉语言", r"视觉[-与 ]?语言|vision[ -]language|VLM"),
        ("多模态", r"多模态|全模态|multimodal"),
        ("视频生成", r"视频生成|video generation"),
        ("视频理解", r"视频理解|video understanding"),
        ("纯文本", r"文本|\btext\b"),
        ("语音", r"语音|音频|speech|audio"),
        ("图像", r"图像|image"),
        ("推荐", r"推荐|recommendation"),
    ):
        if re.search(pattern, label, re.I):
            return value
    return label or "未标注"


def enrich(p):
    """Return suggestions, never touching manual tags or dismissed choices."""
    fields = list(p.get("f") or []) + [""] * 13
    # The browser refreshes the whole library. Cache only the columns
    # contributing to suggestions, and never expose a mutable cached list.
    args = tuple(fields[i] or "" for i in (1, 5, 6, 7, 9)) + (
        p.get("note") or "", p.get("abstract") or "")
    compute = _cached if sum(map(len, args)) <= 8192 else _suggest
    categories, tags, modality = compute(*args)
    return {
        "suggestedCategories": list(categories),
        "suggestedTags": list(tags),
        "modality": modality,
    }


def _suggest(*args):
    title, modality, method, training, benchmarks = (
        _text(field).strip() for field in args[:5]
    )
    note = _text(args[5])
    abstract = args[6]
    inferred = ""
    if abstract:
        description, topics = abstract_signals(abstract)
        if not method:
            method = inferred = description
        if not modality and topics:
            modality = _modality(topics.replace("LLM", "text").replace("KV cache", "").strip())
    subject = title + "\n" + method
    categories = [name for name, pattern in _CATEGORIES if pattern.search(subject)]
    body = "\n".join((subject, modality, training, note))
    tags = re.findall(r"(?<!\w)#([\w][\w+-]*)", note)
    tags.extend(name for name, pattern in _KEYWORDS if pattern.search(body))
    if inferred:
        tags.extend(name for name, pattern in _ABSTRACT_TAGS if pattern.search(inferred))
    for match in _NAME_PATTERN.finditer(body + "\n" + benchmarks):
        name = _CANONICAL[match[0].casefold()]
        # VLLM can refer to a visual large language model, and ordinary
        # "quality" is not necessarily the QA benchmark.
        if name in {"vLLM", "QuALITY"} and name != match[0]:
            continue
        tags.append(name)
    # When the metadata is sparse, retain a method acronym such as AnchorKV.
    if not tags:
        match = re.match(r"([A-Za-z][A-Za-z0-9+\-]{1,24}):", title)
        if match and any(c.isupper() for c in match[1][1:]):
            tags.append(match[1])

    unique = {}
    for tag in tags:
        unique.setdefault(tag.casefold(), tag)
    return tuple(categories), tuple(unique.values()), _modality(modality)


_cached = lru_cache(maxsize=1024)(_suggest)
