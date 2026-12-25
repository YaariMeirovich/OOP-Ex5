"""Studying alone: private notes on slides, the course notebook, and practice with approved concept questions.

A note is visible only to its author. No route tells the lecturer that notes exist."""
import time
from collections import Counter
from itertools import groupby
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field, StrictBool, StrictInt, StringConstraints
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from backend.accounts import auth
from backend.core import hub, models
from backend.core.common import (iso, Language, lecture_for_lecturer, lecture_for_member, lecture_title, lecturer_course,
                                 member_course, MIN_GROUP, refuse, require, require_student, write_lock)
from backend.classroom.discussion import find_poll, poll_open

router = APIRouter(prefix="/api", tags=["study"])
MAX_NOTE = 4000


# ---- Private notes ----
class NoteBody(BaseModel):
    text: str = Field(max_length=MAX_NOTE)
    bookmark: StrictBool = False
    version: StrictInt = Field(0, ge=0)  # the version this text was written on, 0 = a new note


def note_view(note: models.Note) -> dict:
    return {"slide": note.slide, "text": note.text, "bookmark": note.bookmark, "version": note.version,
            "updated_at": iso(note.updated_at)}


@router.get("/sessions/{session_id}/notes")
def my_notes(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture_for_member(db, session_id, user)
    require_student(user)
    return [note_view(note) for note in db.query(models.Note).filter_by(
        session_id=session_id, student_email=user.email).order_by(models.Note.slide)]


@router.put("/sessions/{session_id}/notes/{slide}")
def save_note(session_id: int, slide: int, body: NoteBody, user: auth.CurrentUser, db: auth.Db):
    """Autosave. A text written on an older version is refused, so a second tab never overwrites the first."""
    with write_lock(db):
        lecture = lecture_for_member(db, session_id, user)
        require_student(user)
        require(0 <= slide <= lecture.slide_count, 400, "This lecture has no such slide")
        note = db.query(models.Note).filter_by(session_id=session_id, student_email=user.email, slide=slide).first()
        empty = not body.text.strip() and not body.bookmark
        if note and (note.text, note.bookmark) == (body.text, body.bookmark):
            return note_view(note)  # the same save again: its first answer was lost on the way
        if not note and empty:
            return {"slide": slide, "text": "", "bookmark": False, "version": 0, "updated_at": None}
        if (note.version if note else 0) != body.version:
            raise HTTPException(409, {"code": "NOTE_CHANGED", "message": "This note was changed on another screen",
                                      "note": note and note_view(note)})
        if empty:
            db.delete(note)
            return {"slide": slide, "text": "", "bookmark": False, "version": 0, "updated_at": None}
        if body.bookmark and not (note and note.bookmark):
            bookmarked_again(db, session_id, slide, user.email)
        if not note:
            # Starts from the clock, so a note that is deleted and written again never repeats a version.
            note = models.Note(session_id=session_id, student_email=user.email, slide=slide,
                               version=time.time_ns() // 1_000_000)
            db.add(note)
        else:
            note.version += 1
        note.text, note.bookmark, note.updated_at = body.text, body.bookmark, models.utcnow()
        db.flush()
        return note_view(note)


def bookmarked_again(db, session_id: int, slide: int, email: str):
    """A new bookmark on a slide that was marked as clear brings it back to "Worth another look"."""
    look = db.query(models.SlideLook).filter_by(session_id=session_id, slide=slide, student_email=email).first()
    if look:
        look.version += 1
        look.cleared, look.before = ([key for key in keys if key != "bookmark"] for keys in (look.cleared, look.before))


def notebook(db, course_id: str, user: models.User, q: str = "", bookmarks: bool = False) -> list[models.Note]:
    """My notes in the course, newest lecture first. The search is literal: % and _ are ordinary characters."""
    member_course(db, course_id, user)
    require_student(user)
    notes = db.query(models.Note).join(models.Session).options(joinedload(models.Note.session)).filter(
        models.Session.course_id == course_id, models.Note.student_email == user.email)
    if q.strip():
        notes = notes.filter(or_(models.Note.text.icontains(q.strip(), autoescape=True),
                                 models.Session.title.icontains(q.strip(), autoescape=True)))
    if bookmarks:
        notes = notes.filter(models.Note.bookmark)
    return notes.order_by(models.Session.id.desc(), models.Note.slide).all()


@router.get("/courses/{course_id}/notebook")
def course_notebook(course_id: str, user: auth.CurrentUser, db: auth.Db,
                    q: Annotated[str, Query(max_length=200)] = "", bookmarks: bool = False):
    return [{"session_id": note.session_id, "lecture_title": lecture_title(note.session), "slide": note.slide,
             "text": note.text, "bookmark": note.bookmark} for note in notebook(db, course_id, user, q, bookmarks)]


def plain(text: str) -> str:
    """No HTML tag can come alive when the file is shown as a web page."""
    return text.replace("&", "&amp;").replace("<", "&lt;")


def heading(text: str) -> str:
    """Titles are written by the lecturer, so their Markdown (links, images) is switched off too."""
    text = " ".join(text.split()).replace("\\", "\\\\")
    for character in "`*_[]()!#":
        text = text.replace(character, "\\" + character)
    return plain(text)


NOTEBOOK_WORDS = {
    "en": {"lecture": "Lecture #{}", "slide": "Slide {}", "whole": "Whole lecture", "bookmark": " (bookmarked)"},
    "he": {"lecture": "הרצאה {}", "slide": "שקופית {}", "whole": "כל ההרצאה", "bookmark": " (עם סימנייה)"},
}


@router.get("/courses/{course_id}/notebook.md")
def export_notebook(course_id: str, user: auth.CurrentUser, db: auth.Db, language: Language = "en"):
    words = NOTEBOOK_WORDS[language]
    notes = notebook(db, course_id, user)
    course = member_course(db, course_id, user)
    lines = [f"# {heading(course.title)}", ""]
    for _, group in groupby(notes, key=lambda note: note.session_id):
        group = list(group)
        lecture = group[0].session
        lines += [f"## {heading(lecture.title or words['lecture'].format(lecture.id))} ({lecture.started_at:%Y-%m-%d})", ""]
        for note in group:
            place = words["slide"].format(note.slide) if note.slide else words["whole"]
            lines += [f"### {place}{words['bookmark'] if note.bookmark else ''}", ""]
            # Quoted, so a note that contains "# ..." cannot change the structure of the file.
            lines += [f"> {plain(line)}".rstrip() for line in note.text.splitlines()] + [""]
    return Response("\n".join(lines), media_type="text/markdown; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="notebook-{course.course_id}.md"'})


# ---- Practice: closed concept questions the lecturer approved ----
class PracticeSettings(BaseModel):
    in_practice: StrictBool
    correct_option: StrictInt | None = None
    explanation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class PracticeAnswer(BaseModel):
    option: StrictInt


@router.patch("/polls/{poll_id}/practice")
def set_practice(poll_id: int, body: PracticeSettings, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture_for_lecturer(db, poll.session_id, user)
        require(poll.is_concept, 400, "Only a concept question can be used for practice")
        if poll_open(poll):
            refuse(409, "POLL_OPEN", "Close the voting first")
        if body.correct_option is not None:
            require(0 <= body.correct_option < len(poll.options), 400, "Invalid correct option")
            if poll.correct_option != body.correct_option:
                poll.correct_option = body.correct_option
                for attempt in [*poll.practice_attempts, *poll.retries]:  # judged by the old answer
                    attempt.solved, attempt.revealed = attempt.last_option == body.correct_option, False
        require(not body.in_practice or poll.correct_option is not None, 400, "Choose the correct answer first")
        if body.explanation is not None:
            poll.explanation = body.explanation or None
        poll.in_practice = body.in_practice
        session_id = poll.session_id
        result = {"in_practice": poll.in_practice, "correct_option": poll.correct_option,
                  "explanation": poll.explanation}
    hub.publish(session_id)
    return result


def practice_polls(db, course_id: str) -> list[models.Poll]:
    polls = db.query(models.Poll).join(models.Session).options(joinedload(models.Poll.session)).filter(
        models.Session.course_id == course_id, models.Poll.is_concept, models.Poll.in_practice,
        models.Poll.correct_option.is_not(None)).order_by(models.Session.id.desc(), models.Poll.id).all()
    return [poll for poll in polls if not poll_open(poll)]


def answer_view(poll: models.Poll, attempt: models.PracticeAttempt | None) -> dict:
    """The answer leaves the server only after the student solved the question or asked for it."""
    known = attempt and (attempt.solved or attempt.revealed)
    return {"solved": bool(attempt and attempt.solved), "tries": attempt.tries if attempt else 0,
            "last_option": attempt.last_option if attempt else None,
            "correct_option": poll.correct_option if known else None,
            "explanation": poll.explanation if known else None}


@router.get("/courses/{course_id}/practice")
def practice(course_id: str, user: auth.CurrentUser, db: auth.Db):
    """Students get the questions with their own progress. The lecturer gets class totals, never names."""
    member_course(db, course_id, user)
    polls = practice_polls(db, course_id)
    attempts = db.query(models.PracticeAttempt).filter(
        models.PracticeAttempt.poll_id.in_([poll.id for poll in polls]))
    cards = [{"poll_id": poll.id, "question": poll.question, "options": poll.options, "session_id": poll.session_id,
              "lecture_title": lecture_title(poll.session), "slide": poll.slide} for poll in polls]
    if user.role == "student":
        mine = {attempt.poll_id: attempt for attempt in attempts.filter_by(student_email=user.email)}
        return [{**card, **answer_view(poll, mine.get(poll.id))} for card, poll in zip(cards, polls)]
    lecturer_course(db, course_id, user)
    correct = {poll.id: poll.correct_option for poll in polls}
    tried, first_try = Counter(), Counter()
    for attempt in attempts:
        tried[attempt.poll_id] += 1
        first_try[attempt.poll_id] += attempt.first_option == correct[attempt.poll_id]
    return [{**card, "correct_option": poll.correct_option, "explanation": poll.explanation,
             **({"students": tried[poll.id], "first_correct": first_try[poll.id]} if tried[poll.id] >= MIN_GROUP
                else {"students": None, "first_correct": None, "few": True})}
            for card, poll in zip(cards, polls)]


def practice_poll(db, poll_id: int, user: models.User) -> models.Poll:
    poll = find_poll(db, poll_id)
    lecture_for_member(db, poll.session_id, user)
    require_student(user)
    if poll_open(poll):
        refuse(409, "POLL_OPEN", "The class is still voting on this question")
    if not (poll.is_concept and poll.in_practice and poll.correct_option is not None):
        refuse(409, "NOT_PRACTICE", "This question is not in practice")
    return poll


def my_attempt(db, poll_id: int, user: models.User) -> models.PracticeAttempt | None:
    return db.query(models.PracticeAttempt).filter_by(poll_id=poll_id, student_email=user.email).first()


@router.post("/practice/{poll_id}/answer")
def answer(poll_id: int, body: PracticeAnswer, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):  # a double tap is one attempt row
        poll = practice_poll(db, poll_id, user)
        require(0 <= body.option < len(poll.options), 400, "Invalid poll option")
        correct = body.option == poll.correct_option
        attempt = my_attempt(db, poll_id, user)
        if not attempt:
            attempt = models.PracticeAttempt(poll_id=poll_id, student_email=user.email, first_option=body.option,
                                             last_option=body.option, tries=1, solved=correct, revealed=False)
            db.add(attempt)
        elif not attempt.solved:  # after solving, more tries change nothing
            attempt.tries += 1
            attempt.last_option, attempt.solved = body.option, correct
        return {"correct": correct, "slide": poll.slide, "session_id": poll.session_id, **answer_view(poll, attempt)}


@router.post("/practice/{poll_id}/reveal")
def reveal(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = practice_poll(db, poll_id, user)
        attempt = my_attempt(db, poll_id, user)
        if not attempt:
            refuse(409, "TRY_FIRST", "Try to answer first")
        attempt.revealed = True
        return answer_view(poll, attempt)
