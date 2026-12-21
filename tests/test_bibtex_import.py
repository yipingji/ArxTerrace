"""Offline exports with fictional values only."""
import unittest

from bibtex_import import parse_bibtex


class BibtexImportTests(unittest.TestCase):
    def test_zotero_export(self):
        rows = list(parse_bibtex(r"""
            @inproceedings{test2026,
                title = {A {KV} \textit{Cache} for {长视频} \& {VR}},
                author = {R{\"o}mer, Ren{\'e} and Lin, Mei and {Research and Design, Inc.}},
                year = 2026,
                booktitle = {Example Workshop},
                abstract = {Synthetic text
                  with a {nested {term}}, 85\% and "quotes".},
                doi = {10.1234/a\_b},
                url = {\url{https://example.org/a\_b?q=1\&t=2}},
                keywords = {video, {One, two}; 缓存，深度学习},
                file = {private.pdf:/private/example.pdf:application/pdf},
                note = {Private remark and
                  @article{private,title={private text}} },
                annote = {Do not import},
            }"""))
        self.assertEqual(rows, [dict(
            title="A KV Cache for 长视频 & VR",
            authors="René Römer, Mei Lin, Research and Design, Inc.",
            date="2026", venue="Example Workshop",
            abstract='Synthetic text with a nested term, 85% and "quotes".',
            doi="10.1234/a_b", url="https://example.org/a_b?q=1&t=2",
            tags=["video", "One, two", "缓存", "深度学习"],
        )])

    def test_biblatex_multiline_quoted_values(self):
        [row] = parse_bibtex(r"""
            @ARTICLE(abc,
              TITLE = "Review of {a {quoted} "term"} and
                  an escaped \{brace\}",
              author = "Ana Doe AND Li, Jr, Sam",
              date = {2025-04-02}, year = "2024",
              journalTitle = {Example}, eprinttype = arXiv, eprint = {2504.01234v3}
            )
        """)
        self.assertEqual(row, dict(title='Review of a quoted "term" and an escaped {brace}',
                                   authors="Ana Doe, Sam Li Jr", date="2025-04-02", venue="Example",
                                   arxiv="2504.01234v3"))

    def test_comments_macros_concatenation_and_adjacent_entries(self):
        rows = list(parse_bibtex("\ufeff" + r"""
            % @Article{commented, title={Skip}}
            @Comment{ @misc{commented, title={Skip}} }
            @Comment( Ignore (here) @misc{commented, title={Skip}} )
            @preamble{"\newcommand{\foo}{@article{hidden,title=Skip}}"}
            @STRING{foo = "Journal"}
            @string{bar = FOO # " of Ideas"}
            @article{first,
               % title={Wrong},
               journal = Bar, % inline
               title = "Book" # " " # 3
            }@misc{second, title={Second}, url={https://example.org/a%2Fb}}
        """))
        self.assertEqual(rows, [dict(venue="Journal of Ideas", title="Book 3"),
                                dict(title="Second", url="https://example.org/a%2Fb")])

    def test_eprint_and_local_attachments(self):
        rows = list(parse_bibtex("""
            @misc{a, title="A", archivePrefix=arXiv, eprint={math.GT/0211159}}
            @article{b, journal={arXiv preprint arXiv:2403.01234}}
            @online{c, title={C}, eprintType={jstor}, eprint={2501.12345}}
            @online{d, url={file:///private/attachment.pdf}, eprint={invalid}, note={private}}
        """))
        self.assertEqual(rows, [dict(title="A", arxiv="math.GT/0211159"),
                                dict(venue="arXiv preprint arXiv:2403.01234", arxiv="2403.01234"),
                                dict(title="C"), {}])

    def test_misc_url_and_bare_arxiv_link(self):
        rows = list(parse_bibtex(r"""
            @misc{a, title="One", howpublished={\url{https://example.org/~one}}}
            @misc{b, title="Two", url={arxiv.org/abs/2501.01234}}
            @misc{c, title="Three", howpublished={\url{file:///private/file.pdf}}}
        """))
        self.assertEqual(rows, [dict(title="One", url="https://example.org/~one"),
                                dict(title="Two", arxiv="arxiv.org/abs/2501.01234"),
                                dict(title="Three")])

    def test_malformed_rows_preserve_neighbors(self):
        rows = list(parse_bibtex("""
            @misc{good1,title={First}}
            @misc{bad1, title=}
            @misc{bad2, title={unfinished
            @misc{bad3, title="unfinished
            @misc{missing, year={2025}}
            @book{good2,title="Last"}
            @misc{bad4, title={Unclosed}
        """))
        bad = {"error": "malformed"}
        self.assertEqual(rows, [{"title": "First"}, bad, bad, bad, {"date": "2025"},
                                {"title": "Last"}, bad])

    def test_deep_groups_and_macro_expansion_limits(self):
        nested = "{" * 5000 + "OK" + "}" * 5000
        chain = "".join("@string{x=x#x}" for _ in range(35))
        text = '@string{x="a"}' + chain + '@misc{bad,title=x} @misc{good,title=' + nested + '}'
        self.assertEqual(list(parse_bibtex(text)), [{"error": "malformed"}, {"title": "OK"}])
