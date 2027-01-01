"""Permission checks, transactions and notifications shared by the feature modules."""
import re
from contextlib import contextmanager
from threading import Lock
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from backend.core import invites, models
from backend.core.rules import MIN_GROUP, one_line, refuse, require, visible

__all__ = ["MIN_GROUP", "refuse", "require"]  # used by almost every module together with the functions below

# No real mailbox can have such an address, so a public site gives it no account.
FICTIONAL = (".example", ".test", ".invalid", ".local")
Language = Literal["en", "he"]  # of a file that a person downloads. The pages translate themselves in the browser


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


def lecture_title(lecture) -> str | None:
    return lecture and (lecture.title or f"Lecture #{lecture.number}")


def require_student(user: models.User):
    require(user.role == "student", 403, "Only students can do that")


def limited_text(limit: int):
    """A text field that is not empty and not longer than limit, without characters that nobody can see."""
    return Annotated[str, StringConstraints(max_length=limit), AfterValidator(visible), Field(min_length=1)]


def limited_title(limit: int, empty: bool = False):
    """The same in one line."""
    return Annotated[str, StringConstraints(max_length=limit), AfterValidator(one_line), Field(min_length=0 if empty else 1)]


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


def course_people(db: Session, course_id: str) -> dict[str, str]:
    """email -> name of every student on the list of the course. The name is empty when nobody gave one."""
    if db.get(models.TrialCourse, course_id):
        rows = (db.query(models.TrialStudent.email, models.TrialStudent.name, models.User.name)
                .outerjoin(models.User, models.User.email == models.TrialStudent.email)
                .filter(models.TrialStudent.course_id == course_id).order_by(models.TrialStudent.email))
        return {email: here or account or "" for email, here, account in rows}
    rows = (db.query(models.StudentCourse.student_email, models.User.name)
            .outerjoin(models.User, models.User.email == models.StudentCourse.student_email)
            .filter(models.StudentCourse.course_id == course_id))
    return {email: name or "" for email, name in rows}


def course_members(db: Session, course_id: str) -> list[str]:
    return list(course_people(db, course_id))


def names_in(db: Session, course_id: str, emails) -> dict[str, str]:
    """Names of these people, also of those who left the course. Somebody without a name is not in the answer."""
    names = {
        email: name for email, name in db.query(models.User.email, models.User.name).filter(models.User.email.in_(list(emails)))
    }
    here = course_people(db, course_id)
    return names | {email: here[email] for email in emails if here.get(email)}


def shorten(text: str, limit: int = 150) -> str:
    """The start of a long text, cut between words."""
    if len(text) <= limit:
        return text
    start = text[:limit]
    return (start[:start.rfind(" ")] if " " in start[limit // 2:] else start).rstrip() + "…"


def notify(db: Session, recipients, course_id: str, kind: str, title: str, message: str,
           target_type: str = "course", target_id: int | None = None, except_email: str | None = None):
    """Adds notifications to the open transaction; the caller commits. In a trial course only the lecturer gets any."""
    if db.get(models.TrialCourse, course_id):
        recipients = {find_course(db, course_id).lecturer_email} & set(recipients)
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
