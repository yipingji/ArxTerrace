"""Local-only literature library. Google Drive is an optional replication target."""
import datetime
import hashlib
import json
import logging
import os
import queue
import re
import subprocess
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from unicodedata import normalize
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from arxiv_import import fetch_arxiv, parse_arxiv
from paper_datasets import extract_datasets
from paper_presentations import OVERRIDES, presentations
from keywords import enrich
from preferences import DEFAULTS, apply_rules, library_path, parse_rules, read_settings, save_settings
import deep_read
import paper_pdf
import paper_text
import venues
import citation_counts
import citation_import

BASE = Path(__file__).resolve().parent
DATA = library_path(BASE)
PORT = int(os.environ.get("ARXTERRACE_PORT", 18744))


def library_id():
    # Namespace browser state and detect stale tabs if a port is reused for another library.
    return hashlib.sha256(os.fsencode(DATA)).hexdigest()[:20]


def drive_settings(path):
    """Accept exactly a named rclone root, or the complete read-only workbook configuration."""
    if not path.is_file():
        return "", "", "papers.xlsx"

    def unique_keys(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("drive.json 中的字段不能重复")
        return obj

    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if (not isinstance(config, dict) or set(config) not in ({"root"}, {"root", "book_id", "filename"})
            or any(not isinstance(v, str) or not v.strip() or not v.isprintable() for v in config.values())):
        raise ValueError("drive.json 只需 root，同步原表时还需同时填写 book_id 和 filename")
    root = config["root"].strip()
    remote, sep, folder = root.partition(":")
    if (not sep or not re.fullmatch(r"[\w.][\w. -]*", remote) or remote in (".", "..") or remote.endswith(" ")
            or folder.startswith("//") or "\\" in folder or {"..", "."}.intersection(folder.split("/"))):
        raise ValueError("请指定 rclone 远端目录，例如 gdrive:Research/Papers")
    root = root.rstrip("/")
    if "book_id" not in config:
        return root, "", "papers.xlsx"
    filename = config["filename"].strip()
    if Path(filename).name != filename or "\\" in filename or not filename.lower().endswith(".xlsx"):
        raise ValueError("filename 必须是不含路径的 .xlsx 文件名")
    return root, config["book_id"].strip(), filename


ROOT, BOOK_ID, BOOK_NAME = drive_settings(DATA / "drive.json")
OFFLINE = not ROOT or os.environ.get("ARXTERRACE_NO_SYNC") == "1"
REMOTE = ROOT + ("/文献管理/记录" if BOOK_ID else "/ArxTerrace/events") if ROOT else ""
# Highlighted PDFs sit next to the event folder. ARXTERRACE_PDF_SYNC=0 keeps them local.
PDF_REMOTE = (REMOTE.rsplit("/", 1)[0] + "/pdfs"
              if REMOTE and os.environ.get("ARXTERRACE_PDF_SYNC") != "0" else "")
PDF_CONFLICT = "PDF 两台电脑都改过，另一台的版本已存到 pdfs/conflicts"
book = DATA / BOOK_NAME
events = DATA / "events"
stamp = DATA / "stamp"
lock = threading.Lock()
import_lock = threading.Lock()
citing = threading.Lock()
citation_wake = threading.Event()
wake = threading.Event()
sync_info = dict(status="仅保存在本机" if OFFLINE else "等待同步",
                 syncState="offline" if OFFLINE else "pending", lastSync=None)
LIST_FIELDS = {"categories", "tags", "datasets", "dismissed", "groups", "models"}
MAX_SIZE = 8 * 1024 * 1024
EVENT_FILE = re.compile(r"[0-9]{19}-[a-f0-9]{32}\.json")


class Conflict(ValueError):
    pass


def paper_id(fields):
    return hashlib.sha256((fields[11].strip() or fields[1].strip()).encode()).hexdigest()


def arxiv_key(url):
    """Compare versions without changing the IDs of existing synchronized records."""
    try:
        return parse_arxiv(url).casefold()
    except ValueError:
        return None


def find_arxiv(papers, identifier):
    return next((p for p in papers.values()
                 if arxiv_key(p["f"][11]) == identifier.casefold()
                 or p.get("sources", {}).get("arxiv") == identifier), None)


def read(path):
    """Read the Drive spreadsheet export without requiring a desktop office suite."""
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > 64 * 1024 * 1024:
            raise ValueError("表格过大")
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = ["".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        rows = ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
    result = {}
    for row in rows:
        fields = [""] * 13
        for cell in row.findall("{*}c"):
            ref = cell.get("r", "")
            if not re.fullmatch(r"[A-M][0-9]+", ref):
                continue
            i = ord(ref[0]) - 65
            v = cell.findtext("{*}v", "")
            if cell.get("t") == "inlineStr":
                v = "".join(cell.itertext())
            elif v and cell.get("t") == "s":
                v = strings[int(v)]
            elif i in (3, 12) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v) and 30000 < float(v) < 80000:
                v = str(datetime.date(1899, 12, 30) + datetime.timedelta(days=float(v)))
            fields[i] = v.strip()
        if row is rows[0]:
            if fields[1] != "论文" or fields[11] != "链接":
                raise ValueError("表头变化")
        elif fields[1]:
            key = paper_id(fields)
            if key in result:
                raise ValueError("链接重复")
            # Include the underlying row in the revision even before its first edit.
            # Otherwise saving an old form after a refresh can undo a newer Drive value.
            revision = hashlib.sha256(json.dumps(fields).encode()).hexdigest()
            result[key] = dict(id=key, f=fields, rev=revision)
    if not result:
        raise ValueError("空表")
    return result


def validate_fields(fields):
    if (not isinstance(fields, list) or len(fields) != 13
            or not all(isinstance(x, str) for x in fields) or not fields[1].strip()):
        raise ValueError("请检查标题和论文字段")
    url = fields[11]
    if url:
        parsed = urlsplit(url)
        if parsed.scheme not in ("https", "http") or not parsed.hostname or re.search(r"\s", url):
            raise ValueError("请填写有效的 http 或 https 链接")


def validate(changes, fields):
    if not isinstance(changes, dict) or changes.keys() - LIST_FIELDS - {
            "note", "state", "star", "f", "group", "abstract", "sources", "presentation", "deleted"}:
        raise ValueError("无法识别的修改")
    if not isinstance(changes.get("deleted", False), bool):
        raise ValueError("无效的删除请求")
    choice = changes.get("presentation", "auto")
    if not isinstance(choice, str) or choice not in OVERRIDES:
        raise ValueError("无效的报告形式")
    if "sources" in changes:
        sources = changes["sources"]
        if (not isinstance(sources, dict)
                or sources.keys() - {"abstract", "datasets", "pages", "note", "arxiv", "doi", "title", "authors",
                                     "oral", "oralVenue", "spotlight", "spotlightVenue"}
                or not all(isinstance(v, str) and len(v) <= 16000 for v in sources.values())):
            raise ValueError("请检查论文来源")
        for kind in ("oral", "spotlight"):
            venue = sources.get(kind + "Venue", "")
            if (kind in sources) != bool(venue.strip()) or len(venue) > 160:
                raise ValueError("请同时提供报告的会议名称和来源链接")
        for name in ("abstract", "datasets", "oral", "spotlight"):
            if name in sources:
                url = urlsplit(sources[name])
                if url.scheme != "https" or not url.hostname or re.search(r"\s", sources[name]):
                    raise ValueError("请检查论文来源链接")
        if "doi" in sources and (not sources["doi"] or citation_import.doi_value(sources["doi"]) != sources["doi"]):
            raise ValueError("请检查 DOI")
        if "arxiv" in sources and parse_arxiv(sources["arxiv"]) != sources["arxiv"]:
            raise ValueError("请填写不带版本号的 arXiv 编号")
    abstract = changes.get("abstract", "")
    if not isinstance(abstract, str) or len(abstract) > 32000:
        raise ValueError("请检查论文摘要，最多 32000 个字符")
    for key in LIST_FIELDS & changes.keys():
        values = changes[key]
        if not isinstance(values, list) or not all(isinstance(x, str) for x in values):
            raise ValueError("请检查分类和关键词")
        changes[key] = list(dict.fromkeys(x.strip() for x in values if x.strip()))
    if changes.get("state", "未读") not in ("未读", "在读", "已读"):
        raise ValueError("无效的阅读状态")
    if "group" in changes:
        if not isinstance(changes["group"], str):
            raise ValueError("请检查大类名称")
        changes["group"] = changes["group"].strip()
    if not isinstance(changes.get("note", ""), str) or not isinstance(changes.get("star", False), bool):
        raise ValueError("请检查笔记和收藏状态")
    if "f" in changes:
        validate_fields(changes["f"])
        changes["f"][0] = fields[0]
        if changes["f"][11] != fields[11]:
            raise ValueError("无法修改用于识别论文的链接")


def load_records(path):
    if not EVENT_FILE.fullmatch(path.name):
        raise ValueError("无效的记录文件名")
    if path.stat().st_size > MAX_SIZE:
        raise ValueError("记录过大")
    content = json.loads(path.read_text(encoding="utf-8"))
    records = content.get("items", [content])  # also accept original single-paper edits
    if not isinstance(records, list) or not records:
        raise ValueError("无效的批次")
    for e in records:
        if not re.fullmatch("[a-f0-9]{64}", e["id"]):
            raise ValueError("无效的论文编号")
        validate_fields(e["f"])
        validate(e["changes"], e["f"])
        validate(e.get("before", {}), e["f"])
    return records


def apply_edit(p, e, name):
    # Local changes are patches. Preserve Drive updates to unrelated columns.
    before = e.get("before", {})
    for field, value in e["changes"].items():
        if field == "f":
            value = [new if new != old else current
                     for current, old, new in zip(p["f"], e["f"], value)]
        elif field in LIST_FIELDS and field in before:
            # A concurrent device may have added its own keywords.
            removed = set(before[field]) - set(value)
            value = list(dict.fromkeys(value + [x for x in p.get(field, []) if x not in removed]))
        elif field == "note" and field in before:
            current = p.get("note", "")
            if current != before[field] and current != value:
                # Make competing offline edits visible and let the reader consolidate them.
                value = "\n\n—— 离线笔记合并 ——\n\n".join(filter(None, (current, value)))
        p[field] = value
    # An older event arriving late also invalidates an existing client's revision.
    p["rev"] = hashlib.sha256((p.get("rev", "") + name).encode()).hexdigest()
    if not e.get("autotag") and not e.get("backfill"):
        p["modified"] = name[:19]


def snapshot(include_deleted=False):
    """Replay the event log. Deleted papers are left out unless asked for."""
    papers = read(book) if book.exists() else {}
    invalid = 0
    for path in sorted(events.glob("*.json")):
        try:
            records = load_records(path)
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            invalid += 1
            continue
        for e in records:
            p = papers.setdefault(e["id"], dict(id=e["id"], f=e["f"]))
            apply_edit(p, e, path.stem)
    if not include_deleted:
        papers = {k: p for k, p in papers.items() if not p.get("deleted")}
    return papers, invalid


def split_deleted(papers):
    return ({k: p for k, p in papers.items() if not p.get("deleted")},
            {k: p for k, p in papers.items() if p.get("deleted")})


def library():
    return list(snapshot()[0].values())


def label_key(s):
    return normalize("NFKC", s.strip()).casefold()


def merge_labels(*lists, exclude=()):
    seen = {label_key(x) for x in exclude}
    result = []
    for values in lists:
        for x in values:
            key = label_key(x)
            if key and key not in seen:
                seen.add(key)
                result.append(x.strip())
    return result


def paper_datasets(p):
    # A reader's explicit benchmark list takes precedence over abstract mentions.
    fields = p["f"]
    if not fields[9] and p.get("abstract"):
        fields = fields.copy()
        fields[9] = p["abstract"]
    return extract_datasets(fields)


def paper_labels(p):
    # Only paper metadata is safe for automatic labels shared with MCP and GPT.
    # The note editor explicitly submits hashtags chosen by the reader.
    info = enrich({"f": p["f"], "abstract": p.get("abstract", "")})
    # A dataset is a searchable tag with an additional, explicit facet.
    # Compute on read too, so newly synced sheet rows work before the first edit.
    removed = p.get("dismissed", [])
    datasets = merge_labels(p.get("datasets", []), paper_datasets(p), exclude=removed)
    tags = merge_labels(p.get("tags", []), info["suggestedTags"], datasets, exclude=removed)
    return dict(info, tags=tags, datasets=datasets)


def prepare_labels(p, changes, new):
    if not new and "dismissed" not in changes and changes.keys() & {"tags", "datasets"}:
        old = paper_labels(p)
        removed, added = [], []
        for key in ("tags", "datasets"):
            if key not in changes:
                continue
            removed.extend(merge_labels(old[key], exclude=changes[key]))
            added.extend(merge_labels(changes[key], exclude=old[key]))
        blocked = merge_labels(p.get("dismissed", []), removed, exclude=added)
        if blocked != p.get("dismissed", []):
            changes["dismissed"] = blocked
    updated = {**p, **changes}
    if not new and changes.keys() & {"f", "abstract"}:
        # Correcting the benchmark column should also correct its labels.
        stale = merge_labels(paper_datasets(p), exclude=paper_datasets(updated))
        for key in ("tags", "datasets"):
            if key not in changes and stale:
                updated[key] = merge_labels(p.get(key, []), exclude=stale)
    result = paper_labels(updated)
    for key in ("tags", "datasets"):
        values = result[key]
        if key in changes or values != p.get(key, []):
            changes[key] = values


def prepare(e, papers, known_arxiv=None, removed=None):
    if not isinstance(e, dict):
        raise ValueError("无效的请求")
    if "new" in e:
        pair = e["new"]
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(s, str) for s in pair):
            raise ValueError("请检查标题和链接")
        title, url = (s.strip() for s in pair)
        fields = ["", title] + [""] * 9 + [url, "本地添加"]
        validate_fields(fields)
        key = paper_id(fields)
        identifier = arxiv_key(url)
        duplicate = identifier and (find_arxiv(papers, identifier) if known_arxiv is None
                                    else identifier in known_arxiv)
        if key in papers or duplicate:
            raise Conflict("论文已存在")
        p = dict(id=key, f=fields)
    else:
        p = papers.get(e.get("id"))
        restore = (removed or {}).get(e.get("id"))
        if not p and restore and e.get("changes") == {"deleted": False}:
            # Undoing a deletion. Nothing else can have changed a deleted paper.
            p = restore
        elif not p or e.get("rev") != p.get("rev"):
            raise Conflict("记录已更新，请保留当前编辑内容并刷新后重试")
    changes = e.get("changes", {})
    validate(changes, p["f"])
    changes = changes.copy()
    if "deleted" in changes and (len(changes) > 1 or "new" in e or e.get("backfill") or e.get("autotag")):
        raise ValueError("删除论文时不能同时修改其他内容")
    if "new" in e and p["id"] in (removed or {}):
        changes["deleted"] = False                       # adding a deleted paper again
    backfill = e.get("backfill") is True
    if backfill:
        # A metadata backfill must only fill gaps and append verified labels.
        if ("new" in e or changes.keys() - {"abstract", "datasets", "tags", "sources"}
                or "abstract" in changes and p.get("abstract")):
            raise Conflict("已有资料发生变化，请重新核对")
        if "sources" in changes:
            original = p.get("sources", {})
            if any(k in original and original[k] != v for k, v in changes["sources"].items()):
                raise Conflict("已有来源发生变化，请重新核对")
            changes["sources"] = {**original, **changes["sources"]}
        for key in ("tags", "datasets"):
            if key in changes:
                changes[key] = merge_labels(paper_labels(p)[key], changes[key], exclude=p.get("dismissed", []))
    # A backfill only materializes automatic labels. It must not move all papers
    # to the top of "recently updated" or overwrite the reader's other edits.
    autotag = e.get("autotag") is True and not changes and "new" not in e
    if autotag or "new" in e or changes.keys() & {"f", "abstract", "tags", "datasets", "dismissed"}:
        prepare_labels(p, changes, "new" in e)
    before = {k: p.get(k, [] if k in LIST_FIELDS else "") for k in changes if k in LIST_FIELDS or k == "note"}
    record = dict(id=p["id"], f=p["f"], changes=changes, before=before)
    if autotag:
        record["autotag"] = True
    if backfill:
        record["backfill"] = True
    return record


def save_batch(requests):
    if not isinstance(requests, list) or not requests:
        raise ValueError("请先选择论文")
    with lock:
        events.mkdir(parents=True, exist_ok=True)
        papers, invalid = snapshot(include_deleted=True)
        if invalid:
            raise Conflict("本机存在异常记录，请修复后再编辑")
        return _write_batch(requests, *split_deleted(papers))


def _write_batch(requests, papers, removed=None):
    """Caller holds lock with a verified, current snapshot."""
    # Index both primary and secondary arXiv IDs once for bulk imports.
    identifiers = None
    if len(requests) > 1 and any(isinstance(e, dict) and "new" in e for e in requests):
        identifiers = {key for p in papers.values()
                       for key in (arxiv_key(p["f"][11]), p.get("sources", {}).get("arxiv")) if key}
    records = [prepare(e, papers, identifiers, removed) for e in requests]
    ids = [e["id"] for e in records]
    new_arxiv = [key for e in records if e["id"] not in papers and (key := arxiv_key(e["f"][11]))]
    if len(ids) != len(set(ids)) or len(new_arxiv) != len(set(new_arxiv)):
        raise ValueError("批次内存在重复论文")
    payload = json.dumps({"items": records}, ensure_ascii=False).encode()
    if len(payload) > MAX_SIZE:
        raise ValueError("修改内容过长，请分批保存")
    # One atomic rename for the entire batch, including when running offline.
    latest = max((int(p.name[:19]) for p in events.glob("*.json")
                  if EVENT_FILE.fullmatch(p.name)), default=0)
    path = events / f"{max(time.time_ns(), latest + 1)}-{uuid.uuid4().hex}.json"
    tmp = path.with_suffix(".tmp")
    try:
        with tmp.open("xb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    for e in records:
        if e["changes"].get("deleted"):
            # The copy and its highlights go to the Trash, so a mistake can be undone.
            try:
                paper_pdf.remove(DATA, e["id"])
            except OSError:
                logging.exception("删除本机 PDF 失败")
        elif e["id"] not in papers:
            fetch_pdf_later(e["id"])                     # new, or restored after deletion
    request_sync()
    return ids


def import_file(req):
    # Reparse on confirmation. No temporary files, stored uploads or client-supplied edits.
    rows = citation_import.parse_file(req.get("format"), req.get("text"))
    selected = req.get("selected")
    if "selected" in req and (not isinstance(selected, list) or not selected or
                              not all(type(i) is int and 0 <= i < len(rows) for i in selected)
                              or len(set(selected)) != len(selected)):
        raise ValueError("请勾选要导入的论文")
    with lock:
        papers, invalid = snapshot(include_deleted=True)
        if invalid:
            raise Conflict("本机存在异常记录，请修复后再编辑")
        papers, removed = split_deleted(papers)
        # Check the same snapshot used for the write, including late syncs and other tabs.
        preview = list(citation_import.preview(rows, papers))
        if selected is None:
            return dict(rows=preview, syncEnabled=not OFFLINE)
        wanted = set(selected)
        date = datetime.date.today().isoformat()
        batch = [citation_import.new_paper(row, date) for i, row in enumerate(preview)
                 if i in wanted and row["state"] == "new"]
        if not batch:
            return dict(ids=[], skipped=len(selected))
        events.mkdir(parents=True, exist_ok=True)
        ids = _write_batch(batch, papers, removed)
        return dict(ids=ids, skipped=len(selected) - len(ids))


def save(e):
    return save_batch([e])[0]


def read_paper(req):
    key = req.get("id")
    if (not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key)
            or not isinstance(req.get("rev"), str) or not isinstance(req.get("refresh", False), bool)
            or not isinstance(req.get("cachedOnly", False), bool)):
        raise ValueError("请选择一篇有效的论文。")
    if not deep_read.READING.acquire(blocking=False):
        raise ValueError("已有论文正在精读，请稍后重试。")
    try:
        # Fetch and run the model outside the library lock. The original revision
        # is checked a second time by save() before appending any labels.
        with lock:
            paper = snapshot()[0].get(key)
        if not paper or paper.get("rev") != req["rev"]:
            raise Conflict("论文已更新，请刷新文献库后重试。")
        paper.update(paper_labels(paper))
        report = deep_read.report(paper, DATA, refresh=req.get("refresh", False), pdf=req.get("pdf"),
                                  cached_only=req.get("cachedOnly", False), language=req.get("language", "zh"))
        added, warning = [], ""
        if not report["cached"] and report["keywords"]:
            tags = [item["tag"] for item in report["keywords"]]
            try:
                save(dict(id=key, rev=paper["rev"], changes={"tags": tags}, backfill=True))
                added = tags
            except Conflict:
                warning = "精读期间论文已更新，报告已保存在本机，关键词未写入。请核对后重新精读。"
            except (ValueError, OSError):
                warning = "报告已保存在本机，关键词写入失败，请检查文献库。"
        return dict(report, id=key, added=added, warning=warning,
                    instructions=deep_read.PROMPTS[report["language"]])
    finally:
        deep_read.READING.release()


def pdf_action(req):
    key, action = req.get("id"), req.get("action")
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("请选择一篇有效的论文。")
    if action not in ("save", "open", "reveal"):
        raise ValueError("无效的请求")
    with lock:
        paper = snapshot()[0].get(key)
    if not paper:
        raise Conflict("论文已更新，请刷新文献库后重试。")
    if action == "save":
        size = paper_pdf.save(paper, DATA, pdf=req.get("pdf"), replace=req.get("replace", False),
                              allow_download=not sync_info.get("demo"))
        return dict(id=key, hasPdf=True, size=size)
    paper_pdf.open_file(DATA, paper, reveal=action == "reveal")
    return dict(id=key, hasPdf=True)


def find_venue(req):
    """Fill in where a paper was published, unless the reader already wrote a venue."""
    key = req.get("id")
    if (not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key)
            or not isinstance(req.get("rev"), str) or not isinstance(req.get("force", False), bool)):
        raise ValueError("请选择一篇有效的论文。")
    with lock:
        paper = snapshot()[0].get(key)
    if not paper or paper.get("rev") != req["rev"]:
        raise Conflict("论文已更新，请刷新文献库后重试。")
    current = paper["f"][4].strip()
    if current not in ("", venues.PREPRINT) and not req.get("force", False):
        return dict(id=key, title=paper["f"][1], venue=venues.label(current) or current, changed=False)
    # Network lookups run outside the library lock. save() checks the revision again.
    found = ""
    identifier = arxiv_key(paper["f"][11]) or paper.get("sources", {}).get("arxiv")
    if identifier:
        try:
            found = fetch_arxiv(identifier).get("venue", "")
        except ValueError:
            pass
    found = found or venues.from_dblp(paper["f"][1])
    if not found or found == current:
        return dict(id=key, title=paper["f"][1], venue=venues.label(current), changed=False)
    fields = list(paper["f"])
    fields[4] = found
    save(dict(id=key, rev=paper["rev"], changes=dict(f=fields)))
    return dict(id=key, title=paper["f"][1], venue=venues.label(found) or found, changed=True)


def refresh_citations(force=False):
    """Refresh stale citation counts. Network requests run outside the library lock."""
    if not citing.acquire(blocking=False):
        raise ValueError("正在更新被引次数，请稍后再试。")
    try:
        with lock:
            papers = list(snapshot()[0].values())
        ids = {p["id"]: arxiv_key(p["f"][11]) or (p.get("sources") or {}).get("arxiv", "") for p in papers}
        known = citation_counts.refresh(DATA, papers, ids, force=force)
        return dict(papers=len(papers), counted=known)
    finally:
        citing.release()


def citations_loop():
    # Counts older than a day are refreshed at start, after imports and every few hours.
    while True:
        citation_wake.clear()
        try:
            refresh_citations()
        except Exception:
            logging.exception("更新被引次数失败")
        citation_wake.wait(6 * 3600)


def import_paper(source):
    identifier = parse_arxiv(source)

    def existing():
        with lock:
            paper = find_arxiv(snapshot()[0], identifier)
        if paper:
            return dict(id=paper["id"], title=paper["f"][1], created=False)

    found = existing()
    if found:
        return found
    # Keep the library lock free throughout network I/O. Concurrent submissions
    # for the same work should only fetch metadata once.
    if not import_lock.acquire(timeout=20):
        raise ValueError("上一条收录仍在处理中，请稍后重试")
    try:
        found = existing()
        if found:
            return found
        info = fetch_arxiv(identifier)
        title = info["title"]
        if not info.get("venue"):
            # Authors often skip updating arXiv after acceptance. DBLP knows the published version.
            info["venue"] = venues.from_dblp(title)
        url = "https://arxiv.org/abs/" + identifier
        fields = ["", title, info["authors"], info["date"], info.get("venue", "arXiv 预印本"),
                  "", "", "", "", "", "", url, datetime.date.today().isoformat()]
        try:
            key = save(dict(new=[title, url], changes=dict(f=fields, abstract=info["abstract"],
                                                          sources=dict(abstract=url))))
        except Conflict:
            # A manual edit or a Drive sync may have won the race.
            found = existing()
            if found:
                return found
            raise
        citation_wake.set()
        return dict(id=key, title=title, created=True)
    finally:
        import_lock.release()


AUTO_PDF = os.environ.get("ARXTERRACE_AUTO_PDF", "1") != "0"
pdf_queue = queue.Queue()


def fetch_pdf_later(key):
    """Download a new paper's PDF in the background, so adding it never waits on arXiv."""
    if AUTO_PDF and not sync_info.get("demo"):
        pdf_queue.put(key)


def missing_pdfs():
    """Queue downloads for every paper with an arXiv PDF and no local copy."""
    with lock:
        papers = snapshot()[0]
    saved = paper_pdf.keys(DATA)
    keys = [k for k, p in papers.items() if k not in saved and paper_text.source_url(p)]
    for key in keys:
        pdf_queue.put(key)
    return dict(queued=len(keys), papers=len(papers))


def pdf_loop():
    while True:
        key = pdf_queue.get()
        with lock:
            paper = snapshot()[0].get(key)
        if not paper or paper_pdf.find(DATA, key) or not paper_text.source_url(paper):
            continue
        try:
            paper_pdf.save(paper, DATA)
        except ValueError as error:
            if str(error) != paper_pdf.EXISTS:
                logging.warning("自动下载 PDF 失败：%s · %s", paper["f"][1], error)
        except Exception:
            logging.exception("自动下载 PDF 失败：%s", paper["f"][1])
        else:
            request_sync()
        time.sleep(3)                                    # arXiv asks for a pause between downloads


def request_sync():
    if not OFFLINE:
        sync_info.update(status="等待同步", syncState="pending")
        wake.set()


def rc(*args, timeout=100):
    return subprocess.run(["rclone", *map(str, args), "--retries", "2", "--low-level-retries", "2"],
                          stdout=subprocess.PIPE, check=True, timeout=timeout).stdout


class PdfRemote:
    """The rclone folder paper_pdf.sync replicates with. Each PDF is one transfer."""
    def __init__(self, root):
        self.root = root

    def list(self):
        try:
            out = rc("lsjson", self.root, "--files-only", "--hash")
        except subprocess.CalledProcessError as error:
            if error.returncode == 3:  # rclone: directory not found, nothing uploaded yet
                return {}
            raise
        return {f["Name"]: {k.lower(): v for k, v in (f.get("Hashes") or {}).items()}
                for f in json.loads(out) if not f.get("IsDir")}

    def get(self, name, dst):
        rc("copyto", f"{self.root}/{name}", dst, "--ignore-times", timeout=600)

    def delete(self, name):
        # Google Drive moves deleted files to its trash for 30 days.
        rc("deletefile", f"{self.root}/{name}")

    def put(self, src, name):
        rc("copyto", src, f"{self.root}/{name}", "--ignore-times", timeout=600)


def refresh_book(info):
    if book.exists() and stamp.exists() and stamp.read_text() == info["ModTime"]:
        return
    with tempfile.TemporaryDirectory(dir=DATA) as work:
        tmp = Path(work) / book.name
        rc("copyto", ROOT + "/" + book.name, tmp, "--ignore-times")
        read(tmp)  # Never replace the offline cache with a bad export.
        with lock:
            tmp.replace(book)
            stamp.write_text(info["ModTime"])


def sync_once():
    if OFFLINE:
        return 0
    if not BOOK_ID and stamp.exists():
        raise ValueError("检测到原表同步缓存，请恢复完整配置或为独立文献库使用新的数据目录")
    events.mkdir(parents=True, exist_ok=True)
    files = json.loads(rc("lsjson", ROOT))
    if BOOK_ID:
        sources = [f for f in files if f["Name"] == book.name]
        if len(sources) != 1 or sources[0].get("ID") != BOOK_ID or sources[0].get("IsDir"):
            raise ValueError("原表缺失或不唯一")
        refresh_book(sources[0])
    # Workbooks and standalone libraries can safely coexist in the same remote root.
    parent, leaf = REMOTE.rsplit("/", 1)
    parent_name = parent.rsplit("/", 1)[-1]
    folders = [f for f in files if f["Name"] == parent_name]
    if len(folders) > 1 or (folders and not folders[0].get("IsDir")):
        raise ValueError("同步文件夹冲突")
    # Only replicate uniquely named, immutable event files. No deletions.
    flags = ["--include", "/*.json", "--immutable", "--checksum"]
    record_dirs = []
    if folders:
        entries = json.loads(rc("lsjson", parent))
        record_dirs = [f for f in entries if f["Name"] == leaf]
        if len(record_dirs) > 1 or (record_dirs and not record_dirs[0].get("IsDir")):
            raise ValueError("记录文件夹冲突")
    if record_dirs:
        # Stage downloads outside events so requests never observe partial batches.
        with tempfile.TemporaryDirectory(dir=DATA) as work:
            rc("copy", REMOTE, work, "--compare-dest", events, *flags)
            incoming = list(Path(work).glob("*.json"))
            for path in incoming:
                load_records(path)
            with lock:
                for path in incoming:
                    dst = events / path.name
                    if dst.exists():
                        if path.read_bytes() != dst.read_bytes():
                            raise Conflict("检测到同步文件冲突")
                    else:
                        path.replace(dst)
    if any(events.glob("*.json")):
        with lock:
            if snapshot()[1]:
                raise ValueError("异常记录")
        rc("copy", events, REMOTE, *flags)
    if PDF_REMOTE:
        with lock:
            papers, removed = split_deleted(snapshot(include_deleted=True)[0])
        titles = {key: p["f"][1] for key, p in papers.items()}
        return paper_pdf.sync(DATA, PdfRemote(PDF_REMOTE), titles, deleted=set(removed))
    # Without PDF sync, still remove copies of papers deleted on another computer.
    with lock:
        removed = split_deleted(snapshot(include_deleted=True)[0])[1]
    for key in removed.keys() & paper_pdf.keys(DATA):
        paper_pdf.remove(DATA, key)
    return 0


def sync():
    while True:
        with lock:
            wake.clear()
            sync_info.update(status="正在同步…", syncState="syncing")
        try:
            conflicts = sync_once()
        except Exception:
            logging.exception("Drive 同步失败")
            with lock:
                sync_info.update(status="同步失败，将重试", syncState="error")
        else:
            with lock:
                if not wake.is_set():
                    sync_info.update(status=PDF_CONFLICT if conflicts else time.strftime("已同步 %H:%M"),
                                     syncState="synced", lastSync=int(time.time()))
        wake.wait(180)


def api():
    from paper_facets import facets
    from gpt import chat_enabled

    with lock:
        papers, invalid = snapshot()
        info = sync_info.copy()
        try:
            settings = read_settings(DATA)
        except (ValueError, OSError):
            settings = DEFAULTS.copy()
            info["settingsError"] = "无法读取 settings.json，暂时使用默认设置。保存将覆盖原文件。"
    rules = parse_rules(settings["rules"])
    if invalid:
        info.update(status=f"{invalid} 个记录文件异常", syncState="error")
    items = list(papers.values())
    saved_pdfs = paper_pdf.keys(DATA)
    counts = citation_counts.read(DATA)
    readings = DATA / "readings"
    for p in items:
        if (readings / (p["id"] + ".json")).is_file():
            p["hasReading"] = True
        p["venue"] = venues.label(p["f"][4])
        count = counts.get(p["id"], {}).get("count")
        if isinstance(count, int):
            p["citations"] = count
        if p["id"] in saved_pdfs:
            p["hasPdf"] = True
        p.update(paper_labels(p))
        p["presentations"] = presentations(p)
        p.update(facets(p))
        apply_rules(p, rules)
        p["autoGroup"] = p["autoGroups"][0]
    return dict(items=items, chatEnabled=not info.get("demo") and chat_enabled(),
                settings=settings, libraryId=library_id(),
                legacyStorage=DATA == BASE / "data", **info)


ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/citations.js": ("citations.js", "text/javascript"),
          "/i18n.js": ("i18n.js", "text/javascript"),
          "/graph.js": ("graph.js", "text/javascript"),
          "/reading.js": ("reading.js", "text/javascript"),
          **{f"/covers/{i}.webp": (f"covers/{i}.webp", "image/webp") for i in range(1, 8)},
          "/logo.svg": ("logo.svg", "image/svg+xml"),
          "/style.css": ("style.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    def reply(self, obj, code=200, mime="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, write=False):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        return not write or self.headers.get("Origin") == "http://" + host

    def do_GET(self):
        if not self.allowed():
            return self.reply("禁止访问", 403)
        path = self.path.split("?")[0]
        if path in ASSETS:
            filename, mime = ASSETS[path]
            try:
                content = (BASE / filename).read_bytes()
            except FileNotFoundError:
                return self.reply("资源不存在", 404)
            return self.reply(content, mime=mime)
        if path == "/api":
            try:
                result = api()
            except Exception:
                logging.exception("读取论文库失败")
                return self.reply("本地论文库读取失败", 500)
            return self.reply(result)
        if path == "/settings":
            return self.reply(dict(directory=str(DATA), syncEnabled=not OFFLINE,
                                   workbook=bool(BOOK_ID), configured=bool(ROOT)))
        self.reply("路径不存在", 404)

    def do_POST(self):
        if not self.allowed(write=True):
            return self.reply("禁止访问", 403)
        if sync_info.get("demo") and self.path in ("/import", "/chat", "/deep-read", "/sync", "/venue", "/citations", "/pdfs"):
            return self.reply("演示库不联网。请运行 python3 app.py 使用自己的文献库。", 403)
        library = self.headers.get("X-ArxTerrace-Library")
        if library is not None and library != library_id():
            return self.reply("文献库已切换，请刷新页面后重试", 409)
        if self.path == "/sync":
            with lock:
                request_sync()
                result = sync_info.copy()
            return self.reply(result)
        if self.path not in ("/save", "/batch", "/chat", "/import", "/import-file", "/settings", "/deep-read", "/pdf", "/venue", "/citations", "/pdfs"):
            return self.reply("路径不存在", 404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = deep_read.MAX_UPLOAD + 4096 if self.path in ("/deep-read", "/pdf") else MAX_SIZE
            if not 0 < size <= limit:
                return self.reply("无效的请求长度", 413)
            req = json.loads(self.rfile.read(size))
            if not isinstance(req, dict):
                raise ValueError("无效的请求")
            if self.path == "/settings":
                with lock:
                    result = save_settings(DATA, req)
            elif self.path == "/chat":
                from gpt import ask
                result = ask(req, api()["items"])
            elif self.path == "/deep-read":
                result = read_paper(req)
            elif self.path == "/import-file":
                result = import_file(req)
            elif self.path == "/pdf":
                result = pdf_action(req)
            elif self.path == "/venue":
                result = find_venue(req)
            elif self.path == "/citations":
                if not isinstance(req.get("force", False), bool):
                    raise ValueError("无效的请求")
                result = refresh_citations(req.get("force", False))
            elif self.path == "/pdfs":
                result = missing_pdfs()
            elif self.path == "/import":
                result = import_paper(req.get("source"))
            else:
                result = save(req) if self.path == "/save" else save_batch(req.get("items"))
        except Conflict as error:
            return self.reply(str(error), 409)
        except (ValueError, TypeError) as error:
            return self.reply(str(error), 400)
        except Exception:
            if self.path == "/deep-read":
                return self.reply("精读失败，请检查本地存储空间和 Codex 登录状态。", 502)
            if self.path == "/chat":
                return self.reply("问答服务暂时不可用", 502)
            if self.path == "/pdf":
                logging.exception("处理本机 PDF 失败")
                return self.reply("PDF 保存或打开失败，请检查存储空间和权限。", 500)
            if self.path == "/import":
                logging.exception("收录论文失败")
                return self.reply("暂时无法收录，请重试或手动填写论文资料", 502)
            logging.exception("写入论文库失败")
            return self.reply("本地保存失败，请检查存储空间和权限", 500)
        self.reply(result)


def serve():
    os.umask(0o077)
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
        events.mkdir(mode=0o700, exist_ok=True)
        print(f"ArxTerrace · http://127.0.0.1:{server.server_port}/", flush=True)
        if not OFFLINE:
            threading.Thread(target=sync, daemon=True).start()
        if not sync_info.get("demo") and os.environ.get("ARXTERRACE_CITATIONS") != "0":
            threading.Thread(target=citations_loop, daemon=True).start()
        if not sync_info.get("demo") and AUTO_PDF:
            threading.Thread(target=pdf_loop, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    serve()
