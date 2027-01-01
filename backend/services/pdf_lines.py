"""A PDF knows where every letter stands, and not in which order a Hebrew line is read.

Programs that take text out of a PDF guess the order, and a Hebrew line with code or numbers comes out with its words or its
brackets turned around. Here the letters of a line are put in the order of the screen, and then in the order of reading.
The steps of a code are lost too when the file has places for them and no spaces (LaTeX does that). Without them Python looks
broken."""

import logging
import re

log = logging.getLogger("smartclass.uploads")
HEBREW, LATIN = re.compile(r"[\u0590-\u05ff]"), re.compile(r"[A-Za-z0-9\u00c0-\u024f\u0370-\u03ff]")
# five letters stand only at the end of a word
FINAL_FIRST, FINAL_LAST = re.compile(r"\b[םןץףך][א-ת]"), re.compile(r"[א-ת][םןץףך]\b")
WORD = re.compile(r"[\u0590-\u05ff]+")
CODE = re.compile(
    r"(?:#|//|/\*|--) ?[\u0590-\u05ff][^A-Za-z]*$|^\s*(?:(?:return|print|if|elif|for|while|def|class|const|let|var|int|String|public|private|import)\b|[A-Za-z_][\w.]*\([\"'])"  # noqa: E501
)
# the next line has a step
OPENS = re.compile(
    r"^(?:def|class|if|elif|else|for|while|try|except|finally|with|match|case|async)\b.*:\s*(?:#.*)?$|\{\s*(?://.*)?$",
    re.MULTILINE,
)
NUMBER = re.compile(r"\d+(?:[.,:/-]\d+)*")
MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
PAIRS = {"(": ")", "[": "]", "{": "}"}


def is_hebrew(seen: str) -> bool:
    """Is this line read from the right? A line of code with a Hebrew remark or a Hebrew text in it is read from the left."""
    hebrew, latin = len(HEBREW.findall(seen)), len(re.findall(r"[A-Za-z]", seen))
    return hebrew > 0 and hebrew * 2 >= latin and not CODE.search(seen)


def latin_runs(seen: str) -> list[tuple[int, int]]:
    """The parts of a Hebrew line that are read from the left: O(n), x = 3, 2.5. Together with a bracket that closes inside."""
    runs = []
    for match in re.finditer(r"[^\u0590-\u05ff]+", seen):
        letters = [match.start() + found.start() for found in LATIN.finditer(match[0])]
        if not letters:
            continue
        # numbers alone: each one has its own place in the line
        if NUMBER.search(match[0]) and not re.search(r"[^\W\d_]", match[0]):
            runs += [(match.start() + number.start(), match.start() + number.end()) for number in NUMBER.finditer(match[0])]
            continue
        start, end = letters[0], letters[-1] + 1
        part = seen[start:end]
        for left, right in PAIRS.items():
            if part.count(left) > part.count(right) and seen[end:end + 1] == right:
                end += 1
            elif part.count(right) > part.count(left) and seen[start - 1:start] == left and start > match.start():
                start -= 1
        runs.append((start, end))
    return runs


def reading_order(seen: str, mirrored: bool) -> str:
    """seen: the letters of a Hebrew line from the left side of the page to its right side.
    mirrored: the file wrote a bracket as it looks, and not as it is meant."""
    pieces, at = [], 0
    for start, end in [*latin_runs(seen), (len(seen), len(seen))]:
        between = seen[at:start][::-1]
        pieces.append(between.translate(MIRROR) if mirrored else between)
        pieces.append(seen[start:end])
        at = end
    # the brackets of pop() stand on the other side of it
    return re.sub(r"(?<=[A-Za-z0-9_]) +\(\)", "()", "".join(reversed(pieces)))


def from_left(seen: str, mirrored: bool) -> str:
    """A line that is read from the left. Only its Hebrew words are turned."""
    return re.sub(r"[\u0590-\u05ff](?:[^A-Za-z]*[\u0590-\u05ff])?", lambda words: reading_order(words[0], mirrored), seen)


def turned_brackets(text: str) -> int:
    """How many brackets close before they open."""
    wrong, open_now = 0, 0
    for letter in text:
        if letter == "(":
            open_now += 1
        elif letter == ")":
            wrong, open_now = (wrong, open_now - 1) if open_now else (wrong + 1, 0)
    return wrong + open_now


def whole_words(text: str, plain: str) -> str:
    """The lines are laid out with letters of one width, so a gap can fall inside a word. The guess knows the words.
    A wide gap is between two columns, and stays, unless it leaves a letter alone."""
    words = set(WORD.findall(plain))

    def join(match):
        first, gap, second = match.groups()
        cut = len(gap) == 1 or min(len(first), len(second)) == 1
        return first if cut and first + second in words and not (first in words and second in words) else match[0]
    return re.sub(r"(?<![\u0590-\u05ff])([\u0590-\u05ff]+)( +)(?=([\u0590-\u05ff]+))", join, text)


def with_steps(plain: str, layout) -> str:
    """Code whose lines all begin at the same place gets its steps back from the places on the page. The words stay as they
    are."""
    if len(OPENS.findall(plain)) < 2 or re.search(r"^[ \t]+\S", plain, re.MULTILINE):
        return plain
    places: dict[str, list[int]] = {}
    for line in reversed(layout().split("\n")):
        places.setdefault("".join(line.split()), []).append(len(line) - len(line.lstrip()))
    lines = [(places.get("".join(line.split())) or [None]).pop() if line.strip() else None for line in plain.split("\n")]
    # the measured ones are not exact
    steps = {place: number * 4 for number, place in enumerate(sorted({place for place in lines if place is not None}))}
    return "\n".join(" " * steps.get(place, 0) + line for place, line in zip(lines, plain.split("\n"), strict=True))


def page_text(plain: str, layout) -> str:
    """The text of one page. plain: the guess of the program. layout(): the same lines as they look from left to right, with the
    steps of the code in spaces. The guess stays when the lines look wrong."""
    try:
        if not HEBREW.search(plain):
            return with_steps(plain, layout)
        lines = layout().split("\n")
    except Exception as error:  # a strange font: the guess is better than nothing
        log.info("The lines of a PDF page could not be read: %s", type(error).__name__)
        return plain
    both = [
        [
            reading_order(re.sub(r"\s{2,}", "  ", line.strip()), mirrored)
            if is_hebrew(line)
            else from_left(line.rstrip(), mirrored)
            for line in lines
        ]
        for mirrored in (True, False)
    ]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(min(both, key=lambda texts: sum(map(turned_brackets, texts)))))
    text = whole_words(text, plain)
    lost = len(re.findall(r"\w", text)) < 0.9 * len(re.findall(r"\w", plain))
    return plain if lost or len(FINAL_FIRST.findall(text)) > len(FINAL_LAST.findall(text)) else text
