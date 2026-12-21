"""Offline importer tests. All network connections and delays are mocked."""
import unittest
from unittest.mock import patch

import arxiv_import as arxiv


# Synthetic fixture mirroring the public abstract page's citation meta tags.
PAGE = """<!doctype html>
<html><head>
<meta name="citation_title" content="Selective &amp; Adaptive
  Compression">
<meta property="og:url" content="https://arxiv.org/abs/2403.01234v4">
<meta name="citation_author" content="Qian, Ming">
<meta content='Müller, Léa' name="citation_author" />
<meta name="citation_author" content="Example Consortium">
<meta name="citation_date" content="2024/03/02">
<meta name="citation_online_date" content="2025/06/04">
<meta name="citation_arxiv_id" content="2403.01234">
<meta name="citation_abstract" content="一句摘要。  Size &lt; 10
  and λ = 0.5.">
</head><body>
<script>doNotRun()</script>
<meta name="citation_author" content="Wrong Name">
</body></html>""".encode()


class IdentifierTests(unittest.TestCase):
    def test_normalize(self):
        for value in (
            "2403.01234", "arXiv:2403.01234v1", " ARXIV: 2403.01234v17 ",
            "https://arxiv.org/abs/2403.01234?x=1#page=3",
            "http://www.arxiv.org/pdf/2403.01234v2.pdf",
            "https://arxiv.org/html/2403.01234v2#section",
            "arxiv.org/pdf/2403.01234", "https://export.arxiv.org/abs/2403.01234v42/",
        ):
            with self.subTest(value=value):
                self.assertEqual(arxiv.parse_arxiv(value), "2403.01234")

    def test_legacy_and_id_transitions(self):
        for value, identifier in (
            ("hep-th/9711200v3", "hep-th/9711200"),
            ("arXiv:math.GT/0211159", "math/0211159"),
            ("https://arxiv.org/pdf/cs/0703001v2.pdf", "cs/0703001"),
            ("0704.0001v1", "0704.0001"),
            ("1412.9999", "1412.9999"),
            ("1501.00001", "1501.00001"),
        ):
            self.assertEqual(arxiv.parse_arxiv(value), identifier)

    def test_reject_non_article_urls_and_malformed_numbers(self):
        for value in (
            None, {}, "", "123", "2400.01234", "2413.01234", "2401.00000", "2401.0001",
            "0703.0001", "1412.00001", "math/0704001", "abc/0401001", "2403.01234v0",
            "2403.01234\nextra", "arXiv:2403.01234v2v2", "2403.01234 2403.01235",
            "file:///abs/2403.01234", "https://example.org/abs/2403.01234",
            "https://arxiv.org.example.org/abs/2403.01234",
            "https://arxiv.org@other.example/abs/2403.01234",
            "https://arxiv.org/abs/../2403.01234",
            "https://arxiv.org/abs/2403.01234%2fextra", "https://arxiv.org/list/2403.01234",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                arxiv.parse_arxiv(value)


class FetchTests(unittest.TestCase):
    def setUp(self):
        def patched(target, *args):
            mock = patch.object(arxiv, target, *args)
            self.addCleanup(mock.stop)
            return mock.start()

        self.https = patched("HTTPSConnection")
        self.clock = patched("time")
        self.clock.monotonic.return_value = 100
        patched("_last_request", float("-inf"))
        self.conn = self.https.return_value
        self.reply = self.conn.getresponse.return_value
        self.reply.status = 200
        self.reply.getheader.return_value = "text/html; charset=utf-8"
        self.reply.read.return_value = PAGE

    def test_verified_metadata_and_first_submission(self):
        value = "https://arxiv.org/abs/2403.01234v2?private=1"
        result = arxiv.fetch_arxiv(arxiv.parse_arxiv(value))
        self.assertEqual(result, {
            "title": "Selective & Adaptive Compression",
            "authors": "Ming Qian, Léa Müller, Example Consortium",
            "date": "2024-03-02",
            "abstract": "一句摘要。 Size < 10 and λ = 0.5.",
        })
        self.https.assert_called_once_with("arxiv.org", timeout=arxiv._TIMEOUT)
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/abs/2403.01234"))
        self.reply.read.assert_called_once_with(arxiv._MAX_BYTES + 1)
        self.conn.close.assert_called_once()

    def test_only_canonical_id_accepted_by_downloader(self):
        for value in ("https://arxiv.org/abs/2403.01234", "2403.01234v1", "2403.01234?x=1"):
            with self.assertRaises(ValueError):
                arxiv.fetch_arxiv(value)
        self.https.assert_not_called()

    def test_missing_wrong_or_conflicting_metadata(self):
        for body in (
            b"<html></html>", PAGE.replace(b"2403.01234", b"2403.01235", 1),
            PAGE.replace(b"2403.01234", b"2403.01235"),
            PAGE.replace(b"citation_date", b"missing"),
            PAGE.replace(b"2024/03/02", b"2024/02/31"),
            PAGE.replace(b"citation_author", b"missing"),
            PAGE.replace(b"citation_abstract", b"missing"), b"\xff",
        ):
            self.reply.read.return_value = body
            with self.assertRaises(ValueError):
                arxiv.fetch_arxiv("2403.01234")

    def test_no_redirection_or_retries(self):
        for i, status in enumerate([301, 302, 307, 404, 429, 503], 1):
            self.reply.status = status
            with self.assertRaises(ValueError):
                arxiv.fetch_arxiv("2403.01234")
            self.assertEqual(self.https.call_count, i)
        self.reply.read.assert_not_called()

    def test_reject_non_html_and_oversize_response(self):
        self.reply.getheader.return_value = "application/pdf"
        with self.assertRaises(ValueError):
            arxiv.fetch_arxiv("2403.01234")
        self.reply.read.assert_not_called()
        self.reply.getheader.return_value = "text/html"
        self.reply.read.return_value = PAGE + b" " * arxiv._MAX_BYTES
        with self.assertRaisesRegex(ValueError, "过大"):
            arxiv.fetch_arxiv("2403.01234")

    def test_timeout_and_rate_limit(self):
        self.conn.request.side_effect = TimeoutError("private connection details")
        with self.assertRaisesRegex(ValueError, "网络") as exc:
            arxiv.fetch_arxiv("2403.01234")
        self.assertNotIn("private", str(exc.exception))
        self.conn.close.assert_called_once()
        self.clock.sleep.assert_not_called()
        self.conn.request.side_effect = None
        arxiv.fetch_arxiv("2403.01234")
        self.clock.sleep.assert_called_once()
        self.assertGreaterEqual(self.clock.sleep.call_args.args[0], 3)
