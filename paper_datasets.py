"""Deterministic dataset and benchmark labels from explicit spreadsheet fields."""
import re
from unicodedata import normalize


# Preserve benchmark variants, but not context lengths or evaluation years.
# Spelling and punctuation variants resolve to the first (display) spelling.
_BENCHMARKS = """
RULER|RULER v2|LongBench|LongBench v2|Phonebook Lookup|NIAH|HELMET|SCBench|∞Bench
QASPER|MTOB|LongHealth|QuALITY|TinyMMLU|MMLU-Pro|MMLU|IFEval|System-IFEval
AIME|MATH-500|GSM8K|BBH|HumanEval|KVPress Benchmark|LIMIT|GraphWalks|MRCR|MRCR v2
ARC|ARC-Challenge|ARC-Easy|BoolQ|HellaSwag|OpenBookQA|PIQA|WinoGrande|SciQ|DROP|LAMBADA
MuSiQue|HotpotQA|2WikiMultiHopQA|SQuAD|Natural Questions|TriviaQA|PopQA|ASQA
MemoryAgentBench|LoCoMo|HaluEval|GAIA|SWE-bench Lite|SWE-bench|SWE-bench Verified
ChartQA|DocVQA|VizWiz|TextVQA|TextCaps|COCO|Video-TT|RVS-Ego|OpenASR|VBench
AndroTMem-Bench|MMLongBench-Doc|CG-Bench|LVBench|VideoMME-Long|VideoMME
ICIR-MCQ|OVO-Bench|StreamingBench|Speech Commands|Path-X|Selective Copying
MerRec|CIFAR-10|TCGA-HNSCC
GPQA Diamond|MME|MMMU|MMMU-Pro|MMBench|MMBench-Video|LLaVABench|HallusionBench
MMSearch|A-OKVQA|ViQuAE|V*Bench|RealWorldQA|MathVista|MMVP|OCRBench|NExT-QA
ActivityNet Captions|ActivityNet-QA|DREAM1K|EgoSchema|MVBench|RVS-Movie|MLVU
LongVideoBench|MovieGenBench|VBench-Long|Vox-Infinity|AudioMarathon|SPIRAL|MMAR|MMSU|MMAU
SuperGPQA|Terminal-Bench 2.1|DeepSWE v1.1|VATEX|ScreenSpot|WorldSense|DailyOmni
OmniVideoBench|UGC-VideoCap|DiaDem-Bench|video-SALMONN2|VGGSound|SQuALITY|GovReport
WMT16|C-Eval|CMMLU|MT-Bench|TruthfulQA|MQAR|SWDE|SQuAD v2|HumanEval+|MIMIC-IV
LongMemEval|MSC-Self-Instruct|MemBench|IMO-AnswerBench|BrowseComp|BrowseComp-Plus
DeepSearchQA|MedQA|AG News|BeaverTails|AdvBench|HarmBench|Ring-a-Bell|PIE-Bench++|MNLI
LiveCodeBench|LiveCodeBench v6
"""

# Training text often describes models and protocols. Restrict it to named corpora.
_CORPORA = ("SlimPajama|FineWeb|FineWeb-Edu|WikiText-103|WikiText-2|WikiText|RedPajama|Common Crawl"
            "|The Pile|C4|PG19|OpenWebText2|ShareGPT|LongAlpaca|OpenR1-Math")
_ALIASES = {
    "ARC-C": "ARC-Challenge",
    "ARC-E": "ARC-Easy",
    "OBQA": "OpenBookQA",
    "Open Book QA": "OpenBookQA",
    "Needle in a Haystack": "NIAH",
    "Needle in the Haystack": "NIAH",
    "NQ": "Natural Questions",
    "Infinity Bench": "∞Bench",
    "BIG Bench Hard": "BBH",
    "Video MME Long": "VideoMME-Long",
    "Video MME": "VideoMME",
    "MovieGen Benchmark": "MovieGenBench",
    "DeepSearch QA": "DeepSearchQA",
    "GPQA-D": "GPQA Diamond",
    "Slim Pajama": "SlimPajama",
}
# Accept a compact joint spelling without guessing a split when only ARC is named.
_SPLITS = {
    "ARC-C/E": ("ARC-Challenge", "ARC-Easy"),
    "ARC-Challenge/Easy": ("ARC-Challenge", "ARC-Easy"),
    "ARC-E/C": ("ARC-Easy", "ARC-Challenge"),
    "ARC-Easy/Challenge": ("ARC-Easy", "ARC-Challenge"),
}


def _key(name):
    return re.sub(r"[-_\s]", "", name.casefold())


def _literal(name):
    # Whitespace may be absent in e.g. MATH500 and LongBenchV2.
    parts = re.split(r"[- ]+", name)
    return "[-_ ]*".join(re.escape(part) for part in parts).replace("/", " */ *")


_NAMES = (_BENCHMARKS.strip().replace("\n", "|") + "|" + _CORPORA).split("|")
_LABELS = {_key(name): (name,) for name in _NAMES}
_LABELS.update({_key(alias): (label,) for alias, label in _ALIASES.items()})
_LABELS.update({_key(alias): labels for alias, labels in _SPLITS.items()})
_TRAINING = set(_CORPORA.split("|"))
_PATTERN = re.compile(
    r"(?<![a-z0-9])(?:AIME(?:20)?[0-9]{2}|"
    + "|".join(_literal(name) for name in sorted(
        [*_NAMES, *_ALIASES, *_SPLITS], key=len, reverse=True))
    + r")(?![a-z0-9])",
    re.IGNORECASE | re.ASCII,
)
_DASHES = str.maketrans("‐‑–—−", "-----")


def extract_datasets(f: list[str]) -> list[str]:
    """Return first mentions, benchmark column first, without editing the record."""
    labels = {}
    for index in (9, 8, 7):
        if len(f) <= index or not f[index]:
            continue
        # Some records only name the evaluated dataset next to its score.
        # Prefer the dedicated field, e.g. VideoMME-Long over VideoMME.
        if index == 8 and labels:
            continue
        text = " ".join(normalize("NFKC", f[index]).translate(_DASHES).split())
        for match in _PATTERN.finditer(text):
            name = match[0]
            # Ordinary prose like "quality drop" or "length limit" is not evidence.
            if name.casefold() in {"quality", "drop", "limit", "arc", "spiral"} and name not in {
                    "QuALITY", "DROP", "LIMIT", "ARC", "SPIRAL"}:
                continue
            if name == "ARC" and text[match.end():].startswith("-"):
                continue  # e.g. ARC-AGI is not the science-question benchmark
            if re.search(r"(?:未|没有|不)(?:在|使用|评测|评估|报告|包含|采用) *$", text[:match.start()]):
                continue
            key = "aime" if name.lower().startswith("aime") else _key(name)
            for label in _LABELS[key]:
                if index != 7 or label in _TRAINING:
                    labels[label] = None
    return list(labels)
