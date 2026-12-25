"""Attendance of students who could not scan the QR: at home on the call, late, or without a working phone.

The lecturer decides on every one. "Home" is only what the student says, so it is called "declared" everywhere, and it
is never compared with the number of people counted in the room.
"""
import hmac
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.accounts import auth, limits
from backend.core import hub, models
from backend.core.common import (course_members, iso, lecture_for_lecturer, lecture_for_member, lecture_title, notify, refuse, require,
                                 require_student, write_lock)

router = APIRouter(tags=["attendance exceptions"])
TRIES, TRIES_SECONDS = 5, 600


class CallNumber(BaseModel):
    number: str = Field(min_length=1, max_length=20)


class Addition(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    kind: Literal["late", "no_phone"]


class Decision(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)  # the requests the lecturer saw, so a newer one is not accepted unseen
    accept: bool


def call_number(lecture) -> str:
    """Four digits the lecturer says in the call. Computed like the QR, so nothing is stored. A new round has a new number."""
    digest = hmac.digest(auth.key(), f"call:{lecture.id}:{lecture.attendance_round}".encode(), "sha256")
    return f"{int.from_bytes(digest[:8], 'big') % 10**4:04d}"


def is_later(lecture, row) -> bool:
    return bool(lecture.approved_at and row.created_at > lecture.approved_at)


def without_phone(lecture) -> int:
    """These students sit in the room, so they belong in the comparison with the headcount.
    Whoever was added after the approval does not change what was approved."""
    return sum(row.kind == "no_phone" and not is_later(lecture, row) for row in lecture.exceptions)


def late(lecture) -> int:
    """They came in after check-in, so nobody knows if they were already there when the room was counted."""
    return sum(row.kind == "late" and not is_later(lecture, row) for row in lecture.exceptions)


def forget_scanned(db, lecture, email: str):
    """The student scanned the code after all: the check-in replaces what the lecturer added.

    A request from home stays beside the check-in. Asking from home and then scanning may be a shared code."""
    db.query(models.AttendanceException).filter(
        models.AttendanceException.session_id == lecture.id, models.AttendanceException.student_email == email,
        models.AttendanceException.kind != "home").delete(synchronize_session=False)


def scanned(db, lecture, email: str) -> bool:
    return db.query(models.AttendanceRecord).filter_by(session_id=lecture.id, student_email=email).first() is not None


def find(db, lecture, email: str) -> models.AttendanceException | None:
    return db.query(models.AttendanceException).filter_by(session_id=lecture.id, student_email=email).first()


def view(row) -> dict:
    return {"kind": row.kind, "status": row.status, "time": iso(row.created_at)}


def receipt(db, lecture, email: str) -> dict:
    """What the attendance report says about this student, for this student only."""
    record = db.query(models.AttendanceRecord).filter_by(session_id=lecture.id, student_email=email).first()
    row = None if record else find(db, lecture, email)
    if record:
        said = "present"
    elif row and row.status != "declined":
        said = "present" if row.status == "accepted" else "waiting"
    elif not lecture.approved_at:
        said = "none"
    elif not lecture.class_list:
        said = "unknown"  # approved in an older version, which did not save who was in the course
    else:
        said = "absent" if email in dict(lecture.class_list.people) else "not_enrolled"
    return {"said": said, "approved": lecture.approved_at is not None, "exception": view(row) if row else None,
            "time": iso(record.timestamp) if record else None}


def missed(db, lectures, email: str) -> set[int]:
    """The ended lectures where receipt() says "absent", for the list of a course. The attendance must be approved."""
    ended = [lecture for lecture in lectures if lecture.approved_at and not lecture.is_active]
    ids = [lecture.id for lecture in ended]
    record, row = models.AttendanceRecord, models.AttendanceException
    came = {n for n, in db.query(record.session_id).filter(record.student_email == email, record.session_id.in_(ids))}
    came |= {n for n, in db.query(row.session_id).filter(row.student_email == email, row.status != "declined", row.session_id.in_(ids))}
    return {lecture.id for lecture in ended
            if lecture.id not in came and lecture.class_list and email in dict(lecture.class_list.people)}


def lecturer_view(lecture, people: dict[str, str], came: dict) -> dict:
    """people = the students of the lecture and whoever joined the course later, came = the time of every check-in. Who is in neither can be added."""
    rows = sorted(lecture.exceptions, key=lambda row: row.id)
    known = set(came) | {row.student_email for row in rows if row.status != "declined"}
    return {"call_number": call_number(lecture) if lecture.is_active else None,
            "entries": [{"id": row.id, "name": row.student_name, "email": row.student_email, **view(row),
                         "after_approval": is_later(lecture, row), "scanned": iso(came.get(row.student_email))}
                        for row in rows],
            "can_add": sorted(([email, name] for email, name in people.items() if email not in known),
                              key=lambda person: person[1].casefold())}


@router.post("/api/sessions/{session_id}/from-home")
def ask_from_home(session_id: int, body: CallNumber, user: auth.CurrentUser, db: auth.Db):
    """Works while the lecture is live, also after check-in closed: counting the room does not concern people at home."""
    lecture_for_member(db, session_id, user)
    require_student(user)
    if limits.is_over("call number", f"{session_id}:{user.email}", TRIES, TRIES_SECONDS):
        refuse(429, "TOO_MANY_TRIES", "Too many tries. Wait ten minutes or write to your lecturer")
    with write_lock(db):
        lecture = lecture_for_member(db, session_id, user)
        lecture.require_live()
        if scanned(db, lecture, user.email):
            refuse(409, "CHECKED_IN", "You are already checked in")
        row = find(db, lecture, user.email)
        if row and row.kind != "home":  # added by the lecturer, and removed after the approval
            refuse(409, "REMOVED", "Your lecturer already decided about you in this lecture. Talk to your lecturer")
        if row:
            return receipt(db, lecture, user.email)  # also a declined one: asking again does not change the decision
        if not hmac.compare_digest(call_number(lecture).encode(), body.number.strip().encode()):
            # Checked again here: many wrong numbers sent together would all pass the check before the lock.
            if limits.count_and_check("call number", f"{session_id}:{user.email}", TRIES, TRIES_SECONDS):
                refuse(429, "TOO_MANY_TRIES", "Too many tries. Wait ten minutes or write to your lecturer")
            refuse(400, "WRONG_NUMBER", "That is not the number of this lecture. Ask your lecturer to say it again")
        db.add(models.AttendanceException(session_id=session_id, student_email=user.email, student_name=user.name, kind="home"))
        db.flush()
        result = receipt(db, lecture, user.email)
    hub.publish(session_id)
    return result


@router.post("/api/sessions/{session_id}/exceptions")
def add_exception(session_id: int, body: Addition, user: auth.CurrentUser, db: auth.Db):
    """Also after the approval and after the lecture. Before this, correcting one student meant deleting every check-in."""
    email = body.email.strip().lower()
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        name = dict(lecture.class_list.people).get(email) if lecture.class_list else None
        if not name:  # also somebody who joined the course after the approval
            enrolled = db.query(models.StudentCourse).filter_by(course_id=lecture.course_id, student_email=email).first()
            person = db.query(models.User).filter_by(email=email).first()
            name = enrolled and (person.name if person else email)
        require(name, 404, "This student was not in the course at this lecture")
        if scanned(db, lecture, email):
            refuse(409, "CHECKED_IN", "This student already checked in")
        row = find(db, lecture, email)
        if row and row.kind != "home":
            if row.status != "declined":
                refuse(409, "ADDED", "This student is already on the list")
            if row.kind != body.kind:  # the approved comparison counted this student with the first reason
                was = "arrived late" if row.kind == "late" else "without a working phone"
                refuse(409, "KIND_APPROVED", f"The approved list has this student as {was}. Add them again with that reason")
            row.status, row.decided_at = "accepted", models.utcnow()  # removed after the approval, and now back as it was
        elif row:  # asked from home, but the lecturer saw them in the room
            db.delete(row)
            db.flush()
        if not row or row.kind == "home":
            now = models.utcnow()
            db.add(models.AttendanceException(session_id=session_id, student_email=email, student_name=name[:100],
                                              kind=body.kind, status="accepted", created_at=now, decided_at=now))
    hub.publish(session_id)
    return {"message": "Added"}


@router.post("/api/sessions/{session_id}/exceptions/decide")
def decide(session_id: int, body: Decision, user: auth.CurrentUser, db: auth.Db):
    """A decision can be changed later. The student sees it, and hears about it once."""
    wanted = "accepted" if body.accept else "declined"
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        rows = db.query(models.AttendanceException).filter(
            models.AttendanceException.session_id == session_id, models.AttendanceException.kind == "home",
            models.AttendanceException.id.in_(body.ids), models.AttendanceException.status != wanted,
            models.AttendanceException.student_email.not_in(
                db.query(models.AttendanceRecord.student_email).filter_by(session_id=session_id))).all()
        for row in rows:
            row.status, row.decided_at = wanted, models.utcnow()
        notify(db, {row.student_email for row in rows} & set(course_members(db, lecture.course_id)), lecture.course_id, "attendance",
               "Attendance from home accepted" if body.accept else "Attendance from home not accepted",
               lecture_title(lecture), "session", session_id)
        result = {"changed": len(rows)}
    hub.publish(session_id)
    return result


@router.delete("/api/sessions/{session_id}/exceptions/{exception_id}")
def remove_exception(session_id: int, exception_id: int, user: auth.CurrentUser, db: auth.Db):
    """Only what the lecturer added. A request of a student is declined, so the student sees an answer.

    An entry that was there at the approval stays, marked as removed: the student is absent again, and the numbers that
    were compared with the headcount do not change."""
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        row = db.get(models.AttendanceException, exception_id)
        require(row and row.session_id == session_id and row.kind != "home", 404, "This entry no longer exists")
        if lecture.approved_at and not is_later(lecture, row):
            row.status, row.decided_at = "declined", models.utcnow()
        else:
            db.delete(row)
    hub.publish(session_id)
    return {"message": "Removed"}
