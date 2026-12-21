"""Read selected bibliography fields from RIS and delimited text, without I/O."""
from collections import defaultdict
import csv
import io
from itertools import chain
import re


def _paper(fields):
    if any(s.casefold() in ("note", "attachment", "annotation", "笔记", "附件", "批注")
           for s in fields.get("type", ())):
        return {"error": "malformed"}

    def first(*names):
        return next((v for name in names for v in fields.get(name, ()) if v), "")

    # Keep surnames and initials as exported. A comma can be part of one name.
    authors = "; ".join(dict.fromkeys(fields.get("authors", ())))
    tags = []
    # A Zotero tag or an individual RIS keyword may itself contain a comma.
    for key, separator in (("keyword", r"[;；\r\n]"), ("tags", r"[,，;；|\r\n]")):
        for value in fields.get(key, ()):
            tags.extend(t.strip() for t in re.split(separator, value) if t.strip())
    url = next((s for s in fields.get("url", ()) if s.lower().startswith(("https://", "http://"))), "")
    record = dict(title=first("title"), authors=authors, date=first("date", "year"),
                  venue=first("venue", "abbreviation"), abstract=first("abstract"),
                  doi=first("doi"), url=url, arxiv=first("arxiv"), tags=list(dict.fromkeys(tags)))
    return {k: v for k, v in record.items() if v}


_RIS = {
    "TI": "title", "T1": "title", "CT": "title", "AU": "authors", "A1": "authors",
    "DA": "date", "Y1": "date", "PY": "year", "T2": "venue", "JF": "venue",
    "JO": "venue", "BT": "venue", "JA": "abbreviation", "J2": "abbreviation",
    "AB": "abstract", "N2": "abstract", "DO": "doi", "UR": "url", "KW": "keyword",
    "AN": "arxiv", "TY": "type",
}
_RIS_TAG = re.compile(r"^([A-Za-z][A-Za-z0-9])[ \t]+-[ \t]*(.*)$")


def parse_ris(text: str):
    """Accept repeated tags, wrapped text, and exports missing a final ER."""
    fields = defaultdict(list)
    started = False
    field, parts = None, []
    for line in chain(io.StringIO(text.lstrip("\ufeff"), newline=None), ("ER  -",)):
        line = line.rstrip()
        tag = _RIS_TAG.match(line)
        if not tag:
            if field and line:
                parts.append(line.strip())
            continue
        if field and parts:
            fields[field].append(" ".join(parts))
        key, value = tag.groups()
        key = key.upper()
        if key in ("TY", "ER"):
            if started:
                yield _paper(fields)
                fields.clear()
            started = key == "TY"
        field = _RIS.get(key)
        # AN can also be an accession number in an unrelated database.
        if key == "AN" and not value.lower().startswith("arxiv:"):
            field = None
        if field:
            started = True
        parts = [value] if value else []


_COLUMNS = {
    "type": "item type|reference type|条目类型|文献类型",
    "title": "title|paper title|article title|document title|论文|标题|题名|篇名|论文标题|论文题目|文献标题",
    "authors": "author|authors|author(s)|作者|作者姓名",
    "date": "date|publication date|date published|日期|发表日期|发表时间|出版日期",
    "year": "year|publication year|year published|年|年份|发表年份|出版年份|出版年",
    "venue": "venue|publication title|publication|journal|journal title|booktitle|conference|"
             "secondary title|source title|会议|期刊|会议名称|期刊名称|刊名|来源|出版物标题|会议/期刊",
    "abbreviation": "journal abbreviation|short journal|期刊缩写",
    "abstract": "abstract|abstract note|summary|摘要|内容摘要",
    "url": "url|link|paper url|网址|链接|论文链接",
    "doi": "doi|digital object identifier|数字对象标识符",
    "arxiv": "arxiv|arxiv id|arxiv number|arxiv url|eprint|arxiv 编号|arxiv 链接",
    "tags": "tags|tag|keywords|keyword|author keywords|标签|关键词|关键字",
    "keyword": "manual tags|automatic tags|手动标签|自动标签",
}


def _column(name):
    return re.sub(r"[\s_-]", "", name.casefold())


_CSV = {_column(alias): key for key, names in _COLUMNS.items() for alias in names.split("|")}


def parse_csv(text: str):
    """Detect the separator from the header only, preserving quoted multiline fields."""
    stream = io.StringIO(text.lstrip("\ufeff"), newline="")
    header = next((line for line in stream if line.strip()), "")
    delimiters = ",;\t"
    if re.fullmatch(r"(?i)sep=[,;\t]", header.rstrip("\r\n")):
        delimiters = header[4]
        header = next(stream, "")
    for delimiter in delimiters:
        try:
            names = next(csv.reader([header], delimiter=delimiter, skipinitialspace=True, strict=True))
        except (csv.Error, StopIteration):
            continue
        columns = [_CSV.get(_column(name)) for name in names]
        if "title" in columns:
            break
    else:
        raise ValueError("header")

    reader = csv.reader(stream, delimiter=delimiter, skipinitialspace=True, strict=True)
    while True:
        try:
            row = next(reader)
        except StopIteration:
            return
        except csv.Error:
            yield {"error": "malformed"}
            continue
        if not any(value.strip() for value in row):
            continue
        # Reject shifted columns so a note or an attachment cannot become metadata.
        if len(row) != len(columns):
            yield {"error": "malformed"}
            continue
        fields = defaultdict(list)
        for key, value in zip(columns, row):
            if key and value.strip():
                fields[key].append(value.strip())
        yield _paper(fields)
