"""Read bibliographic exports locally. Never open URLs, attachments or paths from a file."""
import re
from unicodedata import normalize
from urllib.parse import quote, unquote, urlsplit

from arxiv_import import parse_arxiv
from bibtex_import import parse_bibtex
from citation_rows import parse_csv, parse_ris

PARSERS = {"bib": parse_bibtex, "ris": parse_ris, "csv": parse_csv}
MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 2000


def doi_value(value):
    """Accept a bare DOI, doi: prefix or resolver link, preserving the identifier's case."""
    value = value.strip()
    if len(value) > 2048:
        return ""
    match = re.match(r"^(?:https?://)?(?:dx\.)?doi\.org/", value, re.I)
    if match:
        value = unquote(re.split(r"[?#]", value[match.end():], 1)[0])
    else:
        value = re.sub(r"^doi:\s*", "", value, flags=re.I)
    return value if re.fullmatch(r"10\.[0-9]{4,9}/\S+", value) and value.isprintable() else ""


def _arxiv(value):
    try:
        return parse_arxiv(value)
    except ValueError:
        return ""


def _link(value):
    if not value or len(value) > 4096 or not value.isprintable() or re.search(r"[\s\\]", value):
        return ""
    try:
        link = urlsplit(value)
        if (link.scheme in ("http", "https") and link.hostname and link.username is None
                and link.port != 0):
            return value
    except ValueError:
        pass
    return ""


def _normalize(row):
    title = " ".join(row.get("title", "").split())
    if row.get("error") or not title:
        return {"title": title, "error": row.get("error") or "title"}
    fields = {name: row.get(name, "").strip() for name in ("authors", "date", "venue", "abstract")}
    # RIS often uses YYYY/MM/DD/ and omits the day or month.
    date = re.fullmatch(r"([0-9]{4})/(?:([0-9]{1,2})(?:/([0-9]{1,2}))?)?/*", fields["date"])
    if date:
        fields["date"] = "-".join(s.zfill(2) for s in date.groups() if s)
    tags = row.get("tags", [])
    if (len(title) > 4096 or len(fields["abstract"]) > 32000 or len(fields["authors"]) > 16000
            or len(fields["date"]) > 256 or len(fields["venue"]) > 4096
            or len(tags) > 500 or any(len(tag) > 512 for tag in tags)):
        return {"title": title[:120], "error": "length"}

    url = _link(row.get("url", "").strip())
    doi = doi_value(row.get("doi", "")) or doi_value(url)
    arxiv = _arxiv(url) or _arxiv(row.get("arxiv", ""))
    if not arxiv and doi.lower().startswith("10.48550/arxiv."):
        arxiv = _arxiv(doi.split(".", 2)[2])
    if not url and arxiv:
        url = "https://arxiv.org/abs/" + arxiv
    if not url and doi:
        url = "https://doi.org/" + quote(doi, safe="/:;()")
    return dict(fields, title=title, url=url, doi=doi, arxiv=arxiv, tags=tags)


def parse_file(fmt, text):
    if not isinstance(fmt, str) or fmt not in PARSERS:
        raise ValueError("请选择 BibTeX、RIS 或 CSV 文件")
    if not isinstance(text, str) or "\x00" in text or re.search(r"[\ud800-\udfff]", text):
        raise ValueError("请使用 UTF-8 编码的文献文件")
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("文件超过 4 MiB，请拆分后再导入")
    rows = []
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if text.strip():
        try:
            for item in PARSERS[fmt](text):
                if len(rows) >= MAX_ROWS:
                    raise ValueError("单个文件最多导入 2000 条，请拆分后再试")
                rows.append(_normalize(item))
        except ValueError as error:
            if str(error) == "header":
                raise ValueError("CSV 首行需要包含标题列，例如 Title 或 标题") from None
            raise
    if not rows:
        raise ValueError("未找到文献，请检查文件格式和内容")
    return rows


def identity_keys(title, url, sources, *, indexing=False):
    """Common keys for spreadsheet records, saved papers and rows from the same file."""
    keys = set()
    title = " ".join(normalize("NFKC", title).casefold().split())
    if _link(url):
        parts = urlsplit(url)
        keys.add(("url", parts.netloc.lower(), parts.path.rstrip("/"), parts.query))
    doi = sources.get("doi") or doi_value(url)
    if doi:
        keys.add(("doi", doi.casefold()))
        if doi.lower().startswith("10.48550/arxiv."):
            url = doi.split(".", 2)[2]
    for identifier in (sources.get("arxiv"), _arxiv(url)):
        if identifier:
            keys.add(("arxiv", identifier))
    # A title can identify an unnumbered record. Never collapse two papers with
    # different explicit identifiers just because they have the same title.
    numbered = any(key[0] in ("arxiv", "doi") for key in keys)
    if indexing or not numbered:
        keys.add(("title", title))
    if not indexing or not numbered:
        keys.add(("unnumbered", title))
    return keys


def preview(rows, papers):
    existing = set()
    for p in papers.values():
        existing.update(identity_keys(p["f"][1], p["f"][11], p.get("sources", {}), indexing=True))
    seen = set()
    for row in rows:
        if "error" in row:
            yield dict(row, state="invalid")
            continue
        keys = identity_keys(row["title"], row["url"], row)
        if keys & existing:
            state = "existing"
        elif keys & seen:
            state = "duplicate"
        else:
            state = "new"
            seen.update(identity_keys(row["title"], row["url"], row, indexing=True))
        yield dict(row, state=state)


def new_paper(row, date):
    title, url = row["title"], row["url"]
    fields = ["", title, row["authors"], row["date"], row["venue"],
              "", "", "", "", "", "", url, date]
    changes = dict(f=fields, tags=row["tags"])
    if row["abstract"]:
        changes["abstract"] = row["abstract"]
    sources = {k: row[k] for k in ("arxiv", "doi") if row[k]}
    if sources:
        changes["sources"] = sources
    return dict(new=[title, url], changes=changes)
