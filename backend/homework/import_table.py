"""Reading the table of the lecturer: the lines of an Excel or CSV file, and the students of each line.

There is no fixed form, so a student is looked for in every column, by email or by name."""
import csv
import io
import logging
import re
import zipfile
from pathlib import Path

import openpyxl

from backend.core.common import refuse, require
from backend.core.rules import DIRECTION
from backend.services import uploads
from backend.services.github import Repository

log = logging.getLogger("smartclass.imports")

MAX_UNPACKED = 40 * 1024 * 1024
MAX_LINES, MAX_CELLS, MAX_CELL = 500, 40, 2000
EMAIL = re.compile(r"[a-z0-9][a-z0-9._%+-]*@[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)


def read_table(name: str, content: bytes) -> list[tuple[int, list[str]]]:
    """(number of the line, its cells) for every line that is not empty."""
    kind = Path(name).suffix.lower()
    try:
        lines = {".xlsx": excel_lines, ".xlsm": excel_lines, ".csv": csv_lines}[kind](content)
    except KeyError:
        refuse(415, "TABLE_TYPE", "Use an Excel file (.xlsx) or a CSV file")
    except Exception as error:  # openpyxl raises many kinds of errors for a damaged file
        log.info("A table of submissions could not be read: %s", type(error).__name__)
        refuse(422, "TABLE_INVALID", "The file could not be read. Save it again as Excel (.xlsx) or CSV")
    lines = [(number, cells) for number, cells in lines if any(cells)]
    require(lines, 422, "The file is empty")
    require(len(lines) <= MAX_LINES, 413, f"The file can have up to {MAX_LINES} lines")
    return lines


def excel_lines(content: bytes) -> list[tuple[int, list[str]]]:
    """The first sheet that has a link to GitHub, because a cover page may come before it. Otherwise the first sheet."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED:
            raise ValueError("too large")
    written, results = (openpyxl.load_workbook(io.BytesIO(content), data_only=kind).worksheets for kind in (False, True))
    first = None
    for sheet, shown in zip(written, results, strict=True):
        rows = zip(*(page.iter_rows(max_row=MAX_LINES + 2, max_col=MAX_CELLS) for page in (sheet, shown)), strict=True)
        lines = [(row[0].row, [cell_text(*pair) for pair in zip(row, same_row, strict=True)]) for row, same_row in rows]
        if any(Repository.in_cells(cells) for _, cells in lines):
            return lines
        first = first or lines
    return first or []


def cell_text(cell, shown) -> str:
    """The address may be behind the words of the cell ("My project"), and a formula has a result, or a link inside it."""
    parts = [shown.value, cell.hyperlink and cell.hyperlink.target]
    if str(cell.value).startswith("=") and (shown.value is None or "://" in str(cell.value)):
        parts.append(cell.value)
    return " ".join(str(part) for part in parts if part is not None).strip()[:MAX_CELL]


def csv_lines(content: bytes) -> list[tuple[int, list[str]]]:
    text = uploads.decode(content)
    try:
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    return [(reader.line_num, [cell.strip()[:MAX_CELL] for cell in row[:MAX_CELLS]]) for row in reader]


def plain(name: str) -> str:
    return " ".join(DIRECTION.sub("", name or "").split()).casefold()


def emails_in(cells: list[str]) -> list[str]:
    return [email.lower() for cell in cells for email in EMAIL.findall(cell)]


def named_in(cells: list[str], members: dict[str, str]) -> tuple[list[str], str]:
    """Whoever is surely written by name, and a name that is not sure. members: email -> name.

    A wrong student must never be found, so a doubt finds nobody and the lecturer writes the email:
    - A first name and a last name may be in two cells, in any order. When one word fits two names, both are in doubt.
    - In four words or more, as "Noa", "Levi", "Dana", "Cohen", every two are a person, so "Levi", "Dana" is not one.
    - The name "Noa" alone may be half of another name, so it counts only when the whole line is names of students.
    - A name that two students share is in doubt."""
    by_name = {}
    for email, name in members.items():
        if plain(name):  # an empty cell is not the name of a student who has none yet
            by_name.setdefault(plain(name), []).append(email)
    words = [cell for cell in cells if "://" not in cell and "@" not in cell and "github.com" not in cell.lower()]
    parts = []
    for cell in words:  # "Levi, Noa" may be one name or two cells
        parts += [plain(cell)] if plain(cell) in by_name else map(plain, re.split(r"[,;&+\n]", cell))
    found, pairs = [((at,), part) for at, part in enumerate(parts) if part in by_name], []
    for at, (one, other) in enumerate(zip(parts, parts[1:])):
        if name := next((name for name in (f"{one} {other}", f"{other} {one}") if one and other and name in by_name), None):
            pairs.append(((at, at + 1), name))
            if begins_a_name(parts, at):
                found.append(pairs[-1])
    longer = [(places, name) for places, name in found if len(places) == 2 or " " in name]
    covered = {at for places, _ in longer for at in places}
    single = [(places, name) for places, name in found if " " not in name and not covered & set(places)]
    other_words = {at for at, part in enumerate(parts) if re.search(r"[^\W\d_]", part)}
    rest = other_words - covered - {at for places, _ in single for at in places}
    rivals = longer + pairs if rest else longer  # a line that is names from end to end has only one reading
    sure, doubt = [], ""
    for places, name in longer + single:
        overlaps = any(name != other and set(places) & set(theirs) for theirs, other in rivals)
        if len(by_name[name]) > 1 or overlaps or (rest and (places, name) in single):
            doubt = doubt or members[by_name[name][0]]
        else:
            sure.append(by_name[name][0])
    return list(dict.fromkeys(sure)), doubt


def begins_a_name(parts: list[str], at: int) -> bool:
    """In a row of four single words or more, names begin at the first, the third and so on."""
    first = last = at
    while first and is_word(parts[first - 1]):
        first -= 1
    while last < len(parts) and is_word(parts[last]):
        last += 1
    return last - first < 4 or (at - first) % 2 == 0


def is_word(part: str) -> bool:
    """One word of two letters or more, as in a column of first names."""
    return bool(re.fullmatch(r"[^\W\d_]+(?:[-'׳\"״][^\W\d_]*)*", part)) and len(part) > 1


def students_in(cells: list[str], members: dict[str, str]) -> tuple[list[str], str]:
    """The students of the course in this line, and a name that is not sure. An email is sure, and names count only
    without one."""
    if emails := list(dict.fromkeys(email for email in emails_in(cells) if email in members)):
        return emails, ""
    return named_in(cells, members)


def name_only(cells: list[str], members: dict[str, str], own: set[str]) -> str:
    """Somebody who is written by name beside an email of another student. It may be a partner, or only another way to write the
    name of the same student, so the lecturer decides. own: whoever has a line of their own."""
    emails = emails_in(cells)
    if not any(email in members for email in emails):
        return ""
    return next((members[email] for email in named_in(cells, members)[0] if email not in {*own, *emails}), "")


def misspelled(cells: list[str], members: dict[str, str]) -> str:
    """An address that is nearly one of ours: beside a student of the course, at the same place, and unknown. Otherwise empty.
    A private address of somebody who was found by name is not a mistake."""
    emails = emails_in(cells)
    places = {email.split("@")[1] for email in emails if email in members}
    return next((email for email in emails if email not in members and email.split("@")[1] in places), "")
