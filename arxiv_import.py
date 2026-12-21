"""Read one paper's metadata from the official arXiv abstract page."""
from contextlib import contextmanager
from datetime import date
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
import re
from threading import Lock
import time

from paper_presentations import arxiv_venue
from venues import from_text


_INVALID = "请输入有效的 arXiv 编号或 arxiv.org 上的 abs、pdf、html 链接。"
_INCOMPLETE = "arXiv 返回的元数据不完整，无法确认论文信息。"
_MAX_BYTES = 1024 * 1024
_TIMEOUT = 10
_INTERVAL = 3.1
_gate = Lock()
_last_request = float("-inf")

# https://info.arxiv.org/help/arxiv_identifier.html
_LINK = re.compile(
    r"(?:(?:https?://)?(?:www\.|export\.)?arxiv\.org/(abs|pdf|html)/)([^?#]+)",
    re.IGNORECASE | re.ASCII,
)
_MODERN = re.compile(r"(\d{4})\.(\d{4,5})", re.ASCII)
_LEGACY = re.compile(r"([a-z]+(?:-[a-z]+)?)(?:\.[a-z]{2})?/(\d{4})(\d{3})", re.ASCII)
_ARCHIVES = frozenset("""
adap-org alg-geom ao-sci astro-ph atom-ph bayes-an chao-dyn chem-ph cmp-lg comp-gas
cond-mat cs dg-ga funct-an gr-qc hep-ex hep-lat hep-ph hep-th math math-ph mtrl-th
nlin nucl-ex nucl-th patt-sol physics plasm-ph q-alg q-bio quant-ph solv-int supr-con
""".split())


def parse_arxiv(value: str) -> str:
    """Normalize one ID, stripping version, URL query and fragment. No I/O."""
    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError(_INVALID)
    raw = value.strip()
    if re.search(r"[\x00-\x1f\x7f]", raw):
        raise ValueError(_INVALID)
    text = re.split(r"[?#]", raw, 1)[0].strip().lower()
    link = _LINK.fullmatch(text)
    if link:
        path, text = link.groups()
        text = text.removesuffix("/")
        if path == "pdf":
            text = text.removesuffix(".pdf")
    else:
        text = text.removeprefix("arxiv:").strip()
    text = re.sub(r"v[1-9][0-9]*$", "", text)
    modern = _MODERN.fullmatch(text)
    if modern:
        stamp, seq = modern.groups()
        digits = 4 if stamp < "1501" else 5
        if (stamp >= "0704" and "01" <= stamp[2:] <= "12"
                and len(seq) == digits and int(seq) > 0):
            return text
    old = _LEGACY.fullmatch(text)
    if old:
        archive, stamp, seq = old.groups()
        if (archive in _ARCHIVES and (stamp >= "9107" or stamp <= "0703")
                and "01" <= stamp[2:] <= "12" and int(seq) > 0):
            return f"{archive}/{stamp}{seq}"
    raise ValueError(_INVALID)


class _Head(HTMLParser):
    """Read head metadata and arXiv's dedicated author-comments cell."""

    def __init__(self):
        super().__init__()
        self.fields = {}
        self.done = False
        self.comments = []
        self.in_comments = False
        self.jref = []
        self.in_jref = False

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.done = True
        if self.done and tag == "td":
            classes = (dict(attrs).get("class") or "").split()
            self.in_comments = "comments" in classes
            self.in_jref = "jref" in classes
        if self.done or tag != "meta":
            return
        attrs = dict(attrs)
        key = (attrs.get("name") or attrs.get("property") or "").lower()
        content = " ".join((attrs.get("content") or "").split())
        if content and (key.startswith("citation_") or key == "og:url"):
            self.fields.setdefault(key, []).append(content)

    def handle_data(self, data):
        if self.in_comments:
            self.comments.append(data)
        if self.in_jref:
            self.jref.append(data)

    def handle_endtag(self, tag):
        if tag == "td":
            self.in_comments = self.in_jref = False


def _author(name):
    # arXiv emits one citation_author per author in "family, given" order.
    family, comma, given = name.partition(",")
    return f"{given.strip()} {family.strip()}".strip() if comma else name


def _metadata(identifier, body):
    head = _Head()
    try:
        head.feed(body.decode("utf-8"))
        head.close()
    except (UnicodeError, ValueError, AssertionError):
        raise ValueError(_INCOMPLETE) from None
    fields = head.fields
    # Different versions of a paper are OK. Every returned ID must agree.
    ids = fields.get("citation_arxiv_id", []) + fields.get("og:url", [])
    if not ids or any(parse_arxiv(value) != identifier for value in ids):
        raise ValueError("arXiv 返回的论文编号与请求不符，未采用该条目。")
    try:
        title = fields["citation_title"][0]
        authors = ", ".join(map(_author, fields["citation_author"]))
        # citation_online_date is the latest revision, not initial submission.
        submitted = date.fromisoformat(fields["citation_date"][0].replace("/", "-"))
        abstract = fields["citation_abstract"][0]
    except (KeyError, ValueError):
        raise ValueError(_INCOMPLETE) from None
    if not authors:
        raise ValueError(_INCOMPLETE)
    result = dict(title=title, authors=authors, date=submitted.isoformat(), abstract=abstract)
    comments = " ".join(head.comments)
    # A presentation statement keeps its wording so Oral and Spotlight badges still apply.
    venue = arxiv_venue(comments) or from_text(" ".join(head.jref)) or from_text(comments)
    if venue:
        result["venue"] = venue
    return result


def _download(identifier):
    # The caller URL is never requested. HTTPSConnection follows no redirects.
    conn = HTTPSConnection("arxiv.org", timeout=_TIMEOUT)
    try:
        conn.request("GET", "/abs/" + identifier, headers={
            "Accept": "text/html",
            "User-Agent": "ArxTerrace/1.0 (local literature manager)",
        })
        response = conn.getresponse()
        if response.status == 404:
            raise ValueError("arXiv 未找到这篇论文，请检查编号。")
        if response.status == 429:
            raise ValueError("arXiv 请求过于频繁，请稍后重试。")
        if response.status != 200:
            raise ValueError(f"arXiv 请求失败（HTTP {response.status}），请稍后重试。")
        mime = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
        if mime != "text/html":
            raise ValueError(_INCOMPLETE)
        body = response.read(_MAX_BYTES + 1)
        if len(body) > _MAX_BYTES:
            raise ValueError("arXiv 摘要页过大，已停止读取。")
        return body
    except (OSError, HTTPException):
        raise ValueError("无法连接 arXiv，请检查网络后重试。") from None
    finally:
        conn.close()


@contextmanager
def request_slot():
    """Serialize arXiv requests and space the start of metadata and PDF downloads."""
    global _last_request
    with _gate:
        delay = _last_request + _INTERVAL - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        _last_request = time.monotonic()
        yield


def fetch_arxiv(identifier: str) -> dict:
    """Fetch metadata only."""
    if parse_arxiv(identifier) != identifier:
        raise ValueError(_INVALID)
    with request_slot():
        body = _download(identifier)
    return _metadata(identifier, body)
