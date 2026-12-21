"""Read common BibTeX and BibLaTeX exports as plain bibliographic metadata."""
import re
from unicodedata import normalize

from arxiv_import import parse_arxiv


_HEADER = re.compile(r"%[^\r\n]*|@([a-zA-Z][\w-]*)\s*([{(])")
_NEXT = re.compile(r"[ \t]*@[a-zA-Z][\w-]*\s*[{(]")
_SPACE = re.compile(r"\s+|%[^\r\n]*")
_NAME = re.compile(r'[^@,(){}"=#%\s]+')
_DELIMITER = re.compile(r'\\[\s\S]|[{}"()\r\n]')
_FIELDS = set("""
    title author year date journal journaltitle booktitle eventtitle abstract url doi
    arxiv arxivid arxiv_id eprint eprinttype archiveprefix keywords keyword howpublished
""".split())
_ACCENTS = dict(zip("'`^~\"=.cvuH", "\u0301\u0300\u0302\u0303\u0308\u0304\u0307\u0327\u030c\u0306\u030b"))
_TEX = re.compile(r"""\\(?:([`'^~"=.]|[cvuH](?![A-Za-z]))\s*(?:\{([A-Za-z])\}|([A-Za-z]))"""
                  r"""|([A-Za-z]+)|([{}%&#$_ ]))|[{}]""")
_FORMAT = {"textit", "textbf", "emph", "textsc", "texttt", "textrm", "mathrm", "url"}


def _plain(value):
    # Decode common accents, escapes and case-protecting braces. Never run TeX.
    def replace(match):
        accent, grouped, letter, word, symbol = match.groups()
        if accent in _ACCENTS:
            return normalize("NFC", (grouped or letter) + _ACCENTS[accent])
        if word:
            return "" if word in _FORMAT else match.group()
        return symbol or ""

    return " ".join(_TEX.sub(replace, value).split())


def _parts(text, separator):
    """Split only at the top level, e.g. keep {Research and Design, Inc.} intact."""
    depth = start = 0
    for match in re.finditer(r"\\.|[{}]|" + separator, text, re.I):
        token = match.group()
        if token == "{":
            depth += 1
        elif token == "}":
            depth -= 1
        elif not depth and not token.startswith("\\"):
            yield text[start:match.start()].strip()
            start = match.end()
    yield text[start:].strip()


def _authors(value):
    for name in _parts(value, r"(?<=\s)and(?=\s)"):
        parts = list(_parts(name, ","))
        if len(parts) in (2, 3):
            name = " ".join([parts[-1], *parts[:-1]])
        if author := _plain(name):
            yield author


def _metadata(fields):
    def get(*keys):
        return next((_plain(fields[key]) for key in keys if fields.get(key)), "")

    venue = get("journaltitle", "journal", "booktitle", "eventtitle")
    url = get("url", "howpublished")
    arxiv = get("arxiv", "arxivid", "arxiv_id")
    if not arxiv and get("eprinttype", "archiveprefix").lower() in ("", "arxiv"):
        arxiv = get("eprint")
    if not arxiv and (found := re.search(r"\barxiv:\s*(\S+)", venue, re.I)):
        arxiv = found[1]
    if arxiv or url.lower().startswith("arxiv.org/"):
        arxiv = arxiv or url
        try:
            parse_arxiv(arxiv)
        except ValueError:
            arxiv = ""
    keywords = fields.get("keywords") or fields.get("keyword", "")
    tags = [tag for part in _parts(keywords, "[,;，；]") if (tag := _plain(part))]
    row = dict(title=get("title"), authors=", ".join(_authors(fields.get("author", ""))),
               date=get("date", "year"), venue=venue, abstract=get("abstract"),
               url=url if url.lower().startswith(("https://", "http://")) else "",
               doi=get("doi"), arxiv=arxiv, tags=list(dict.fromkeys(tags)))
    return {name: value for name, value in row.items() if value}


class _Reader:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.strings = {}
        # Bound cumulative amplification, even across chained @string definitions.
        self.budget = 4 * len(text) + 65536

    def peek(self):
        while match := _SPACE.match(self.text, self.pos):
            self.pos = match.end()
        if self.pos >= len(self.text):
            raise ValueError
        return self.text[self.pos]

    def name(self):
        match = _NAME.match(self.text, self.pos)
        if not match:
            raise ValueError
        self.pos = match.end()
        return match.group()

    def group(self, recover=False):
        closing = {"{": "}", '"': '"', "(": ")"}[self.text[self.pos]]
        self.pos += 1
        start = self.pos
        depth = parens = 0
        for match in _DELIMITER.finditer(self.text, start):
            char = match.group()
            self.pos = match.end()
            if not depth and not parens and char == closing:
                return self.text[start:match.start()]
            elif char == "{":
                depth += 1
            elif char == "}":
                if not depth:
                    raise ValueError
                depth -= 1
            elif closing == ")" and not depth and char in "()":
                parens += 1 if char == "(" else -1
            elif recover and not depth and char in "\r\n":
                # Recover a subsequent entry after an unterminated title or abstract.
                if _NEXT.match(self.text, self.pos):
                    raise ValueError
        self.pos = len(self.text)
        raise ValueError

    def value(self, keep):
        parts = []
        length = 0
        while True:
            if self.peek() in '{"':
                part = self.group(recover=keep)
            else:
                part = self.name()
                key = part.lower()
                if keep and key in self.strings:
                    part = self.strings[key]
                    self.budget -= len(part)
                    if self.budget < 0:
                        raise ValueError
            if keep:
                length += len(part)
                if length > 65536:
                    raise ValueError
                parts.append(part)
            if self.peek() != "#":
                return "".join(parts)
            self.pos += 1

    def fields(self, kind, opening):
        close = "}" if opening == "{" else ")"
        if kind != "string":
            if self.peek() != ",":
                self.name()  # citation key
            if self.peek() != ",":
                raise ValueError
            self.pos += 1
        fields = {}
        while self.peek() != close:
            key = self.name().lower()
            if self.peek() != "=":
                raise ValueError
            self.pos += 1
            keep = kind == "string" or key in _FIELDS
            value = self.value(keep)
            if keep:
                fields[key] = value
            token = self.peek()
            if token == ",":
                self.pos += 1
            elif token != close:
                raise ValueError
        self.pos += 1
        return fields


def parse_bibtex(text: str):
    """Yield one dict per entry, skipping directives, comments and private fields."""
    reader = _Reader(text)
    while match := _HEADER.search(text, reader.pos):
        reader.pos = match.end()
        if not match[1]:
            continue  # line comment
        kind = match[1].lower()
        try:
            if kind in ("comment", "preamble"):
                reader.pos -= 1
                reader.group()
            elif kind == "string":
                reader.strings.update(reader.fields(kind, match[2]))
            else:
                yield _metadata(reader.fields(kind, match[2]))
        except ValueError:
            if kind not in ("comment", "preamble", "string"):
                yield {"error": "malformed"}
