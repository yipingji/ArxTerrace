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
