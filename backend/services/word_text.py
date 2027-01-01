"""The text of a Word file, with its formulas in one line: (1)/(2), x^(2), √(x+1), ∑_(i=1)^(n).
A row of a table is one line too, "Tests | 40", and a heading has an empty line above it.

Read as plain tokens: building a document tree takes seconds for a tiny file with a million empty paragraphs."""
import html
import re

from backend.services.word_lists import Lists

TOKEN = re.compile(r"<(?:w|m):t(?: [^<>]*)?>(?P<text>[^<]*)</(?:w|m):t>"
                   r"|<(?P<end>/?)(?P<tag>w:(?:br|cr|tab|noBreakHyphen|p|tc|tr|pStyle|ilvl|numId)|m:(?:nary|rad|num|den|sub|sup|deg|e|d|mr|chr|begChr|endChr)|mc:Fallback)(?P<more>(?: [^<>]*)?/?)>")
HEADING = re.compile(r'w:val="(?:Heading ?\d|Title|[1-6])"', re.IGNORECASE)  # Word in Hebrew calls the headings 1, 2 and 3
VALUE = re.compile(r'w:val="(\d{1,9})"')
SIGN = re.compile(r'm:val="([^"]{0,8})"')
OPEN = {"m:nary": "∫", "m:rad": "√", "m:num": "(", "m:den": "(", "m:sub": "_(", "m:sup": "^(", "m:deg": "[", "m:d": "("}
CLOSE = {"m:num": ")/", "m:den": ")", "m:sub": ")", "m:sup": ")", "m:deg": "]", "m:mr": "; "}


def read(xml: str, most: int, numbering: str = "") -> str:
    """The reading stops after about this many characters. numbering: the rules of the lists, word/numbering.xml."""
    lists, level, counted = Lists(numbering), 0, False
    parts, used = [], 0
    copies = rows = 0  # inside the second copy of a text box, which is there for an older Word, and inside the rows of a matrix
    cells = []  # where the open cells of a table begin
    ends = []  # what closes the brackets, the roots and the cells that are open now
    for token in TOKEN.finditer(xml):
        tag, closing, empty = token["tag"], bool(token["end"]), (token["more"] or "").endswith("/")
        if tag == "mc:Fallback":
            copies = max(0, copies + (-1 if closing else 1))
        if copies:
            continue
        if tag is None:
            part = html.unescape(token["text"])
        elif tag in ("w:tc", "w:tr"):
            if closing:
                _end_of_cell(parts, cells) if tag == "w:tc" else _end_of_row(parts)
            elif tag == "w:tc" and not empty:
                cells.append(len(parts))
            continue
        elif tag == "w:pStyle":
            if HEADING.search(token["more"]) and parts and not cells:
                parts.append("\n")
            continue
        elif tag in ("w:ilvl", "w:numId"):
            value = VALUE.search(token["more"])
            if value and tag == "w:ilvl":
                level = int(value[1])
            if not value or tag == "w:ilvl" or counted:  # a second number is how the paragraph was before a tracked change
                continue
            part, counted = lists.label(value[1], level), True
        elif tag[0] == "w":
            if (tag == "w:p") != closing:  # the end of a paragraph, or a break
                continue
            part = {"w:tab": "\t", "w:noBreakHyphen": "-"}.get(tag, "\n")
            if tag == "w:tab" and "w:pos" in token["more"]:  # a mark on the ruler, and not a tab in the text
                continue
            if tag == "w:p":
                level, counted = 0, False
        elif tag in ("m:chr", "m:begChr", "m:endChr"):
            sign = SIGN.search(token["more"])
            _put_sign(tag, html.unescape(sign[1]) if sign else "", parts, ends)
            continue
        elif tag in ("m:e", "m:d"):
            if empty:
                continue
            if closing:
                part = ends.pop() if ends else ""
            else:
                root = tag == "m:e" and "".join(parts[-3:]).endswith(("√", "√[]")) or tag == "m:e" and parts and parts[-1] == "]"
                ends.append(")" if root or tag == "m:d" else " " if rows else "")
                part = "(" if root else OPEN.get(tag, "")
        else:
            if tag == "m:mr" and not empty:
                rows = max(0, rows + (-1 if closing else 1))
            part = "" if empty else (CLOSE if closing else OPEN).get(tag, "")
        parts.append(part)
        used += len(part)
        if used > most:
            break
    return re.sub(r"\n{3,}", "\n\n", "".join(parts).replace("√[]", "√"))


def _end_of_cell(parts: list[str], cells: list[int]):
    start = cells.pop() if cells else len(parts)
    while len(parts) > start and parts[-1] == "\n":
        parts.pop()
    parts.append(" | ")


def _end_of_row(parts: list[str]):
    if parts and parts[-1] == " | ":
        parts[-1] = "\n"


def _put_sign(tag: str, sign: str, parts: list[str], ends: list[str]):
    """The sign of a sum, which is an integral when nothing is written, and other brackets than round ones."""
    last = parts[-1] if parts else ""
    if tag == "m:chr" and last == "∫":
        parts[-1] = sign or "∫"
    elif tag == "m:begChr" and last == "(":
        parts[-1] = sign
    elif tag == "m:endChr" and ends:
        ends[-1] = sign
