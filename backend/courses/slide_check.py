"""Check this slide: many are lost, so the lecturer asks one question, explains, and the class votes again.

The votes are an ordinary concept question (discussion.py). This module opens it on the slide of the screen, closes the
first vote without showing the answer, and saves what the lecturer decided. Only the lecturer sees the check itself.
"""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.accounts import auth
from backend.classroom import discussion, runner
from backend.classroom.lost_signals import signals
from backend.core import hub, models
from backend.core.common import (lecture_for_lecturer, limited_text, MIN_GROUP, refuse, require, require_live,
                                 write_lock)
from backend.courses import planning

router = APIRouter(prefix="/api", tags=["slide check"])


class NewCheck(BaseModel):
    slide: int  # the slide on the lecturer's screen, to refuse a question that arrives after a change
    question: limited_text(300)
    options: list[limited_text(100)] = Field(min_length=2, max_length=6)
    correct_option: int = Field(ge=0)
    part_id: int | None = None  # a waiting question of the class plan, asked now with this text


class Decision(BaseModel):
    decision: Literal["clear", "next"]


@router.post("/sessions/{session_id}/check")
def open_check(session_id: int, body: NewCheck, user: auth.CurrentUser, db: auth.Db):
    with signals.lock, write_lock(db):  # the class cannot move to another slide between the check and the poll
        lecture = lecture_for_lecturer(db, session_id, user)
        require_live(lecture)
        if not lecture.slide_count:
            refuse(409, "NO_SLIDES", "This lecture has no slides")
        discussion.require_free(lecture, alone=True)
        running = runner.current(lecture)
        if running and running.kind in runner.CLOCK:  # a check never ends a task or a break by itself, or competes with it
            refuse(409, "TASK_RUNNING", "A break is running. End it before you open a vote" if running.kind == "break"
                   else "A task is running. End it before you open a vote")
        if body.slide != lecture.slide:
            refuse(409, "SLIDE_CHANGED", f"The class is on slide {lecture.slide} now. Go back to slide {body.slide} to ask about it")
        if not db.query(models.SlidePulse).filter_by(session_id=session_id, slide=body.slide).first():
            refuse(409, "NOT_LOST", f"A check opens once {MIN_GROUP} students are lost on the slide")
        poll = planned_poll(db, lecture, user, body) if body.part_id is not None else discussion.add_poll(
            db, lecture, user, discussion.NewPoll(question=body.question, options=body.options, is_concept=True,
                                                  correct_option=body.correct_option))
        lost = signals.count(session_id)
        poll.slide_check = models.SlideCheck(lost=lost if lost >= MIN_GROUP else None)
        db.flush()
        result = discussion.check_view(poll)
    hub.publish(session_id)
    return result


def planned_poll(db, lecture, user, body: NewCheck) -> models.Poll:
    """The question of the plan starts like any other part, with the text and the answer that the lecturer confirmed."""
    part = runner.find_part(db, body.part_id, user)
    require(part.session_id == lecture.id and part.kind == "question", 404, "This part no longer exists")
    runner.require_waiting(part)
    part.title, part.options, part.correct_option = body.question, body.options, body.correct_option
    runner.begin(db, part, user)
    return discussion.find_poll(db, part.poll_id)


def find_check(db, poll_id: int, user) -> models.Poll:
    poll = db.get(models.Poll, poll_id)
    require(poll and poll.slide_check, 404, "This check no longer exists")
    lecture_for_lecturer(db, poll.session_id, user)
    require_live(poll.session)
    return poll


@router.post("/checks/{poll_id}/explain")
def explain(poll_id: int, user: auth.CurrentUser, db: auth.Db):
    """Closes the first vote. The answer stays hidden, and the same question opens again after the explanation.

    When nobody voted there is nothing to compare, so the question closes."""
    with write_lock(db):
        poll = find_check(db, poll_id, user)
        discussion.require_open(poll)
        require(poll.round == 1, 409, "The second round already started")
        if not poll.votes:
            poll.is_active = False
        elif not poll.slide_check.explained_at:
            poll.slide_check.explained_at = models.utcnow()
        db.flush()
        result, session_id = discussion.check_view(poll), poll.session_id
    hub.publish(session_id)
    return result


@router.post("/checks/{poll_id}/decide")
def decide(poll_id: int, body: Decision, user: auth.CurrentUser, db: auth.Db):
    with signals.lock:
        with write_lock(db):
            poll = find_check(db, poll_id, user)
            if discussion.poll_open(poll):
                refuse(409, "POLL_OPEN", "Close the voting first")
            check, lecture = poll.slide_check, poll.session
            if check.decision and check.decision != body.decision:
                refuse(409, "DECIDED", "This slide was already decided in another window")
            first_time, topic = not check.decision, None
            if first_time:
                check.decision, check.decided_at = body.decision, models.utcnow()
                if body.decision == "next":
                    planning.bring_back(db, lecture, poll.slide, user)
                else:
                    topic = planning.take_off(db, lecture, poll.slide)
                part = runner.current(lecture)
                if part and part.poll_id == poll.id:  # the question of the plan is finished too
                    part.end()
            on_screen = lecture.slide == poll.slide
            result, session_id = {**discussion.check_view(poll), "topic": topic}, lecture.id
        if first_time and on_screen:  # after the commit, because the signals live in memory
            signals.settle(session_id, clear=body.decision == "clear")
    hub.publish(session_id)
    return result
