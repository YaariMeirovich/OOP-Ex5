"""The live lecture: WebSocket, synchronized slides, the anonymous "I'm lost" signal and the Zoom link."""
import asyncio
import hashlib
import hmac
import secrets
from collections import Counter
from threading import Lock
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, limits
from backend.core import config, hub, invites, models
from backend.classroom import attendance, discussion, media, runner
from backend.core.common import (is_lecturer, lecture_for_lecturer, lecture_for_member, MIN_GROUP,
                                 no_paid_service, one_at_a_time, require, require_live, require_student,
                                 write_lock)
from backend.core.database import SessionLocal
from backend.homework import uploads

router = APIRouter(tags=["live lecture"])
RECHECK_SECONDS = 15
# "I'm lost" lives only in memory and is keyed by an HMAC with a random key of this process,
# so neither the database nor any response can tell who pressed it. The database keeps one number per
# slide, the largest group lost at the same time, for the lecturer's review after class.
_pulse_key = secrets.token_bytes(32)
_lost: dict[int, set[bytes]] = {}
_ready: dict[int, int] = {}  # lecture -> the slide where 3 were lost, so "Check this slide" stays until the slide changes
_resets: Counter[int] = Counter()  # grows when the lecturer clears the signals, so the phones reset their button
_pulse_lock = Lock()  # a tap and a slide change happen one after the other, so a tap belongs to one slide


def pulse_id(session_id: int, email: str) -> bytes:
    return hmac.digest(_pulse_key, f"{session_id}:{email}".encode(), "sha256")


def forget(session_ids, email: str):
    """A student who left the course no longer counts as lost."""
    with _pulse_lock:
        for session_id in session_ids:
            _lost.get(session_id, set()).discard(pulse_id(session_id, email))


def clear_signals(session_id: int):
    """The slide changed or it is clear now."""
    _lost.pop(session_id, None)
    _ready.pop(session_id, None)


def settle(session_id: int, clear: bool):
    """The lecturer decided about the slide on the screen. The caller holds _pulse_lock."""
    _ready.pop(session_id, None)
    if clear:
        _lost.pop(session_id, None)
        _resets[session_id] += 1


# ---- State sent to every open screen ----
def revision(*values) -> str:
    return hashlib.sha256(repr(values).encode()).hexdigest()[:12]


def snapshot(session_id: int) -> dict | None:
    with SessionLocal() as db:
        lecture = db.get(models.Session, session_id)
        if not lecture:
            clear_signals(session_id)
            return None
        if not lecture.is_active:
            clear_signals(session_id)
        shared = {
            "session_id": lecture.id, "title": lecture.title, "course_title": lecture.course.title,
            "is_active": lecture.is_active, "slide": lecture.slide, "slide_count": lecture.slide_count,
            "max_slide": discussion.shown_slides(lecture),
            "zoom_url": lecture.zoom_url, "attendance_open": attendance.attendance_open(lecture),
            "attendance_approved": lecture.approved_at is not None, "attendance_round": lecture.attendance_round,
            # Says only that something changed. Times with microseconds go in, so nobody can guess names or numbers from it.
            "exceptions_rev": revision(*((row.id, row.status, row.created_at, row.decided_at) for row in lecture.exceptions)),
            "forum_rev": discussion.forum_revision(db, session_id),
            "summary_rev": revision(lecture.ai_summary, lecture.transcript_summary)}
        for_all, for_staff = runner.live_view(lecture)
        shared.update(for_all)
        rows = discussion.find_polls(db, session_id)
        polls = [discussion.poll_view(poll, staff=True) for poll in rows]
        # Never part of a poll, because students receive those: a new field there would reach them.
        checks = [discussion.check_view(poll) for poll in rows if poll.slide_check]
        can_check = lecture.is_active and _ready.get(session_id) == lecture.slide
        checked_in = db.query(models.AttendanceRecord).filter_by(session_id=session_id).count()
    counters = {"online": hub.online(session_id), "checked_in_count": checked_in}
    safe = [discussion.student_safe(poll) for poll in polls]
    return {"lecturer": {**shared, "polls": polls, **counters, "lost_count": len(_lost.get(session_id, ())),
                         "checks": checks, "can_check": can_check, **for_staff},
            "student": {**shared, "polls": safe, "signal_rev": _resets[session_id]},
            # Shown to the whole room: no names, comments or forum text.
            "projector": {**shared, **counters, "polls": [
                {name: value for name, value in poll.items() if not name.startswith("comments")} for poll in safe]}}


hub.snapshot = snapshot


# ---- WebSocket ----
def same_origin(ws: WebSocket) -> bool:
    """Browsers do not apply CORS to WebSockets, so the server must refuse other sites itself."""
    origin = ws.headers.get("origin")
    allowed = {ws.headers.get("host"), urlsplit(config.public_url()).netloc} - {None, ""}
    return not origin or urlsplit(origin).netloc in allowed


def admit(ws: WebSocket, session_id: int, view: str | None) -> tuple[str, str, dict]:
    """Checks sign-in and membership. Returns (email, login id, first message)."""
    with SessionLocal() as db:
        user = auth.identify(ws, db)
        lecture = lecture_for_member(db, session_id, user)
        role = "lecturer" if is_lecturer(db, lecture, user) else "student"
        if view:
            require(view == "projector" and role == "lecturer", 403, "The projector view is for the lecturer")
            role = "projector"
        checked_in = role == "student" and db.query(models.AttendanceRecord).filter_by(
            session_id=session_id, student_email=user.email).first() is not None
        lost = pulse_id(session_id, user.email) in _lost.get(session_id, ())
        return user.email, auth.read_token(ws)["jti"], {"type": "me", "role": role, "checked_in": checked_in,
                                                        "lost": lost}


async def until_closed(ws: WebSocket):
    """Clients only listen; anything they send is ignored."""
    try:
        while (await ws.receive())["type"] != "websocket.disconnect":
            pass
    except RuntimeError:
        pass  # closed by the server meanwhile


@router.websocket("/ws/sessions/{session_id}")
async def lecture_socket(ws: WebSocket, session_id: int, view: str | None = None):
    if not same_origin(ws):
        return await ws.close(code=1008)
    await ws.accept()
    client = closed = None
    try:
        email, login_id, me = await run_in_threadpool(admit, ws, session_id, view)
        address = limits.client_address(ws)
        if invites.is_open(email) and hub.crowded(address, me["role"]):
            return await ws.close(code=1013)  # the page tries again, and meanwhile asks every few seconds
        await ws.send_json(me)
        client = hub.Client(ws, email, me["role"], login_id, address)
        hub.join(session_id, client)
        closed = asyncio.create_task(until_closed(ws))
        while not (await asyncio.wait({closed}, timeout=RECHECK_SECONDS))[0]:
            # Covers an expired login or a lost message. Sign-out and removal are immediate through hub.kick.
            await run_in_threadpool(admit, ws, session_id, view)
            room = hub._rooms.get(session_id)
            if not room or client not in room.clients:  # the hub gave up on this connection
                return await ws.close(code=1011)
    except HTTPException as error:
        try:
            await ws.close(code=4000 + error.status_code)  # 4401, 4403, 4404
        except RuntimeError:
            pass  # already closed
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        if closed:
            closed.cancel()
        if client:
            hub.leave(session_id, client)


# ---- Slides ----
class SlideNumber(BaseModel):
    slide: int


class Lost(BaseModel):
    lost: bool
    slide: int | None = None  # the slide on the student's screen, to refuse a tap that arrives after a change


def check_upload(db, session_id: int, user):
    lecture_for_lecturer(db, session_id, user)
    db.close()  # the upload can take a while


@router.post("/api/sessions/{session_id}/slides", max_body_size=uploads.MAX_BODY)
async def upload_slides(session_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: file. The lecturer is checked before the upload is received."""
    await run_in_threadpool(check_upload, db, session_id, user)
    form = await uploads.read_form(request, media.MAX_DECK, 1, "The slides file is too large")
    try:
        files = uploads.form_files(form, "file")
        require(files, 400, "Choose a PDF or PPTX file")
        return await run_in_threadpool(save_slides, session_id, files[0], user, db)
    finally:
        await form.close()


def save_slides(session_id: int, file, user, db):
    lecture = lecture_for_lecturer(db, session_id, user)
    with one_at_a_time("slides", session_id):
        db.refresh(lecture)
        require(not lecture.slide_count, 409, "This lecture already has slides")
        db.commit()  # release the connection while rendering
        count = media.save_deck(session_id, file.filename, file.file.read(media.MAX_DECK + 1))
        lecture = db.get(models.Session, session_id, populate_existing=True)
        if not lecture:
            media.remove(session_id)
            raise HTTPException(404, "Lecture not found")
        lecture.slide_count, lecture.slide, lecture.max_slide = count, 1, 1
        db.commit()
    hub.publish(session_id)
    return {"slide_count": count}


@router.get("/api/sessions/{session_id}/slides/{number}")
def get_slide(session_id: int, number: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    require(1 <= number <= lecture.slide_count, 404, "Slide not found")
    discussion.require_shown(db, lecture, user, number)
    return media.slide_image(session_id, number)


@router.post("/api/sessions/{session_id}/slide")
def move_to_slide(session_id: int, body: SlideNumber, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    with _pulse_lock:
        db.refresh(lecture)
        require_live(lecture)
        require(1 <= body.slide <= lecture.slide_count, 400, "This lecture has no such slide")
        changed = lecture.slide != body.slide
        if changed:
            lecture.max_slide = max(discussion.shown_slides(lecture), body.slide)
            lecture.slide = body.slide
            db.commit()
            clear_signals(session_id)  # the signal is about one slide
    if changed:
        hub.publish(session_id)
    return {"slide": body.slide}


@router.get("/api/sessions/{session_id}/slide-summary")
def slide_summary(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    last = discussion.last_visible_slide(db, lecture, user)
    return {"slides": [{"slide": number, "text": text} for number, text in
                       enumerate(media.slide_texts(session_id)[:last], 1)], "method": "extractive"}


def remember_peak(db, session_id: int, slide: int, count: int):
    with write_lock(db):
        row = db.query(models.SlidePulse).filter_by(session_id=session_id, slide=slide).first()
        if not row:
            db.add(models.SlidePulse(session_id=session_id, slide=slide, peak=count))
        elif count > row.peak:
            row.peak = count


@router.post("/api/sessions/{session_id}/lost")
def signal_lost(session_id: int, body: Lost, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    require_student(user)
    student = pulse_id(session_id, user.email)
    with _pulse_lock:
        db.refresh(lecture)
        require_live(lecture)
        if body.slide is not None and body.slide != lecture.slide:
            # The slide change already cleared every signal, so only a new one has to be refused.
            require(not body.lost, 409, {"code": "SLIDE_CHANGED", "message": "The slide changed. Tap again if needed"})
            return {"lost": False}
        signals = _lost.setdefault(session_id, set())
        (signals.add if body.lost else signals.discard)(student)
        if body.lost and lecture.slide_count and len(signals) >= MIN_GROUP:
            remember_peak(db, session_id, lecture.slide, len(signals))
            _ready[session_id] = lecture.slide
    hub.publish(session_id)
    hub.tell(session_id, user.email, {"type": "lost", "lost": body.lost, "slide": lecture.slide})
    return {"lost": body.lost}


# ---- Zoom link ----
@router.post("/api/sessions/{session_id}/zoom")
def create_zoom_meeting(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    no_paid_service(user)
    require_live(lecture)
    with one_at_a_time("zoom", session_id):
        db.refresh(lecture)
        if lecture.zoom_url:
            return {"zoom_url": lecture.zoom_url}
        title = lecture.title or lecture.course.title
        db.commit()  # release the connection while waiting for Zoom
        meeting_id, url = media.create_meeting(title)
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.zoom_meeting_id, lecture.zoom_url = meeting_id, url
        db.commit()
    hub.publish(session_id)
    return {"zoom_url": url}
