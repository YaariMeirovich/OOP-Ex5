"""Polls: ordinary ones, and "vote, discuss, vote again" concept questions. The rules of one poll are in core/models/polls.py."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session, selectinload

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.core.common import (course_members, find_course, is_lecturer, iso, lecture_for_lecturer,
                                 lecture_for_member, limited_text, limited_title, notify, require, shorten, write_lock)

router = APIRouter(prefix="/api", tags=["polls"])

MIN_MOVEMENT = 5  # students who voted twice, before the lecturer sees how they moved


class PollText(BaseModel):
    """What the lecturer writes, now or while preparing the lecture."""
    question: limited_text(300)
    options: list[limited_title(100)] = Field(min_length=2, max_length=12)
    allow_multiple: bool = False
    is_concept: bool = False
    correct_option: int | None = None

    def require_sense(self):
        require(len(set(self.options)) == len(self.options), 400, "Each option must be different")
        require(not (self.is_concept and self.allow_multiple), 400, "A concept question has a single choice")
        require(self.correct_option is None or self.is_concept and 0 <= self.correct_option < len(self.options),
                400, "Invalid correct option")


class NewPoll(PollText):
    duration_minutes: int | None = Field(default=None, ge=1, le=10080)


class Vote(BaseModel):
    option: int
    round: int | None = None  # the round on the student's screen
    chosen: bool | None = None  # several answers: what the press means on that screen, so an old screen never undoes a vote


class NewComment(BaseModel):
    message: limited_text(1500)


def both_rounds(poll: models.Poll) -> dict | None:
    """Before and after the discussion, only for students who voted in both rounds, so the groups are the same."""
    pairs = poll.compared
    return {"students": len(pairs), "before_correct": sum(before for before, _ in pairs),
            "after_correct": sum(after for _, after in pairs)} if pairs else None


def movement(poll: models.Poll) -> dict | None:
    """How many students moved between the two votes, for the lecturer only. Two equal totals can hide a lot of movement.

    Numbers without names, and only from MIN_MOVEMENT students who voted twice, because these groups are smaller."""
    moves = poll.compared
    if len(moves) < MIN_MOVEMENT:
        return None
    return {"students": len(moves), "to_correct": moves.count((False, True)), "to_wrong": moves.count((True, False)),
            "stayed_correct": moves.count((True, True)), "stayed_wrong": moves.count((False, False))}


def poll_view(poll: models.Poll) -> dict:
    """Everything, as the lecturer sees it. For a student it goes through student_safe()."""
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
    return {"poll_id": poll.id, "question": poll.question, "options": poll.options,
            "allow_multiple": poll.allow_multiple, "is_active": poll.is_open, "expires_at": iso(poll.closes_at),
            "is_concept": poll.is_concept, "round": poll.round, "correct_option": poll.correct_option,
            "slide": poll.slide,
            "both_rounds": both_rounds(poll), "movement": movement(poll),
            "results": results(poll.round), "first_results": results(1) if second else None,
            "total_votes": voters.get(poll.round, 0), "first_total_votes": voters.get(1, 0) if second else None,
            "comments_paused": poll.is_concept and poll.is_open,
            "comments": [{"id": comment.id, "name": comment.author_name, "message": comment.message,
                          "created_at": iso(comment.created_at)}
                         for comment in sorted(poll.comments, key=lambda comment: comment.id)]}


def student_safe(view: dict, voted=False) -> dict:
    """Seeing the majority would make students copy it. A student sees the results of an open poll only after voting,
    and those of an open concept question only after it closes."""
    view = {name: value for name, value in view.items() if name != "movement"}
    if view["is_concept"] and view["is_active"]:
        return {**view, "results": None, "first_results": None, "correct_option": None, "comments": []}
    return {**view, "results": None} if view["is_active"] and not voted else view


def voters_now(db: Session, session_id: int) -> dict[str, frozenset[int]]:
    """Each student who voted in an ordinary poll that is open now, with the numbers of these polls."""
    voted = defaultdict(set)
    for poll in db.query(models.Poll).filter_by(session_id=session_id, is_active=True, is_concept=False):
        if poll.is_open:
            for email, in db.query(models.PollVote.student_email).filter_by(poll_id=poll.id).distinct():
                voted[email].add(poll.id)
    return {email: frozenset(polls) for email, polls in voted.items()}


def find_polls(db: Session, session_id: int) -> list[models.Poll]:
    return db.query(models.Poll).options(selectinload(models.Poll.comments)).filter_by(
        session_id=session_id).order_by(models.Poll.id.desc()).all()


def find_poll(db: Session, poll_id: int) -> models.Poll:
    poll = db.get(models.Poll, poll_id)
    require(poll, 404, "Poll not found")
    return poll


@router.get("/sessions/{session_id}/polls")
def get_polls(session_id: int, user: auth.CurrentUser, db: auth.Db):
    staff = is_lecturer(db, lecture_for_member(db, session_id, user), user)
    polls = find_polls(db, session_id)
    mine = {}
    for poll_id, number, option in db.query(models.PollVote.poll_id, models.PollVote.round, models.PollVote.option
                                            ).filter(models.PollVote.student_email == user.email,
                                                     models.PollVote.poll_id.in_([poll.id for poll in polls])):
        mine.setdefault((poll_id, number), []).append(option)

    def view(poll):
        votes, everything = sorted(mine.get((poll.id, poll.round), [])), poll_view(poll)
        return {**(everything if staff else student_safe(everything, voted=bool(votes))), "my_votes": votes}
    return [view(poll) for poll in polls]


@router.post("/sessions/{session_id}/polls")
def create_poll(session_id: int, body: NewPoll, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = add_poll(db, lecture_for_lecturer(db, session_id, user), user, body)
    hub.publish(session_id)
    return {"poll_id": poll.id}


def add_poll(db: Session, lecture: models.Session, user: models.User, body: NewPoll) -> models.Poll:
    """Inside an open transaction."""
    sandbox.check_room(db, user, models.Poll, session_id=lecture.id)
    body.require_sense()
    require(lecture.is_active or not body.is_concept, 409, "A concept question needs a live lecture")
    require(lecture.is_active or body.duration_minutes, 400, "A poll after the lecture needs a duration")
    lecture.require_no_vote(alone=body.is_concept)
    closes_at = None if lecture.is_active else models.utcnow() + timedelta(minutes=body.duration_minutes)
    poll = models.Poll(session_id=lecture.id, question=body.question, options=body.options,
                       allow_multiple=body.allow_multiple, closes_at=closes_at, is_concept=body.is_concept,
                       correct_option=body.correct_option, slide=lecture.screen_slide if lecture.is_active else None)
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
        poll.require_vote(body.option, body.round)
        mine = db.query(models.PollVote).filter_by(poll_id=poll_id, round=poll.round,
                                                   student_email=user.email).all()
        chosen = {row.option for row in mine}
        wanted = poll.after_press(chosen, body.option, body.chosen)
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
        poll.start_second_vote()
        session_id = poll.session_id
    hub.publish(session_id)
    return {"round": 2}


@router.post("/polls/{poll_id}/close")
def close_poll(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture_for_lecturer(db, poll.session_id, user)
        poll.close()
        session_id = poll.session_id
    hub.publish(session_id)
    return {"is_active": False}


@router.post("/polls/{poll_id}/comments")
def comment_on(poll_id: int, body: NewComment, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        poll = find_poll(db, poll_id)
        lecture = lecture_for_member(db, poll.session_id, user)
        require(not (poll.is_concept and poll.is_open), 409,  # a comment would give the answer away
                {"code": "COMMENTS_PAUSED", "message": "Comments open after voting closes"})
        sandbox.check_room(db, user, models.PollComment, poll_id=poll_id)
        comment = models.PollComment(poll_id=poll_id, email=user.email, author_name=user.name, message=body.message)
        db.add(comment)
        notify(db, [find_course(db, lecture.course_id).lecturer_email], lecture.course_id, "poll_comment",
               "New poll discussion reply", f"{user.name}: {shorten(body.message)}", "session", lecture.id,
               except_email=user.email)
        db.flush()
    hub.publish(lecture.id)
    return {"id": comment.id}
