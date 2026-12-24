"""Answers that the lecturer promised: open until everybody can read an answer, also in the next lecture.

There is no score and no "late" label. Students see the promise without the name of the person who asked.
"""
from datetime import timedelta

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.orm import joinedload, selectinload

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.core.common import (course_members, iso, lecture_title, lecturer_course, limited_text, member_course,
                                 MIN_GROUP, notify, refuse, require, require_student, write_lock)

router = APIRouter(prefix="/api", tags=["promised answers"])
CLOSED_SHOWN = timedelta(days=21)  # how long an answered promise stays on the course page
CLOSED_MOST = 5


class SaidAloud(BaseModel):
    text: limited_text(300)


class Switch(BaseModel):
    on: bool


class PromisedAnswer(BaseModel):
    text: limited_text(3000)
    can_answer: bool = True


def waiting(promise) -> set[str]:
    return {row.student_email for row in (promise.post.supports if promise.post else promise.waits)}


def views(db, course, user, only_open=False) -> list[dict]:
    """Open promises first, oldest first, then the ones closed lately. The number of queries does not grow."""
    query = db.query(models.Promise).options(
        selectinload(models.Promise.waits),
        joinedload(models.Promise.post).selectinload(models.ForumPost.supports)).filter_by(course_id=course.course_id)
    rows = query.filter_by(status="open").order_by(models.Promise.id).all()
    if not only_open:
        rows += (query.filter(models.Promise.status != "open", models.Promise.closed_at > models.utcnow() - CLOSED_SHOWN)
                 .order_by(models.Promise.closed_at.desc()).limit(CLOSED_MOST).all())
    titles = {row.id: lecture_title(row) for row in db.query(models.Session).filter(
        models.Session.id.in_({promise.session_id for promise in rows}))}
    found = []
    for promise in rows:
        people, post = waiting(promise), promise.post
        # The person who asked waits as well, so three people are the asker and two others.
        total = len(people) + bool(post and post.student_email != course.lecturer_email)
        found.append({
            "id": promise.id, "text": post.message[:300] if post else promise.text, "status": promise.status,
            "session_id": promise.session_id, "lecture_title": titles.get(promise.session_id),
            "post_id": promise.post_id, "slide": post.slide if post else None, "answer": promise.answer,
            "waiting": total if total >= MIN_GROUP else None, "mine": bool(post and post.student_email == user.email),
            "waiting_mine": user.email in people, "created_at": iso(promise.created_at), "closed_at": iso(promise.closed_at)})
    return found


def close(promise, text: str, can_answer: bool = True):
    promise.status, promise.answer, promise.closed_at = "answered" if can_answer else "cannot", text, models.utcnow()


def close_with_reply(post, text: str):
    """Called when the lecturer replies to a question: that reply is the promised answer."""
    if post.promise and post.promise.status == "open":
        close(post.promise, text)


def open_again(post):
    """The asker says that the answer is still unclear, so it still has to come."""
    if post.promise and post.promise.status != "open":
        post.promise.status, post.promise.answer, post.promise.closed_at = "open", None, None


def find_promise(db, promise_id: int) -> models.Promise:
    promise = db.get(models.Promise, promise_id)
    require(promise, 404, "This promise no longer exists")
    return promise


@router.post("/forum/{post_id}/promise")
def promise_answer(post_id: int, body: Switch, user: auth.CurrentUser, db: auth.Db):
    """One tap in class: "I'll get back to you". A second tap takes it back."""
    with write_lock(db):
        post = db.get(models.ForumPost, post_id)
        require(post, 404, "Question not found")
        lecture = post.session
        course = lecturer_course(db, lecture.course_id, user)
        require(post.student_email != course.lecturer_email, 400, "This is not a question of a student")
        if body.on and not post.promise:
            sandbox.check_room(db, user, models.Promise, course_id=course.course_id, status="open")
            post.promise = models.Promise(course_id=course.course_id, session_id=lecture.id)
        elif body.on:
            open_again(post)
        elif post.promise and post.promise.status == "open":
            post.promise = None
        session_id = lecture.id
    hub.publish(session_id)
    return {"on": body.on}


@router.post("/courses/{course_id}/promises")
def promise_aloud(course_id: str, body: SaidAloud, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        sandbox.check_room(db, user, models.Promise, course_id=course_id, status="open")
        same = db.query(models.Promise).filter_by(course_id=course_id, status="open", text=body.text).first()
        if same:  # a double click
            return {"id": same.id}
        live = db.query(models.Session).filter_by(course_id=course_id, is_active=True).first()
        promise = models.Promise(course_id=course.course_id, session_id=live and live.id, text=body.text)
        db.add(promise)
        db.flush()
        result, session_id = {"id": promise.id}, promise.session_id
    if session_id:
        hub.publish(session_id)
    return result


@router.post("/promises/{promise_id}/answer")
def answer_promise(promise_id: int, body: PromisedAnswer, user: auth.CurrentUser, db: auth.Db):
    """The answer to a question becomes a normal reply, so the asker can still say whether it helped."""
    with write_lock(db):
        promise = find_promise(db, promise_id)
        course = lecturer_course(db, promise.course_id, user)
        if promise.status != "open":
            refuse(409, "PROMISE_CLOSED", "This was already answered")
        post, people = promise.post, waiting(promise)
        if post:
            post.replies.append(models.ForumReply(author_email=user.email, author_name=user.name, message=body.text))
            post.asker_status = None
            people = people | {post.student_email}
        else:
            people = {*course_members(db, course.course_id)}  # nobody had to tap to be waiting for it
        close(promise, body.text, body.can_answer)
        notify(db, people & {*course_members(db, course.course_id)}, course.course_id, "promise",
               "The answer you waited for" if body.can_answer else "Your lecturer could not answer",
               (post.message if post else promise.text)[:150], *(("session", promise.session_id) if promise.session_id else ()))
        result, session_id = {"status": promise.status}, promise.session_id
    if session_id:
        hub.publish(session_id)
    return result


@router.post("/promises/{promise_id}/wait")
def wait_too(promise_id: int, body: Switch, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        promise = find_promise(db, promise_id)
        member_course(db, promise.course_id, user)
        require_student(user)
        require(promise.status == "open", 409, "This was already answered")
        post = promise.post
        require(not post or post.student_email != user.email, 403, "Only for a question of another student")
        table, where = ((models.QuestionSupport, {"post_id": post.id}) if post else
                        (models.PromiseWait, {"promise_id": promise.id}))
        mine = db.query(table).filter_by(student_email=user.email, **where).first()
        if body.on and not mine:
            db.add(table(student_email=user.email, **where))
        elif mine and not body.on:
            db.delete(mine)
        session_id = promise.session_id
    if session_id:
        hub.publish(session_id)
    return {"on": body.on}


@router.delete("/promises/{promise_id}")
def remove_promise(promise_id: int, user: auth.CurrentUser, db: auth.Db):
    """Only for a mistake: an open promise. What was answered stays."""
    with write_lock(db):
        promise = find_promise(db, promise_id)
        lecturer_course(db, promise.course_id, user)
        require(promise.status == "open", 409, "This was already answered")
        session_id = promise.session_id
        db.delete(promise)
    if session_id:
        hub.publish(session_id)
    return {"removed": True}
