"""Where a paper was published, as a short label such as "ICLR 2025".

Two sources, in order: what the authors wrote on arXiv (comments and journal
reference), then the DBLP record whose title matches exactly. Statements that a
paper is only submitted or under review are ignored. A lookup that finds
nothing returns "", and the caller keeps the paper marked as a preprint.
"""
import json
import re
from http.client import HTTPException, HTTPSConnection
from threading import Lock
import time
from unicodedata import normalize
from urllib.parse import urlencode

PREPRINT = "arXiv 预印本"

# Canonical name: spellings authors use. Acronyms match as whole words.
_ACRONYMS = {
    "NeurIPS": r"NeurIPS|NIPS", "ICML": r"ICML", "ICLR": r"ICLR", "AAAI": r"AAAI", "IJCAI": r"IJCAI",
    "ACL": r"ACL", "EMNLP": r"EMNLP", "NAACL": r"NAACL", "EACL": r"EACL", "COLING": r"COLING",
    "COLM": r"COLM", "CoNLL": r"CoNLL", "TACL": r"TACL", "CVPR": r"CVPR", "ICCV": r"ICCV",
    "ECCV": r"ECCV", "WACV": r"WACV", "BMVC": r"BMVC", "KDD": r"KDD", "SIGIR": r"SIGIR",
    "WSDM": r"WSDM", "CIKM": r"CIKM", "WWW": r"WWW|TheWebConf", "AISTATS": r"AISTATS", "UAI": r"UAI",
    "COLT": r"COLT", "MLSys": r"MLSys", "TMLR": r"TMLR", "JMLR": r"JMLR", "TPAMI": r"T-?PAMI",
    "IJCV": r"IJCV", "ICASSP": r"ICASSP", "Interspeech": r"INTERSPEECH", "CoRL": r"CoRL",
    "RSS": r"RSS", "ICRA": r"ICRA", "IROS": r"IROS", "LREC": r"LREC(?:-COLING)?", "ACM MM": r"ACM ?MM",
    "SIGGRAPH": r"SIGGRAPH(?: Asia)?", "OSDI": r"OSDI", "SOSP": r"SOSP", "NSDI": r"NSDI",
    "EuroSys": r"EuroSys", "ASPLOS": r"ASPLOS", "ISCA": r"ISCA",
    "USENIX ATC": r"(?:USENIX )?ATC", "PPoPP": r"PPoPP",
}
_NAMES = {
    "NeurIPS": r"Neural Information Processing Systems", "ICML": r"International Conference on Machine Learning",
    "ICLR": r"International Conference on Learning Representations",
    "CVPR": r"Computer Vision and Pattern Recognition", "ACL": r"Association for Computational Linguistics",
    "EMNLP": r"Empirical Methods in Natural Language Processing",
    "TMLR": r"Transactions on Machine Learning Research", "COLM": r"Conference on Language Modeling",
}
# Short acronyms that are also ordinary words or common abbreviations need an exact case match.
_CASE_SENSITIVE = {"ACL", "RSS", "COLT", "UAI", "USENIX ATC", "ISCA", "SOSP"}
_PATTERNS = [(name, re.compile(rf"(?<![\w-])(?:{spelling})(?![\w-])", 0 if name in _CASE_SENSITIVE else re.I))
             for name, spelling in _ACRONYMS.items()]
_PATTERNS += [(name, re.compile(spelling, re.I)) for name, spelling in _NAMES.items()]
_YEAR = re.compile(r"(?<!\d)(?:(?:19|20)(\d\d)|['\u2019](\d\d))(?!\d)")
_NOT_PUBLISHED = re.compile(
    r"submitted|submission|under review|in review|preprint|rejected|withdrawn|extended version|"
    r"version of|journal version|draft|non-archival|待审|投稿|[?？]", re.I)
_JOURNALS = {"Trans. Mach. Learn. Res.": "TMLR", "Trans. Assoc. Comput. Linguistics": "TACL",
             "J. Mach. Learn. Res.": "JMLR", "IEEE Trans. Pattern Anal. Mach. Intell.": "TPAMI",
             "Int. J. Comput. Vis.": "IJCV"}


def _year(segment, after):
    years = [m for m in _YEAR.finditer(segment)]
    if not years:
        return ""
    # Prefer the year nearest the venue name: "NeurIPS 2024" or "2024 NeurIPS".
    best = min(years, key=lambda m: abs(m.start() - after))
    return best[0] if best[1] else "20" + best[2]


def from_text(text):
    """Find an affirmative venue statement such as "Accepted at ICLR 2025 (oral)"."""
    if not isinstance(text, str):
        return ""
    for segment in re.split(r"[;。\n|]|\.\s", normalize("NFKC", text)):
        segment = " ".join(segment.split())
        if not segment or len(segment) > 300 or _NOT_PUBLISHED.search(segment):
            continue
        found = [(m.start(), m.end(), name) for name, pattern in _PATTERNS
                 for m in [pattern.search(segment)] if m]
        if not found:
            continue
        start, end, name = min(found)
        year = _year(segment, end)
        if not year:
            continue
        label = f"{name} {year}"
        if re.search(r"\bfindings\b", segment, re.I):
            label += " Findings"
        elif re.search(r"\bworkshops?\b", segment, re.I):
            label += " Workshop"
        return label
    return ""


def label(venue):
    """A short label for a stored venue: "ICLR 2025" from a long sentence, or "" for a preprint."""
    venue = (venue or "").strip()
    if not venue or venue == PREPRINT:
        return ""
    return from_text(venue) or (venue if len(venue) <= 40 else "")


def _key(title):
    return re.sub(r"[\W_]+", "", normalize("NFKC", title or "").casefold())


_gate = Lock()
_last = float("-inf")


def from_dblp(title, *, timeout=10):
    """Look up the published version of a paper on DBLP by exact title. Never raises."""
    global _last
    if not _key(title):
        return ""
    query = urlencode(dict(q=title, format="json", h=20))
    try:
        with _gate:
            # DBLP asks clients to keep a gentle pace.
            delay = _last + 1.5 - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            _last = time.monotonic()
            conn = HTTPSConnection("dblp.org", timeout=timeout)
            try:
                conn.request("GET", "/search/publ/api?" + query, headers={
                    "Accept": "application/json", "User-Agent": "ArxTerrace/1.0 (local literature manager)"})
                response = conn.getresponse()
                if response.status != 200:
                    return ""
                body = response.read(2 * 1024 * 1024)
            finally:
                conn.close()
        hits = json.loads(body)["result"]["hits"].get("hit", [])
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        return ""
    for hit in hits if isinstance(hits, list) else []:
        info = hit.get("info", {}) if isinstance(hit, dict) else {}
        if _key(info.get("title")) != _key(title) or not str(info.get("year", "")).isdigit():
            continue
        if info.get("type") not in ("Conference and Workshop Papers", "Journal Articles"):
            continue
        venue = info.get("venue")
        venue = venue[0] if isinstance(venue, list) and venue else venue
        if not isinstance(venue, str) or not venue.strip() or venue == "CoRR":
            continue
        venue = _JOURNALS.get(venue, venue)
        findings = "(Findings)" in venue
        venue = re.sub(r"\s*\([^)]*\)", "", venue).strip()
        return f"{venue} {info['year']}" + (" Findings" if findings else "")
    return ""
