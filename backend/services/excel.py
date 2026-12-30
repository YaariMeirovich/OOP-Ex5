"""Excel files for the lecturer, in English or in Hebrew."""
import io
import re

import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from backend.services.report_words import UserText, hebrew, in_language

EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def zone_name(offset: int) -> str:
    hours, minutes = divmod(abs(offset), 60)
    return f"UTC{'-' if offset < 0 else '+'}{hours:02d}:{minutes:02d}" if offset else "UTC"


def safe_cell(text: str) -> str:
    """Excel runs text that starts with one of these characters as a formula. A leading ' keeps it text."""
    text = re.sub("[\ufffe\uffff]", "", ILLEGAL_CHARACTERS_RE.sub("", text))
    return UserText("'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text)


def fill_sheet(sheet, rows, widths):
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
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
