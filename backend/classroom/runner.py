"""The class plan that runs the lecture: parts written before class, started one after the other.

A question part opens its poll. A task or a break puts one instruction and one clock on every screen. What was not
reached moves to the next class or is dropped, and students see which. Before a part starts, only the lecturer sees it.
"""
from collections import Counter
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.core.common import (is_lecturer, iso, lecture_for_member, lecturer_course, limited_text, member_course,
                                 MIN_GROUP, refuse, require, require_student, write_lock)
from backend.classroom import discussion
from backend.classroom.part_kinds import kind_of, KINDS

router = APIRouter(prefix="/api", tags=["class plan"])
MOST_WAITING = 8


class PartBody(BaseModel):
    kind: Literal["talk", "task", "question", "break"]
    title: limited_text(300)
    minutes: int = Field(ge=1, le=120)
    options: list[limited_text(100)] | None = Field(default=None, min_length=2, max_length=6)
    correct_option: int | None = None

    @model_validator(mode="after")
    def question_has_options(self):
        if not KINDS[self.kind].has_options:
            self.options = self.correct_option = None
        elif not self.options or len(set(self.options)) != len(self.options):
            raise ValueError("A question needs at least two different options")
        elif self.correct_option is not None and not 0 <= self.correct_option < len(self.options):
            raise ValueError("Invalid correct option")
        return self


class NewPart(PartBody):
    session_id: int | None = None  # a live lecture: the part is next in line there
    start: bool = False            # and it starts at once
    plan_item_id: int | None = None  # the topic of the plan that it was made from


class Order(BaseModel):
    ids: list[int] = Field(max_length=100)  # parts that were not reached can make a plan longer than 8


class Leave(BaseModel):
    to: Literal["next", "drop"]


class Signal(BaseModel):
    state: Literal["done", "more", "stuck"] | None


# ---- What each screen may see ----
def public_view(part) -> dict:
    """For students and the projector, and only for a part that started or was left out. Never the correct option."""
    took = part.started_at and part.ended_at and max(1, round((part.ended_at - part.started_at).total_seconds() / 60))
    return {"id": part.id, "kind": part.kind, "title": part.title, "status": part.status, "slide": part.slide,
            "poll_id": part.poll_id, "seconds_left": part.seconds_left if part.status == "current" else None,
            "seconds_in": round((models.utcnow() - part.started_at).total_seconds()) if part.status == "current" else None,
            "took": took}


def staff_view(part) -> dict:
    return {**public_view(part), "minutes": part.minutes, "options": part.options, "correct_option": part.correct_option,
            "moved_from": part.moved_from, "started_at": iso(part.started_at),
            "plan_item_id": part.topic and part.topic.plan_item_id}


def for_students(lecture) -> list[dict]:
    """In the order in which it happened. A part that still waits, here or in the next class, is not mentioned:
    its question would be known before it is asked."""
    shown = [part for part in lecture.parts if part.status not in ("planned", "moved")]
    return [public_view(part) for part in sorted(shown, key=lambda part: (part.started_at is None, part.started_at or 0, part.position))]


def signal_totals(part) -> dict:
    counted = Counter(row.state for row in part.signals)
    if counted.total() < MIN_GROUP:
        return {"few": True, "any": bool(counted)}
    return {name: counted[name] for name in ("done", "more", "stuck")}


def live_view(lecture) -> tuple[dict, dict]:
    """(for everybody, for the lecturer only) in the snapshot of the live lecture."""
    part = lecture.current_part if lecture.is_active else None
    revision = [(p.id, p.status, p.position, p.title, p.minutes, p.poll_id, str(p.clock_ends)) for p in lecture.plan]
    totals = signal_totals(part) if part and kind_of(part).takes_signals else None
    return {"part": part and public_view(part)}, {"parts_rev": discussion.short_hash(revision), "signals": totals}


def drafts(db, course_id: str) -> list[models.ClassPart]:
    return db.query(models.ClassPart).filter_by(course_id=course_id, session_id=None).order_by(
        models.ClassPart.position, models.ClassPart.id).all()


# ---- Start and end of a lecture (called inside an open transaction) ----
def take_drafts(db, lecture):
    for part in drafts(db, lecture.course_id):
        part.session_id = lecture.id


def move_to_next(db, part):
    waiting = drafts(db, part.course_id)
    if len(waiting) >= 2 * MOST_WAITING:  # nobody looked at these plans for a long time
        part.leave_out()
        return
    db.add(part.move_to_next_class(waiting[-1].position + 1 if waiting else 1))
    db.flush()


def finish(db, lecture):
    """Both ways a lecture can end call this. What was not reached waits for the next class.

    Only when twice the usual number of parts waits already are the rest left out, and the lecture still lists them."""
    if part := lecture.current_part:
        part.end()
    for part in lecture.plan:
        if part.status == "planned":
            move_to_next(db, part)


# ---- Writing the plan ----
def find_part(db, part_id: int, user) -> models.ClassPart:
    part = db.get(models.ClassPart, part_id)
    require(part, 404, "This part no longer exists")
    lecturer_course(db, part.course_id, user)
    return part


@router.post("/courses/{course_id}/parts")
def add_part(course_id: str, body: NewPart, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecturer_course(db, course_id, user)
        if body.session_id is None:
            waiting = drafts(db, course_id)
            position = waiting[-1].position + 1 if waiting else 1
        else:
            lecture = db.get(models.Session, body.session_id)
            require(lecture and lecture.course_id == course_id, 404, "Lecture not found")
            lecture.require_live()
            sandbox.check_room(db, user, models.ClassPart, session_id=lecture.id)
            waiting = [part for part in lecture.plan if part.status == "planned"]
            position = waiting[0].position - 1 if waiting else 1 + max((part.position for part in lecture.parts), default=0)
        require(len(waiting) < MOST_WAITING, 409, f"A plan has up to {MOST_WAITING} parts")
        part = models.ClassPart(course_id=course_id, position=position, **body.model_dump(exclude={"start", "plan_item_id"}))
        if body.plan_item_id is not None:
            topic = db.get(models.PlanItem, body.plan_item_id)
            require(topic and topic.course_id == course_id, 404, "Plan topic not found")
            part.topic = models.PartTopic(plan_item_id=topic.id)
        db.add(part)
        db.flush()
        if body.start and body.session_id:
            begin(db, part, user)
        result = staff_view(part)
    if body.session_id:
        hub.publish(body.session_id)
    return result


@router.post("/courses/{course_id}/parts/order")
def order_parts(course_id: str, body: Order, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecturer_course(db, course_id, user)
        waiting = {part.id: part for part in drafts(db, course_id)}
        if sorted(body.ids) != sorted(waiting):
            refuse(409, "PLAN_CHANGED", "The plan changed in another window. Look at it again")
        for position, part_id in enumerate(body.ids, 1):
            waiting[part_id].position = position
    return {"ids": body.ids}


@router.patch("/parts/{part_id}")
def change_part(part_id: int, body: PartBody, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        part = find_part(db, part_id, user)
        part.require_waiting()
        for name, value in body.model_dump().items():
            setattr(part, name, value)
        result, session_id = staff_view(part), part.session_id
    if session_id:
        hub.publish(session_id)
    return result


@router.delete("/parts/{part_id}")
def remove_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        part = find_part(db, part_id, user)
        part.require_waiting()
        session_id = part.session_id
        db.delete(part)
    if session_id:
        hub.publish(session_id)
    return {"removed": True}


# ---- In class ----
def live_part(db, part_id: int, user) -> models.ClassPart:
    part = find_part(db, part_id, user)
    require(part.session, 409, "Start the lecture first")
    part.session.require_live()
    return part


def begin(db, part, user):
    lecture = part.session
    lecture.require_no_slide_check()
    if before := lecture.current_part:  # the class goes on, so the last part stops
        kind_of(before).stop(before)
    kind_of(part).start(db, part, user)


@router.post("/parts/{part_id}/start")
def start_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    """The page names the part it showed as next. An old window or a second click never starts another one."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        lecture = part.session
        if part.status != "current":
            part.require_waiting()
            begin(db, part, user)
        result, session_id = staff_view(part), lecture.id
    hub.publish(session_id)
    return result


@router.post("/parts/{part_id}/end")
def stop_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    """"Back to class": every screen shows the slide again, and the next part waits."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        if part.status == "current":
            kind_of(part).require_can_stop(part)
            kind_of(part).stop(part)
        session_id = part.session_id
    hub.publish(session_id)
    return {"status": part.status}


@router.post("/parts/{part_id}/extend")
def extend_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        part = live_part(db, part_id, user)
        if part.status != "current":
            refuse(409, "NO_CLOCK", "This part is no longer running")
        kind_of(part).extend(part)
        db.flush()
        result, session_id = {"seconds_left": part.seconds_left}, part.session_id
    hub.publish(session_id)
    return result


@router.post("/parts/{part_id}/leave")
def leave_part(part_id: int, body: Leave, user: auth.CurrentUser, db: auth.Db):
    """"We will not get to this today". Students see where it went."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        part.require_waiting()
        if body.to == "next":
            move_to_next(db, part)
        else:
            part.leave_out()
        result, session_id = {"status": part.status}, part.session_id
    hub.publish(session_id)
    return result


@router.post("/parts/{part_id}/signal")
def signal(part_id: int, body: Signal, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        part = db.get(models.ClassPart, part_id)
        require(part and part.session, 404, "This part no longer exists")
        member_course(db, part.course_id, user)
        require_student(user)
        if part.status != "current" or not kind_of(part).takes_signals or not part.session.is_active:
            refuse(409, "TASK_ENDED", "This task has ended")
        mine = db.query(models.PartSignal).filter_by(part_id=part_id, student_email=user.email).first()
        if mine and body.state is None:
            db.delete(mine)
        elif mine:
            mine.state = body.state
        elif body.state:
            db.add(models.PartSignal(part_id=part_id, student_email=user.email, state=body.state))
        session_id = part.session_id
    hub.publish(session_id)
    return {"state": body.state}


@router.get("/sessions/{session_id}/parts")
def lecture_parts(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    if is_lecturer(db, lecture, user):
        return {"parts": [staff_view(part) for part in lecture.plan]}
    part = lecture.current_part
    mine = part and db.query(models.PartSignal).filter_by(part_id=part.id, student_email=user.email).first()
    return {"parts": for_students(lecture), "my_signal": mine.state if mine else None}
