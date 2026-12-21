"""Synthetic PDFs and mocked arXiv responses, isolated from the user's library."""
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import arxiv_import
import paper_text as pdf


def fixture(*texts):
    """An actual, minimal PDF with an optional text string on each page."""
    pages = " ".join(f"{4 + 2*i} 0 R" for i in range(len(texts)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(texts)} /Kids [{pages}] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(texts):
        stream = f"BT /F1 12 Tf 40 730 Td ({text}) Tj ET\n"
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2*i} 0 R >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")
    data = "%PDF-1.4\n"
    refs = ["0000000000 65535 f "]
    for i, obj in enumerate(objects, 1):
        refs.append(f"{len(data):010d} 00000 n ")
        data += f"{i} 0 obj\n{obj}\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(refs)}\n" + "\n".join(refs)
    data += f"\ntrailer\n<< /Size {len(refs)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return data.encode("ascii")


class SourceTests(unittest.TestCase):
    def test_version_pinning(self):
        def source(url, **sources):
            return pdf.source_url({"f": [""]*11 + [url], "sources": sources})

        base = "https://arxiv.org/pdf/2403.01234"
        recorded = "https://arxiv.org/abs/2403.01234v2#v7"
        self.assertEqual(source(base + "v3.pdf?x=v5", abstract=recorded), base + "v3")
        self.assertEqual(source("http://arxiv.org/html/2403.01234", abstract=recorded), base + "v2")
        self.assertEqual(source("2403.01234", abstract="https://arxiv.org/abs/2403.01235v3"), base)
        self.assertEqual(source("https://example.org/", arxiv="2403.01234", abstract=recorded), base + "v2")
        self.assertEqual(source("https://arxiv.org/abs/math.GT/0211159v7/"),
                         "https://arxiv.org/pdf/math/0211159v7")
        self.assertEqual(source("https://example.org/", abstract=recorded), "")
        self.assertEqual(source("https://example.org/", arxiv="https://arxiv.org/abs/2403.01234"), "")
        self.assertEqual(pdf.source_url({}), "")

    def setUp(self):
        def mock(target, attr, *args):
            p = patch.object(target, attr, *args)
            self.addCleanup(p.stop)
            return p.start()
        mock(arxiv_import, "_last_request", float("-inf"))
        self.clock = mock(arxiv_import, "time")
        self.clock.monotonic.return_value = 10
        self.https = mock(pdf, "HTTPSConnection")
        self.extract = mock(pdf, "extract_pages")
        self.conn = self.https.return_value
        self.reply = self.conn.getresponse.return_value.__enter__.return_value
        self.reply.status = 200
        self.reply.getheader.return_value = "application/pdf; charset=binary"
        self.reply.length = None
        self.url = "https://arxiv.org/pdf/2403.01234v2"

    def test_fixed_host_streaming_and_shared_rate_limit(self):
        with arxiv_import.request_slot():
            pass
        self.reply.read1.side_effect = [b"%PDF-", b"body", b""]
        self.extract.return_value = ["text", "", "last"]
        self.assertEqual(pdf.read_pages(self.url), ["text", "", "last"])
        self.extract.assert_called_once_with(b"%PDF-body")
        self.https.assert_called_once_with("arxiv.org", timeout=15)
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/pdf/2403.01234v2"))
        self.conn.close.assert_called_once()
        self.assertGreaterEqual(self.clock.sleep.call_args.args[0], 3)

    def test_unverified_destinations_and_redirects_never_fetched(self):
        for destination in ("", "http://arxiv.org/pdf/2403.01234", self.url+"?x=1",
                            "https://arxiv.org@other.example/pdf/2403.01234", "file:///private"):
            with self.assertRaises(ValueError):
                pdf.read_pages(destination)
        self.https.assert_not_called()
        for status in [301, 307, 404, 429, 503]:
            self.reply.status = status
            with self.assertRaises(ValueError):
                pdf.read_pages(self.url)
        self.reply.status = 200
        self.reply.getheader.return_value = "text/html"
        with self.assertRaises(ValueError):
            pdf.read_pages(self.url)
        self.reply.read1.assert_not_called()
        self.extract.assert_not_called()

    def test_oversize_incomplete_and_timeout(self):
        with patch.object(pdf, "MAX_PDF_BYTES", 8):
            self.reply.length = 9
            with self.assertRaisesRegex(ValueError, "超过"):
                pdf.read_pages(self.url)
            self.reply.read1.assert_not_called()
            self.reply.length = None
            self.reply.read1.side_effect = [b"01234567", b"8"]
            with self.assertRaisesRegex(ValueError, "超过"):
                pdf.read_pages(self.url)
        self.reply.length = 10
        self.reply.read1.side_effect = [b"x", b""]
        with self.assertRaisesRegex(ValueError, "不完整"):
            pdf.read_pages(self.url)
        self.conn.request.side_effect = TimeoutError("private")
        with self.assertRaisesRegex(ValueError, "超时") as err:
            pdf.read_pages(self.url)
        self.assertNotIn("private", str(err.exception))
        self.extract.assert_not_called()


@unittest.skipUnless(shutil.which("pdftotext"), "requires poppler (pdftotext)")
class ExtractionTests(unittest.TestCase):
    def test_real_extraction_preserves_blank_pages(self):
        pages = ["", "A synthetic introduction", "", "Section 4.1 - Results", ""]
        self.assertEqual(pdf.extract_pages(fixture(*pages)), pages)
        with self.assertRaisesRegex(ValueError, "正文"):
            pdf.extract_pages(fixture("", ""))

    def test_reject_invalid_input_and_truncation(self):
        with self.assertRaisesRegex(ValueError, "解析"):
            pdf.extract_pages(b"%PDF-invalid")
        with self.assertRaisesRegex(ValueError, "解析"):
            pdf.extract_pages(b"<html>")
        sample = fixture("This is a very small test")
        with patch.object(pdf, "MAX_PDF_BYTES", 8), self.assertRaisesRegex(ValueError, "超过"):
            pdf.extract_pages(sample)
        with patch.object(pdf, "_MAX_TEXT_BYTES", 8), self.assertRaisesRegex(ValueError, "超过"):
            pdf.extract_pages(sample)
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("private", 20)):
            with self.assertRaisesRegex(ValueError, "超时"):
                pdf.extract_pages(sample)

    def test_missing_dependencies(self):
        with patch.object(shutil, "which", return_value=None), self.assertRaisesRegex(ValueError, "poppler-utils"):
            pdf.extract_pages(fixture("example"))


class LimitTests(unittest.TestCase):
    def test_shim_limits_without_prlimit(self):
        with patch.object(pdf.shutil, "which", return_value=None):
            cmd = pdf._limited("/bin/echo")
            probe_cmd = pdf._limited(sys.executable)
        self.assertEqual(cmd[:3], [sys.executable, "-I", "-c"])
        result = subprocess.run(cmd + ["ok"], capture_output=True, text=True, timeout=10)
        self.assertEqual((result.returncode, result.stdout), (0, "ok\n"))
        code = "import resource; print(resource.getrlimit(resource.RLIMIT_FSIZE)[0])"
        probe = subprocess.run(probe_cmd + ["-c", code], capture_output=True, text=True, timeout=10)
        self.assertEqual(int(probe.stdout), pdf._MAX_TEXT_BYTES + 1)

    def test_prlimit_preferred_when_present(self):
        with patch.object(pdf.shutil, "which", return_value="/usr/bin/prlimit"):
            self.assertEqual(pdf._limited("/x/pdftotext")[0], "/usr/bin/prlimit")
