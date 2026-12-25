"""The learning loop around a class: what a student does next, preparation, and the lecturer's next-class plan.

The lecturer gets evidence as counts with their base, never names. Totals about needs and answers stay hidden
below common.MIN_GROUP students."""
import re
from collections import Counter
from datetime import date
from itertools import chain, zip_longest
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictInt, StringConstraints
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import joinedload, selectinload

from backend.accounts import auth, sandbox
from backend.core import invites, models
from backend.classroom import exceptions, media, promises, runner
from backend.core.common import (course_members, lecture_for_lecturer, lecture_title, lecturer_course,
                                 limited_text, member_course, MIN_GROUP, notify, refuse, require,
                                 require_student, write_lock)
from backend.classroom.attendance import open_prep
from backend.classroom.shared_topics import SHARED_PREPS, shared_preps, topic_key
from backend.classroom.topics import closed_concept, covered_places, last_questions, place_of
from backend.learning import resume
from backend.classroom.discussion import check_view, checked_polls, OPEN, question_status

router = APIRouter(prefix="/api", tags=["planning"])

RECENT_LECTURES = 5
MAX_SUGGESTIONS = 12
DONE_SHOWN = 10
SLIDE_LABEL_LENGTH = 70  # characters of a slide's first line in the name of a topic
MISSED_SHOWN = 2  # practice questions answered wrong, as separate next steps
WEAK = 0.7  # a concept question is suggested again when fewer than 70% were correct
FEW = {"few": True}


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


def prep_totals(prep: models.Prep) -> dict:
    """Counts every stored answer, also of students removed later, so removing somebody reveals nothing."""
    answered = len(prep.responses)
    visible = answered >= MIN_GROUP
    needs = Counter(index for row in prep.responses for index in set(row.needs))
    return {"id": prep.id, "goal": prep.goal, "resource_url": prep.resource_url,
            "topics": [{"text": text, "needs": needs[index] if visible else None}
                       for index, text in enumerate(prep.topics)],
            "answered": answered if visible or not answered else None, "totals_visible": visible,
            "topics_locked": answered > 0, **({} if visible or not answered else FEW)}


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


# ---- Evidence for the plan ----
def last_round(poll: models.Poll) -> dict:
    """Correct answers in the poll's last vote. A concept question has one vote per student and round.

    A revote that nobody used does not hide the first vote."""
    votes = ([vote for vote in poll.votes if vote.round == poll.round]
             or [vote for vote in poll.votes if vote.round == 1])
    if len(votes) < MIN_GROUP:
        return {"correct": None, "voters": None, **FEW}
    return {"correct": sum(vote.option == poll.correct_option for vote in votes), "voters": len(votes)}


def both_rounds(poll: models.Poll) -> dict | None:
    """First and second answers of the same people: only students who voted twice are compared."""
    if poll.round != 2:
        return None
    first, second = ({v.student_email: v.option for v in poll.votes if v.round == number} for number in (1, 2))
    same = first.keys() & second.keys()
    if len(same) < MIN_GROUP:
        return FEW
    return {"voters": len(same), "before": sum(first[email] == poll.correct_option for email in same),
            "after": sum(second[email] == poll.correct_option for email in same)}


def check_result(poll: models.Poll) -> dict:
    """The question asked from a plan topic. After a discussion the same people are compared, when there are enough."""
    both = both_rounds(poll)
    return {**last_round(poll), **({"both": both} if both and both != FEW else {})}


INTERNAL = ("strength", "at", "plan_item_id", "again")  # parts of a candidate that are never sent


def candidate(kind, source_id, lecture, slide, label, strength, at=None, plan_item_id=None, **evidence) -> dict:
    """strength is None when the evidence is too weak to suggest. It only orders one kind.

    at is when the evidence was created: the start of its lecture unless something more exact is known."""
    return {"kind": kind, "source_id": str(source_id), "session_id": lecture and lecture.id,
            "lecture_title": lecture_title(lecture), "slide": slide, "label": label[:200],
            "evidence": {"type": kind, **evidence}, "strength": strength,
            "at": at or (lecture and lecture.started_at), "plan_item_id": plan_item_id}


def slide_label(lecture, slide: int, texts: list[str]) -> str:
    """A name that says what the slide is about, because students read it in the preparation."""
    lines = (" ".join(line.split()) for line in (texts[slide - 1] if 0 < slide <= len(texts) else "").splitlines())
    first = next((line for line in lines if re.search(r"[^\W\d_]", line)), None)  # not only a page number
    if not first:
        return f"Slide {slide} of {lecture_title(lecture)}"
    return f"Slide {slide}: {first if len(first) <= SLIDE_LABEL_LENGTH else first[:SLIDE_LABEL_LENGTH].rstrip() + '…'}"


def in_plan(found: dict, items) -> bool:
    """Is this topic in the plan already, open or covered? Only newer evidence brings a covered topic back."""
    for item in items:
        if (item.kind, item.source_id) == (found["kind"], found["source_id"]):
            return not found.get("again")
        if found["plan_item_id"] == item.id or topic_key(found["label"]) == topic_key(item.label):
            if not (item.done and item.covered_at and found["at"] and found["at"] > item.covered_at):
                return True
    return False


def wrong_share(correct, base):
    """How many were wrong out of the base; None when the group is small or most were right."""
    return 1 - correct / base if base and correct / base < WEAK else None


def find_evidence(db, course, recent=(), wanted=()) -> dict:
    """{(kind, source_id): candidate} for the recent lectures and for the wanted sources of plan items.

    One query per table whatever the number of lectures. A source outside the course is never found."""
    ids = {"question": [], "poll": [], "practice": [], "prep": [], "lost": []}
    for kind, source in wanted:
        if re.fullmatch(r"\d{1,15}(:\d{1,6})?", source or "") and kind in ids:
            ids[kind].append(int(source.split(":")[0]))
    in_course = models.Session.course_id == course.course_id
    found = []

    posts = (db.query(models.ForumPost).join(models.Session)
             .options(joinedload(models.ForumPost.session), selectinload(models.ForumPost.replies),
                      joinedload(models.ForumPost.promise),
                      selectinload(models.ForumPost.supports))
             .filter(in_course, models.ForumPost.student_email != course.lecturer_email,
                     or_(models.Session.id.in_(recent), models.ForumPost.id.in_(ids["question"]))))
    for post in posts:
        status, me_too = question_status(post), len(post.supports)
        found.append(candidate("question", post.id, post.session, post.slide, post.message,
                               me_too if status in OPEN and status != "promised" else None, at=post.created_at,
                               me_too=me_too, status=status))

    polls = (db.query(models.Poll).join(models.Session)
             .options(joinedload(models.Poll.session), selectinload(models.Poll.votes), joinedload(models.Poll.slide_check),
                      selectinload(models.Poll.practice_attempts))
             .filter(in_course, closed_concept(),
                     or_(models.Session.id.in_(recent), models.Poll.id.in_(ids["poll"] + ids["practice"]))))
    for poll in polls:
        result = last_round(poll)
        # A slide check is told on its slide below, so the same topic is not suggested twice.
        found.append(candidate("poll", poll.id, poll.session, poll.slide, poll.question,
                               None if poll.slide_check else wrong_share(result["correct"], result["voters"]), plan_item_id=poll.plan_item_id, **result,
                               both=both_rounds(poll)))
        if poll.in_practice:
            tried = len(poll.practice_attempts)
            right = sum(a.first_option == poll.correct_option for a in poll.practice_attempts)
            numbers = {"correct": right, "students": tried} if tried >= MIN_GROUP else {
                "correct": None, "students": None, **FEW}
            found.append(candidate("practice", poll.id, poll.session, poll.slide, poll.question,
                                   wrong_share(numbers["correct"], numbers["students"]), plan_item_id=poll.plan_item_id,
                                   **numbers))

    # The last check of every slide.
    checks = {(poll.session_id, poll.slide): check_view(poll) for poll in checked_polls(db, {*recent, *ids["lost"]})}
    pulses = (db.query(models.SlidePulse).join(models.Session).options(joinedload(models.SlidePulse.session))
              .filter(in_course, or_(models.Session.id.in_(recent), models.Session.id.in_(ids["lost"]))))
    texts = {}  # one file per lecture
    for pulse in pulses:
        if pulse.session_id not in texts:
            texts[pulse.session_id] = media.slide_names(pulse.session_id)
        check = checks.get((pulse.session_id, pulse.slide))
        # A slide that was marked as clear keeps its story, after the slides that still wait for something.
        strength = 0 if check and check["decision"] == "clear" else pulse.peak
        found.append(candidate("lost", f"{pulse.session_id}:{pulse.slide}", pulse.session, pulse.slide,
                               slide_label(pulse.session, pulse.slide, texts[pulse.session_id]), strength,
                               peak=pulse.peak, **({"check": check} if check else {})))

    # The open preparation counts too: its needs are what the next class is about.
    preps = (db.query(models.Prep).options(selectinload(models.Prep.responses))
             .filter(models.Prep.course_id == course.course_id,
                     or_(models.Prep.session_id.in_(recent), models.Prep.is_open, models.Prep.id.in_(ids["prep"]))))
    lectures = {s.id: s for s in db.query(models.Session).join(
        models.Prep, models.Prep.session_id == models.Session.id).filter(in_course)}
    for prep in preps:
        totals = prep_totals(prep)
        for index, topic in enumerate(totals["topics"]):
            few = {} if totals["totals_visible"] else FEW
            found.append(candidate("prep", f"{prep.id}:{index}", lectures.get(prep.session_id), None, topic["text"],
                                   topic["needs"] or None, at=prep.created_at, needs=topic["needs"],
                                   answered=totals["answered"], **few))
    return {(item["kind"], item["source_id"]): item for item in found}


# ---- Slides that students asked to go over again ----
def add_requests(db, course_id: str, found: dict, items) -> dict:
    """Adds the number of requests to the evidence of their slide. Fewer than MIN_GROUP leave no trace at all.

    One slide has one row: the open topic of the plan, otherwise a suggestion that is there already, otherwise a new one.
    Like the preparation, requests of students who were removed later still count, so a removal reveals nothing."""
    covered, asked = covered_places(items), {}
    for session_id, slide, at in (db.query(models.SlideRequest.session_id, models.SlideRequest.slide, models.SlideRequest.created_at)
                                  .join(models.Session).filter(models.Session.course_id == course_id)):
        if (session_id, slide) not in covered or at > covered[session_id, slide]:
            asked.setdefault((session_id, slide), []).append(at)
    asked = {place: times for place, times in asked.items() if len(times) >= MIN_GROUP}
    if not asked:
        return found
    lectures = {row.id: row for row in db.query(models.Session).filter(models.Session.id.in_({place[0] for place in asked}))}
    texts = {}  # one file per lecture
    for (session_id, slide), times in sorted(asked.items()):
        lecture, source = lectures[session_id], f"{session_id}:{slide}"
        waiting = [item for item in items if not item.done and place_of(item) == (session_id, slide)]
        host = next((found[item.kind, item.source_id] for item in waiting if (item.kind, item.source_id) in found), None)
        if not host and not waiting and slide:
            rows = [item for item in found.values() if (item["session_id"], item["slide"]) == (session_id, slide)
                    and item["strength"] is not None]
            host = next((row for kind in ("lost", "poll", "practice")
                         for row in sorted(rows, key=lambda item: item["strength"], reverse=True)
                         if row["kind"] == kind and (kind == "lost" or not in_plan(row, items))), None)
        if not host:
            if slide and session_id not in texts:
                texts[session_id] = media.slide_names(session_id)
            label = slide_label(lecture, slide, texts[session_id]) if slide else lecture_title(lecture)
            host = found["asked", source] = candidate("asked", source, lecture, slide or None, label, 0)
        host["evidence"]["asked"], host["at"] = len(times), max(times)
        host["again"] = host["kind"] in ("lost", "asked") and any(
            item.done and (item.kind, item.source_id) == (host["kind"], host["source_id"]) for item in items)
    return found


def suggestions(found: dict, recent, items) -> list[dict]:
    """The strongest of each kind in turn. The kinds are not comparable, so there is no common score.

    Slides that students asked for come first in every turn, the most requests on top."""
    groups = []
    for kind in ("asked", "question", "poll", "lost", "prep", "practice"):
        strong = [item for item in found.values() if ("asked" if "asked" in item["evidence"] else item["kind"]) == kind
                  and item["strength"] is not None
                  and (item["session_id"] in recent or kind in ("asked", "prep")) and not in_plan(item, items)]
        groups.append(sorted(strong, key=lambda item: (item["evidence"].get("asked", 0), item["strength"], item["session_id"] or 0),
                             reverse=True))
    mixed = [item for item in chain.from_iterable(zip_longest(*groups)) if item]
    return [{key: value for key, value in item.items() if key not in INTERNAL} for item in mixed[:MAX_SUGGESTIONS]]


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
                     "now": check_result(now) if now else None,
                     # The question this slide had in class, to ask it again, and its result when the same words were asked now.
                     "question": question and {"question": question.question, "options": question.options,
                                               "correct_option": question.correct_option},
                     "last_time": last_round(question) if same else None,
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
        if item.done and item.covered_at and (place := place_of(item)):  # these requests were answered in class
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


# ---- The student's next steps ----
def step(kind, title, detail, target_type, target_id=None, **extra) -> dict:
    return {"kind": kind, "title": title, "detail": detail, "target_type": target_type, "target_id": target_id,
            **extra}


def explained_topics(db, course_id: str) -> list[dict]:
    """Topics from a preparation that the lecturer marked as covered after it. Other topics of the plan stay private."""
    covered = db.query(models.PlanItem).filter_by(course_id=course_id, done=True).all()
    found = []
    for prep, lecture in shared_preps(db, course_id):
        for text in prep.topics:
            if any(topic_key(item.label) == topic_key(text) and item.covered_at and item.covered_at >= lecture.started_at
                   for item in covered):
                found.append({"topic": text, "session_id": lecture.id, "lecture_title": lecture_title(lecture)})
    return found[:SHARED_PREPS]


def still_waiting(db, course_id: str, email: str) -> list[dict]:
    """One step for all my questions of ended lectures that nobody answered. It opens the newest one.

    The last step, because the student has nothing to do. A saved follow-up question has its own place on the page."""
    posts = (db.query(models.ForumPost).join(models.Session)
             .filter(models.Session.course_id == course_id, models.Session.is_active.is_(False),
                     models.ForumPost.student_email == email, ~models.ForumPost.promise.has(),
                     ~models.ForumPost.replies.any(models.ForumReply.author_email != email))
             .order_by(models.ForumPost.id.desc()).all())
    if not posts:
        return []
    detail = ("Your question is still waiting for an answer" if len(posts) == 1
              else f"{len(posts)} of your questions are still waiting for an answer")
    return [step("waiting", posts[0].message[:120], detail, "question", posts[0].session_id, slide=posts[0].slide,
                 post_id=posts[0].id)]


@router.get("/courses/{course_id}/my-steps")
def my_steps(course_id: str, user: auth.CurrentUser, db: auth.Db):
    """Only the caller's own data. The number of queries does not grow with the course, and nothing is written.

    "Late" compares with the date of the server, so it can be some hours off for a student in another time zone."""
    course = member_course(db, course_id, user)
    require_student(user)
    today, email = date.today().isoformat(), user.email
    in_course = models.Session.course_id == course_id
    sessions = db.query(models.Session).filter(in_course).order_by(models.Session.id.desc()).all()
    checked_in = {row.session_id for row in db.query(models.AttendanceRecord.session_id).join(models.Session)
                  .filter(in_course, models.AttendanceRecord.student_email == email)}
    apart = {row.session_id: row for row in db.query(models.AttendanceException).join(models.Session)
             .filter(in_course, models.AttendanceException.student_email == email)}
    notes = dict(db.query(models.Note.session_id, func.count()).join(models.Session)
                 .filter(in_course, models.Note.student_email == email).group_by(models.Note.session_id).all())
    total, solved, missed = Counter(), Counter(), []
    for poll_id, session_id, slide, text, attempt, done in (
            db.query(models.Poll.id, models.Poll.session_id, models.Poll.slide, models.Poll.question,
                     models.PracticeAttempt.id, models.PracticeAttempt.solved)
            .select_from(models.Poll).join(models.Session)
            .outerjoin(models.PracticeAttempt, and_(models.PracticeAttempt.poll_id == models.Poll.id,
                                                    models.PracticeAttempt.student_email == email))
            .filter(in_course, models.Poll.in_practice, closed_concept())
            .order_by(models.PracticeAttempt.id.desc())):
        total[session_id] += 1
        solved[session_id] += bool(done)
        if attempt and not done:  # tried and still wrong, newest first
            missed.append(step("missed", text, f"Look at slide {slide}, then try again" if slide
                               else "Look at the lecture, then try again", "practice_question", poll_id,
                               session_id=session_id, slide=slide, poll_id=poll_id))

    def at_the_door(session_id):
        row = apart.get(session_id)
        if session_id in checked_in or (row and row.status == "accepted"):
            return "You are checked in"
        return "Your lecturer decides about your attendance from home" if row and row.status == "waiting" else "Open it to check in"
    steps = [step("live", lecture_title(s), at_the_door(s.id), "session", s.id) for s in sessions if s.is_active]

    homework = (db.query(models.Assignment, models.Submission)
                .outerjoin(models.Submission, and_(models.Submission.assignment_id == models.Assignment.id,
                                                   models.Submission.student_email == email))
                .filter(models.Assignment.course_id == course_id)
                .order_by(models.Assignment.due_date, models.Assignment.id).all())
    late, due = [], []
    for assignment, submission in homework:
        if not submission:
            is_late = assignment.due_date < today
            (late if is_late else due).append(step(
                "overdue" if is_late else "due", assignment.title, f"Due {assignment.due_date}",
                "assignment", assignment.id, due_date=assignment.due_date))
        elif submission.revision and submission.final_grade_approved:  # a new upload waits for the lecturer
            until = submission.revision.get("due_date")
            steps.append(step("revision", assignment.title, f"Due {until}" if until else "Your lecturer asked for changes",
                              "assignment", assignment.id, due_date=until))
    steps += late

    prep = open_prep(db, course_id)
    mine = prep and db.query(models.PrepResponse).filter_by(prep_id=prep.id, student_email=email).first()
    if prep and not mine:
        steps.append(step("prep", prep.goal or "Prepare for the next class",
                          "Say which topics you need help with" if prep.topics else "Tell your lecturer you are ready",
                          "prep", prep.id))
    steps += due

    answered = (db.query(models.ForumPost).join(models.Session)
                .filter(in_course, models.ForumPost.student_email == email, models.ForumPost.asker_status.is_(None),
                        models.ForumPost.replies.any(models.ForumReply.author_email != email),
                        ~models.ForumPost.promise.has(models.Promise.status == "open"))
                .order_by(models.ForumPost.id.desc()))
    steps += [step("confirm", post.message[:120], "Your question has an answer. Is it clear now?",
                   "question", post.session_id, slide=post.slide, post_id=post.id) for post in answered]

    steps += missed[:MISSED_SHOWN]
    left = total.total() - solved.total()
    if left > len(missed[:MISSED_SHOWN]):  # otherwise the steps above already say everything
        steps.append(step("practice", "Practice questions", f"{left} left to solve", "practice"))
    steps += still_waiting(db, course_id, email)
    return {"steps": steps,
            "prep": prep and {"id": prep.id, "goal": prep.goal, "resource_url": prep.resource_url,
                              "topics": prep.topics, "my_needs": mine.needs if mine else None},
            "explained": explained_topics(db, course_id), "promises": promises.views(db, course, user),
            "resume": resume.for_course(db, sessions, checked_in | {i for i, row in apart.items() if row.status == "accepted"}, email),
            "lectures": {s.id: {"checked_in": s.id in checked_in, "notes": notes.get(s.id, 0),
                                "exception": exceptions.view(apart[s.id]) if s.id in apart and s.id not in checked_in else None,
                                "practice_done": solved[s.id], "practice_total": total[s.id]} for s in sessions}}
