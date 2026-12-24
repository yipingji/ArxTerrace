"""Local PDF copies that the reader highlights in a desktop PDF app.

Each copy lives in <data>/pdfs/<paper id>/<paper title>.pdf. The folder keeps the
stable paper ID, and the file carries the title, so a PDF app shows which paper
is open. The title is cosmetic: renaming a paper renames its file when it is
next opened or synced. Copies saved by earlier versions as <data>/pdfs/<id>.pdf
are moved into place on first use.

Annotations are written into the PDF by the reader's app, so a saved copy is
never replaced unless the request asks for it explicitly.
"""
import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import paper_text

MAX_UPLOAD = 4 * ((paper_text.MAX_PDF_BYTES + 2) // 3)
EXISTS = "本机已有这篇论文的 PDF，替换会丢失其中的高亮和批注。"
MISSING = "本机还没有这篇论文的 PDF。"
NO_SOURCE = "没有可下载的 arXiv 原文，请选择这篇论文的 PDF。"
NO_OPENER = "找不到打开 PDF 的程序。"
KEY = re.compile(r"[a-f0-9]{64}")


def folder(directory):
    return Path(directory) / "pdfs"


def filename(title):
    """A file name that shows the title and is valid on macOS, Linux and Windows drives."""
    name = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]+', " ", str(title or ""))
    name = re.sub(r"\s+", " ", name).strip().lstrip(".").strip()
    # Most file systems allow 255 bytes per name. Leave room for ".pdf".
    while len(name.encode("utf-8")) > 200:
        name = name[:-1]
    return (name.rstrip(" .") or "paper") + ".pdf"


def _visible_pdfs(path):
    try:
        return sorted(p for p in path.iterdir()
                      if p.suffix.lower() == ".pdf" and not p.name.startswith(".") and p.is_file())
    except OSError:
        return []


def find(directory, key):
    """The saved copy of a paper, or None."""
    files = _visible_pdfs(folder(directory) / key)
    if files:
        return files[0]
    legacy = folder(directory) / (key + ".pdf")
    return legacy if legacy.is_file() else None


def keys(directory):
    """IDs of every paper with a saved copy, in either layout."""
    found = set()
    try:
        entries = list(folder(directory).iterdir())
    except OSError:
        return found
    for entry in entries:
        key = entry.name[:-4] if entry.name.endswith(".pdf") else entry.name
        if KEY.fullmatch(key) and find(directory, key):
            found.add(key)
    return found


def place(directory, key, title):
    """Move a saved copy to <id>/<title>.pdf. Returns its path, or None if there is none."""
    current = find(directory, key)
    if current is None:
        return None
    wanted = folder(directory) / key / filename(title)
    if current == wanted:
        return current
    wanted.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        # A hard link never replaces an existing file, so a copy cannot be lost.
        os.link(current, wanted)
    except FileExistsError:
        return current
    os.unlink(current)
    return wanted


def _trash_dir():
    trash = Path.home() / ".Trash"
    return trash if sys.platform == "darwin" and trash.is_dir() else None


def _trash(path):
    """Move a file or folder to the macOS Trash, or delete it where there is none."""
    trash = _trash_dir()
    if trash:
        target = trash / path.name
        if target.exists():
            target = trash / f"{path.stem} {time.strftime('%H.%M.%S')}{path.suffix}"
        try:
            shutil.move(str(path), str(target))
            return
        except OSError:
            pass
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def remove(directory, key):
    """Take away the saved copy of a deleted paper. Returns True if there was one."""
    found = False
    while (current := find(directory, key)) is not None:
        # Name the copy in the Trash after the paper, not after its ID folder.
        _trash(current)
        found = True
    for leftover in (folder(directory) / key, folder(directory) / (key + ".pdf")):
        if leftover.is_dir():
            shutil.rmtree(leftover, ignore_errors=True)
        elif leftover.is_file():
            _trash(leftover)
            found = True
    path = folder(directory)
    if path.is_dir():
        manifest = _read_manifest(path)
        if manifest["files"].pop(key + ".pdf", None) is not None:
            _write_manifest(path, manifest)
    return found


def decode(upload):
    if not isinstance(upload, str) or not 0 < len(upload) <= MAX_UPLOAD:
        raise ValueError("请上传不超过 32 MiB 的 PDF。")
    try:
        return base64.b64decode(upload, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("无法读取这个 PDF。") from None


def _temporary(directory, content):
    if not isinstance(content, (bytes, bytearray)) or not content.startswith(b"%PDF-"):
        raise ValueError(paper_text._INVALID)
    if len(content) > paper_text.MAX_PDF_BYTES:
        raise ValueError(paper_text._TOO_LARGE)
    folder(directory).mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=folder(directory), prefix=".", suffix=".part", delete=False)
    with tmp:
        tmp.write(content)
    return tmp.name


def store(directory, key, content, title="", *, replace=False):
    tmp = _temporary(directory, content)
    try:
        current = find(directory, key)
        if current and not replace:
            raise ValueError(EXISTS)
        if current:
            os.replace(tmp, current)
            return place(directory, key, title)
        target = folder(directory) / key / filename(title)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            # Fails if a copy appeared meanwhile, so annotations are never overwritten.
            os.link(tmp, target)
        except FileExistsError:
            raise ValueError(EXISTS) from None
        return target
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save(paper, directory, *, pdf=None, replace=False, allow_download=True):
    """Keep a copy from arXiv or from an upload. Returns the file size in bytes."""
    if not isinstance(replace, bool):
        raise ValueError("无效的请求")
    if not replace and find(directory, paper["id"]):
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
    store(directory, paper["id"], content, paper["f"][1], replace=replace)
    return len(content)


def opener(target, reveal=False):
    if sys.platform == "darwin":
        if reveal:
            return ["open", "-R", str(target)]
        app = os.environ.get("ARXTERRACE_PDF_APP", "").strip()
        return ["open", *(["-a", app] if app else []), str(target)]
    return ["xdg-open", str(target.parent if reveal else target)]


def open_file(directory, paper, *, reveal=False):
    target = place(directory, paper["id"], paper["f"][1])
    if target is None:
        raise ValueError(MISSING)
    cmd = opener(target, reveal)
    if not shutil.which(cmd[0]):
        raise ValueError(NO_OPENER)
    # Detach so a long-lived viewer never ties up the request thread.
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


# --- Replication ---------------------------------------------------------
# The remote keeps flat <id>.pdf files, so renaming a paper never duplicates it.
# PDFs change when the reader highlights them, so unlike immutable event files
# they need a three-way comparison. A manifest records the content hash both
# sides agreed on at the last sync (the base). Whichever side differs from the
# base changed; when both changed, the local copy wins and the other computer's
# version is kept under conflicts/ so no highlights are lost. Copies are deleted
# only when their paper is deleted from the library, on every computer.
NAME = re.compile(r"([a-f0-9]{64})\.pdf")
HASHES = {"md5": hashlib.md5, "sha1": hashlib.sha1, "sha256": hashlib.sha256}
MANIFEST = ".sync.json"


def _read_manifest(path):
    try:
        data = json.loads((path / MANIFEST).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and isinstance(data.get("files"), dict) else {"files": {}}
    except (OSError, ValueError):
        return {"files": {}}


def _write_manifest(path, manifest):
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path, prefix=".", suffix=".part",
                                      delete=False)
    try:
        with tmp:
            json.dump(manifest, tmp)
        os.replace(tmp.name, path / MANIFEST)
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


def _fetch(remote, name, path):
    """Download into a temporary file and validate it before it can replace anything."""
    tmp = tempfile.NamedTemporaryFile(dir=path, prefix=".", suffix=".part", delete=False)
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


def sync(directory, remote, titles=None, deleted=()):
    """Replicate saved copies with a remote folder. Returns the number of conflicts kept.

    Copies of deleted papers are removed here and from the remote."""
    titles = titles or {}
    deleted = set(deleted)
    path = folder(directory)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = _read_manifest(path)
    files = manifest["files"]
    remote_files = {n: h for n, h in remote.list().items() if NAME.fullmatch(n)}
    kind = _pick_kind(remote_files)
    conflicts = 0
    for key in sorted(keys(directory) | {n[:-4] for n in remote_files}):
        name = key + ".pdf"
        if key in deleted:
            if name in remote_files:
                remote.delete(name)
            remove(directory, key)
            files.pop(name, None)
            continue
        title = titles.get(key, "")
        entry = files.setdefault(name, {})
        file = place(directory, key, title) if title else find(directory, key)
        local = _local_hash(file, kind, entry) if file else None
        theirs = (remote_files.get(name) or {}).get(kind)
        base = entry.get("base") if entry.get("kind") == kind else None
        if local and local == theirs:
            entry["base"] = local
        elif local and (theirs is None or theirs == base):
            remote.put(str(file), name)                      # only this computer changed
            entry["base"] = local
        elif theirs and (local is None or local == base):
            tmp = _fetch(remote, name, path)                 # only the other computer changed
            try:
                if file is None:
                    file = path / key / filename(title)
                    file.parent.mkdir(mode=0o700, exist_ok=True)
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
            tmp = _fetch(remote, name, path)
            (path / "conflicts").mkdir(mode=0o700, exist_ok=True)
            stem = filename(title or key)[:-4]
            os.replace(tmp, path / "conflicts" / f"{stem} (另一台电脑 {time.strftime('%Y%m%d-%H%M%S')}).pdf")
            remote.put(str(file), name)
            entry["base"] = local
            conflicts += 1
        _write_manifest(path, manifest)
    return conflicts
