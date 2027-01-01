"""Preparing a lecture before class: its name, slides and polls. Only the lecturer of the course sees it.

start() turns it into a live lecture. Its polls then wait on the lecturer's screen until each one is opened."""
from fastapi import APIRouter, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, sandbox
from backend.classroom import media
from backend.classroom.attendance import LectureName, open_lecture
from backend.classroom.polls import NewPoll, PollText, add_poll
from backend.core import hub, models
from backend.core.common import (iso, lecture_for_lecturer, lecturer_course, limited_title, one_at_a_time, refuse,
                                 require, write_lock)
from backend.services import uploads

router = APIRouter(prefix="/api", tags=["preparing a lecture"])


class NewDraft(BaseModel):
    title: limited_title(200, empty=True) = ""


def find_draft(db, draft_id: int, user: models.User) -> models.LectureDraft:
    draft = db.get(models.LectureDraft, draft_id)
    require(draft, 404, "Lecture not found")
    lecturer_course(db, draft.course_id, user)
    draft.require_not_started()
    return draft


def find_poll(db, poll_id: int, user: models.User) -> models.DraftPoll:
    """Also after the lecture started: then the poll waits to be opened."""
    poll = db.get(models.DraftPoll, poll_id)
    require(poll, 404, "Poll not found")
    lecturer_course(db, poll.draft.course_id, user)
    return poll


def poll_view(poll: models.DraftPoll) -> dict:
    return {"id": poll.id, "question": poll.question, "options": poll.options, "allow_multiple": poll.allow_multiple,
            "is_concept": poll.is_concept, "correct_option": poll.correct_option}


def polls_of(draft: models.LectureDraft | None) -> list[dict]:
    return [poll_view(poll) for poll in sorted(draft.polls, key=lambda poll: poll.id)] if draft else []


def draft_view(draft: models.LectureDraft) -> dict:
    return {"id": draft.id, "course_id": draft.course_id, "course_title": draft.course.title, "title": draft.title,
            "slide_count": draft.slide_count, "created_at": iso(draft.created_at), "polls": polls_of(draft),
            "slides_rev": media.deck_revision(media.DraftSlides(draft.id)) if draft.slide_count else ""}


# ---- Lectures in preparation ----
@router.get("/courses/{course_id}/drafts")
def list_drafts(course_id: str, user: auth.CurrentUser, db: auth.Db):
    course = lecturer_course(db, course_id, user)
    return [{"id": draft.id, "title": draft.title, "slide_count": draft.slide_count, "poll_count": len(draft.polls)}
            for draft in sorted(course.drafts, key=lambda draft: -draft.id) if not draft.session_id]


@router.post("/courses/{course_id}/drafts")
def create_draft(course_id: str, body: NewDraft, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        sandbox.check_room(db, user, models.LectureDraft, course_id=course_id, session_id=None)
        draft = models.LectureDraft(course_id=course.course_id, title=body.title or None)
        db.add(draft)
        db.flush()
        view = draft_view(draft)
    return view


@router.get("/drafts/{draft_id}")
def get_draft(draft_id: int, user: auth.CurrentUser, db: auth.Db):
    return draft_view(find_draft(db, draft_id, user))


@router.patch("/drafts/{draft_id}")
def rename_draft(draft_id: int, body: LectureName, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        draft = find_draft(db, draft_id, user)
        draft.title = body.title or None
        title = draft.title
    return {"title": title}


@router.delete("/drafts/{draft_id}")
def delete_draft(draft_id: int, user: auth.CurrentUser, db: auth.Db):
    with one_at_a_time("draft slides", draft_id), write_lock(db):
        db.delete(find_draft(db, draft_id, user))
    media.remove(media.DraftSlides(draft_id))
    return {"message": "Lecture deleted"}


# ---- Slides ----
@router.post("/drafts/{draft_id}/slides", max_body_size=uploads.MAX_BODY)
async def upload_slides(draft_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: file. The first slides, or other slides instead of them."""
    def check():
        find_draft(db, draft_id, user)
        db.close()  # the upload can take a while

    await run_in_threadpool(check)
    form = await uploads.read_form(request, media.MAX_DECK, 1, "The slides file is too large")
    try:
        files = uploads.form_files(form, "file")
        require(files, 400, "Choose a PDF or PPTX file")
        return await run_in_threadpool(save_slides, draft_id, files[0], user, db)
    finally:
        await form.close()


def save_slides(draft_id: int, file, user: models.User, db) -> dict:
    with one_at_a_time("draft slides", draft_id):  # starting or deleting waits until the slides are ready
        find_draft(db, draft_id, user)
        db.commit()  # release the connection while rendering
        count = media.save_deck(media.DraftSlides(draft_id), file.filename, file.file.read(media.MAX_DECK + 1))
        with write_lock(db):
            if not db.get(models.LectureDraft, draft_id):  # the course was deleted meanwhile
                media.remove(media.DraftSlides(draft_id))
            draft = find_draft(db, draft_id, user)
            draft.slide_count = count
            db.flush()
            view = draft_view(draft)
    return view


@router.get("/drafts/{draft_id}/slides/{number}")
def get_slide(draft_id: int, number: int, user: auth.CurrentUser, db: auth.Db):
    draft = find_draft(db, draft_id, user)
    require(1 <= number <= draft.slide_count, 404, "Slide not found")
    return media.slide_image(media.DraftSlides(draft_id), number)


# ---- Polls ----
@router.post("/drafts/{draft_id}/polls")
def add_draft_poll(draft_id: int, body: PollText, user: auth.CurrentUser, db: auth.Db):
    body.require_sense()
    with write_lock(db):
        draft = find_draft(db, draft_id, user)
        sandbox.check_room(db, user, models.DraftPoll, draft_id=draft_id)
        poll = models.DraftPoll(draft_id=draft.id, **body.model_dump())
        db.add(poll)
        db.flush()
        view = poll_view(poll)
    return view


@router.put("/draft-polls/{poll_id}")
def change_draft_poll(poll_id: int, body: PollText, user: auth.CurrentUser, db: auth.Db):
    body.require_sense()
    with write_lock(db):
        poll = find_poll(db, poll_id, user)
        for name, value in body.model_dump().items():
            setattr(poll, name, value)
        view = poll_view(poll)
    return view


@router.delete("/draft-polls/{poll_id}")
def delete_draft_poll(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        db.delete(find_poll(db, poll_id, user))
    return {"message": "Poll deleted"}


# ---- In class ----
@router.post("/drafts/{draft_id}/start")
def start(draft_id: int, user: auth.CurrentUser, db: auth.Db):
    """The lecture opens with its name and slides, and check-in is open. The class gets the usual message now."""
    with one_at_a_time("draft slides", draft_id), write_lock(db):
        draft = find_draft(db, draft_id, user)
        if db.query(models.Session).filter_by(course_id=draft.course_id, is_active=True).first():
            refuse(409, "LIVE", "Another lecture is live in this course. End it first")
        lecture = open_lecture(db, draft.course, user, title=draft.title, slide_count=draft.slide_count)
        draft.session_id = lecture.id
        if draft.slide_count:
            media.copy_to_lecture(draft.id, lecture.id)
        session_id = lecture.id
    media.remove(media.DraftSlides(draft_id))
    return {"session_id": session_id}


@router.get("/sessions/{session_id}/prepared-polls")
def prepared_polls(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_lecturer(db, session_id, user)
    return polls_of(lecture.draft)


@router.post("/draft-polls/{poll_id}/open")
def open_poll(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    """The class votes from now on."""
    with write_lock(db):  # two presses must not open it twice
        prepared = find_poll(db, poll_id, user)
        lecture = prepared.draft.session
        require(lecture, 409, "Start the lecture first")
        lecture.require_live()
        values = {name: value for name, value in poll_view(prepared).items() if name != "id"}
        poll = add_poll(db, lecture, user, NewPoll(**values))
        db.delete(prepared)
        result, session_id = {"poll_id": poll.id}, lecture.id
    hub.publish(session_id)
    return result
