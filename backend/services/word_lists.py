"""The numbers that Word writes by itself before the items of a list: 1. 2. 3., (a), 1.1 or א. ב. ג.

They are not in the text of the file, only the rules for them (word/numbering.xml). Without them the AI gets the answers of a
homework without the numbers of the questions."""
import html
import re

RULE = re.compile(
    r'<(?P<end>/?)w:(?P<tag>abstractNum|lvl|start|numFmt|lvlText|num|abstractNumId|lvlOverride|startOverride)(?=[ '
    r'/>])(?P<more>[^<>]*)>'
)
VALUE = re.compile(r'w:(?:val|abstractNumId|ilvl|numId)="([^"]{0,60})"')
ROMAN = (
    (1000, "m"),
    (900, "cm"),
    (500, "d"),
    (400, "cd"),
    (100, "c"),
    (90, "xc"),
    (50, "l"),
    (40, "xl"),
    (10, "x"),
    (9, "ix"),
    (5, "v"),
    (4, "iv"),
    (1, "i"),
)
GEMATRIA = (
    (400, "ת"),
    (300, "ש"),
    (200, "ר"),
    (100, "ק"),
    (90, "צ"),
    (80, "פ"),
    (70, "ע"),
    (60, "ס"),
    (50, "נ"),
    (40, "מ"),
    (30, "ל"),
    (20, "כ"),
    (16, "טז"),
    (15, "טו"),
    (10, "י"),
    (9, "ט"),
    (8, "ח"),
    (7, "ז"),
    (6, "ו"),
    (5, "ה"),
    (4, "ד"),
    (3, "ג"),
    (2, "ב"),
    (1, "א"),
)
LEVELS, LARGEST = 9, 3000


def _sum_of(number: int, signs) -> str:
    text = ""
    for worth, sign in signs:
        while number >= worth:
            text += sign
            number -= worth
    return text


def written(number: int, kind: str) -> str:
    if not 0 < number <= LARGEST:
        return str(number)
    if kind in ("lowerLetter", "upperLetter"):  # after z comes aa
        text = chr(97 + (number - 1) % 26) * ((number - 1) // 26 + 1)
    elif kind in ("lowerRoman", "upperRoman"):
        text = _sum_of(number, ROMAN)
    elif kind in ("hebrew1", "hebrew2"):
        return _sum_of(number, GEMATRIA)
    else:
        return str(number)
    return text.upper() if kind.startswith("upper") else text


class Lists:
    """Counts the items of all the lists of one file, in the order of reading."""

    def __init__(self, rules: str = ""):
        self.levels: dict[tuple[str, int], dict] = {}     # (kind of list, level): its first number, its signs and its pattern
        self.kinds: dict[str, str] = {}                   # list: kind of list. Two lists of one kind go on counting together
        self.again: dict[tuple[str, int], int] = {}       # (list, level): this list starts from its own number
        self.counts: dict[str, list[int | None]] = {}     # kind of list: the last number of every level
        kind = number = ""
        level = 0
        for rule in RULE.finditer(rules):
            value = VALUE.search(rule["more"])
            tag, value = rule["tag"], html.unescape(value[1]) if value else ""
            if rule["end"]:
                continue
            if tag == "abstractNum":
                kind, number = value, ""
            elif tag == "num":
                number = value
            elif tag in ("lvl", "lvlOverride"):
                level = int(value) if value.isdigit() else 0
            elif tag == "abstractNumId" and number:
                self.kinds[number] = value
            elif tag == "startOverride" and value.isdigit():
                self.again[number, level] = int(value)
            elif not number and tag in ("start", "numFmt", "lvlText"):
                self.levels.setdefault((kind, level), {})[tag] = value

    def label(self, number: str, level: int) -> str:
        """What stands before the next item of this list, with a space after it."""
        kind = self.kinds.get(number)
        if kind is None or not 0 <= level < LEVELS:
            return ""
        counts = self.counts.setdefault(kind, [None] * LEVELS)
        if (number, level) in self.again:
            counts[level] = self.again.pop((number, level))
        else:
            counts[level] = self._first(kind, level) if counts[level] is None else counts[level] + 1
        counts[level + 1:] = [None] * (LEVELS - level - 1)
        rule = self.levels.get((kind, level), {})
        if rule.get("numFmt", "decimal") == "bullet":
            return "- "
        if rule.get("numFmt") == "none":
            return ""

        def sign(place: re.Match) -> str:
            at = int(place[1]) - 1
            count = counts[at] if counts[at] is not None else self._first(kind, at)
            return written(count, self.levels.get((kind, at), {}).get("numFmt", "decimal"))
        text = re.sub(r"%([1-9])", sign, rule.get("lvlText", "")).strip()
        return f"{text} " if text else ""

    def _first(self, kind: str, level: int) -> int:
        start = self.levels.get((kind, level), {}).get("start", "1")
        return int(start) if start.isdigit() else 1
