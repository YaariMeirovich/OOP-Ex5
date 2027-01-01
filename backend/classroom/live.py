"""The live lecture: WebSocket, synchronized slides and the Zoom link."""
import asyncio
import hashlib
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, limits, sandbox
from backend.core import config, hub, invites, models
from backend.classroom import discussion, media, unclear
from backend.classroom import polls as poll_rules
from backend.core.common import (is_lecturer, lecture_for_lecturer, lecture_for_member,
                                 one_at_a_time, require, write_lock)
from backend.core.database import SessionLocal
from backend.services import uploads

router = APIRouter(tags=["live lecture"])
RECHECK_SECONDS = 15


# ---- State sent to every open screen ----
def revision(*values) -> str:
    return hashlib.sha256(repr(values).encode()).hexdigest()[:12]


def snapshot(session_id: int) -> dict | None:
    with SessionLocal() as db:
        lecture = db.get(models.Session, session_id)
        if not lecture:
            return None
        shared = {
            "session_id": lecture.id, "title": lecture.title, "number": lecture.number, "course_title": lecture.course.title,
            "is_active": lecture.is_active, "slide": lecture.slide, "slide_count": lecture.slide_count,
            "slides_rev": media.deck_revision(lecture.id) if lecture.slide_count else "",
            "max_slide": lecture.furthest_slide,
            "zoom_url": lecture.zoom_url, "attendance_open": lecture.check_in_open,
            "attendance_approved": lecture.approved_at is not None, "attendance_round": lecture.attendance_round,
            # Says only that something changed. Times with microseconds go in, so nobody can guess names or numbers from it.
            "exceptions_rev": revision(*((row.id, row.status, row.created_at, row.decided_at) for row in lecture.exceptions),
                                       db.query(models.StudentCourse).filter_by(course_id=lecture.course_id).count()),
            "forum_rev": discussion.forum_revision(db, session_id),
            "summary_rev": revision(lecture.ai_summary, lecture.transcript_summary)}
        polls = [poll_rules.poll_view(poll) for poll in poll_rules.find_polls(db, session_id)]
        voters = poll_rules.voters_now(db, session_id)
        lost = unclear.lost_now(db, lecture)
        checked_in = db.query(models.AttendanceRecord).filter_by(session_id=session_id).count()
    counters = {"online": hub.online(session_id), "checked_in_count": checked_in}
    safe = [poll_rules.student_safe(poll) for poll in polls]
    groups = {}  # the polls somebody voted in -> what these students see: also the results of these polls
    for voted in set(voters.values()):
        groups[voted] = {**shared, "polls": [poll_rules.student_safe(poll, voted=poll["poll_id"] in voted) for poll in polls]}
    return {**{email: groups[voted] for email, voted in voters.items()},
            "lecturer": {**shared, "polls": polls, **counters, **lost},
            "student": {**shared, "polls": safe},
            # Shown to the whole room: no names, comments or forum text, and no results before the voting closes.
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
        return user.email, auth.read_token(ws)["jti"], {"type": "me", "role": role, "checked_in": checked_in}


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
            if not hub.is_joined(session_id, client):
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
    """The first slides of a lecture, or other slides instead of them. A file that cannot be read changes nothing."""
    lecture_for_lecturer(db, session_id, user)
    with one_at_a_time("slides", session_id):
        db.commit()  # release the connection while rendering
        count = media.save_deck(session_id, file.filename, file.file.read(media.MAX_DECK + 1))
        lecture = db.get(models.Session, session_id, populate_existing=True)
        if not lecture:
            media.remove(session_id)
            raise HTTPException(404, "Lecture not found")
        if lecture.slide_count:
            replace_slides(db, lecture, count)
        else:
            lecture.slide_count, lecture.slide, lecture.max_slide = count, 1, 1
        db.commit()
    hub.publish(session_id)
    return {"slide_count": count}


def replace_slides(db, lecture: models.Session, count: int):
    """The class stays on the same slide number, and everything that belongs to a slide stays with its number.
    What belonged to a slide that is gone: a mark is deleted, and a question or a poll stays without a slide."""
    lecture.slide_count = count
    lecture.slide, lecture.max_slide = min(lecture.slide, count), min(lecture.furthest_slide, count)
    db.query(models.SlideFlag).filter(models.SlideFlag.session_id == lecture.id, models.SlideFlag.slide > count).delete()
    db.query(models.UnderstoodSlide).filter(
        models.UnderstoodSlide.session_id == lecture.id, models.UnderstoodSlide.slide > count
    ).delete()
    for table in (models.ForumPost, models.Poll, models.PracticeQuestion):
        db.query(table).filter(table.session_id == lecture.id, table.slide > count).update({"slide": None})
    report = lecture.unclear_report
    if report:
        report.topics = [{**topic, "slides": [slide for slide in topic["slides"] if slide <= count]} for topic in report.topics]


@router.get("/api/sessions/{session_id}/slides/{number}")
def get_slide(session_id: int, number: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    require(1 <= number <= lecture.slide_count, 404, "Slide not found")
    discussion.require_shown(db, lecture, user, number)
    return media.slide_image(session_id, number)


@router.post("/api/sessions/{session_id}/slide")
def move_to_slide(session_id: int, body: SlideNumber, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.require_live()
        require(1 <= body.slide <= lecture.slide_count, 400, "This lecture has no such slide")
        changed = lecture.slide != body.slide
        if changed:
            lecture.max_slide = max(lecture.furthest_slide, body.slide)
            lecture.slide = body.slide
    if changed:
        hub.publish(session_id)
    return {"slide": body.slide}


# ---- Zoom link ----
@router.post("/api/sessions/{session_id}/zoom")
def create_zoom_meeting(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    lecture.require_live()
    with one_at_a_time("zoom", session_id):
        db.refresh(lecture)
        if lecture.zoom_url:
            return {"zoom_url": lecture.zoom_url}
        sandbox.take_ai_call(user.email)
        title = lecture.title or lecture.course.title
        db.commit()  # release the connection while waiting for Zoom
        meeting_id, url = media.create_meeting(title)
        lecture = lecture_for_lecturer(db, session_id, user)
        lecture.zoom_meeting_id, lecture.zoom_url = meeting_id, url
        db.commit()
    hub.publish(session_id)
    return {"zoom_url": url}
