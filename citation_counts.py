"""Citation counts from Semantic Scholar, cached in <data>/citations.json.

Counts change daily, so they never enter the synced edit log. Each computer
keeps its own cache and refreshes it about once a day. arXiv papers and papers
with a DOI are looked up together in one batch request; other papers are matched
by exact title, one request each. Failures leave the previous counts in place.
"""
import json
import os
import re
import tempfile
import time
from http.client import HTTPException, HTTPSConnection
from unicodedata import normalize
from urllib.parse import urlencode

HOST = "api.semanticscholar.org"
FILE = "citations.json"
MAX_AGE = 24 * 3600
BATCH = 500
HEADERS = {"User-Agent": "ArxTerrace/1.0 (local literature manager)", "Accept": "application/json"}


def read(directory):
    try:
        data = json.loads((directory / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    # A count of None records that Semantic Scholar answered but does not know the paper.
    return {k: v for k, v in data.items() if isinstance(v, dict)
            and (v.get("count") is None or isinstance(v.get("count"), int))
            and isinstance(v.get("updated"), (int, float))} if isinstance(data, dict) else {}


def write(directory, data):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory, prefix=".", suffix=".part",
                                      delete=False)
    try:
        with tmp:
            json.dump(data, tmp)
        os.replace(tmp.name, directory / FILE)
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


def _request(method, path, body=None):
    """One JSON request. {} means not found; None means it failed, e.g. a rate limit."""
    headers = dict(HEADERS)
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if key:
        headers["x-api-key"] = key
    if body is not None:
        body = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    conn = HTTPSConnection(HOST, timeout=20)
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = response.read(8 * 1024 * 1024)
        if response.status == 404:
            return {}  # answered: no such paper
        return json.loads(data) if response.status == 200 else None
    except (OSError, HTTPException, ValueError):
        return None
    finally:
        conn.close()


def _title_key(title):
    return re.sub(r"[\W_]+", "", normalize("NFKC", title or "").casefold())


def external_id(paper, arxiv_id):
    """The identifier Semantic Scholar accepts for this paper, or "" for a title lookup."""
    if arxiv_id:
        return "ARXIV:" + arxiv_id
    doi = (paper.get("sources") or {}).get("doi", "").strip()
    return "DOI:" + doi if doi else ""


def lookup(papers, arxiv_ids, *, pause=1.1):
    """Return {paper id: count or None}. None: Semantic Scholar answered but has no count.
    Papers missing from the result could not be checked, e.g. because of a rate limit."""
    found = {}
    by_external = {}
    for p in papers:
        ext = external_id(p, arxiv_ids.get(p["id"], ""))
        if ext:
            by_external.setdefault(ext, []).append(p["id"])
    externals = list(by_external)
    for start in range(0, len(externals), BATCH):
        chunk = externals[start:start + BATCH]
        result = _request("POST", "/graph/v1/paper/batch?fields=citationCount", {"ids": chunk})
        if not isinstance(result, list):
            continue
        for ext, entry in zip(chunk, result):
            count = entry.get("citationCount") if isinstance(entry, dict) else None
            for key in by_external[ext]:
                found[key] = count if isinstance(count, int) else None
    for p in papers:
        title = p["f"][1]
        if p["id"] in found or external_id(p, arxiv_ids.get(p["id"], "")) or not _title_key(title):
            continue
        time.sleep(pause)  # the public API is shared and rate limited
        query = urlencode(dict(query=title, fields="title,citationCount"))
        result = _request("GET", "/graph/v1/paper/search/match?" + query)
        if isinstance(result, dict) or result == []:
            found[p["id"]] = None
        for entry in (result or {}).get("data", []) if isinstance(result, dict) else []:
            if (isinstance(entry, dict) and _title_key(entry.get("title")) == _title_key(title)
                    and isinstance(entry.get("citationCount"), int)):
                found[p["id"]] = entry["citationCount"]
                break
    return found


def refresh(directory, papers, arxiv_ids, *, force=False, now=None):
    """Update counts older than a day. Returns how many papers have a count."""
    now = time.time() if now is None else now
    cache = read(directory)
    stale = [p for p in papers if force or p["id"] not in cache
             or now - cache[p["id"]]["updated"] > MAX_AGE]
    if stale:
        for key, count in lookup(stale, arxiv_ids).items():
            if count is None and isinstance(cache.get(key, {}).get("count"), int):
                count = cache[key]["count"]  # keep a known count if a later lookup misses
            cache[key] = dict(count=count, updated=now)
        write(directory, cache)
    return sum(1 for p in papers if isinstance(cache.get(p["id"], {}).get("count"), int))
