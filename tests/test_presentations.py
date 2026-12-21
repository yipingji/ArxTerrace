"""Presentation types remain separate from user stars, research tags and ranking."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import app
import arxterrace
import mcp_server
from arxiv_import import _metadata
from paper_presentations import presentations, venue_types


def fields(venue):
    f = [""] * 13
    f[1] = "Temporal Graphs: A Spotlight on Oral Health"
    f[4] = venue
    f[11] = "https://example.org/paper"
    return f


class PresentationTest(unittest.TestCase):
    def test_explicit_venue_and_tag_only(self):
        for v in ["NeurIPS 2026（口头报告）", "EMNLP'26 oRAL", "Accept (Oral)", "ＩＣＬＲ（ＯＲＡＬ）"]:
            self.assertEqual(venue_types(v), {"Oral"})
        for v in ["ICML 2026 spotlight", "Spotlight Poster", "NeurIPS（聚光灯报告）"]:
            self.assertEqual(venue_types(v), {"Spotlight"})
        for v in ["", "Poster", "CVPR Highlight", "Temporal Analysis", "coral", "spotlights",
                  "NeurIPS Oral?", "不确定（Oral 待核实）", "non-oral", "Spotlight candidate"]:
            self.assertFalse(venue_types(v), v)
        paper = dict(f=fields("Poster"), note="Oral", abstract="Spotlight", star=True,
                     tags=["Temporal", "oral health", "spotlight analysis"])
        self.assertEqual(presentations(paper), [])
        paper["tags"].extend(["oral", "Oral", "Spotlight"])
        self.assertEqual(presentations(paper), ["Oral", "Spotlight"])

    def test_arxiv_only_reads_explicit_author_comment(self):
        template = """<html><head>
        <meta name="citation_title" content="Temporal Graphs">
        <meta name="citation_arxiv_id" content="2401.00001">
        <meta name="citation_date" content="2024/01/01">
        <meta name="citation_author" content="Demo, Test">
        <meta name="citation_abstract" content="ICLR 2024 Oral">
        </head><body>NeurIPS 2024 Spotlight
        <td class="tablecell comments mathjax">{}</td></body></html>"""
        def venue(comment):
            return _metadata("2401.00001", template.format(comment).encode()).get("venue")
        self.assertEqual(venue("EMNLP 2026 Oral"), "EMNLP 2026 Oral")
        self.assertEqual(venue("Accepted to ICLR 2026 as an <b>Oral</b> presentation. More details"),
                         "Accepted to ICLR 2026 as an Oral presentation")
        self.assertEqual(venue("NeurIPS 2026 (Spotlight)"), "NeurIPS 2026 (Spotlight)")
        # Other accepted venues are recorded as a short label without a presentation badge.
        self.assertEqual(venue("Accepted to ICML 2024"), "ICML 2024")
        self.assertEqual(venue("A new dataset on oral health at ACL 2025"), "ACL 2025")
        for comment in ["", "ICLR 2024 Oral?", "Submitted for Oral at ACL 2025", "12 pages, 4 figures"]:
            self.assertIsNone(venue(comment))

    def test_backfill_manual_override_and_agent_search(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with patch.multiple(app, DATA=path, events=path / "events", book=path / "sample.xlsx", OFFLINE=True):
                f = fields("preprint")
                key = app.save(dict(new=[f[1], f[11]], changes=dict(f=f, star=True, note="Oral")))
                def read():
                    return app.api()["items"][0]
                p = read()
                self.assertFalse(arxterrace.matches(p, ["oral"], []))
                original = p["modified"]
                source = dict(oralVenue="Example Workshop", oral="https://example.org/schedule",
                              spotlightVenue="Example 2026", spotlight="https://example.org/spotlights")
                app.save(dict(id=key, rev=p["rev"], backfill=True, changes=dict(sources=source)))
                p = read()
                self.assertEqual(p["sources"], source)
                self.assertEqual(p["presentations"], ["Oral", "Spotlight"])
                self.assertEqual(p["modified"], original)
                self.assertEqual(mcp_server.search([p], "oral")["papers"][0]["presentations"], p["presentations"])
                for mode, expected in [("none", []), ("oral", ["Oral"]), ("spotlight", ["Spotlight"]),
                                       ("both", ["Oral", "Spotlight"]), ("auto", ["Oral", "Spotlight"])]:
                    app.save(dict(id=key, rev=p["rev"], changes=dict(presentation=mode)))
                    p = read()
                    self.assertEqual(p["presentations"], expected)
                    self.assertEqual(p["f"], f)
                    self.assertEqual(p["note"], "Oral")
                    self.assertTrue(p["star"])
                    self.assertEqual(arxterrace.matches(p, ["口头报告"], []), "Oral" in expected)

    def test_invalid_metadata_rejected(self):
        for changes in [dict(presentation="guess"), dict(presentation=[]),
                        dict(sources={"oralVenue": "ICLR"}),
                        dict(sources={"spotlight": "javascript:alert()", "spotlightVenue": "ICML"})]:
            with self.assertRaises(ValueError):
                app.validate(changes, fields("Poster"))
