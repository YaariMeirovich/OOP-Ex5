"""The text of a Word file, with its formulas in one line: (1)/(2), x^(2), √(x+1), ∑_(i=1)^(n).
A row of a table is one line too, "Tests | 40", and a heading has an empty line above it.

Read as plain tokens: building a document tree takes seconds for a tiny file with a million empty paragraphs."""
import html
import re

from backend.services.word_lists import Lists

TOKEN = re.compile(
    r"<(?:w|m):t(?: [^<>]*)?>(?P<text>[^<]*)</(?:w|m):t>"
    r"|<(?P<end>/?)(?P<tag>w:(?:br|cr|tab|noBreakHyphen|p|tc|tr|pStyle|ilvl|numId)|m:(?:nary|rad|num|den|sub|sup|deg|e|d|mr|chr|begChr|endChr)|mc:Fallback)(?P<more>(?: [^<>]*)?/?)>"  # noqa: E501
)
HEADING = re.compile(r'w:val="(?:Heading ?\d|Title|[1-6])"', re.IGNORECASE)  # Word in Hebrew calls the headings 1, 2 and 3
VALUE = re.compile(r'w:val="(\d{1,9})"')
SIGN = re.compile(r'm:val="([^"]{0,8})"')
OPEN = {"m:nary": "∫", "m:rad": "√", "m:num": "(", "m:den": "(", "m:sub": "_(", "m:sup": "^(", "m:deg": "["}
CLOSE = {"m:num": ")/", "m:den": ")", "m:sub": ")", "m:sup": ")", "m:deg": "]", "m:mr": "; "}


def read(xml: str, most: int, numbering: str = "") -> str:
    """The reading stops after about this many characters. numbering: the rules of the lists, word/numbering.xml."""
    return WordReader(numbering).read(xml, most)


class WordReader:
    """Walks over the marks of one file. Each mark has a method in MARKS, which returns the text to write, or None for nothing."""

    def __init__(self, numbering: str = ""):
        self.lists = Lists(numbering)
        self.level, self.counted = 0, False  # the place of this paragraph in its list, and if its number was already written
        self.parts: list[str] = []
        self.copies = 0             # inside the second copy of a text box, which is there for an older Word
        self.rows = 0               # inside the rows of a matrix
        self.cells: list[int] = []  # where the open cells of a table begin
        self.ends: list[str] = []   # what closes the brackets, the roots and the cells that are open now

    def read(self, xml: str, most: int) -> str:
        used = 0
        for token in TOKEN.finditer(xml):
            part = self._text_of(token)
            if part is None:
                continue
            self.parts.append(part)
            used += len(part)
            if used > most:
                break
        return re.sub(r"\n{3,}", "\n\n", "".join(self.parts).replace("√[]", "√"))

    def _text_of(self, token: re.Match) -> str | None:
        tag, closing, more = token["tag"], bool(token["end"]), token["more"] or ""
        if tag == "mc:Fallback":
            self.copies = max(0, self.copies + (-1 if closing else 1))
        if self.copies or tag == "mc:Fallback":
            return None
        if tag is None:
            return html.unescape(token["text"])
        return self.MARKS.get(tag, WordReader._formula)(self, tag, closing, more)

    # ---- The text, its tables and its lists ----

    def _paragraph(self, tag: str, closing: bool, more: str) -> str | None:
        if not closing:
            return None
        self.level, self.counted = 0, False
        return "\n"

    def _break(self, tag: str, closing: bool, more: str) -> str | None:
        return None if closing else "\n"

    def _hyphen(self, tag: str, closing: bool, more: str) -> str | None:
        return None if closing else "-"

    def _tab(self, tag: str, closing: bool, more: str) -> str | None:
        return None if closing or "w:pos" in more else "\t"  # w:pos: a mark on the ruler, and not a tab in the text

    def _style(self, tag: str, closing: bool, more: str) -> None:
        if HEADING.search(more) and self.parts and not self.cells:
            self.parts.append("\n")

    def _level(self, tag: str, closing: bool, more: str) -> None:
        if value := VALUE.search(more):
            self.level = int(value[1])

    def _number(self, tag: str, closing: bool, more: str) -> str | None:
        value = VALUE.search(more)
        if not value or self.counted:  # a second number is how the paragraph was before a tracked change
            return None
        self.counted = True
        return self.lists.label(value[1], self.level)

    def _cell(self, tag: str, closing: bool, more: str) -> None:
        if not closing:
            if not more.endswith("/"):
                self.cells.append(len(self.parts))
            return
        start = self.cells.pop() if self.cells else len(self.parts)
        while len(self.parts) > start and self.parts[-1] == "\n":
            self.parts.pop()
        self.parts.append(" | ")

    def _row(self, tag: str, closing: bool, more: str) -> None:
        if closing and self.parts and self.parts[-1] == " | ":
            self.parts[-1] = "\n"

    # ---- Formulas ----

    def _formula(self, tag: str, closing: bool, more: str) -> str:
        return "" if more.endswith("/") else (CLOSE if closing else OPEN).get(tag, "")

    def _matrix_row(self, tag: str, closing: bool, more: str) -> str:
        if not more.endswith("/"):
            self.rows = max(0, self.rows + (-1 if closing else 1))
        return self._formula(tag, closing, more)

    def _sign(self, tag: str, closing: bool, more: str) -> None:
        """The sign of a sum, which is an integral when nothing is written, and other brackets than round ones."""
        found = SIGN.search(more)
        sign, last = html.unescape(found[1]) if found else "", self.parts[-1] if self.parts else ""
        if tag == "m:chr" and last == "∫":
            self.parts[-1] = sign or "∫"
        elif tag == "m:begChr" and last == "(":
            self.parts[-1] = sign
        elif tag == "m:endChr" and self.ends:
            self.ends[-1] = sign

    def _brackets(self, tag: str, closing: bool, more: str) -> str | None:
        if more.endswith("/"):
            return None
        if closing:
            return self.ends.pop() if self.ends else ""
        self.ends.append(")")
        return "("

    def _content(self, tag: str, closing: bool, more: str) -> str | None:
        """What a root, a sum or a cell of a matrix holds. Only a root needs brackets around it."""
        if more.endswith("/"):
            return None
        if closing:
            return self.ends.pop() if self.ends else ""
        root = "".join(self.parts[-3:]).endswith(("√", "√[]")) or self.parts[-1:] == ["]"]
        self.ends.append(")" if root else " " if self.rows else "")
        return "(" if root else ""

    MARKS = {
        "w:p": _paragraph,
        "w:br": _break,
        "w:cr": _break,
        "w:tab": _tab,
        "w:noBreakHyphen": _hyphen,
        "w:pStyle": _style,
        "w:ilvl": _level,
        "w:numId": _number,
        "w:tc": _cell,
        "w:tr": _row,
        "m:mr": _matrix_row,
        "m:chr": _sign,
        "m:begChr": _sign,
        "m:endChr": _sign,
        "m:d": _brackets,
        "m:e": _content,
    }
