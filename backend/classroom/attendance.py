"""Lectures, the rotating check-in QR and the lecturer's approval. The files are in attendance_report.py."""
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, StrictInt

from backend.accounts import auth, limits, sandbox
from backend.core import config, hub, invites, models
from backend.classroom import count, example, exceptions, media, runner
from backend.classroom.room_check import RoomCheck
from backend.classroom.rotating_code import RotatingCode
from backend.core.example_texts import TEXTS
from backend.core.common import (course_members, CourseRef, find_course, is_lecturer, iso, Language,
                                 lecture_for_lecturer, lecture_for_member, lecturer_course,
                                 notify, one_at_a_time, refuse, require, write_lock)

router = APIRouter(tags=["lectures and attendance"])
WRONG_CODES, WRONG_SECONDS = 20, 300  # nobody types so many by mistake


class NewLecture(CourseRef):
    language: Language = "en"  # of the sample slides on a public test site


class LectureName(BaseModel):
    title: str = Field(max_length=200)


class Restart(BaseModel):
    round: int | None = None  # the round the lecturer saw, so an old question cannot delete a newer round


class QrControl(BaseModel):
    enabled: bool


class Scan(BaseModel):
    session_id: int
    qr_code: str = Field(min_length=1, max_length=40)


class Headcount(BaseModel):
    people: StrictInt = Field(ge=0, le=1000)


class Approval(BaseModel):
    approve_mismatch: bool = False


# ---- Lectures ----
def open_prep(db, course_id: str) -> models.Prep | None:
    return db.query(models.Prep).filter_by(course_id=course_id, is_open=True).order_by(models.Prep.id.desc()).first()


def attach_prep(db, course_id: str, session_id: int):
    """Called inside the transaction that starts a lecture: the open preparation belongs to that lecture now."""
    prep = open_prep(db, course_id)
    if prep:
        prep.is_open, prep.session_id = False, session_id


def add_sample_slides(db, session_id: int, words):
    """Visitors cannot upload, so a public lecture gets its slides here. Also after a render that failed."""
    try:
        with one_at_a_time("sample slides", session_id):
            lecture = db.get(models.Session, session_id, populate_existing=True)
            if lecture and not lecture.slide_count:
                count = media.save_deck(session_id, words.slides.name, words.slides.read_bytes())
                lecture.slide_count, lecture.slide, lecture.max_slide = count, 1, 1
                db.commit()
    except HTTPException as error:
        if error.status_code != 409:  # 409: another visitor started the same lecture and its slides are on the way
            raise
    hub.publish(session_id)


@router.post("/api/sessions/start")
def start_lecture(body: NewLecture, user: auth.CurrentUser, db: auth.Db):
    public, deleted, ended = invites.is_open(user.email), [], []
    with write_lock(db):  # two quick clicks must not start two lectures
        course = lecturer_course(db, body.course_id, user)
        if public:  # a course of a visitor keeps its own plan, and only the sample course is filled again
            deleted, ended = sandbox.tidy(db, course.course_id, keep=example.TITLES, finish=runner.finish)
            if course.course_id == invites.COURSE:
                example.clean(db, course.course_id)
                example.restore_plan(db, course.course_id)
                example.plan_next_class(db, course.course_id)
        lecture = db.query(models.Session).filter_by(course_id=course.course_id, is_active=True).first()
        already_active = lecture is not None
        if not lecture:
            lecture = models.Session(course_id=course.course_id)
            db.add(lecture)
            db.flush()
            attach_prep(db, course.course_id, lecture.id)
            runner.take_drafts(db, lecture)
            notify(db, course_members(db, course.course_id), course.course_id, "new_session",
                   "New lecture started", "A live lecture is now available in your course", "session", lecture.id)
        result = {"session_id": lecture.id, "course_id": course.course_id, "already_active": already_active}
    for lecture_id in deleted:
        media.remove(lecture_id)
    for lecture_id in deleted + ended:
        hub.publish(lecture_id)
    if public:
        add_sample_slides(db, result["session_id"], TEXTS[body.language])
    return result


@router.get("/api/sessions/{session_id}/status")
def lecture_status(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    checked_in = db.query(models.AttendanceRecord).filter_by(session_id=session_id, student_email=user.email).first()
    return {"session_id": lecture.id, "course_id": lecture.course_id,
            "course_title": find_course(db, lecture.course_id).title,
            "role": "lecturer" if is_lecturer(db, lecture, user) else "student",
            "title": lecture.title, "is_active": lecture.is_active,
            "attendance_open": lecture.check_in_open, "attendance_approved": lecture.approved_at is not None,
            "checked_in": checked_in is not None, "slide": lecture.slide, "slide_count": lecture.slide_count,
            "my_attendance": exceptions.receipt(db, lecture, user.email) if user.role == "student" else None,
            "zoom_url": lecture.zoom_url, "started_at": iso(lecture.started_at), "ended_at": iso(lecture.ended_at)}


@router.patch("/api/sessions/{session_id}")
def rename_lecture(session_id: int, body: LectureName, user: auth.CurrentUser, db: auth.Db):
    """An empty name goes back to the default "Lecture #<id>"."""
    title = body.title.strip() or None
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        if {lecture.title, title} & set(example.TITLES):  # the example is found by its titles
            sandbox.keep_sample(user, lecture.course_id)
        lecture.title = title
    hub.publish(session_id)
    return {"session_id": session_id, "title": title}


@router.delete("/api/sessions/{session_id}")
def delete_lecture(session_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        if lecture.is_active:
            refuse(409, "LIVE", "End the lecture before deleting it")
        if lecture.title in example.TITLES:
            sandbox.keep_sample(user, lecture.course_id)
        db.query(models.Notification).filter_by(target_type="session", target_id=session_id).delete(
            synchronize_session=False)
        db.delete(lecture)
    media.remove(session_id)
    hub.publish(session_id)
    return {"message": "Lecture deleted", "session_id": session_id}


# ---- Rotating QR ----
def qr_payload(lecture, request: Request) -> dict:
    if not lecture.check_in_open:
        return {"qr_enabled": False}
    now = time.time()
    rotating = RotatingCode(lecture.id)
    code = rotating.at(now)
    base = (config.public_url() or str(request.base_url)).rstrip("/")
    # After "#" the code stays in the browser: it reaches no server log and no Referer header.
    return {"qr_enabled": True, "qr_code": code, "qr_text": f"{base}/#checkin={lecture.id}.{code[3:]}",
            "expires_in_seconds": rotating.seconds_left(now), "period_seconds": rotating.SECONDS}


@router.get("/api/sessions/{session_id}/qr")
def current_qr(session_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Lecturer only. A student who could read the code here could check in from home."""
    return qr_payload(lecture_for_lecturer(db, session_id, user), request)


@router.post("/api/sessions/{session_id}/qr-control")
def control_qr(session_id: int, body: QrControl, request: Request, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.open_check_in() if body.enabled else lecture.close_check_in()
        result = qr_payload(lecture, request)
    hub.publish(session_id)
    return result


@router.post("/api/attendance/scan")
def scan(body: Scan, request: Request, user: auth.CurrentUser, db: auth.Db):
    if user.role != "student":
        refuse(403, "NOT_STUDENT", "Only students check in. You are signed in as a lecturer")
    # A public test account belongs to every visitor, so one visitor must not lock the others out.
    who = f"{user.email} {limits.client_address(request)}" if invites.is_open(user.email) else user.email
    if limits.is_over("wrong QR code", who, WRONG_CODES, WRONG_SECONDS):
        refuse(429, "TOO_MANY_TRIES", "Too many wrong codes. Wait a few minutes or ask your lecturer")
    # The lock makes parallel scans of one student, and a scan during approval, run one after the other.
    # The unique constraint on (lecture, student) is the final guard.
    with write_lock(db):
        lecture = db.get(models.Session, body.session_id)
        require(lecture, 404, "Lecture not found")
        if not db.query(models.StudentCourse).filter_by(course_id=lecture.course_id,
                                                        student_email=user.email).first():
            refuse(403, "NOT_ENROLLED", "Join this course before checking in")
        record = db.query(models.AttendanceRecord).filter_by(session_id=lecture.id, student_email=user.email).first()
        if record:  # say so even if the code has rotated or check-in has closed since
            return {"status": "already", "time": iso(record.timestamp), "message": "You are already checked in"}
        if not lecture.check_in_open:
            refuse(409, "CLOSED", "Check-in is closed. Ask your lecturer")
        if not RotatingCode(lecture.id).accepts(body.qr_code.strip(), time.time()):
            limits.count_and_check("wrong QR code", who, WRONG_CODES, WRONG_SECONDS)
            refuse(400, "QR_EXPIRED", "This code has expired. Scan the code on the screen now")
        now = models.utcnow()
        exceptions.forget_scanned(db, lecture, user.email)
        db.add(models.AttendanceRecord(session_id=lecture.id, student_email=user.email, student_name=user.name,
                                       timestamp=now))
    hub.publish(body.session_id)
    return {"status": "checked_in", "time": iso(now), "message": "You are checked in"}


# ---- Cross-check, approval and end of the lecture ----
def enrolled_now(db, course_id: str) -> dict[str, str]:
    return {email: name or email for email, name in
            db.query(models.StudentCourse.student_email, models.User.name)
            .outerjoin(models.User, models.User.email == models.StudentCourse.student_email)
            .filter(models.StudentCourse.course_id == course_id)}


def check_in_count(db, session_id: int) -> int:
    return db.query(models.AttendanceRecord).filter_by(session_id=session_id).count()


def room_check(db, lecture) -> RoomCheck:
    no_phone = exceptions.without_phone(lecture)
    return RoomCheck(check_in_count(db, lecture.id) + no_phone, lecture.headcount, no_phone, exceptions.late(lecture))


def approve_list(db, lecture, allow_mismatch: bool) -> dict:
    """Inside the open transaction. The report keeps the class list of this moment, whoever joins or leaves later."""
    check = room_check(db, lecture)
    lecture.approve_attendance(check, models.ClassList(people=sorted(enrolled_now(db, lecture.course_id).items())), allow_mismatch)
    return check.as_dict()


@router.get("/api/sessions/{session_id}/live-state")
def live_state(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    records = (db.query(models.AttendanceRecord).filter_by(session_id=session_id)
               .order_by(models.AttendanceRecord.timestamp.desc(), models.AttendanceRecord.id.desc()).all())
    approved = lecture.approved_at is not None
    # After the approval these are the students of the report, whoever joined or left later.
    people = dict(lecture.class_list.people) if lecture.class_list else enrolled_now(db, lecture.course_id)
    photo = None
    if lecture.photo_counts:
        photo = {**count.summarize(lecture.photo_counts), "counted_at": iso(lecture.photo_counted_at)}
    return {"session_id": session_id, "is_active": lecture.is_active, "qr_enabled": lecture.check_in_open,
            "attendance_round": lecture.attendance_round,
            "checked_in_count": len(records), "student_count": len(people),
            "students": [{"name": r.student_name, "email": r.student_email, "time": iso(r.timestamp)}
                         for r in records],
            "photo": photo, "headcount": lecture.headcount,
            "crosscheck": room_check(db, lecture).as_dict(),
            "exceptions": exceptions.lecturer_view(lecture, people, {r.student_email: r.timestamp for r in records}),
            "attendance_approved": approved, "approved_at": iso(lecture.approved_at),
            "approved_with_discrepancy": lecture.approved_with_discrepancy, "report_ready": approved,
            "class_list_saved": lecture.class_list is not None}


@router.post("/api/sessions/{session_id}/headcount")
def set_headcount(session_id: int, body: Headcount, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.count_people(body.people)
        check = room_check(db, lecture).as_dict()
    hub.publish(session_id)
    return {"headcount": body.people, "crosscheck": check}


@router.post("/api/sessions/{session_id}/approve")
def approve_attendance(session_id: int, body: Approval, user: auth.CurrentUser, db: auth.Db):
    """The lecture stays live; only check-in is finished."""
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        check = approve_list(db, lecture, body.approve_mismatch)
        result = {"approved_at": iso(lecture.approved_at),
                  "approved_with_discrepancy": lecture.approved_with_discrepancy, "crosscheck": check}
    hub.publish(session_id)
    return result


@router.post("/api/sessions/{session_id}/reset-attendance")
def reset_attendance(session_id: int, request: Request, user: auth.CurrentUser, db: auth.Db, body: Restart | None = None):
    """Start a new check-in round in the same live lecture. Questions and polls stay."""
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.require_live()
        if body and body.round not in (None, lecture.attendance_round):
            refuse(409, "ROUND_CHANGED", "Attendance was already restarted. Nothing was deleted")
        db.query(models.AttendanceRecord).filter_by(session_id=session_id).delete(synchronize_session=False)
        db.query(models.AttendanceException).filter_by(session_id=session_id).delete(synchronize_session=False)
        lecture.restart_attendance()
        result = qr_payload(lecture, request)
    hub.publish(session_id)
    return result


@router.post("/api/sessions/{session_id}/close")
def close_lecture(session_id: int, body: Approval, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.require_live()
        check = approve_list(db, lecture, body.approve_mismatch)
        runner.finish(db, lecture)
        lecture.end()
        result = {"session_id": session_id, "checked_in_count": check_in_count(db, session_id), "headcount": lecture.headcount,
                  "approved_with_discrepancy": lecture.approved_with_discrepancy, "crosscheck": check}
    hub.publish(session_id)
    return result
