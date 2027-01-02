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


def named_in(cells: list[str], members: dict[str, str]) -> list[str]:
    """Whoever is written by name. A first name and a last name may be in two cells, in any order: "Noa", "Levi" is Noa Levi,
    and not also the student who is only called Noa. A name that two students share finds nobody."""
    by_name = {}
    for email, name in members.items():
        if plain(name):  # an empty cell is not the name of a student who has none yet
            by_name.setdefault(plain(name), []).append(email)
    used, owners = set(), []
    for at, (one, other) in enumerate(zip(cells, cells[1:])):
        for word in (plain(f"{one} {other}"), plain(f"{other} {one}")):
            if one and other and word in by_name:
                owners.append(by_name[word])
                used |= {at, at + 1}
    owners += [by_name[plain(cell)] for at, cell in enumerate(cells) if at not in used and plain(cell) in by_name]
    return list(dict.fromkeys(owner[0] for owner in owners if len(owner) == 1))


def students_in(cells: list[str], members: dict[str, str], own: set[str] = frozenset()) -> list[str]:
    """The students of the course in this line. members: email -> name. own: whoever has a line of their own, by email.

    An email is sure. Beside it, a name adds a partner only when it cannot be the owner of that email: see not_sure()."""
    emails = list(dict.fromkeys(email for email in emails_in(cells) if email in members))
    if not emails:
        return named_in(cells, members)
    return emails if not_sure(cells, members, own) else emails + partners(cells, members, own)


def partners(cells: list[str], members: dict[str, str], own: set[str]) -> list[str]:
    """Written by full name, beside somebody who is written by email."""
    known = {*own, *emails_in(cells)}
    return [email for email in named_in(cells, members) if email not in known and " " in plain(members[email])]


def not_sure(cells: list[str], members: dict[str, str], own: set[str]) -> str:
    """A name that may be of the owner of the email, who has no name in the course yet, and not of a partner. Otherwise empty."""
    nameless = any(email in members and not plain(members[email]) for email in emails_in(cells))
    return next((members[email] for email in partners(cells, members, own) if nameless), "")


def misspelled(cells: list[str], members: dict[str, str]) -> str:
    """An address that is nearly one of ours: beside a student of the course, at the same place, and unknown. Otherwise empty.
    A private address of somebody who was found by name is not a mistake."""
    emails = emails_in(cells)
    places = {email.split("@")[1] for email in emails if email in members}
    return next((email for email in emails if email not in members and email.split("@")[1] in places), "")
