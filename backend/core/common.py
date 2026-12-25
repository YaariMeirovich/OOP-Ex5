"""Permission checks, transactions and notifications shared by the feature modules."""
import re
from contextlib import contextmanager
from threading import Lock
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from backend.core import invites, models

MIN_GROUP = 3  # class totals about needs or answers are hidden from the lecturer below this many students
Language = Literal["en", "he"]  # of a file that a person downloads. The pages translate themselves in the browser


def require(condition, status: int, message: str):
    if not condition:
        raise HTTPException(status, message)


def valid_email(email: str) -> bool:
    return len(email) <= 254 and bool(re.fullmatch(r"[a-z0-9][a-z0-9._%+-]*@[a-z0-9.-]+\.[a-z]{2,}", email))


def begin_write(db):
    """Take SQLite's single write lock before reading. Everything read earlier is read again, never trusted."""
    db.rollback()
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")


@contextmanager
def write_lock(db):
    """begin_write() as a block, so a check and the change it allows are one step.

    Commits at the end. An error rolls back at once and releases the lock."""
    begin_write(db)
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def refuse(status: int, code: str, message: str):
    """An error with a stable code that the page can translate or react to."""
    raise HTTPException(status, {"code": code, "message": message})


def lecture_title(lecture) -> str | None:
    return lecture and (lecture.title or f"Lecture #{lecture.id}")


def require_live(lecture):
    if not lecture.is_active:
        refuse(409, "ENDED", "This lecture has ended")


def require_student(user: models.User):
    require(user.role == "student", 403, "Only students can do that")


def limited_text(limit: int):
    """A text field that is not empty and not longer than limit."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]


def iso(moment):
    return moment.isoformat() + "Z" if moment else None


class CourseRef(BaseModel):
    course_id: str = Field(min_length=1, max_length=40)


def find_course(db: Session, course_id: str) -> models.Course:
    course = db.query(models.Course).filter_by(course_id=course_id).first()
    require(course, 404, "Course not found")
    return course


def lecturer_course(db: Session, course_id: str, user: models.User) -> models.Course:
    course = find_course(db, course_id)
    require(course.lecturer_email == user.email, 403, "Only this course's lecturer can do that")
    return course


def same_world(course: models.Course, email: str) -> bool:
    """Test accounts belong only in courses of the test lecturer, and real people never do."""
    return invites.is_test(course.lecturer_email) == invites.is_test(email)


def no_paid_service(user: models.User):
    require(not invites.is_test(user.email), 403, "Test accounts cannot use AI or Zoom")


def member_course(db: Session, course_id: str, user: models.User) -> models.Course:
    course = find_course(db, course_id)
    require(same_world(course, user.email), 403, "You are not enrolled in this course")
    require(course.lecturer_email == user.email or db.query(models.StudentCourse).filter_by(
        course_id=course_id, student_email=user.email).first(), 403, "You are not enrolled in this course")
    return course


def lecture_for_member(db: Session, session_id: int, user: models.User) -> models.Session:
    lecture = db.get(models.Session, session_id)
    require(lecture, 404, "Lecture not found")
    member_course(db, lecture.course_id, user)
    return lecture


def lecture_for_lecturer(db: Session, session_id: int, user: models.User) -> models.Session:
    lecture = db.get(models.Session, session_id)
    require(lecture, 404, "Lecture not found")
    lecturer_course(db, lecture.course_id, user)
    return lecture


def is_lecturer(db: Session, lecture: models.Session, user: models.User) -> bool:
    return find_course(db, lecture.course_id).lecturer_email == user.email


def course_members(db: Session, course_id: str) -> list[str]:
    return [email for (email,) in db.query(models.StudentCourse.student_email).filter_by(course_id=course_id)]


def notify(db: Session, recipients, course_id: str, kind: str, title: str, message: str,
           target_type: str = "course", target_id: int | None = None, except_email: str | None = None):
    """Adds notifications to the open transaction; the caller commits."""
    for email in set(recipients) - {None, "", except_email}:
        db.add(models.Notification(recipient_email=email, course_id=course_id, kind=kind, title=title[:250],
                                   message=message[:1500], target_type=target_type, target_id=target_id))


_busy: set[tuple[str, int | str]] = set()
_busy_lock = Lock()


@contextmanager
def one_at_a_time(action: str, key: int | str):
    """A double click must not render a deck twice or create two meetings."""
    with _busy_lock:
        require((action, key) not in _busy, 409, "Already in progress")
        _busy.add((action, key))
    try:
        yield
    finally:
        with _busy_lock:
            _busy.discard((action, key))
