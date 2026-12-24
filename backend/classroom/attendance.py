"""Lectures, the rotating check-in QR, the lecturer's approval and the attendance report."""
import csv
import hmac
import io
import time
from datetime import timedelta
from typing import Annotated

import openpyxl
from fastapi import APIRouter, HTTPException, Query, Request, Response
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from pydantic import BaseModel, Field, StrictInt

from backend.accounts import auth, sandbox
from backend.core import config, hub, invites, models
from backend.classroom import count, example, media
from backend.core.common import (course_members, CourseRef, find_course, is_lecturer, iso,
                                 lecture_for_lecturer, lecture_for_member, lecture_title, lecturer_course,
                                 notify, one_at_a_time, refuse, require, require_live, write_lock)

router = APIRouter(tags=["lectures and attendance"])
QR_SECONDS = 10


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


def require_unapproved(lecture):
    if lecture.approved_at:
        refuse(409, "APPROVED", "Attendance is already approved. Restart attendance to change it")


def attendance_open(lecture) -> bool:
    return lecture.is_active and lecture.attendance_open and lecture.approved_at is None


# ---- Lectures ----
def open_prep(db, course_id: str) -> models.Prep | None:
    return db.query(models.Prep).filter_by(course_id=course_id, is_open=True).order_by(models.Prep.id.desc()).first()


def attach_prep(db, course_id: str, session_id: int):
    """Called inside the transaction that starts a lecture: the open preparation belongs to that lecture now."""
    prep = open_prep(db, course_id)
    if prep:
        prep.is_open, prep.session_id = False, session_id


def add_sample_slides(db, session_id: int):
    """Visitors cannot upload, so a public lecture gets its slides here. Also after a render that failed."""
    try:
        with one_at_a_time("sample slides", session_id):
            lecture = db.get(models.Session, session_id, populate_existing=True)
            if lecture and not lecture.slide_count:
                count = media.save_deck(session_id, "demo.pdf", sandbox.SAMPLE_SLIDES.read_bytes())
                lecture.slide_count, lecture.slide, lecture.max_slide = count, 1, 1
                db.commit()
    except HTTPException as error:
        if error.status_code != 409:  # 409: another visitor started the same lecture and its slides are on the way
            raise
    hub.publish(session_id)


@router.post("/api/sessions/start")
def start_lecture(body: CourseRef, user: auth.CurrentUser, db: auth.Db):
    public, deleted, ended = invites.is_open(user.email), [], []
    with write_lock(db):  # two quick clicks must not start two lectures
        course = lecturer_course(db, body.course_id, user)
        if public:
            deleted, ended = sandbox.tidy(db, course.course_id, keep=example.TITLES)
            example.restore_plan(db, course.course_id)
        lecture = db.query(models.Session).filter_by(course_id=course.course_id, is_active=True).first()
        already_active = lecture is not None
        if not lecture:
            lecture = models.Session(course_id=course.course_id)
            db.add(lecture)
            db.flush()
            attach_prep(db, course.course_id, lecture.id)
            notify(db, course_members(db, course.course_id), course.course_id, "new_session",
                   "New lecture started", "A live lecture is now available in your course", "session", lecture.id)
        result = {"session_id": lecture.id, "course_id": course.course_id, "already_active": already_active}
    for lecture_id in deleted:
        media.remove(lecture_id)
    for lecture_id in deleted + ended:
        hub.publish(lecture_id)
    if public:
        add_sample_slides(db, result["session_id"])
    return result


@router.get("/api/sessions/{session_id}/status")
def lecture_status(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    checked_in = db.query(models.AttendanceRecord).filter_by(session_id=session_id, student_email=user.email).first()
    return {"session_id": lecture.id, "course_id": lecture.course_id,
            "course_title": find_course(db, lecture.course_id).title,
            "role": "lecturer" if is_lecturer(db, lecture, user) else "student",
            "title": lecture.title, "is_active": lecture.is_active,
            "attendance_open": attendance_open(lecture), "attendance_approved": lecture.approved_at is not None,
            "checked_in": checked_in is not None, "slide": lecture.slide, "slide_count": lecture.slide_count,
            "zoom_url": lecture.zoom_url, "started_at": iso(lecture.started_at), "ended_at": iso(lecture.ended_at)}


@router.patch("/api/sessions/{session_id}")
def rename_lecture(session_id: int, body: LectureName, user: auth.CurrentUser, db: auth.Db):
    """An empty name goes back to the default "Lecture #<id>"."""
    title = body.title.strip() or None
    with write_lock(db):
        lecture_for_lecturer(db, session_id, user).title = title
    hub.publish(session_id)
    return {"session_id": session_id, "title": title}


@router.delete("/api/sessions/{session_id}")
def delete_lecture(session_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        if lecture.is_active:
            refuse(409, "LIVE", "End the lecture before deleting it")
        db.query(models.Notification).filter_by(target_type="session", target_id=session_id).delete(
            synchronize_session=False)
        db.delete(lecture)
    media.remove(session_id)
    hub.publish(session_id)
    return {"message": "Lecture deleted", "session_id": session_id}


# ---- Rotating QR ----
def qr_at(session_id: int, slot: int) -> str:
    """The code of one 10-second slot. Nothing is stored: the server can always compute it again."""
    digest = hmac.digest(auth.key(), f"qr:{session_id}:{slot}".encode(), "sha256")
    return f"QR-{int.from_bytes(digest[:8], 'big') % 10**8:08d}"


def qr_is_valid(session_id: int, code: str) -> bool:
    """The previous slot is accepted too, for scanning and network delay: a code lives at most 20 seconds."""
    slot = int(time.time() // QR_SECONDS)
    return any(hmac.compare_digest(qr_at(session_id, s).encode(), code.encode()) for s in (slot, slot - 1))


def qr_payload(lecture, request: Request) -> dict:
    if not attendance_open(lecture):
        return {"qr_enabled": False}
    now = time.time()
    code = qr_at(lecture.id, int(now // QR_SECONDS))
    base = (config.public_url() or str(request.base_url)).rstrip("/")
    # After "#" the code stays in the browser: it reaches no server log and no Referer header.
    return {"qr_enabled": True, "qr_code": code, "qr_text": f"{base}/#checkin={lecture.id}.{code[3:]}",
            "expires_in_seconds": round(QR_SECONDS - now % QR_SECONDS, 2), "period_seconds": QR_SECONDS}


@router.get("/api/sessions/{session_id}/qr")
def current_qr(session_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Lecturer only. A student who could read the code here could check in from home."""
    return qr_payload(lecture_for_lecturer(db, session_id, user), request)


@router.post("/api/sessions/{session_id}/qr-control")
def control_qr(session_id: int, body: QrControl, request: Request, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        require_live(lecture)
        if body.enabled:
            require_unapproved(lecture)
        lecture.attendance_open = body.enabled
        result = qr_payload(lecture, request)
    hub.publish(session_id)
    return result


@router.post("/api/attendance/scan")
def scan(body: Scan, user: auth.CurrentUser, db: auth.Db):
    if user.role != "student":
        refuse(403, "NOT_STUDENT", "Only students check in. You are signed in as a lecturer")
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
        if not attendance_open(lecture):
            refuse(409, "CLOSED", "Check-in is closed. Ask your lecturer")
        if not qr_is_valid(lecture.id, body.qr_code.strip()):
            refuse(400, "QR_EXPIRED", "This code has expired. Scan the code on the screen now")
        now = models.utcnow()
        db.add(models.AttendanceRecord(session_id=lecture.id, student_email=user.email, student_name=user.name,
                                       timestamp=now))
    hub.publish(body.session_id)
    return {"status": "checked_in", "time": iso(now), "message": "You are checked in"}


# ---- Cross-check, approval and end of the lecture ----
def crosscheck(scanned: int, people: int | None) -> dict:
    """Compare check-ins with the lecturer's own headcount. Photo estimates never enter here."""
    if people is None:
        status, message = "no_count", "Count the students in the room, without yourself, and type the number."
    elif scanned > people:
        status = "more_checkins"
        message = (f"{scanned} checked in but {people} {"student was" if people == 1 else "students were"} counted. "
                   "Restart attendance, count again, or approve with the discrepancy noted.")
    elif people > scanned:
        status = "more_people"
        missing = people - scanned
        message = (f"{people} {"student" if people == 1 else "students"} counted, {scanned} checked in. "
                   f"{missing} {'student' if missing == 1 else 'students'} did not check in.")
    else:
        status, message = "match", f"{scanned} {'check-in matches' if scanned == 1 else 'check-ins match'} the headcount."
    return {"status": status, "scanned": scanned, "people": people,
            "difference": None if people is None else abs(scanned - people), "message": message}


def check_in_count(db, session_id: int) -> int:
    return db.query(models.AttendanceRecord).filter_by(session_id=session_id).count()


def approve_list(db, lecture, approve_mismatch: bool) -> dict:
    """Approve inside the open transaction. An existing approval is kept as it is."""
    check = crosscheck(check_in_count(db, lecture.id), lecture.headcount)
    if lecture.approved_at:
        return check
    uncounted = check["status"] == "no_count" and check["scanned"] > 0  # an empty list needs no headcount
    mismatch = check["status"] == "more_checkins"
    if uncounted and not approve_mismatch:
        refuse(409, "NO_HEADCOUNT", "Type how many students are in the room before approving")
    if mismatch and not approve_mismatch:
        refuse(409, "MORE_CHECKINS", check["message"])
    lecture.attendance_open = False
    lecture.photo_token = None
    lecture.approved_at = models.utcnow()
    lecture.approved_with_discrepancy = uncounted or mismatch
    return check


@router.get("/api/sessions/{session_id}/live-state")
def live_state(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    records = (db.query(models.AttendanceRecord).filter_by(session_id=session_id)
               .order_by(models.AttendanceRecord.timestamp.desc(), models.AttendanceRecord.id.desc()).all())
    approved = lecture.approved_at is not None
    photo = None
    if lecture.photo_counts:
        photo = {**count.summarize(lecture.photo_counts), "counted_at": iso(lecture.photo_counted_at)}
    return {"session_id": session_id, "is_active": lecture.is_active, "qr_enabled": attendance_open(lecture),
            "attendance_round": lecture.attendance_round,
            "checked_in_count": len(records), "student_count": len(course_members(db, lecture.course_id)),
            "students": [{"name": r.student_name, "email": r.student_email, "time": iso(r.timestamp)}
                         for r in records],
            "photo": photo, "headcount": lecture.headcount,
            "crosscheck": crosscheck(len(records), lecture.headcount),
            "attendance_approved": approved, "approved_at": iso(lecture.approved_at),
            "approved_with_discrepancy": lecture.approved_with_discrepancy, "report_ready": approved}


@router.post("/api/sessions/{session_id}/headcount")
def set_headcount(session_id: int, body: Headcount, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        require_live(lecture)
        require_unapproved(lecture)
        lecture.headcount = body.people
        lecture.attendance_open = False  # late scans must not change what was just counted
        check = crosscheck(check_in_count(db, session_id), body.people)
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
        require_live(lecture)
        if body and body.round not in (None, lecture.attendance_round):
            refuse(409, "ROUND_CHANGED", "Attendance was already restarted. Nothing was deleted")
        db.query(models.AttendanceRecord).filter_by(session_id=session_id).delete(synchronize_session=False)
        lecture.photo_counts = lecture.photo_counted_at = lecture.headcount = lecture.approved_at = None
        lecture.approved_with_discrepancy = False
        lecture.attendance_open = True
        lecture.attendance_round += 1
        result = qr_payload(lecture, request)
    hub.publish(session_id)
    return result


@router.post("/api/sessions/{session_id}/close")
def close_lecture(session_id: int, body: Approval, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        require_live(lecture)
        check = approve_list(db, lecture, body.approve_mismatch)
        lecture.is_active = lecture.attendance_open = False
        lecture.ended_at = models.utcnow()
        db.query(models.Poll).filter_by(session_id=session_id, closes_at=None).update(
            {models.Poll.is_active: False}, synchronize_session=False)
        result = {"session_id": session_id, "checked_in_count": check["scanned"], "headcount": lecture.headcount,
                  "approved_with_discrepancy": lecture.approved_with_discrepancy, "crosscheck": check}
    hub.publish(session_id)
    return result


# ---- Report ----
def safe_cell(text: str) -> str:
    """Excel runs text that starts with one of these characters as a formula. A leading ' keeps it text."""
    text = ILLEGAL_CHARACTERS_RE.sub("", text)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text


def local_time(moment, offset: int) -> str:
    """The database keeps UTC. offset is minutes east of UTC, sent by the lecturer's browser."""
    return f"{moment + timedelta(minutes=offset):%Y-%m-%d %H:%M:%S}"


def zone_name(offset: int) -> str:
    hours, minutes = divmod(abs(offset), 60)
    return f"UTC{'-' if offset < 0 else '+'}{hours:02d}:{minutes:02d}" if offset else "UTC"


def report_rows(db, lecture, offset: int) -> list[list[str]]:
    """The whole roster, plus students who checked in and were later removed from the course."""
    people = {email: (name or email, "", "Absent") for email, name in
              db.query(models.StudentCourse.student_email, models.User.name)
              .outerjoin(models.User, models.User.email == models.StudentCourse.student_email)
              .filter(models.StudentCourse.course_id == lecture.course_id)}
    for record in lecture.attendance_records:
        people[record.student_email] = (record.student_name, local_time(record.timestamp, offset), "Present")
    rows = sorted(([name, email, checked_in, status] for email, (name, checked_in, status) in people.items()),
                  key=lambda row: (row[0].casefold(), row[1]))
    return [["Student Name", "Institutional Email", f"Check-in time ({zone_name(offset)})", "Status"],
            *([safe_cell(cell) for cell in row] for row in rows)]


def lecture_rows(db, lecture, offset: int) -> list[list]:
    """The second sheet: what the list was compared with, and when it was approved."""
    checked_in = check_in_count(db, lecture.id)
    students = db.query(models.StudentCourse).filter_by(course_id=lecture.course_id).count()
    different = lecture.approved_with_discrepancy or lecture.headcount not in (None, checked_in)
    return [["Detail", "Value"],
            ["Course", safe_cell(find_course(db, lecture.course_id).title)],
            ["Lecture", safe_cell(lecture_title(lecture))],
            [f"Date ({zone_name(offset)})", local_time(lecture.started_at, offset)],
            ["Headcount", "Not counted" if lecture.headcount is None else lecture.headcount],
            ["Check-ins", checked_in],
            ["Students in the course", students],
            [f"Approved at ({zone_name(offset)})", local_time(lecture.approved_at, offset)],
            ["Approved with a difference", "Yes" if different else "No"]]


def fill_sheet(sheet, rows, widths):
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "A2"
    for column, width in zip("ABCD", widths):
        sheet.column_dimensions[column].width = width


@router.get("/api/sessions/{session_id}/attendance-report")
def attendance_report(session_id: int, user: auth.CurrentUser, db: auth.Db, format: str = "xlsx",
                      utc_offset: Annotated[int, Query(ge=-840, le=840)] = 0):
    lecture = lecture_for_lecturer(db, session_id, user)
    require(format in ("xlsx", "csv"), 422, "Choose xlsx or csv")
    if not lecture.approved_at:
        refuse(409, "NOT_APPROVED", "Approve the attendance list before downloading it")
    rows = report_rows(db, lecture, utc_offset)
    if format == "csv":
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        content, mime = text.getvalue().encode("utf-8-sig"), "text/csv"  # the BOM makes Excel show Hebrew
    else:
        workbook = openpyxl.Workbook()
        workbook.active.title = "Attendance Report"
        fill_sheet(workbook.active, rows, (28, 34, 30, 12))
        fill_sheet(workbook.create_sheet("Lecture"), lecture_rows(db, lecture, utc_offset), (32, 44))
        file = io.BytesIO()
        workbook.save(file)
        content, mime = file.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="attendance_lecture_{session_id}.{format}"'})
