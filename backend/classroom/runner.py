"""The class plan that runs the lecture: parts written before class, started one after the other.

A question part opens its poll. A task or a break puts one instruction and one clock on every screen. What was not
reached moves to the next class or is dropped, and students see which. Before a part starts, only the lecturer sees it.
"""
from collections import Counter
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from backend.accounts import auth, sandbox
from backend.core import hub, models
from backend.core.common import (is_lecturer, iso, lecture_for_member, lecturer_course, limited_text, member_course,
                                 MIN_GROUP, refuse, require, require_live, require_student, write_lock)
from backend.classroom import discussion
from backend.classroom.topics import last_questions

router = APIRouter(prefix="/api", tags=["class plan"])
MOST_WAITING = 8
CLOCK = ("task", "break")


class PartBody(BaseModel):
    kind: Literal["talk", "task", "question", "break"]
    title: limited_text(300)
    minutes: int = Field(ge=1, le=120)
    options: list[limited_text(100)] | None = Field(default=None, min_length=2, max_length=6)
    correct_option: int | None = None

    @model_validator(mode="after")
    def question_has_options(self):
        if self.kind != "question":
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
def seconds_left(part) -> int | None:
    return part.clock_ends and max(0, round((part.clock_ends - models.utcnow()).total_seconds()))


def public_view(part) -> dict:
    """For students and the projector, and only for a part that started or was left out. Never the correct option."""
    took = part.started_at and part.ended_at and max(1, round((part.ended_at - part.started_at).total_seconds() / 60))
    return {"id": part.id, "kind": part.kind, "title": part.title, "status": part.status, "slide": part.slide,
            "poll_id": part.poll_id, "seconds_left": seconds_left(part) if part.status == "current" else None,
            "seconds_in": round((models.utcnow() - part.started_at).total_seconds()) if part.status == "current" else None,
            "took": took}


def staff_view(part) -> dict:
    return {**public_view(part), "minutes": part.minutes, "options": part.options, "correct_option": part.correct_option,
            "moved_from": part.moved_from, "started_at": iso(part.started_at),
            "plan_item_id": part.topic and part.topic.plan_item_id}


def in_order(parts) -> list:
    return sorted(parts, key=lambda part: (part.position, part.id))


def current(lecture) -> models.ClassPart | None:
    return next((part for part in lecture.parts if part.status == "current"), None)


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
    part = current(lecture) if lecture.is_active else None
    revision = [(p.id, p.status, p.position, p.title, p.minutes, p.poll_id, str(p.clock_ends)) for p in in_order(lecture.parts)]
    totals = signal_totals(part) if part and part.kind == "task" else None
    return {"part": part and public_view(part)}, {"parts_rev": discussion.short_hash(revision), "signals": totals}


def drafts(db, course_id: str) -> list[models.ClassPart]:
    return in_order(db.query(models.ClassPart).filter_by(course_id=course_id, session_id=None))


# ---- Start and end of a lecture (called inside an open transaction) ----
def take_drafts(db, lecture):
    for part in drafts(db, lecture.course_id):
        part.session_id = lecture.id


def move_to_next(db, part):
    """The next class gets its own copy, so this lecture still says that the part was not reached."""
    waiting = drafts(db, part.course_id)
    if len(waiting) >= 2 * MOST_WAITING:  # nobody looked at these plans for a long time
        part.status = "dropped"
        return
    part.status = "moved"
    db.add(models.ClassPart(course_id=part.course_id, kind=part.kind, title=part.title, minutes=part.minutes,
                            options=part.options, correct_option=part.correct_option, moved_from=part.id, topic=topic_link(part),
                            position=waiting[-1].position + 1 if waiting else 1))
    db.flush()


def topic_link(part) -> models.PartTopic | None:
    return part.topic and models.PartTopic(plan_item_id=part.topic.plan_item_id)


def finish(db, lecture):
    """Both ways a lecture can end call this. What was not reached waits for the next class.

    Only when twice the usual number of parts waits already are the rest left out, and the lecture still lists them."""
    if part := current(lecture):
        part.end()
    for part in in_order(lecture.parts):
        if part.status == "planned":
            move_to_next(db, part)


# ---- Writing the plan ----
def find_part(db, part_id: int, user) -> models.ClassPart:
    part = db.get(models.ClassPart, part_id)
    require(part, 404, "This part no longer exists")
    lecturer_course(db, part.course_id, user)
    return part


def require_waiting(part):
    if part.status != "planned":
        refuse(409, "PART_STARTED", "This part already started or was left out")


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
            require_live(lecture)
            sandbox.check_room(db, user, models.ClassPart, session_id=lecture.id)
            waiting = [part for part in in_order(lecture.parts) if part.status == "planned"]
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
        require_waiting(part)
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
        require_waiting(part)
        session_id = part.session_id
        db.delete(part)
    if session_id:
        hub.publish(session_id)
    return {"removed": True}


# ---- In class ----
def live_part(db, part_id: int, user) -> models.ClassPart:
    part = find_part(db, part_id, user)
    require(part.session, 409, "Start the lecture first")
    require_live(part.session)
    return part


def checked_topic(db, part) -> int | None:
    """The open plan topic that a question part checks, so its result reaches the topic like an ad hoc question.

    A part that was made from a topic knows it, also after the lecturer changed the words. A topic that was covered in the
    meantime stays covered: a weak answer is then suggested as a new topic. Without such a topic only the same text,
    without the spaces around it, links them: the name of the topic, or else the question that its slide had before. Exactly
    one open topic must have it. A question that is not linked can be asked again; a wrong link would show a false result."""
    if part.topic:
        topic = db.get(models.PlanItem, part.topic.plan_item_id)
        return topic.id if topic and not topic.done else None
    topics = db.query(models.PlanItem).filter_by(course_id=part.course_id, done=False).all()
    questions = {item_id: poll.question for item_id, poll in last_questions(db, topics).items()}
    for words in ({item.id: item.label for item in topics}, questions):
        same = [item_id for item_id, text in words.items() if text.strip() == part.title.strip()]
        if same:
            return same[0] if len(same) == 1 else None
    return None


def require_no_check(lecture):
    """A slide check runs until its second vote. Going on would close it, show the answer and lose that vote."""
    if any(poll.slide_check and discussion.poll_open(poll) for poll in lecture.polls):
        refuse(409, "CHECK_OPEN", "Finish the slide check first")


def begin(db, part, user):
    lecture = part.session or db.get(models.Session, part.session_id)
    require_no_check(lecture)
    if before := current(lecture):
        close_question(before)
        before.end()
    now = models.utcnow()
    part.status, part.started_at = "current", now  # a question is refused below when another vote is open
    part.slide = lecture.slide if lecture.slide_count else None
    if part.kind in CLOCK:
        part.clock_ends = now + timedelta(minutes=part.minutes)
    if part.kind == "question":
        part.poll_id = discussion.add_poll(db, lecture, user, discussion.NewPoll(
            question=part.title, options=part.options, is_concept=True, correct_option=part.correct_option,
            plan_item_id=checked_topic(db, part))).id


@router.post("/parts/{part_id}/start")
def start_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    """The page names the part it showed as next. An old window or a second click never starts another one."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        lecture = part.session
        if part.status != "current":
            require_waiting(part)
            begin(db, part, user)
        result, session_id = staff_view(part), lecture.id
    hub.publish(session_id)
    return result


def close_question(part):
    """The class goes on, so voting on the question of the last part ends."""
    if part.poll_id:
        poll = next((poll for poll in part.session.polls if poll.id == part.poll_id), None)
        if poll:
            poll.is_active = False


@router.post("/parts/{part_id}/end")
def stop_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    """"Back to class": every screen shows the slide again, and the next part waits."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        if part.status == "current":
            if part.kind == "question":
                require_no_check(part.session)
            close_question(part)
            part.end()
        session_id = part.session_id
    hub.publish(session_id)
    return {"status": part.status}


@router.post("/parts/{part_id}/extend")
def extend_part(part_id: int, user: auth.CurrentUser, db: auth.Db):
    """Two more minutes, counted from now when the time was already up. Whoever asked for more time got an answer."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        if part.status != "current" or part.kind not in CLOCK:
            refuse(409, "NO_CLOCK", "This part is no longer running")
        part.clock_ends = max(part.clock_ends, models.utcnow()) + timedelta(minutes=2)
        for row in [row for row in part.signals if row.state == "more"]:
            part.signals.remove(row)
        db.flush()
        result, session_id = {"seconds_left": seconds_left(part)}, part.session_id
    hub.publish(session_id)
    return result


@router.post("/parts/{part_id}/leave")
def leave_part(part_id: int, body: Leave, user: auth.CurrentUser, db: auth.Db):
    """"We will not get to this today". Students see where it went."""
    with write_lock(db):
        part = live_part(db, part_id, user)
        require_waiting(part)
        if body.to == "next":
            move_to_next(db, part)
        else:
            part.status = "dropped"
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
        if part.status != "current" or part.kind != "task" or not part.session.is_active:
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
        return {"parts": [staff_view(part) for part in in_order(lecture.parts)]}
    part = current(lecture)
    mine = part and db.query(models.PartSignal).filter_by(part_id=part.id, student_email=user.email).first()
    return {"parts": for_students(lecture), "my_signal": mine.state if mine else None}
