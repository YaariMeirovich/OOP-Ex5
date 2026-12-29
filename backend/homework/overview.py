"""Where the homework stands: the lists of assignments, and for the lecturer who submitted, who did not, and what waits for a grade."""
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy.orm import Session

from backend.accounts import auth
from backend.core import models
from backend.core.common import Language, course_members, member_course
from backend.homework.assignments import assignment_for_lecturer, due_date
from backend.homework.due import due_moment
from backend.services.excel import EXCEL, excel_file, safe_cell, zone_name

router = APIRouter(prefix="/api", tags=["homework"])


def grade_now(submission: models.Submission) -> str | None:
    """For the lecturer. While a new version waits, the last approved grade still counts."""
    if submission.final_grade_approved:
        return submission.llm_grade
    return submission.history[-1]["grade"] if submission.history else None


class Progress:
    """The submissions of one assignment against the students who are in the course today."""

    def __init__(self, assignment: models.Assignment, members: list[str]):
        self.members = members
        self.by_email = {row.student_email: row for row in assignment.submissions}
        self.missing = [email for email in members if email not in self.by_email]
        self.waiting = sum(not row.final_grade_approved for row in self.by_email.values())

    def numbers(self) -> dict:
        return {"students": len(self.members), "submitted": len(self.members) - len(self.missing), "waiting": self.waiting}


def my_submission_view(submission: models.Submission | None) -> dict | None:
    """What the student may know: a grade that waits for the due date is not there yet."""
    if not submission:
        return None
    asked, earlier = submission.open_revision, submission.history[-1]["grade"] if submission.history else None
    return {"graded": submission.published, "grade": submission.llm_grade if submission.published else earlier,
            "revision": bool(asked), "revision_due": asked["due_date"] if asked else None}


def list_for(db: Session, user: models.User, courses: list[models.Course]) -> list[dict]:
    """The assignments of these courses, the newest first. A student gets their own state, and only the lecturer gets the numbers."""
    ids = [course.course_id for course in courses]
    rows = db.query(models.Assignment).filter(models.Assignment.course_id.in_(ids)).order_by(models.Assignment.id.desc()).all()
    mine = {row.assignment_id: row for row in db.query(models.Submission).filter(
        models.Submission.student_email == user.email, models.Submission.assignment_id.in_([row.id for row in rows]))}
    members = {course.course_id: course_members(db, course.course_id) for course in courses if course.lecturer_email == user.email}
    result = []
    for row in rows:
        item = {"id": row.id, "title": row.title, "description": row.description, "due_date": row.due_date,
                "has_reference": bool(row.reference_path)}
        if row.course_id in members:
            item["progress"] = Progress(row, members[row.course_id]).numbers()
        else:
            item["my_submission"] = my_submission_view(mine.get(row.id))
        result.append(item | {"course_id": row.course_id, "course_title": row.course.title})
    return result


@router.get("/courses/{course_id}/assignments")
def course_assignments(course_id: str, user: auth.CurrentUser, db: auth.Db):
    return list_for(db, user, [member_course(db, course_id, user)])


@router.get("/assignments")
def my_assignments(user: auth.CurrentUser, db: auth.Db):
    """For the home page: the assignments of all my courses."""
    courses = db.query(models.Course)
    if user.role == "lecturer":
        courses = courses.filter_by(lecturer_email=user.email)
    else:
        courses = courses.join(models.StudentCourse).filter(models.StudentCourse.student_email == user.email)
    return list_for(db, user, courses.all())


def names_of(db: Session, emails) -> dict[str, str]:
    names = defaultdict(str)
    names.update(dict(tuple(row) for row in db.query(models.User.email, models.User.name).filter(models.User.email.in_(list(emails)))))
    return names


@router.get("/assignments/{assignment_id}/progress")
def assignment_progress(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    """For the lecturer only: the numbers, and who has not submitted yet."""
    assignment = assignment_for_lecturer(db, assignment_id, user)
    progress = Progress(assignment, course_members(db, assignment.course_id))
    names = names_of(db, progress.missing)
    return {**progress.numbers(), "missing": sorted(({"email": email, "name": names[email]} for email in progress.missing),
                                                    key=lambda row: (row["name"] or row["email"]).lower())}


def is_late(submitted_at: datetime, due: str, utc_offset: int) -> bool:
    """After the due moment. A due date without an hour ends with the day of the lecturer (utc_offset: minutes east of UTC)."""
    moment, whole_day = due_moment(due)
    return submitted_at + timedelta(minutes=utc_offset if whole_day else 0) > moment


def due_row(due: str, utc_offset: int) -> list[str]:
    moment, whole_day = due_moment(due)
    if whole_day:
        return ["Due date", due]
    return [f"Due date ({zone_name(utc_offset)})", f"{moment + timedelta(minutes=utc_offset):%Y-%m-%d %H:%M}"]


def state_of(submission: models.Submission | None) -> str:
    if not submission:
        return "Not submitted"
    if submission.final_grade_approved and submission.revision:
        return "Revision requested"
    return "Grade approved" if submission.final_grade_approved else "Waiting for a grade"


@router.get("/assignments/{assignment_id}/grades-report")
def grades_report(assignment_id: int, user: auth.CurrentUser, db: auth.Db,
                  utc_offset: Annotated[int, Query(ge=-840, le=840)] = 0, language: Language = "en"):
    """For the lecturer only: one row for each student. Only an approved grade is in the file."""
    assignment = assignment_for_lecturer(db, assignment_id, user)
    progress = Progress(assignment, course_members(db, assignment.course_id))
    emails = [*progress.members, *(email for email in progress.by_email if email not in progress.members)]
    names, rows = names_of(db, emails), []
    for email in emails:
        row = progress.by_email.get(email)
        cells = [safe_cell(names[email]), safe_cell(email), state_of(row)]
        if row:
            sent, grade = f"{row.submitted_at + timedelta(minutes=utc_offset):%Y-%m-%d %H:%M}", grade_now(row)
            cells += [sent, "Yes" if is_late(row.submitted_at, due_date(row), utc_offset) else "No", int(grade) if grade else ""]
        rows.append(cells)
    rows.sort(key=lambda row: (row[0] or row[1]).lower())
    head = ["Student Name", "Institutional Email", "Status", "Submitted at", "Late", "Grade"]
    about = [["Detail", "Value"], ["Assignment", safe_cell(assignment.title)], ["Course", safe_cell(assignment.course.title)],
             due_row(assignment.due_date, utc_offset)]
    return Response(excel_file([("Grades", [head, *rows], (28, 34, 24, 20, 10, 10)), ("Assignment", about, (24, 44))], language),
                    media_type=EXCEL, headers={"Content-Disposition": f'attachment; filename="grades_assignment_{assignment_id}.xlsx"'})
