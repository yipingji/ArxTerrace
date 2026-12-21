"""Derive presentation badges from explicit evidence, separately from favorites."""
import re
from unicodedata import normalize

TYPES = ("Oral", "Spotlight")
_PATTERNS = {
    "Oral": re.compile(r"(?<![a-z0-9])oral(?![a-z0-9])|口头(?:报告|展示|演讲|发表|汇报|演示)", re.I),
    "Spotlight": re.compile(r"(?<![a-z0-9])spot[ -]?light(?![a-z0-9])|(?:聚光灯|焦点|亮点)(?:报告|展示|演讲)", re.I),
}
_UNCONFIRMED = re.compile(
    r"\b(?:not|non|no|without|pending|possible|candidate|nominated|unconfirmed|rejected|submitted|withdrawn)\b"
    r"|under review|待(?:核实|定|确认)|未(?:确认|核实|获|入选)|候选|提名|取消|非(?:主会)?\s*(?:oral|spot|口头)|[?？]", re.I)
_TAGS = {"oral": "Oral", "口头报告": "Oral", "口头展示": "Oral", "spotlight": "Spotlight",
         "spotlight poster": "Spotlight", "oral presentation": "Oral", "聚光灯报告": "Spotlight",
         "焦点报告": "Spotlight"}
OVERRIDES = {"auto": (), "none": (), "oral": ("Oral",), "spotlight": ("Spotlight",), "both": TYPES}


def venue_types(venue):
    text = normalize("NFKC", venue)
    return {name for name, pattern in _PATTERNS.items()
            if pattern.search(text) and not _UNCONFIRMED.search(text)}


def presentations(paper):
    choice = paper.get("presentation", "auto")
    if choice != "auto":
        return list(OVERRIDES[choice])
    found = venue_types(paper["f"][4])
    for tag in paper.get("tags", []):
        found.add(_TAGS.get(normalize("NFKC", tag.strip()).casefold()))
    sources = paper.get("sources", {})
    return [name for name in TYPES if name in found or sources.get(name.lower() + "Venue")]


def arxiv_venue(comment):
    """Only use a short, affirmative conference statement in the author's comments."""
    for line in re.split(r"[;。\n]|\.\s", normalize("NFKC", comment)):
        line = " ".join(line.split())
        if (0 < len(line) <= 180 and venue_types(line)
                and re.search(r"\b[A-Za-z][A-Za-z0-9-]{1,17}[ '\u2019-]*(?:20)?\d\d\b", line)
                and not re.search(r"https?://|\boral (?:health|cancer|history|disease)\b", line, re.I)):
            return line
    return ""
