"""Questions tied to slides, and polls: ordinary ones and "vote, discuss, vote again" concept questions."""
import hashlib
from collections import Counter
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, Session, object_session, selectinload

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.classroom import promises
from backend.core.common import (course_members, find_course, is_lecturer, iso, lecture_for_lecturer,
                                 lecture_for_member, limited_text, MIN_GROUP, notify, refuse, require, require_student,
                                 write_lock)

router = APIRouter(prefix="/api", tags=["discussion"])


# ---- Slides that were already shown ----
def shown_slides(lecture: models.Session) -> int:
    """The furthest slide the class has reached."""
    return max(lecture.max_slide, lecture.slide)


def last_visible_slide(db: Session, lecture: models.Session, user: models.User) -> int:
    """During the lecture students cannot look ahead (the next slide may hold an answer). After it, all is open.

    The projector window uses the lecturer's login, so it is never limited."""
    if lecture.is_active and not is_lecturer(db, lecture, user):
        return min(shown_slides(lecture), lecture.slide_count)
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


OPEN = ("unanswered", "promised", "unclear")


def has_answer(post: models.ForumPost) -> bool:
    return any(reply.author_email != post.student_email for reply in post.replies)


def question_status(post: models.ForumPost) -> str:
    """Silence is never counted as understanding: only the asker can confirm an answer.

    A promised answer is still coming, also when a classmate replied meanwhile."""
    if has_answer(post) and post.asker_status:
        return post.asker_status
    if post.promise and post.promise.status == "open":
        return "promised"
    return "not_confirmed" if has_answer(post) else "unanswered"


def forum_posts(db: Session, session_id: int) -> list[models.ForumPost]:
    return db.query(models.ForumPost).options(selectinload(models.ForumPost.replies), joinedload(models.ForumPost.promise),
                                             selectinload(models.ForumPost.supports)).filter_by(
        session_id=session_id).order_by(models.ForumPost.id.desc()).all()


def forum_revision(db: Session, session_id: int) -> str:
    """Changes with every question, reply, status or "me too", so open screens know when to reload the forum."""
    posts = db.execute(select(models.ForumPost.id, models.ForumPost.asker_status).where(
        models.ForumPost.session_id == session_id).order_by(models.ForumPost.id)).all()
    last_reply = db.scalar(select(func.max(models.ForumReply.id)).join(models.ForumPost).where(
        models.ForumPost.session_id == session_id))
    support = db.execute(select(models.QuestionSupport.post_id, func.count()).join(models.ForumPost).where(
        models.ForumPost.session_id == session_id).group_by(models.QuestionSupport.post_id).order_by(
        models.QuestionSupport.post_id)).all()
    promised = db.execute(select(models.Promise.id, models.Promise.status).where(
        models.Promise.session_id == session_id).order_by(models.Promise.id)).all()
    state = [tuple(post) for post in posts], [tuple(row) for row in promised], last_reply, [tuple(row) for row in support]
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
             "status": question_status(post), "promised": bool(post.promise and post.promise.status == "open"),
             "created_at": iso(post.created_at),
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
               f"{user.name}: {body.message[:150]}", "session", session_id, except_email=user.email)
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
        if user.email == lecture.course.lecturer_email:
            promises.close_with_reply(post, body.message)
        # Somebody who left the course no longer receives its content.
        asker = {post.student_email} & {*course_members(db, lecture.course_id)}
        notify(db, [*asker, lecture.course.lecturer_email], lecture.course_id, "forum_reply",
               "New forum reply", f"{user.name}: {body.message[:150]}", "session", lecture.id, except_email=user.email)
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
                   f"{user.name}: {post.message[:150]}", "session", lecture.id, except_email=user.email)
        if body.status == "unclear":
            promises.open_again(post)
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


def checked_polls(db: Session, session_ids) -> list[models.Poll]:
    """The polls of slide checks with their votes, oldest first."""
    return (db.query(models.Poll).join(models.SlideCheck).options(selectinload(models.Poll.votes),
                                                                  joinedload(models.Poll.slide_check), joinedload(models.Poll.session))
            .filter(models.Poll.session_id.in_(session_ids)).order_by(models.Poll.id).all())


@router.get("/sessions/{session_id}/question-heatmap")
def question_heatmap(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """Questions per slide. Open = unanswered, or answered and still unclear to the asker.

    Only the lecturer also gets lost_peak, the most students who were lost at the same time on that slide,
    and the last check of that slide."""
    lecture = lecture_for_member(db, session_id, user)
    asked, still_open = Counter(), Counter()
    for post in forum_posts(db, session_id):
        if post.student_email == lecture.course.lecturer_email:
            continue  # an announcement by the lecturer is not a question
        asked[post.slide] += 1
        still_open[post.slide] += question_status(post) in OPEN
    slides = [{"slide": number, "questions": asked[number], "open": still_open[number]}
              for number in range(1, lecture.slide_count + 1)]
    if is_lecturer(db, lecture, user):
        peaks = {row.slide: row.peak for row in db.query(models.SlidePulse).filter_by(session_id=session_id)}
        checks = {poll.slide: poll for poll in checked_polls(db, [session_id])}
        for item in slides:
            item["lost_peak"] = peaks.get(item["slide"])
            item["check"] = check_view(checks[item["slide"]]) if item["slide"] in checks else None
    return {"slides": slides, "general": asked[None]}


# ---- Polls ----
MIN_MOVEMENT = 5  # students who voted twice, before the lecturer sees how they moved


class NewPoll(BaseModel):
    question: limited_text(300)
    options: list[limited_text(100)] = Field(min_length=2, max_length=12)
    allow_multiple: bool = False
    duration_minutes: int | None = Field(default=None, ge=1, le=10080)
    is_concept: bool = False
    correct_option: int | None = None
    plan_item_id: int | None = None  # the topic of the lecturer's plan that this question checks


class Vote(BaseModel):
    option: int
    round: int | None = None  # the round on the student's screen
    chosen: bool | None = None  # several answers: what the press means on that screen, so an old screen never undoes a vote


class NewComment(BaseModel):
    message: limited_text(1500)


def poll_open(poll: models.Poll) -> bool:
    if poll.closes_at:
        return poll.is_active and models.utcnow() < poll.closes_at
    return poll.is_active and poll.session.is_active


def both_rounds(poll: models.Poll) -> dict | None:
    """Before and after the discussion, only for students who voted in both rounds, so the groups are the same."""
    if not poll.is_concept or poll.correct_option is None or poll.round != 2 or poll_open(poll):
        return None
    first, second = ({row.student_email: row.option for row in poll.votes if row.round == number}
                     for number in (1, 2))
    same = first.keys() & second.keys()
    if len(same) < MIN_GROUP:
        return None
    return {"students": len(same), "before_correct": sum(first[email] == poll.correct_option for email in same),
            "after_correct": sum(second[email] == poll.correct_option for email in same)}


def check_pause(poll: models.Poll) -> str | None:
    """In a slide check the lecturer explains between the votes. "now": nobody can vote. "over": the second vote came after it.

    The poll itself stays open meanwhile, so no screen shows the answer before the second vote."""
    if not poll.slide_check or not poll.slide_check.explained_at:
        return None
    return "over" if poll.round == 2 else "now" if poll_open(poll) else None


def to_explain(poll: models.Poll, options: list[int]) -> dict:
    """What the lecturer should talk about: the correct answer, and the wrong one that most chose (several when equal).

    A few voters say nothing about the class, so then wrong is None."""
    wrong = Counter(option for option in options if option != poll.correct_option)
    most = max(wrong.values(), default=0)
    return {"correct": poll.options[poll.correct_option],
            "wrong": [poll.options[option] for option in sorted(wrong) if wrong[option] == most]
            if len(options) >= MIN_GROUP else None, "count": most if len(options) >= MIN_GROUP else None}


def check_view(poll: models.Poll) -> dict | None:
    """The whole story of a checked slide, for the lecturer only: lost, first vote, second vote, decision."""
    check = poll.slide_check
    if not check:
        return None
    first = [vote.option for vote in poll.votes if vote.round == 1]
    stage = ("result" if not poll_open(poll) else "second" if poll.round == 2 else "explain" if check.explained_at else "first")
    return {"poll_id": poll.id, "slide": poll.slide, "stage": stage, "round": poll.round, "lost": check.lost,
            "voted": sum(vote.round == poll.round for vote in poll.votes),
            "first": {"correct": first.count(poll.correct_option), "voters": len(first)}
            if stage != "first" and len(first) >= MIN_GROUP else None,
            "to_explain": to_explain(poll, first) if stage == "explain" else None,
            "both": both_rounds(poll), "decision": check.decision}


def movement(poll: models.Poll) -> dict | None:
    """How many students moved between the two votes, for the lecturer only. Two equal totals can hide a lot of movement.

    Numbers without names, and only from MIN_MOVEMENT students who voted twice, because these groups are smaller."""
    if both_rounds(poll) is None:
        return None
    first, second = ({row.student_email: row.option == poll.correct_option for row in poll.votes if row.round == number}
                     for number in (1, 2))
    moves = [(first[email], second[email]) for email in first.keys() & second.keys()]
    if len(moves) < MIN_MOVEMENT:
        return None
    return {"students": len(moves), "to_correct": moves.count((False, True)), "to_wrong": moves.count((True, False)),
            "stayed_correct": moves.count((True, True)), "stayed_wrong": moves.count((False, False))}


def poll_view(poll: models.Poll, staff: bool) -> dict:
    db = object_session(poll)
    counts = {(number, option): votes for number, option, votes in db.execute(
        select(models.PollVote.round, models.PollVote.option, func.count()).where(
            models.PollVote.poll_id == poll.id).group_by(models.PollVote.round, models.PollVote.option))}
    voters = dict(db.execute(  # people, not ticks: one person can choose several options
        select(models.PollVote.round, func.count(models.PollVote.student_email.distinct())).where(
            models.PollVote.poll_id == poll.id).group_by(models.PollVote.round)).all())

    def results(number):
        return [counts.get((number, index), 0) for index in range(len(poll.options))]

    second = poll.round == 2
    view = {"poll_id": poll.id, "question": poll.question, "options": poll.options,
            "allow_multiple": poll.allow_multiple, "is_active": poll_open(poll), "expires_at": iso(poll.closes_at),
            "is_concept": poll.is_concept, "round": poll.round, "correct_option": poll.correct_option,
            "slide": poll.slide, "in_practice": poll.in_practice, "plan_item_id": poll.plan_item_id,
            "both_rounds": both_rounds(poll), "movement": movement(poll),
            "results": results(poll.round), "first_results": results(1) if second else None,
            "total_votes": voters.get(poll.round, 0), "first_total_votes": voters.get(1, 0) if second else None,
            "pause": check_pause(poll),
            "comments_paused": poll.is_concept and poll_open(poll),
            "comments": [{"id": comment.id, "name": comment.author_name, "message": comment.message,
                          "created_at": iso(comment.created_at)}
                         for comment in sorted(poll.comments, key=lambda comment: comment.id)]}
    return view if staff else student_safe(view)


def student_safe(view: dict) -> dict:
    """Seeing the majority would make students copy it, so an open concept question hides every result."""
    view = {name: value for name, value in view.items() if name not in ("in_practice", "plan_item_id", "movement")}
    if view["is_concept"] and view["is_active"]:
        return {**view, "results": None, "first_results": None, "correct_option": None, "comments": []}
    return view


def find_polls(db: Session, session_id: int) -> list[models.Poll]:
    return db.query(models.Poll).options(selectinload(models.Poll.comments), joinedload(models.Poll.slide_check)).filter_by(
        session_id=session_id).order_by(models.Poll.id.desc()).all()


def find_poll(db: Session, poll_id: int) -> models.Poll:
    poll = db.get(models.Poll, poll_id)
    require(poll, 404, "Poll not found")
    return poll


def require_open(poll: models.Poll):
    require(poll_open(poll), 409, {"code": "POLL_CLOSED", "message": "This poll is closed"})


@router.get("/sessions/{session_id}/polls")
def get_polls(session_id: int, user: auth.CurrentUser, db: auth.Db):
    staff = is_lecturer(db, lecture_for_member(db, session_id, user), user)
    polls = find_polls(db, session_id)
    mine = {}
    for poll_id, number, option in db.query(models.PollVote.poll_id, models.PollVote.round, models.PollVote.option
                                            ).filter(models.PollVote.student_email == user.email,
                                                     models.PollVote.poll_id.in_([poll.id for poll in polls])):
        mine.setdefault((poll_id, number), []).append(option)
    return [{**poll_view(poll, staff), "my_votes": sorted(mine.get((poll.id, poll.round), []))} for poll in polls]


@router.post("/sessions/{session_id}/polls")
def create_poll(session_id: int, body: NewPoll, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = add_poll(db, lecture_for_lecturer(db, session_id, user), user, body)
    hub.publish(session_id)
    return {"poll_id": poll.id}


def require_free(lecture: models.Session, alone: bool):
    """A concept question (planned, a slide check or asked freely) has the attention of the class alone.

    Two ordinary polls may be open together. The caller holds the write lock, so two windows cannot both pass."""
    if lecture.is_active and any(poll_open(poll) and (alone or poll.is_concept) for poll in lecture.polls):
        refuse(409, "POLL_OPEN", "A vote is already open. Close it first")


def add_poll(db: Session, lecture: models.Session, user: models.User, body: NewPoll) -> models.Poll:
    """Inside an open transaction: from the poll form, and from a question of the class plan."""
    sandbox.check_room(db, user, models.Poll, session_id=lecture.id)
    require(len(set(body.options)) == len(body.options), 400, "Each option must be different")
    if body.is_concept:
        require(lecture.is_active, 409, "A concept question needs a live lecture")
        require(not body.allow_multiple, 400, "A concept question has a single choice")
    require(body.correct_option is None or body.is_concept and 0 <= body.correct_option < len(body.options),
            400, "Invalid correct option")
    require(lecture.is_active or body.duration_minutes, 400, "A poll after the lecture needs a duration")
    require_free(lecture, alone=body.is_concept)
    if body.plan_item_id is not None:
        item = db.get(models.PlanItem, body.plan_item_id)
        require(item and item.course_id == lecture.course_id, 404, "Plan item not found")
    closes_at = None if lecture.is_active else models.utcnow() + timedelta(minutes=body.duration_minutes)
    poll = models.Poll(session_id=lecture.id, question=body.question, options=body.options,
                       allow_multiple=body.allow_multiple, closes_at=closes_at, is_concept=body.is_concept,
                       correct_option=body.correct_option, plan_item_id=body.plan_item_id,
                       slide=lecture.slide if lecture.slide_count else None)
    db.add(poll)
    notify(db, course_members(db, lecture.course_id), lecture.course_id, "new_poll", "New class poll",
           body.question, "session", lecture.id)
    db.flush()
    return poll


@router.post("/polls/{poll_id}/vote")
def vote(poll_id: int, body: Vote, user: auth.CurrentUser, db: auth.Db):
    require(user.role == "student", 403, "Only students can vote")
    with write_lock(db):  # two parallel taps must not both see "no vote yet"
        poll = find_poll(db, poll_id)
        lecture_for_member(db, poll.session_id, user)
        require_open(poll)
        require(body.round in (None, poll.round), 409, {  # a slow first vote must not count as the second one
            "code": "ROUND_CHANGED", "message": "The second vote started. Vote again after the discussion"})
        if check_pause(poll) == "now":
            refuse(409, "VOTE_PAUSED", "The first vote is closed. A second vote opens after the explanation")
        require(0 <= body.option < len(poll.options), 400, "Invalid poll option")
        mine = db.query(models.PollVote).filter_by(poll_id=poll_id, round=poll.round,
                                                   student_email=user.email).all()
        chosen = {row.option for row in mine}
        # Multiple choice: tapping an option again removes it (like WhatsApp). Single choice: replace.
        if not poll.allow_multiple:
            wanted = {body.option}
        elif body.chosen is None:
            wanted = chosen ^ {body.option}
        else:
            wanted = chosen | {body.option} if body.chosen else chosen - {body.option}
        for row in mine:
            if row.option not in wanted:
                db.delete(row)
        for option in wanted - chosen:
            db.add(models.PollVote(poll_id=poll_id, round=poll.round, student_email=user.email, option=option))
        session_id, result = poll.session_id, {"my_votes": sorted(wanted), "round": poll.round}
    hub.publish(session_id)
    hub.tell(session_id, user.email, {"type": "votes", "poll_id": poll_id, **result})
    return result


@router.post("/polls/{poll_id}/revote")
def revote(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    """Second round after students discussed. The first round is kept for the before/after comparison."""
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture_for_lecturer(db, poll.session_id, user)
        require(poll.is_concept, 400, "Only a concept question has a second round")
        require_open(poll)
        require(poll.round == 1, 409, "The second round already started")
        require(poll.votes, 409, {"code": "NO_VOTES", "message": "Nobody has voted yet"})
        poll.round, session_id = 2, poll.session_id
    hub.publish(session_id)
    return {"round": 2}


@router.post("/polls/{poll_id}/close")
def close_poll(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture_for_lecturer(db, poll.session_id, user)
        poll.is_active, session_id = False, poll.session_id
    hub.publish(session_id)
    return {"is_active": False}


@router.post("/polls/{poll_id}/comments")
def comment_on(poll_id: int, body: NewComment, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture = lecture_for_member(db, poll.session_id, user)
        require(not (poll.is_concept and poll_open(poll)), 409,  # a comment would give the answer away
                {"code": "COMMENTS_PAUSED", "message": "Comments open after voting closes"})
        sandbox.check_room(db, user, models.PollComment, poll_id=poll_id)
        comment = models.PollComment(poll_id=poll_id, email=user.email, author_name=user.name, message=body.message)
        db.add(comment)
        notify(db, [find_course(db, lecture.course_id).lecturer_email], lecture.course_id, "poll_comment",
               "New poll discussion reply", f"{user.name}: {body.message[:150]}", "session", lecture.id,
               except_email=user.email)
        db.flush()
    hub.publish(lecture.id)
    return {"id": comment.id}
