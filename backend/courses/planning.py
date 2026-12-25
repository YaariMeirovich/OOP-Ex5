"""The preparation of the students and the lecturer's plan for the next class.

The lecturer gets evidence as counts with their base, never names. Totals about needs and answers stay hidden
below common.MIN_GROUP students."""
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictInt, StringConstraints
from sqlalchemy.orm import selectinload

from backend.accounts import auth, sandbox
from backend.classroom import media, promises, runner
from backend.classroom.attendance import open_prep
from backend.classroom.topic_visibility import topic_key
from backend.classroom.topics import closed_concept, last_questions
from backend.core import invites, models
from backend.core.common import (course_members, lecture_for_lecturer, lecture_title, lecturer_course,
                                 limited_text, member_course, notify, refuse, require, require_student, write_lock)
from backend.courses.evidence import add_requests, check_result, compared_result, find_evidence, prep_totals, slide_label, suggestions

router = APIRouter(prefix="/api", tags=["planning"])

RECENT_LECTURES = 5
DONE_SHOWN = 10


class PrepBody(BaseModel):
    goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    resource_url: str | None = Field(None, max_length=500)
    topics: list[limited_text(120)] = Field(default_factory=list, max_length=4)


class PrepAnswer(BaseModel):
    prep_id: int
    needs: list[StrictInt] = Field(default_factory=list, max_length=4)


class NewPlanItem(BaseModel):
    kind: Literal["question", "poll", "lost", "asked", "prep", "practice", "own"]
    source_id: str | None = Field(None, max_length=40)
    label: limited_text(200)


class PlanChange(BaseModel):
    label: limited_text(200) | None = None
    done: bool | None = None


# ---- Preparation ----
def clean_link(url: str | None) -> str | None:
    """Students click this link, so only a plain https address is accepted."""
    url = (url or "").strip()
    if not url:
        return None
    try:
        parts = urlsplit(url)
        parts.port  # raises ValueError when the port is not a number
        valid = (parts.scheme == "https" and "." in (parts.hostname or "") and "@" not in parts.netloc
                 and not re.search(r"[\s\\<>\"\x00-\x1f\x7f]", url))
    except ValueError:
        valid = False
    if not valid:
        refuse(400, "BAD_LINK", "Use a full link that starts with https://")
    return url


@router.put("/courses/{course_id}/prep")
def save_prep(course_id: str, body: PrepBody, user: auth.CurrentUser, db: auth.Db):
    link = clean_link(body.resource_url)
    require(body.goal or body.topics, 400, "Write a goal or at least one topic")
    require(not (link and invites.is_open(user.email)), 403, sandbox.REFUSED)  # other visitors would follow it
    require(len(set(body.topics)) == len(body.topics), 400, "Each topic must be different")
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        sandbox.check_room(db, user, models.Prep, course_id=course_id)
        prep = open_prep(db, course_id)
        if prep and prep.topics != body.topics:
            if prep.responses:
                refuse(409, "PREP_ANSWERED", "Students already answered, so the topics cannot change. "
                                             "You can still change the goal and the link")
            # A new row: an answer from a page that still shows the old topics is refused, not misread.
            prep.is_open = False
            replacement = models.Prep(course_id=course_id, goal=body.goal, topics=body.topics)
            db.add(replacement)
            prep = replacement
        elif not prep:
            prep = models.Prep(course_id=course_id, goal=body.goal, topics=body.topics)
            db.add(prep)
            notify(db, course_members(db, course_id), course_id, "new_prep", "Prepare for the next class",
                   body.goal or course.title)
        prep.goal, prep.resource_url = body.goal, link
        db.flush()
        result = prep_totals(prep)
    return result


@router.delete("/courses/{course_id}/prep")
def close_prep(course_id: str, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        lecturer_course(db, course_id, user)
        prep = open_prep(db, course_id)
        require(prep, 404, "There is no open preparation")
        prep.is_open = False
    return {"closed": True}


@router.post("/courses/{course_id}/prep/answer")
def answer_prep(course_id: str, body: PrepAnswer, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        member_course(db, course_id, user)
        require_student(user)
        prep = db.query(models.Prep).filter_by(id=body.prep_id, course_id=course_id).first()
        require(prep, 404, "Preparation not found")
        if not prep.is_open:
            refuse(409, "PREP_CLOSED", "This preparation changed or closed. Check the page again")
        needs = sorted(set(body.needs))
        require(all(0 <= index < len(prep.topics) for index in needs), 400, "Invalid topic")
        mine = db.query(models.PrepResponse).filter_by(prep_id=prep.id, student_email=user.email).first()
        if not mine:
            mine = models.PrepResponse(prep_id=prep.id, student_email=user.email)
            db.add(mine)
        mine.needs = needs
    return {"my_needs": needs}


# ---- What the plan shows ----
def plan_view(db, items, found: dict) -> list[dict]:
    """before = the source question in class; now = the newest closed question asked from this plan item."""
    ids = [item.id for item in items]
    checks = {poll.plan_item_id: poll for poll in db.query(models.Poll).join(models.Session)
              .options(selectinload(models.Poll.votes))
              .filter(models.Poll.plan_item_id.in_(ids), closed_concept()).order_by(models.Poll.id)}
    questions = last_questions(db, items)
    lecture_ids = {item.session_id for item in items}
    started = (db.query(models.Session.id, models.Session.started_at).filter_by(course_id=items[0].course_id)
               .order_by(models.Session.started_at.desc()).all() if any(item.done for item in items) else [])
    titles = {s.id: lecture_title(s) for s in db.query(models.Session).filter(models.Session.id.in_(lecture_ids))}
    view = []
    for item in items:
        source = found.get((item.kind, item.source_id))
        evidence = source and source["evidence"]
        before = evidence and item.kind == "poll" and {
            key: evidence[key] for key in ("correct", "voters", "few") if key in evidence}
        question, now = questions.get(item.id), checks.get(item.id)
        same = question and now and now.id > question.id and topic_key(now.question) == topic_key(question.question)
        view.append({"id": item.id, "kind": item.kind, "label": item.label, "session_id": item.session_id,
                     "lecture_title": titles.get(item.session_id), "slide": item.slide, "done": item.done,
                     "evidence": evidence, "before": before or None,
                     "now": (compared_result if same else check_result)(now) if now else None,
                     # The question this slide had in class, to ask it again, and its result when the same words were asked now.
                     "question": question and {"question": question.question, "options": question.options,
                                               "correct_option": question.correct_option},
                     "last_time": compared_result(question) if same else None,
                     "returned_in": returned_in(item, checks.get(item.id), started)})
    return view


def returned_in(item, check, started) -> int | None:
    """The lecture where the topic came back: where it was asked, or, if later, the last one before it was ticked."""
    asked = check.session_id if check else None
    if not item.done or not item.covered_at:
        return asked
    covered = next((session_id for session_id, start in started if start <= item.covered_at), None)
    return max(filter(None, (asked, covered)), default=None)


# ---- The lecturer's plan ----
@router.get("/courses/{course_id}/next-class")
def next_class(course_id: str, user: auth.CurrentUser, db: auth.Db):
    course = lecturer_course(db, course_id, user)
    recent = [row.id for row in db.query(models.Session.id).filter_by(course_id=course_id, is_active=False)
              .order_by(models.Session.id.desc()).limit(RECENT_LECTURES)]
    items = db.query(models.PlanItem).filter_by(course_id=course_id).order_by(models.PlanItem.id.desc()).all()
    shown = ([item for item in reversed(items) if not item.done]
             + [item for item in items if item.done][:DONE_SHOWN])
    found = find_evidence(db, course, recent, {(item.kind, item.source_id) for item in shown})
    add_requests(db, course_id, found, items)
    prep = open_prep(db, course_id)
    return {"prep": prep and prep_totals(prep), "plan": plan_view(db, shown, found),
            "suggestions": suggestions(found, recent, items), "promises": promises.views(db, course, user, only_open=True),
            "parts": [runner.staff_view(part) for part in runner.drafts(db, course_id)]}


def bring_back(db, lecture: models.Session, slide: int, user) -> int:
    """The slide goes into the plan like a suggestion that was accepted. Inside an open transaction; returns the topic.

    The topic of this slide is used again. A slide with the same name that still waits from another lecture moves here, so
    the plan has it once and shows the newest result."""
    source = f"{lecture.id}:{slide}"
    found = find_evidence(db, lecture.course, wanted=[("lost", source)]).get(("lost", source))
    require(found, 404, "This topic is no longer available")
    items = db.query(models.PlanItem).filter(models.PlanItem.course_id == lecture.course_id,
                                             models.PlanItem.kind.in_(("lost", "asked"))).all()
    old = (next((item for item in items if item.source_id == source), None)
           or next((item for item in items if not item.done and topic_key(item.label) == topic_key(found["label"])), None))
    if old:
        old.done, old.covered_at, old.kind = False, None, "lost"
        old.source_id, old.session_id, old.slide = source, lecture.id, slide
        return old.id
    sandbox.check_room(db, user, models.PlanItem, course_id=lecture.course_id)
    item = models.PlanItem(course_id=lecture.course_id, kind="lost", source_id=source, session_id=lecture.id, slide=slide,
                           label=found["label"])
    db.add(item)
    db.flush()
    return item.id


def take_off(db, lecture: models.Session, slide: int) -> str | None:
    """The slide is clear now, after it was brought back earlier in this lecture. Inside an open transaction.

    "removed": the topic waited exactly as bring_back wrote it. "kept": the lecturer gave it other words or already asked
    about it, so it stays. None: no topic of this slide waits."""
    source = f"{lecture.id}:{slide}"
    item = db.query(models.PlanItem).filter_by(course_id=lecture.course_id, kind="lost", source_id=source, done=False).first()
    if not item:
        return None
    asked = db.query(models.Poll.id).filter_by(plan_item_id=item.id).first()
    if asked or item.label != slide_label(lecture, slide, media.slide_names(lecture.id))[:200]:
        return "kept"
    db.delete(item)
    return "removed"


@router.post("/courses/{course_id}/plan")
def add_to_plan(course_id: str, body: NewPlanItem, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        item = models.PlanItem(course_id=course_id, kind=body.kind, label=body.label)
        if body.kind == "own":
            require(body.source_id is None, 400, "Your own topic has no source")
        else:
            found = find_evidence(db, course, wanted=[(body.kind, body.source_id)])
            items = db.query(models.PlanItem).filter_by(course_id=course_id).all()
            source = add_requests(db, course_id, found, items).get((body.kind, body.source_id))
            require(source, 404, "This topic is no longer available")
            old = db.query(models.PlanItem).filter_by(
                course_id=course_id, kind=body.kind, source_id=body.source_id).first()
            if old and source and source.get("again"):  # covered, and then enough students asked once more
                old.done, old.covered_at = False, None
                return {"id": old.id, "already": False}
            if old:  # a double click
                return {"id": old.id, "already": True}
            item.source_id, item.session_id, item.slide = body.source_id, source["session_id"], source["slide"]
        sandbox.check_room(db, user, models.PlanItem, course_id=course_id)
        db.add(item)
        db.flush()
        result = {"id": item.id, "already": False}
    return result


def plan_item(db, item_id: int, user) -> models.PlanItem:
    item = db.get(models.PlanItem, item_id)
    require(item, 404, "Plan topic not found")
    lecturer_course(db, item.course_id, user)
    return item


@router.patch("/plan/{item_id}")
def change_plan_item(item_id: int, body: PlanChange, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        item = plan_item(db, item_id, user)
        if body.label is not None:
            item.label = body.label
        if body.done is not None:
            if body.done != item.done:
                item.covered_at = models.utcnow() if body.done else None
            item.done = body.done
        result = {"id": item.id, "label": item.label, "done": item.done}
    return result


@router.delete("/plan/{item_id}")
def remove_plan_item(item_id: int, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        item = plan_item(db, item_id, user)
        if item.done and item.covered_at and (place := item.place):  # these requests were answered in class
            db.query(models.SlideRequest).filter(models.SlideRequest.session_id == place[0], models.SlideRequest.slide == place[1],
                                                 models.SlideRequest.created_at <= item.covered_at).delete()
        db.delete(item)
    return {"removed": True}


@router.get("/sessions/{session_id}/plan")
def lecture_plan(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """What the lecturer sees while teaching: the open topics and what students said they need."""
    lecture = lecture_for_lecturer(db, session_id, user)
    items = (db.query(models.PlanItem).filter_by(course_id=lecture.course_id, done=False)
             .order_by(models.PlanItem.id).all())
    found = find_evidence(db, lecture.course, wanted={(item.kind, item.source_id) for item in items})
    add_requests(db, lecture.course_id, found, db.query(models.PlanItem).filter_by(course_id=lecture.course_id).all())
    prep = db.query(models.Prep).filter_by(session_id=session_id).order_by(models.Prep.id.desc()).first()
    return {"plan": plan_view(db, items, found), "prep": prep and prep_totals(prep),
            "promises": promises.views(db, lecture.course, user, only_open=True)}
