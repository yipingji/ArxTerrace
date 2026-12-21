"""Fictional RIS, Zotero and generic CSV exports."""
import unittest

from citation_rows import parse_csv, parse_ris


class RISImportTests(unittest.TestCase):
    def test_repeated_and_wrapped_fields(self):
        text = """TY  - JOUR
TI  - Mirror: understanding
      imaginary gardens
AU  - Qiu, Ana
AU  - Lin, Mo
PY  - 2024
Y1  - 2024/10/04
JA  - J. Imag.
JF  - Journal of Imaginary Gardens
AB  - One.
      Two.
N1  - personal note
      KW  - part of a note
L1  - file:///private/draft.pdf
KW  - Fruit, citrus
KW  - Geometry
KW  - Geometry
UR  - file:///private/final.pdf
UR  - https://example.org/gardens
DO  - 10.1234/mirror
ER  -
"""
        self.assertEqual(list(parse_ris("\ufeff" + text.replace("\n", "\r\n"))), [{
            "title": "Mirror: understanding imaginary gardens",
            "authors": "Qiu, Ana; Lin, Mo", "date": "2024/10/04",
            "venue": "Journal of Imaginary Gardens", "abstract": "One. Two.",
            "url": "https://example.org/gardens", "doi": "10.1234/mirror",
            "tags": ["Fruit, citrus", "Geometry"],
        }])

    def test_missing_end_markers_and_alternate_fields(self):
        text = ("TY - CONF\rT1 - Clouds\rA1 - Rain\rT2 - Weather\rAN - arXiv:2401.12345v2\r"
                "TY - JOUR\rN2 - Missing title\rER -\rER -\r"
                "TY - JOUR\rTI - Sun\rAN - 623412\rPY - 2023")
        self.assertEqual(list(parse_ris(text)), [
            dict(title="Clouds", authors="Rain", venue="Weather", arxiv="arXiv:2401.12345v2"),
            dict(abstract="Missing title"), dict(title="Sun", date="2023")])

    def test_no_record_without_metadata(self):
        self.assertEqual(list(parse_ris("not RIS\nER  -\n")), [])


class CSVImportTests(unittest.TestCase):
    def test_zotero_export(self):
        text = ('\ufeff"Key","Item Type","Title","Publication Year","Date","Author","Publication Title",'
                '"Manual Tags","Automatic Tags","Notes","File Attachments","Abstract Note","Url","DOI"\r\n'
                'K1,journalArticle,"A, ""Garden""",2022,2022-03-01,"Doe, Sam; Lee, Jean",Trees,'
                '"Plant, citrus; Trees",Trees; Flowers,private,/draft.pdf,"Trees\r\nand leaves",'
                'https://example.org/trees,10.1234/trees\r\n')
        self.assertEqual(list(parse_csv(text)), [{
            "title": 'A, "Garden"', "authors": "Doe, Sam; Lee, Jean", "date": "2022-03-01",
            "venue": "Trees", "abstract": "Trees\r\nand leaves",
            "tags": ["Plant, citrus", "Trees", "Flowers"],
            "url": "https://example.org/trees", "doi": "10.1234/trees",
        }])

    def test_delimiters_and_chinese_columns(self):
        for prefix, sep in [("", "\t"), ("", ";"), ("sep=;\n", ";")]:
            text = prefix + sep.join(["论文标题", "作者", "发表年份", "arXiv 编号", "关键词"]) + "\n"
            text += sep.join([" 视频数据 ", "李", "2022", "2201.12345", "视频，压缩；学习"])
            with self.subTest(sep=sep):
                self.assertEqual(list(parse_csv(text)), [dict(
                    title="视频数据", authors="李", date="2022", arxiv="2201.12345",
                    tags=["视频", "压缩", "学习"])])

    def test_malformed_rows_and_missing_titles(self):
        text = ('\nTitle,Author,Notes\nA,T,P\nBad,CSV,fields,here\n"B"broken,Q,R\n'
                ',X,missing\n\nFinal,,\n')
        self.assertEqual(list(parse_csv(text)), [
            {"title": "A", "authors": "T"}, {"error": "malformed"}, {"error": "malformed"},
            {"authors": "X"}, {"title": "Final"}])

    def test_private_fields_and_attachment_records_ignored(self):
        text = ('Title,Item Type,URL,notes,File Attachments\n'
                'One,book,file:///tmp/private,secret,/a.pdf\n'
                'secret,note,,,\nsecret,attachment,,,\n')
        self.assertEqual(list(parse_csv(text)), [
            {"title": "One"}, {"error": "malformed"}, {"error": "malformed"}])

    def test_require_title_column(self):
        for text in ("", "Unnamed,Author", "Publication Title,Notes\nA,B", '"unclosed'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "^header$"):
                list(parse_csv(text))


if __name__ == "__main__":
    unittest.main()
