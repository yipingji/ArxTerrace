"""Bounded, page-preserving PDF text extraction for paper reports."""
from http.client import HTTPException, HTTPSConnection
import re
import shutil
import subprocess
import sys
import tempfile
import time

from arxiv_import import parse_arxiv, request_slot

MAX_PDF_BYTES = 32 * 1024 * 1024
_MAX_TEXT_BYTES = 4 * 1024 * 1024
_PDF_ROOT = "https://arxiv.org/pdf/"
_TOO_LARGE = "PDF 超过 32 MiB，未读取。"
_INVALID = "无法解析 PDF，请检查文件是否完整、加密或损坏。"
_MISSING = ("提取 PDF 文字需要 pdftotext。macOS 用 brew install poppler 安装，"
            "Debian / Ubuntu 安装 poppler-utils 和 util-linux。")
# Without util-linux (macOS), apply the same limits in a short-lived interpreter that then execs
# the parser. RLIMIT_AS is not enforced on every platform, so each limit is best effort except CPU
# and file size, which bound the work and the output on both Linux and macOS.
_LIMIT_SHIM = """import os, resource, sys
for name, value in (("RLIMIT_AS", 536870912), ("RLIMIT_CPU", 15), ("RLIMIT_CORE", 0),
                    ("RLIMIT_FSIZE", int(sys.argv[1]))):
    try:
        resource.setrlimit(getattr(resource, name), (value, value))
    except (AttributeError, ValueError, OSError):
        if name in ("RLIMIT_CPU", "RLIMIT_FSIZE"):
            raise
os.execv(sys.argv[2], sys.argv[2:])
"""


def _limited(parser):
    limits = shutil.which("prlimit")
    if limits:
        return [limits, "--as=536870912", "--cpu=15", "--core=0", f"--fsize={_MAX_TEXT_BYTES + 1}",
                "--", parser]
    return [sys.executable, "-I", "-c", _LIMIT_SHIM, str(_MAX_TEXT_BYTES + 1), parser]


def _id_version(value):
    try:
        identifier = parse_arxiv(value)
    except ValueError:
        return "", ""
    # parse_arxiv normalizes legacy IDs and drops revisions for deduplication.
    path = re.split(r"[?#]", value, 1)[0].strip().lower()
    suffix = re.search(r"(v[1-9][0-9]*)(?:\.pdf)?/?$", path)
    return identifier, suffix[1] if suffix else ""


def source_url(p):
    """Prefer the selected revision, then the same paper's recorded abstract revision."""
    fields = p.get("f") or []
    sources = p.get("sources") or {}
    identifier, version = _id_version(fields[11] if len(fields) > 11 else "")
    if not identifier:
        # A conference record may have a separately verified canonical arXiv ID.
        identifier, _ = _id_version(sources.get("arxiv"))
        if not identifier or identifier != sources["arxiv"]:
            return ""
    if not version:
        other, revision = _id_version(sources.get("abstract"))
        if other == identifier:
            version = revision
    return _PDF_ROOT + identifier + version


def _download(url):
    identifier, version = _id_version(url)
    if not identifier or url != _PDF_ROOT + identifier + version:
        raise ValueError("未找到可核对的 arXiv PDF 链接。")
    with request_slot():
        deadline = time.monotonic() + 60
        conn = HTTPSConnection("arxiv.org", timeout=15)
        try:
            conn.request("GET", "/pdf/" + identifier + version, headers={
                "Accept": "application/pdf",
                "User-Agent": "ArxTerrace/1.0 (local literature manager)",
            })
            with conn.getresponse() as response:
                if response.status == 429:
                    raise ValueError("arXiv 请求过于频繁，请稍后重试。")
                if response.status != 200:
                    raise ValueError(f"arXiv PDF 下载失败（HTTP {response.status}）。")
                mime = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
                if mime != "application/pdf":
                    raise ValueError("arXiv 没有返回 PDF 文件。")
                size = response.length
                if size is not None and size > MAX_PDF_BYTES:
                    raise ValueError(_TOO_LARGE)
                data = bytearray()
                while time.monotonic() < deadline:
                    chunk = response.read1(min(65536, MAX_PDF_BYTES + 1 - len(data)))
                    if not chunk:
                        if size is not None and size != len(data):
                            raise ValueError("PDF 下载不完整，请重试。")
                        return bytes(data)
                    data.extend(chunk)
                    if len(data) > MAX_PDF_BYTES:
                        raise ValueError(_TOO_LARGE)
                raise TimeoutError
        except TimeoutError:
            raise ValueError("下载 arXiv PDF 超时，请稍后重试。") from None
        except (OSError, HTTPException):
            raise ValueError("无法连接 arXiv 下载 PDF，请检查网络。") from None
        finally:
            conn.close()


def extract_pages(pdf_bytes):
    """Extract UTF-8 in reading order, keeping blank pages so page numbers are stable."""
    if not isinstance(pdf_bytes, (bytes, bytearray)) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError(_INVALID)
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError(_TOO_LARGE)
    parser = shutil.which("pdftotext")
    if not parser:
        raise ValueError(_MISSING)
    # Bound output on disk, not in a PIPE, and avoid preexec_fn in the multithreaded server.
    cmd = _limited(parser) + ["-enc", "UTF-8", "-eol", "unix", "-", "-"]
    try:
        with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryFile(dir=cwd) as output:
            result = subprocess.run(cmd, cwd=cwd, env={"LANG": "C.UTF-8"}, input=pdf_bytes,
                                    stdout=output, stderr=subprocess.DEVNULL, timeout=20)
            if output.tell() > _MAX_TEXT_BYTES:
                raise ValueError("PDF 提取的文字超过 4 MiB，请选择较短的文件。")
            if result.returncode:
                raise ValueError(_INVALID)
            output.seek(0)
            text = output.read(_MAX_TEXT_BYTES + 1).decode("utf-8")
    except subprocess.TimeoutExpired:
        raise ValueError("PDF 提取超时，请检查文件或稍后重试。") from None
    except (OSError, UnicodeError):
        raise ValueError(_INVALID) from None
    if not any(c.isalpha() for c in text):
        raise ValueError("PDF 中没有可提取的正文，扫描件需先做文字识别。")
    # Poppler adds a form feed after each page, including the last.
    return [page.strip() for page in text.removesuffix("\f").split("\f")]


def download(url):
    """Fetch only the canonical HTTPS URL returned by source_url."""
    return _download(url)


def read_pages(url):
    """Read only the canonical HTTPS URL returned by source_url."""
    return extract_pages(_download(url))
