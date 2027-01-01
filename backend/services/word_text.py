"""The text of a Word file, with its formulas in one line: (1)/(2), x^(2), √(x+1), ∑_(i=1)^(n).

Read as plain tokens: building a document tree takes seconds for a tiny file with a million empty paragraphs."""
import html
import re

TOKEN = re.compile(r"<(?:w|m):t(?: [^<>]*)?>(?P<text>[^<]*)</(?:w|m):t>"
                   r"|<(?P<end>/?)(?P<tag>w:(?:br|cr|tab|p)|m:(?:nary|rad|num|den|sub|sup|deg|e|d|mr|chr|begChr|endChr)|mc:Fallback)(?P<more>(?: [^<>]*)?/?)>")
SIGN = re.compile(r'm:val="([^"]{0,8})"')
OPEN = {"m:nary": "∫", "m:rad": "√", "m:num": "(", "m:den": "(", "m:sub": "_(", "m:sup": "^(", "m:deg": "[", "m:d": "("}
CLOSE = {"m:num": ")/", "m:den": ")", "m:sub": ")", "m:sup": ")", "m:deg": "]", "m:mr": "; "}


def read(xml: str, most: int) -> str:
    """The reading stops after about this many characters."""
    parts, used = [], 0
    copies = rows = 0  # inside the second copy of a text box, which is there for an older Word, and inside the rows of a matrix
    ends = []  # what closes the brackets, the roots and the cells that are open now
    for token in TOKEN.finditer(xml):
        tag, closing, empty = token["tag"], bool(token["end"]), (token["more"] or "").endswith("/")
        if tag == "mc:Fallback":
            copies = max(0, copies + (-1 if closing else 1))
        if copies:
            continue
        if tag is None:
            part = html.unescape(token["text"])
        elif tag[0] == "w":
            if (tag == "w:p") != closing:  # the end of a paragraph, or a break
                continue
            part = "\n"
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


def _put_sign(tag: str, sign: str, parts: list[str], ends: list[str]):
    """The sign of a sum, which is an integral when nothing is written, and other brackets than round ones."""
    last = parts[-1] if parts else ""
    if tag == "m:chr" and last == "∫":
        parts[-1] = sign or "∫"
    elif tag == "m:begChr" and last == "(":
        parts[-1] = sign
    elif tag == "m:endChr" and ends:
        ends[-1] = sign
