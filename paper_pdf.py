"""Local PDF copies that the reader highlights in a desktop PDF app.

Files live in <data>/pdfs/<paper id>.pdf, stay on this computer and are never
replicated to Drive. Annotations are written into the PDF by the reader's app,
so a saved copy is never replaced unless the request asks for it explicitly.
"""
import base64
import binascii
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import paper_text

MAX_UPLOAD = 4 * ((paper_text.MAX_PDF_BYTES + 2) // 3)
EXISTS = "本机已有这篇论文的 PDF，替换会丢失其中的高亮和批注。"
MISSING = "本机还没有这篇论文的 PDF。"
NO_SOURCE = "没有可下载的 arXiv 原文，请选择这篇论文的 PDF。"
NO_OPENER = "找不到打开 PDF 的程序。"


def path(directory, key):
    return Path(directory) / "pdfs" / (key + ".pdf")


def decode(upload):
    if not isinstance(upload, str) or not 0 < len(upload) <= MAX_UPLOAD:
        raise ValueError("请上传不超过 32 MiB 的 PDF。")
    try:
        return base64.b64decode(upload, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("无法读取这个 PDF。") from None


def store(directory, key, content, *, replace=False):
    if not isinstance(content, (bytes, bytearray)) or not content.startswith(b"%PDF-"):
        raise ValueError(paper_text._INVALID)
    if len(content) > paper_text.MAX_PDF_BYTES:
        raise ValueError(paper_text._TOO_LARGE)
    target = path(directory, key)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=target.parent, prefix=".", suffix=".part", delete=False)
    try:
        with tmp:
            tmp.write(content)
        if replace:
            os.replace(tmp.name, target)
        else:
            # A hard link fails if a copy appeared meanwhile, so annotations are never overwritten.
            try:
                os.link(tmp.name, target)
            except FileExistsError:
                raise ValueError(EXISTS) from None
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)
    return target


def save(paper, directory, *, pdf=None, replace=False, allow_download=True):
    """Keep a copy from arXiv or from an upload. Returns the file size in bytes."""
    if not isinstance(replace, bool):
        raise ValueError("无效的请求")
    if not replace and path(directory, paper["id"]).exists():
        raise ValueError(EXISTS)
    if pdf is None:
        url = paper_text.source_url(paper)
        if not url:
            raise ValueError(NO_SOURCE)
        if not allow_download:
            raise ValueError("演示库不联网。请运行 python3 app.py 使用自己的文献库。")
        content = paper_text.download(url)
    else:
        content = decode(pdf)
    store(directory, paper["id"], content, replace=replace)
    return len(content)


def opener(target, reveal=False):
    if sys.platform == "darwin":
        if reveal:
            return ["open", "-R", str(target)]
        app = os.environ.get("ARXTERRACE_PDF_APP", "").strip()
        return ["open", *(["-a", app] if app else []), str(target)]
    return ["xdg-open", str(target.parent if reveal else target)]


def open_file(directory, key, *, reveal=False):
    target = path(directory, key)
    if not target.is_file():
        raise ValueError(MISSING)
    cmd = opener(target, reveal)
    if not shutil.which(cmd[0]):
        raise ValueError(NO_OPENER)
    # Detach so a long-lived viewer never ties up the request thread.
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


# --- Replication ---------------------------------------------------------
# PDFs change when the reader highlights them, so unlike immutable event files
# they need a three-way comparison. A manifest records the content hash both
# sides agreed on at the last sync (the base). Whichever side differs from the
# base changed; when both changed, the local copy wins and the other computer's
# version is kept under conflicts/ so no highlights are lost. Nothing is deleted.
import hashlib
import json
import re
import time

NAME = re.compile(r"[a-f0-9]{64}\.pdf")
HASHES = {"md5": hashlib.md5, "sha1": hashlib.sha1, "sha256": hashlib.sha256}
MANIFEST = ".sync.json"


def _read_manifest(folder):
    try:
        data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and isinstance(data.get("files"), dict) else {"files": {}}
    except (OSError, ValueError):
        return {"files": {}}


def _write_manifest(folder, manifest):
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder, prefix=".", suffix=".part",
                                      delete=False)
    try:
        with tmp:
            json.dump(manifest, tmp)
        os.replace(tmp.name, folder / MANIFEST)
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


def _local_hash(file, kind, entry):
    """Hash a local copy, reusing the cached value while size and mtime are unchanged."""
    st = file.stat()
    stamp = [st.st_size, st.st_mtime_ns]
    if entry.get("stamp") == stamp and entry.get("kind") == kind and entry.get("local"):
        return entry["local"]
    digest = HASHES[kind]()
    with open(file, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    entry.update(stamp=stamp, kind=kind, local=digest.hexdigest())
    return entry["local"]


def _pick_kind(remote_files):
    kinds = [k for k in HASHES if all(k in (h or {}) for h in remote_files.values())]
    if remote_files and not kinds:
        raise ValueError("PDF 同步需要远端支持 MD5、SHA-1 或 SHA-256 校验。")
    return kinds[0] if kinds else "md5"


def _fetch(remote, name, folder):
    """Download into a temporary file and validate it before it can replace anything."""
    tmp = tempfile.NamedTemporaryFile(dir=folder, prefix=".", suffix=".part", delete=False)
    tmp.close()
    try:
        remote.get(name, tmp.name)
        with open(tmp.name, "rb") as f:
            if not f.read(5) == b"%PDF-":
                raise ValueError("远端 PDF 无效：" + name)
        if os.path.getsize(tmp.name) > paper_text.MAX_PDF_BYTES:
            raise ValueError(paper_text._TOO_LARGE)
        return tmp.name
    except BaseException:
        os.unlink(tmp.name)
        raise


def sync(directory, remote):
    """Replicate pdfs/ with a remote folder. Returns the number of conflicts kept."""
    folder = Path(directory) / "pdfs"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = _read_manifest(folder)
    files = manifest["files"]
    remote_files = {n: h for n, h in remote.list().items() if NAME.fullmatch(n)}
    kind = _pick_kind(remote_files)
    local_names = {p.name for p in folder.iterdir() if NAME.fullmatch(p.name) and p.is_file()}
    conflicts = 0
    for name in sorted(local_names | set(remote_files)):
        entry = files.setdefault(name, {})
        file = folder / name
        local = _local_hash(file, kind, entry) if name in local_names else None
        theirs = (remote_files.get(name) or {}).get(kind)
        base = entry.get("base") if entry.get("kind") == kind else None
        if local and local == theirs:
            entry["base"] = local
        elif local and (theirs is None or theirs == base):
            remote.put(str(file), name)                      # only this computer changed
            entry["base"] = local
        elif theirs and (local is None or local == base):
            tmp = _fetch(remote, name, folder)               # only the other computer changed
            try:
                if local is None:
                    try:
                        os.link(tmp, file)                   # a new local save always wins
                    except FileExistsError:
                        continue
                elif _local_hash(file, kind, {}) == local:   # not edited while downloading
                    os.replace(tmp, file)
                else:
                    continue
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            entry.pop("stamp", None)
            entry["base"] = _local_hash(file, kind, entry)
        else:                                                # both changed: keep both
            tmp = _fetch(remote, name, folder)
            (folder / "conflicts").mkdir(mode=0o700, exist_ok=True)
            os.replace(tmp, folder / "conflicts" / f"{name[:-4]}-{time.strftime('%Y%m%d-%H%M%S')}.pdf")
            remote.put(str(file), name)
            entry["base"] = local
            conflicts += 1
        _write_manifest(folder, manifest)
    return conflicts
