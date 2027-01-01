"""Questions of the class, tied to slides."""
import hashlib
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.core.common import (course_members, is_lecturer, iso, lecture_for_member, limited_text, notify,
                                 require, require_student, shorten, write_lock)

router = APIRouter(prefix="/api", tags=["discussion"])


# ---- Slides that were already shown ----
def last_visible_slide(db: Session, lecture: models.Session, user: models.User) -> int:
    """During the lecture students cannot look ahead (the next slide may hold an answer). After it, all is open.

    The projector window uses the lecturer's login, so it is never limited."""
    if lecture.is_active and not is_lecturer(db, lecture, user):
        return min(lecture.furthest_slide, lecture.slide_count)
    return lecture.slide_count


def require_shown(db: Session, lecture: models.Session, user: models.User, slide: int):
    require(slide <= last_visible_slide(db, lecture, user), 403,
            {"code": "NOT_SHOWN", "message": "This slide has not been shown yet"})


# ---- Questions ----
class NewPost(BaseModel):
    message: limited_text(3000)
    slide: int | None = None


class NewReply(BaseModel):
    message: limited_text(3000)


class MeToo(BaseModel):
    on: bool


class AskerStatus(BaseModel):
    status: Literal["got_it", "unclear"]


OPEN = ("unanswered", "unclear")


def has_answer(post: models.ForumPost) -> bool:
    return any(reply.author_email != post.student_email for reply in post.replies)


def question_status(post: models.ForumPost) -> str:
    """Silence is never counted as understanding: only the asker can confirm an answer."""
    return (post.asker_status or "not_confirmed") if has_answer(post) else "unanswered"


def forum_posts(db: Session, session_id: int) -> list[models.ForumPost]:
    return (
        db.query(models.ForumPost)
        .options(selectinload(models.ForumPost.replies), selectinload(models.ForumPost.supports))
        .filter_by(session_id=session_id)
        .order_by(models.ForumPost.id.desc())
        .all()
    )


def forum_revision(db: Session, session_id: int) -> str:
    """Changes with every question, reply, status or "me too", so open screens know when to reload the forum."""
    posts = db.execute(select(models.ForumPost.id, models.ForumPost.asker_status).where(
        models.ForumPost.session_id == session_id).order_by(models.ForumPost.id)).all()
    last_reply = db.scalar(select(func.max(models.ForumReply.id)).join(models.ForumPost).where(
        models.ForumPost.session_id == session_id))
    support = db.execute(select(models.QuestionSupport.post_id, func.count()).join(models.ForumPost).where(
        models.ForumPost.session_id == session_id).group_by(models.QuestionSupport.post_id).order_by(
        models.QuestionSupport.post_id)).all()
    state = [tuple(post) for post in posts], last_reply, [tuple(row) for row in support]
    return short_hash(state)


def short_hash(state) -> str:
    return hashlib.sha256(repr(state).encode()).hexdigest()[:12]


def find_post(db: Session, post_id: int, user: models.User) -> tuple[models.ForumPost, models.Session]:
    post = db.get(models.ForumPost, post_id)
    require(post, 404, "Question not found")
    return post, lecture_for_member(db, post.session_id, user)


@router.get("/sessions/{session_id}/forum")
def get_forum(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    lecturer = lecture.course.lecturer_email
    return [{"id": post.id, "student_name": post.student_name, "mine": post.student_email == user.email,
             "is_lecturer": post.student_email == lecturer, "message": post.message, "slide": post.slide,
             "status": question_status(post), "created_at": iso(post.created_at),
             "me_too": len(post.supports),
             "me_too_mine": any(row.student_email == user.email for row in post.supports),
             "replies": [{"id": reply.id, "author_name": reply.author_name,
                          "is_lecturer": reply.author_email == lecturer, "message": reply.message,
                          "created_at": iso(reply.created_at)}
                         for reply in sorted(post.replies, key=lambda reply: reply.id)]}
            for post in forum_posts(db, session_id)]


@router.post("/sessions/{session_id}/forum")
def ask(session_id: int, body: NewPost, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecture = lecture_for_member(db, session_id, user)
        sandbox.check_room(db, user, models.ForumPost, session_id=session_id)
        slide = body.slide
        if slide is not None:
            require(1 <= slide <= lecture.slide_count, 400, "This lecture has no such slide")
            require_shown(db, lecture, user, slide)
        elif "slide" not in body.model_fields_set and lecture.is_active and lecture.slide_count:
            slide = lecture.slide  # an explicit null means a general question
        post = models.ForumPost(session_id=session_id, student_email=user.email, student_name=user.name,
                                message=body.message, slide=slide)
        db.add(post)
        notify(db, [lecture.course.lecturer_email], lecture.course_id, "forum_post", "New class forum question",
               f"{user.name}: {shorten(body.message)}", "session", session_id, except_email=user.email)
        db.flush()
    hub.publish(session_id)
    return {"id": post.id, "slide": slide}


@router.post("/forum/{post_id}/replies")
def reply_to(post_id: int, body: NewReply, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):  # an answer and the asker's "Got it" are handled one after the other
        post, lecture = find_post(db, post_id, user)
        sandbox.check_room(db, user, models.ForumReply, post_id=post_id)
        reply = models.ForumReply(post_id=post_id, author_email=user.email, author_name=user.name, message=body.message)
        db.add(reply)
        if user.email != post.student_email:
            post.asker_status = None  # a new answer needs a new confirmation
        # Somebody who left the course no longer receives its content.
        asker = {post.student_email} & {*course_members(db, lecture.course_id)}
        notify(db, [*asker, lecture.course.lecturer_email], lecture.course_id, "forum_reply",
               "New forum reply", f"{user.name}: {shorten(body.message)}", "session", lecture.id, except_email=user.email)
        db.flush()
        lecture_id, reply_id = lecture.id, reply.id
    hub.publish(lecture_id)
    return {"id": reply_id}


@router.post("/forum/{post_id}/status")
def confirm(post_id: int, body: AskerStatus, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):  # an answer and the asker's "Got it" are handled one after the other
        post, lecture = find_post(db, post_id, user)
        require(post.student_email == user.email, 403, "Only the person who asked can do that")
        require(has_answer(post), 409, "Wait for an answer first")
        if body.status == "unclear" and post.asker_status != "unclear":
            notify(db, [lecture.course.lecturer_email], lecture.course_id, "forum_unclear", "An answer is still unclear",
                   f"{user.name}: {shorten(post.message)}", "session", lecture.id, except_email=user.email)
        post.asker_status = body.status
        lecture_id = lecture.id
    hub.publish(lecture_id)
    return {"status": body.status}


@router.post("/forum/{post_id}/me-too")
def me_too(post_id: int, body: MeToo, user: auth.CurrentUser, db: auth.Db):
    """"I have the same question". Everybody sees only the number, and nobody is notified."""
    with write_lock(db):  # a double tap must count once
        post, lecture = find_post(db, post_id, user)
        require_student(user)
        require(post.student_email not in (user.email, lecture.course.lecturer_email), 403,
                "Only for a question of another student")
        mine = db.query(models.QuestionSupport).filter_by(post_id=post_id, student_email=user.email).first()
        if body.on and not mine:
            db.add(models.QuestionSupport(post_id=post_id, student_email=user.email))
        elif mine and not body.on:
            db.delete(mine)
        db.flush()
        count = db.query(models.QuestionSupport).filter_by(post_id=post_id).count()
        session_id = lecture.id
    hub.publish(session_id)
    return {"count": count, "on": body.on}
