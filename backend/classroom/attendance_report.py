"""The attendance files: Excel and CSV of one lecture, and one Excel file of the whole course."""
import csv
import io
from typing import NamedTuple

from fastapi import APIRouter, Response
from sqlalchemy.orm import joinedload, selectinload

from backend.accounts import auth
from backend.core import models
from backend.classroom import exceptions
from backend.classroom.attendance import check_in_count, enrolled_now
from backend.core.common import (find_course, Language, lecture_for_lecturer, lecture_title, lecturer_course, refuse,
                                 require)
from backend.services.clock import UTC, Clock, ReaderClock
from backend.services.excel import EXCEL, excel_file, safe_cell
from backend.services.report_words import in_language

router = APIRouter(tags=["lectures and attendance"])

NOT_KNOWN = "No check-in (class list not saved)"
NOT_DECIDED = "Not decided"
HOME = "Home, declared"
PRESENT = {"home": "Present, home", "late": "Present, late", "no_phone": "Present"}
ADDED = {"late": "Arrived late", "no_phone": "No working phone"}
CLASS_LIST_SAVED = "Saved when attendance was approved"
CLASS_LIST_MISSING = ("Not saved: approved in an older version. The list shows the students of today, "
                      "so a person without a check-in may have joined later")


def title_cell(lecture, before: str = "") -> str:
    """A lecture without a name of its own gets a number, and that text follows the language of the file."""
    text = before + lecture_title(lecture)
    return safe_cell(text) if lecture.title else text


def local_time(moment, clock: Clock) -> str:
    return f"{clock.local(moment):%Y-%m-%d %H:%M:%S}"


def added_text(lecture, row, clock: Clock) -> str:
    """A request from home was made by the student, so only a decision about a late one is mentioned."""
    if row.kind == "home":
        return "Asked after approval" if exceptions.is_later(lecture, row) else ""
    after = ", after approval" if exceptions.is_later(lecture, row) else ""
    return f"{ADDED[row.kind]}, {local_time(row.created_at, clock)}{after}"


class Person(NamedTuple):
    """One line of the report."""
    name: str
    email: str
    time: str = ""
    status: str = ""
    where: str = ""
    added: str = ""  # what the lecturer did by hand


def report_people(db, lecture, clock: Clock = UTC) -> list[Person]:
    """The class list of the approval, plus students who checked in and left the course before it. For the file and the page."""
    saved = lecture.class_list
    missing = "Absent" if saved else NOT_KNOWN
    listed = saved.people if saved else enrolled_now(db, lecture.course_id).items()
    people = {email: Person(name, email, status=missing) for email, name in listed}
    for record in lecture.attendance_records:
        people[record.student_email] = Person(record.student_name, record.student_email, local_time(record.timestamp, clock),
                                              "Present", "Room")
    came = {record.student_email for record in lecture.attendance_records}
    for row in lecture.exceptions:
        email, asked = row.student_email, local_time(row.created_at, clock)
        if email in came:  # only a request from home stays beside a check-in
            people[email] = people[email]._replace(where="Room", added=f"Asked from home at {asked}, then checked in")
        elif row.status == "declined" and row.kind != "home":
            person = people.get(email, Person(row.student_name, email, status=missing))
            people[email] = person._replace(added=f"{ADDED[row.kind]}, removed after approval")
        elif row.status != "declined":  # a declined request leaves the student as they were
            home = row.kind == "home"
            people[email] = Person(row.student_name, email, asked if home else "",
                                   "Present" if row.status == "accepted" else NOT_DECIDED, HOME if home else "Room",
                                   added_text(lecture, row, clock))
    return sorted(people.values(), key=lambda person: (person.name.casefold(), person.email))


def report_rows(db, lecture, clock: Clock) -> list[list[str]]:
    rows = report_people(db, lecture, clock)
    return [["Student Name", "Institutional Email", f"Check-in time ({clock.name})", "Status", "Where",
             "Added by the lecturer"], *([safe_cell(person.name), safe_cell(person.email), *person[2:]] for person in rows)]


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


def lecture_rows(db, lecture, clock: Clock) -> list[list]:
    """The second sheet: what the list was compared with, and when it was approved."""
    checked_in = check_in_count(db, lecture.id)
    saved = lecture.class_list
    return [
        ["Detail", "Value"],
        ["Course", safe_cell(find_course(db, lecture.course_id).title)],
        ["Lecture", title_cell(lecture)],
        [f"Date ({clock.name})", local_time(lecture.started_at, clock)],
        ["Headcount", "Not counted" if lecture.headcount is None else lecture.headcount],
        ["Check-ins", checked_in],
        ["Students in the course", len(saved.people if saved else enrolled_now(db, lecture.course_id))],
        ["Class list", CLASS_LIST_SAVED if saved else CLASS_LIST_MISSING],
        [f"Approved at ({clock.name})", local_time(lecture.approved_at, clock)],
        ["Approved with a difference", difference_text(lecture, checked_in)],
        *(list(pair) for pair in exception_totals(lecture)),
        [
            "Compared with the headcount",
            "Check-ins and students without a phone, as they were at the approval. Late students may explain a higher count",
        ],
    ]


class CourseAttendance:
    """Everybody in every approved lecture of one course, for the file of the whole course."""

    def __init__(self, lectures: list, now: dict[str, str]):
        self.lectures, self.now = lectures, now  # now: {email: name} of the students in the course today
        self.lists = {lecture.id: dict(lecture.class_list.people) if lecture.class_list else None for lecture in lectures}
        self.came = {lecture.id: {r.student_email: r.student_name for r in lecture.attendance_records} for lecture in lectures}
        self.other = {
            lecture.id: {
                r.student_email: r
                for r in lecture.exceptions
                if r.status != "declined" and r.student_email not in self.came[lecture.id]
            }
            for lecture in lectures
        }

    def names(self) -> dict[str, str]:
        names = {}
        for lecture in self.lectures:  # the newest name of a person wins
            names.update((self.lists[lecture.id] or {}) | self.came[lecture.id]
                         | {email: row.student_name for email, row in self.other[lecture.id].items()})
        return names | self.now

    def status(self, email: str, lecture) -> str:
        if email in self.came[lecture.id]:
            return "Present"
        if row := self.other[lecture.id].get(email):
            return NOT_DECIDED if row.status == "waiting" else PRESENT[row.kind]
        if self.lists[lecture.id] is None:
            return NOT_KNOWN if email in self.now else "Not on record"
        return "Absent" if email in self.lists[lecture.id] else "Not enrolled"

    def student_rows(self, clock: Clock) -> list[list]:
        """One row for each student and one column for each lecture."""
        rows = [["Student Name", "Institutional Email", "In the course today", "Present", "Out of",
                 *(title_cell(lecture, f"{local_time(lecture.started_at, clock)[:10]} ") for lecture in self.lectures)]]
        for email, name in sorted(self.names().items(), key=lambda person: (person[1].casefold(), person[0])):
            row = [self.status(email, lecture) for lecture in self.lectures]
            present = sum(cell.startswith("Present") for cell in row)
            rows.append([safe_cell(name), safe_cell(email), "Yes" if email in self.now else "No", present,
                         present + row.count("Absent"), *row])
        return rows

    def lecture_rows(self, clock: Clock) -> list[list]:
        rows = [["Lecture", f"Date ({clock.name})", "Students in the course", "Check-ins", "Headcount",
                 "Approved with a difference", "Class list", "Without a phone", "Arrived late", "From home, declared",
                 "From home, not decided"]]
        for lecture in self.lectures:
            saved, scanned = self.lists[lecture.id], len(self.came[lecture.id])
            rows.append([title_cell(lecture), local_time(lecture.started_at, clock),
                         "Not saved" if saved is None else len(saved), scanned,
                         "Not counted" if lecture.headcount is None else lecture.headcount,
                         difference_text(lecture, scanned),
                         CLASS_LIST_MISSING if saved is None else CLASS_LIST_SAVED,
                         *(number for _, number in exception_totals(lecture))])
        return rows


def course_sheets(db, course, clock: Clock) -> list[tuple]:
    """One sheet about the students, one about the lectures, and one that explains the words."""
    lectures = (db.query(models.Session).options(selectinload(models.Session.attendance_records),
                                                 selectinload(models.Session.exceptions),
                                                 joinedload(models.Session.class_list))
                .filter(models.Session.course_id == course.course_id, models.Session.approved_at.is_not(None))
                .order_by(models.Session.started_at, models.Session.id).all())
    if not lectures:
        refuse(409, "NOT_APPROVED", "Approve the attendance of at least one lecture before downloading the course file")
    course_attendance = CourseAttendance(lectures, enrolled_now(db, course.course_id))
    return [("Course attendance", course_attendance.student_rows(clock), (28, 34, 20, 10, 10, *(24 for _ in lectures))),
            ("Lectures", course_attendance.lecture_rows(clock), (32, 24, 22, 12, 12, 26, 60, 18, 16, 22, 24)),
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
                             clock: ReaderClock, language: Language = "en"):
    course = lecturer_course(db, course_id, user)
    return Response(excel_file(course_sheets(db, course, clock), language), media_type=EXCEL, headers={
        "Content-Disposition": 'attachment; filename="course_attendance.xlsx"'})


@router.get("/api/sessions/{session_id}/attendance-names")
def attendance_names(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """Lecturer only: the people of the file in groups. Before the approval nobody is absent, so only who came is named."""
    lecture = lecture_for_lecturer(db, session_id, user)
    groups = {"Absent": [], NOT_DECIDED: [], NOT_KNOWN: [], "Present": []}
    for person in report_people(db, lecture):
        groups[person.status].append({"name": person.name, "email": person.email})
    approved = lecture.approved_at is not None
    return {"approved": approved, "class_list_saved": lecture.class_list is not None,
            "absent": groups["Absent"], "waiting": groups[NOT_DECIDED],
            "unknown": groups[NOT_KNOWN] if approved else [], "present": groups["Present"]}


@router.get("/api/sessions/{session_id}/attendance-report")
def attendance_report(session_id: int, user: auth.CurrentUser, db: auth.Db, clock: ReaderClock,
                      format: str = "xlsx", language: Language = "en"):
    lecture = lecture_for_lecturer(db, session_id, user)
    require(format in ("xlsx", "csv"), 422, "Choose xlsx or csv")
    if not lecture.approved_at:
        refuse(409, "NOT_APPROVED", "Approve the attendance list before downloading it")
    rows = report_rows(db, lecture, clock)
    if format == "csv":
        text = io.StringIO(newline="")
        csv.writer(text).writerows(in_language(rows, language))
        content, mime = text.getvalue().encode("utf-8-sig"), "text/csv"  # the BOM makes Excel show Hebrew
    else:
        content, mime = excel_file([("Attendance Report", rows, (28, 34, 30, 14, 18, 44)),
                                    ("Lecture", lecture_rows(db, lecture, clock), (32, 44))], language), EXCEL
    return Response(content, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="attendance_lecture_{session_id}.{format}"'})
