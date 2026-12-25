"""The attendance files: Excel and CSV of one lecture, and one Excel file of the whole course."""
import csv
import io
from datetime import timedelta
from typing import Annotated

import openpyxl
from fastapi import APIRouter, Query, Response
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import joinedload, selectinload

from backend.accounts import auth
from backend.core import models
from backend.classroom import exceptions
from backend.classroom.attendance import check_in_count, enrolled_now
from backend.classroom.report_words import hebrew, in_language, UserText
from backend.core.common import (find_course, Language, lecture_for_lecturer, lecture_title, lecturer_course, refuse,
                                 require)

router = APIRouter(tags=["lectures and attendance"])
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

NOT_KNOWN = "No check-in (class list not saved)"
NOT_DECIDED = "Not decided"
HOME = "Home, declared"
PRESENT = {"home": "Present, home", "late": "Present, late", "no_phone": "Present"}
ADDED = {"late": "Arrived late", "no_phone": "No working phone"}
CLASS_LIST_SAVED = "Saved when attendance was approved"
CLASS_LIST_MISSING = ("Not saved: approved in an older version. The list shows the students of today, "
                      "so a person without a check-in may have joined later")


def safe_cell(text: str) -> str:
    """Excel runs text that starts with one of these characters as a formula. A leading ' keeps it text."""
    text = ILLEGAL_CHARACTERS_RE.sub("", text)
    return UserText("'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text)


def title_cell(lecture, before: str = "") -> str:
    """A lecture without a name of its own gets a number, and that text follows the language of the file."""
    text = before + lecture_title(lecture)
    return safe_cell(text) if lecture.title else text


def local_time(moment, offset: int) -> str:
    """The database keeps UTC. offset is minutes east of UTC, sent by the lecturer's browser."""
    return f"{moment + timedelta(minutes=offset):%Y-%m-%d %H:%M:%S}"


def zone_name(offset: int) -> str:
    hours, minutes = divmod(abs(offset), 60)
    return f"UTC{'-' if offset < 0 else '+'}{hours:02d}:{minutes:02d}" if offset else "UTC"


def added_text(lecture, row, offset: int) -> str:
    """A request from home was made by the student, so only a decision about a late one is mentioned."""
    if row.kind == "home":
        return "Asked after approval" if exceptions.is_later(lecture, row) else ""
    after = ", after approval" if exceptions.is_later(lecture, row) else ""
    return f"{ADDED[row.kind]}, {local_time(row.created_at, offset)}{after}"


def report_rows(db, lecture, offset: int) -> list[list[str]]:
    """The class list of the approval, plus students who checked in and left the course before it."""
    saved = lecture.class_list
    missing = "Absent" if saved else NOT_KNOWN
    people = {email: (name, "", missing, "", "") for email, name in
              (saved.people if saved else enrolled_now(db, lecture.course_id).items())}
    for record in lecture.attendance_records:
        people[record.student_email] = (record.student_name, local_time(record.timestamp, offset), "Present", "Room", "")
    came = {record.student_email for record in lecture.attendance_records}
    for row in lecture.exceptions:
        if row.student_email in came:  # only a request from home stays beside a check-in
            name, time, status, _, _ = people[row.student_email]
            people[row.student_email] = (name, time, status, "Room", f"Asked from home at {local_time(row.created_at, offset)}, then checked in")
        elif row.status == "declined" and row.kind != "home":
            name, *rest = people.get(row.student_email, (row.student_name, "", missing, "", ""))
            people[row.student_email] = (name, *rest[:3], f"{ADDED[row.kind]}, removed after approval")
        elif row.status != "declined":  # a declined request leaves the student as they were
            home = row.kind == "home"
            people[row.student_email] = (row.student_name, local_time(row.created_at, offset) if home else "",
                                         "Present" if row.status == "accepted" else NOT_DECIDED,
                                         HOME if home else "Room", added_text(lecture, row, offset))
    rows = sorted(([name, email, *rest] for email, (name, *rest) in people.items()),
                  key=lambda row: (row[0].casefold(), row[1]))
    return [["Student Name", "Institutional Email", f"Check-in time ({zone_name(offset)})", "Status", "Where",
             "Added by the lecturer"], *([safe_cell(name), safe_cell(email), *rest] for name, email, *rest in rows)]


def differs(lecture, checked_in: int) -> bool:
    """As it was at the approval: nobody who was added later changes this answer."""
    room = checked_in + exceptions.without_phone(lecture)
    return lecture.approved_with_discrepancy or (
        lecture.headcount is not None and not room <= lecture.headcount <= room + exceptions.late(lecture))


def difference_text(lecture, checked_in: int) -> str:
    if lecture.headcount is None:
        return "Not counted"  # nothing was compared, so nobody knows if there was a difference
    return "Yes" if differs(lecture, checked_in) else "No"


def exception_totals(lecture) -> list[tuple[str, int]]:
    came = {record.student_email for record in lecture.attendance_records}

    def number(kind, status):
        return sum(row.kind == kind and row.status == status and row.student_email not in came for row in lecture.exceptions)
    return [("Without a phone, added by the lecturer", number("no_phone", "accepted")),
            ("Arrived late, added by the lecturer", number("late", "accepted")),
            ("From home, declared", number("home", "accepted")), ("From home, not decided", number("home", "waiting"))]


def lecture_rows(db, lecture, offset: int) -> list[list]:
    """The second sheet: what the list was compared with, and when it was approved."""
    checked_in = check_in_count(db, lecture.id)
    saved = lecture.class_list
    return [["Detail", "Value"],
            ["Course", safe_cell(find_course(db, lecture.course_id).title)],
            ["Lecture", title_cell(lecture)],
            [f"Date ({zone_name(offset)})", local_time(lecture.started_at, offset)],
            ["Headcount", "Not counted" if lecture.headcount is None else lecture.headcount],
            ["Check-ins", checked_in],
            ["Students in the course", len(saved.people if saved else enrolled_now(db, lecture.course_id))],
            ["Class list", CLASS_LIST_SAVED if saved else CLASS_LIST_MISSING],
            [f"Approved at ({zone_name(offset)})", local_time(lecture.approved_at, offset)],
            ["Approved with a difference", difference_text(lecture, checked_in)],
            *(list(pair) for pair in exception_totals(lecture)),
            ["Compared with the headcount", "Check-ins and students without a phone, as they were at the approval. Late students may explain a higher count"]]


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


def course_sheets(db, course, offset: int) -> list[tuple]:
    """One row for each student and one column for each approved lecture, and a second sheet about the lectures."""
    lectures = (db.query(models.Session).options(selectinload(models.Session.attendance_records),
                                                 selectinload(models.Session.exceptions),
                                                 joinedload(models.Session.class_list))
                .filter(models.Session.course_id == course.course_id, models.Session.approved_at.is_not(None))
                .order_by(models.Session.started_at, models.Session.id).all())
    if not lectures:
        refuse(409, "NOT_APPROVED", "Approve the attendance of at least one lecture before downloading the course file")
    now = enrolled_now(db, course.course_id)
    lists = {lecture.id: dict(lecture.class_list.people) if lecture.class_list else None for lecture in lectures}
    came = {lecture.id: {r.student_email: r.student_name for r in lecture.attendance_records} for lecture in lectures}
    other = {lecture.id: {r.student_email: r for r in lecture.exceptions
                          if r.status != "declined" and r.student_email not in came[lecture.id]} for lecture in lectures}
    names = {}
    for lecture in lectures:  # the newest name of a person wins
        names.update((lists[lecture.id] or {}) | came[lecture.id]
                     | {email: row.student_name for email, row in other[lecture.id].items()})
    names.update(now)

    def status(email, lecture):
        if email in came[lecture.id]:
            return "Present"
        if row := other[lecture.id].get(email):
            return NOT_DECIDED if row.status == "waiting" else PRESENT[row.kind]
        if lists[lecture.id] is None:
            return NOT_KNOWN if email in now else "Not on record"
        return "Absent" if email in lists[lecture.id] else "Not enrolled"
    rows = []
    for email, name in sorted(names.items(), key=lambda person: (person[1].casefold(), person[0])):
        row = [status(email, lecture) for lecture in lectures]
        present = sum(cell.startswith("Present") for cell in row)
        rows.append([safe_cell(name), safe_cell(email), "Yes" if email in now else "No", present,
                     present + row.count("Absent"), *row])
    header = ["Student Name", "Institutional Email", "In the course today", "Present", "Out of",
              *(title_cell(lecture, f"{local_time(lecture.started_at, offset)[:10]} ") for lecture in lectures)]
    about = [["Lecture", f"Date ({zone_name(offset)})", "Students in the course", "Check-ins", "Headcount",
              "Approved with a difference", "Class list", "Without a phone", "Arrived late", "From home, declared",
              "From home, not decided"]]
    for lecture in lectures:
        saved, scanned = lists[lecture.id], len(came[lecture.id])
        about.append([title_cell(lecture), local_time(lecture.started_at, offset),
                      "Not saved" if saved is None else len(saved), scanned,
                      "Not counted" if lecture.headcount is None else lecture.headcount,
                      difference_text(lecture, scanned),
                      CLASS_LIST_MISSING if saved is None else CLASS_LIST_SAVED,
                      *(number for _, number in exception_totals(lecture))])
    return [("Course attendance", [header, *rows], (28, 34, 20, 10, 10, *(24 for _ in lectures))),
            ("Lectures", about, (32, 24, 22, 12, 12, 26, 60, 18, 16, 22, 24)),
            ("How to read it", READING, (36, 90))]


READING = [["Word", "Meaning"],
           ["Present", "Checked in, or was added by the lecturer without a working phone, and the lecturer approved the list"],
           [PRESENT["late"], "Arrived after the check-in and was added by the lecturer. Counted as present"],
           [PRESENT["home"], "Said they followed from home, and the lecturer accepted. Not verified. Counted as present"],
           [NOT_DECIDED, "Said they followed from home, and the lecturer has not answered. Not counted"],
           ["Absent", "Was in the course when the list was approved, and did not check in"],
           ["Not enrolled", "Was not in the course when the list was approved. Not counted"],
           [NOT_KNOWN, "The lecture was approved in an older version, which did not save who was in the course. Not counted"],
           ["Not on record", "Same, for a student who is not in the course today. Not counted"],
           ["Out of", "Present + Absent of this student"],
           ["Lectures in this file", "Only lectures with an approved attendance list"]]


@router.get("/api/courses/{course_id}/attendance-report")
def course_attendance_report(course_id: str, user: auth.CurrentUser, db: auth.Db,
                             utc_offset: Annotated[int, Query(ge=-840, le=840)] = 0, language: Language = "en"):
    course = lecturer_course(db, course_id, user)
    return Response(excel_file(course_sheets(db, course, utc_offset), language), media_type=EXCEL, headers={
        "Content-Disposition": 'attachment; filename="course_attendance.xlsx"'})


@router.get("/api/sessions/{session_id}/attendance-report")
def attendance_report(session_id: int, user: auth.CurrentUser, db: auth.Db, format: str = "xlsx",
                      utc_offset: Annotated[int, Query(ge=-840, le=840)] = 0, language: Language = "en"):
    lecture = lecture_for_lecturer(db, session_id, user)
    require(format in ("xlsx", "csv"), 422, "Choose xlsx or csv")
    if not lecture.approved_at:
        refuse(409, "NOT_APPROVED", "Approve the attendance list before downloading it")
    rows = report_rows(db, lecture, utc_offset)
    if format == "csv":
        text = io.StringIO(newline="")
        csv.writer(text).writerows(in_language(rows, language))
        content, mime = text.getvalue().encode("utf-8-sig"), "text/csv"  # the BOM makes Excel show Hebrew
    else:
        content, mime = excel_file([("Attendance Report", rows, (28, 34, 30, 14, 18, 44)),
                                    ("Lecture", lecture_rows(db, lecture, utc_offset), (32, 44))], language), EXCEL
    return Response(content, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="attendance_lecture_{session_id}.{format}"'})
