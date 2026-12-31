"""Excel files for the lecturer, in English or in Hebrew."""
import io
import re

import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

from backend.services.report_words import UserText, hebrew, in_language

PAGE_WIDTH = 280  # characters across a page that can still be read
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def zone_name(offset: int) -> str:
    hours, minutes = divmod(abs(offset), 60)
    return f"UTC{'-' if offset < 0 else '+'}{hours:02d}:{minutes:02d}" if offset else "UTC"


def safe_cell(text: str) -> str:
    """Excel runs text that starts with one of these characters as a formula. A leading ' keeps it text."""
    text = re.sub("[\ufffe\uffff]", "", ILLEGAL_CHARACTERS_RE.sub("", text))
    return UserText("'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text)


def fill_sheet(sheet, rows, widths):
    """Long text goes on in another line, and on paper the columns are on one page, or on a few when there are many lectures."""
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    # Without this an email or a date in a Hebrew sheet stands at the other side of its column, against the next one.
    side, order = ("right", 2) if sheet.sheet_view.rightToLeft else ("left", 1)
    place = Alignment(horizontal=side, vertical="top", wrap_text=True, readingOrder=order)
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = place
    sheet.page_setup.orientation, sheet.page_setup.paperSize = "landscape", sheet.PAPERSIZE_A4
    sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = -(-sum(widths) // PAGE_WIDTH), 0  # as many pages down as it takes
    sheet.print_title_rows = "1:1"
    sheet.freeze_panes = "A2"
    for number, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(number)].width = width


def excel_file(sheets, language: str = "en") -> bytes:
    """sheets = [(title, rows, column widths)]. A Hebrew file also reads from the right."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for title, rows, widths in sheets:
        sheet = workbook.create_sheet(hebrew(title) if language == "he" else title)
        sheet.sheet_view.rightToLeft = language == "he"
        fill_sheet(sheet, in_language(rows, language), widths)
    file = io.BytesIO()
    workbook.save(file)
    return file.getvalue()
