"""Where a student continues: the slides not opened yet, and what was answered since the last visit.

"Opened" means that the slide was on the screen of this student, never that it was read. The rows are private:
no route shows them, or a total of them, to the lecturer.
"""
from collections import defaultdict
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.orm import joinedload, selectinload

from backend.accounts import auth
from backend.classroom.discussion import question_status, shown_slides
from backend.core import models
from backend.core.common import iso, lecture_for_member, lecture_title, require_student, write_lock

router = APIRouter(prefix="/api", tags=["study"])
SAME_VISIT = timedelta(minutes=30)  # a reload, or a phone that slept, is still the same visit
RECENT = timedelta(days=21)
LECTURES_CHECKED = 8
LECTURES_SHOWN = 3
ANSWERS_SHOWN = 3


class Visit(BaseModel):
    slides: list[Annotated[StrictInt, Field(ge=1)]] = Field(default=[], max_length=1000)
    finished: StrictBool = False
    summary_shown: StrictBool = False  # the page told the student about the summary, so it is not news any more


def slides_open(lecture) -> int:
    """How many slides a student may open now."""
    return min(shown_slides(lecture), lecture.slide_count) if lecture.is_active else lecture.slide_count


def reached(lecture) -> int:
    """The slides this lecture is about. After class, those the class got to; all of them if nobody moved the slides."""
    if lecture.is_active:
        return slides_open(lecture)
    return min(lecture.max_slide, lecture.slide_count) if lecture.max_slide > 1 else lecture.slide_count


def not_opened(lecture, visit) -> list[int]:
    seen = set(visit.slides) if visit else set()
    return [slide for slide in range(1, reached(lecture) + 1) if slide not in seen]


def new_answers(posts, email: str, since) -> list[dict]:
    """Questions of a lecture that got an answer after `since`: the student's own, joined ones, and answers of the lecturer."""
    found = []
    for post in posts:
        lecturer = post.session.course.lecturer_email
        involved = email == post.student_email or any(row.student_email == email for row in post.supports)
        if question_status(post) in ("unanswered", "promised"):
            continue
        times = [reply.created_at for reply in post.replies if reply.author_email not in (email, post.student_email)
                 and (involved or reply.author_email == lecturer)]
        if times and (since is None or max(times) > since):
            found.append({"post_id": post.id, "text": post.message[:160], "slide": post.slide, "at": iso(max(times)),
                          "mine": post.student_email == email, "to_confirm": post.student_email == email and not post.asker_status})
    return sorted(sorted(found, key=lambda item: item["at"], reverse=True), key=lambda item: not item["mine"])


def posts_of(db, session_ids) -> dict[int, list]:
    grouped = defaultdict(list)
    for post in (db.query(models.ForumPost).filter(models.ForumPost.session_id.in_(session_ids))
                 .options(selectinload(models.ForumPost.replies), selectinload(models.ForumPost.supports),
                          joinedload(models.ForumPost.promise),
                          joinedload(models.ForumPost.session).joinedload(models.Session.course))):
        grouped[post.session_id].append(post)
    return grouped


def practice_left(db, session_ids, email: str) -> dict[int, list[int]]:
    solved = {row.poll_id for row in db.query(models.PracticeAttempt.poll_id).filter_by(student_email=email, solved=True)}
    grouped = defaultdict(list)
    for poll_id, session_id in db.query(models.Poll.id, models.Poll.session_id).filter(
            models.Poll.session_id.in_(session_ids), models.Poll.in_practice).order_by(models.Poll.id):
        if poll_id not in solved:
            grouped[session_id].append(poll_id)
    return grouped


def for_course(db, sessions, present: set[int], email: str) -> list[dict]:
    """The finished lectures where something is left, newest first. The number of queries does not grow."""
    oldest = models.utcnow() - RECENT
    recent = [row for row in sessions if not row.is_active and (row.ended_at or row.started_at) > oldest][:LECTURES_CHECKED]
    ids = [row.id for row in recent]
    visits = {row.session_id: row for row in db.query(models.LectureVisit).filter(
        models.LectureVisit.session_id.in_(ids), models.LectureVisit.student_email == email)}
    posts, practice, found = posts_of(db, ids), practice_left(db, ids, email), []
    for lecture in recent:
        visit, was_here = visits.get(lecture.id), lecture.id in present
        if not visit and was_here:  # in class before this list existed, or without a phone: nothing is known, so nothing is claimed
            continue
        left = [] if visit and visit.finished else not_opened(lecture, visit)
        answers = [item for item in new_answers(posts[lecture.id], email, visit.seen_at if visit else None)
                   if not item["to_confirm"]]  # these are already a step of their own
        summary = bool(lecture.ai_summary or lecture.transcript_summary) and not (visit and visit.summary_seen)
        if not (left or answers or summary) and visit:
            continue
        found.append({"session_id": lecture.id, "title": lecture_title(lecture), "absent": not was_here,
                      "started": bool(visit and visit.slides), "slides": reached(lecture), "opened": reached(lecture) - len(left),
                      "next_slide": left[0] if left else None,
                      "skipped": bool(left and visit and visit.slides and left[0] < max(visit.slides)), "answers": answers[:ANSWERS_SHOWN], "answers_total": len(answers),
                      "summary": summary, "practice": len(practice[lecture.id]),
                      "practice_question": practice[lecture.id][0] if practice[lecture.id] else None})
    return found[:LECTURES_SHOWN]


@router.put("/sessions/{session_id}/visit")
def visit(session_id: int, body: Visit, user: auth.CurrentUser, db: auth.Db):
    """The page of the lecture reports the slides it showed. The answer says what was new when this visit began."""
    with write_lock(db):
        lecture = lecture_for_member(db, session_id, user)
        require_student(user)
        now = models.utcnow()
        row = db.query(models.LectureVisit).filter_by(session_id=session_id, student_email=user.email).first()
        if not row:
            row = models.LectureVisit(session_id=session_id, student_email=user.email, slides=[], seen_at=now)
            db.add(row)
        elif now - row.seen_at > SAME_VISIT:
            row.since = row.seen_at
        opened = set(row.slides) | {slide for slide in body.slides if slide <= slides_open(lecture)}
        row.slides, row.seen_at, row.finished = sorted(opened), now, row.finished or body.finished
        answers = [] if lecture.is_active else new_answers(posts_of(db, [session_id])[session_id], user.email, row.since)
        summary = bool(lecture.ai_summary or lecture.transcript_summary) and not row.summary_seen and not lecture.is_active
        row.summary_seen = row.summary_seen or (summary and body.summary_shown)
        left = practice_left(db, [session_id], user.email)[session_id]
        db.flush()
        return {"opened": row.slides, "finished": row.finished, "returned": row.since is not None,
                "answers": answers[:ANSWERS_SHOWN], "answers_total": len(answers), "summary": summary,
                "practice": len(left), "practice_question": left[0] if left else None}
