"""Why a topic is suggested for the next class: questions, votes, lost slides, needs, practice and requests of students.

Every number comes with its base and without names, and small groups are hidden (common.MIN_GROUP)."""
import re
from collections import Counter
from itertools import chain, zip_longest

from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload

from backend.classroom import media
from backend.classroom.discussion import check_view, checked_polls, OPEN, question_status
from backend.classroom.topics import closed_concept, covered_places
from backend.classroom.topic_visibility import topic_key
from backend.core import models
from backend.core.common import lecture_title, MIN_GROUP

MAX_SUGGESTIONS = 12
SLIDE_LABEL_LENGTH = 70  # characters of a slide's first line in the name of a topic
WEAK = 0.7  # a concept question is suggested again when fewer than 70% were correct
FEW = {"few": True}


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


def result_of(poll: models.Poll, votes: list) -> dict:
    """Correct answers in one vote. A concept question has one vote per student and round."""
    if len(votes) < MIN_GROUP:
        return {"correct": None, "voters": None, **FEW}
    return {"correct": sum(vote.option == poll.correct_option for vote in votes), "voters": len(votes)}


def last_round(poll: models.Poll) -> dict:
    """A second vote that only one or two students used does not hide the first vote of the class."""
    votes = poll.votes_in(poll.round)
    return result_of(poll, votes if len(votes) >= MIN_GROUP else poll.votes_in(1))


def both_rounds(poll: models.Poll) -> dict | None:
    """First and second answers of the same people: only students who voted twice are compared."""
    if poll.round != 2:
        return None
    pairs = poll.before_and_after()
    if len(pairs) < MIN_GROUP:
        return FEW
    return {"voters": len(pairs), "before": sum(before for before, _ in pairs), "after": sum(after for _, after in pairs)}


def check_result(poll: models.Poll) -> dict:
    """The question asked from a plan topic. After a discussion the same people are compared, when there are enough."""
    both = both_rounds(poll)
    return {**last_round(poll), **({"both": both} if both and both != FEW else {})}


def compared_result(poll: models.Poll) -> dict:
    """The same question in two classes: first votes are compared with first votes, before any discussion."""
    return {**check_result(poll), "first": result_of(poll, poll.votes_in(1))}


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


# ---- One function for each kind of evidence ----
def from_questions(db, course, recent, ids) -> list[dict]:
    posts = (db.query(models.ForumPost).join(models.Session)
             .options(joinedload(models.ForumPost.session), selectinload(models.ForumPost.replies),
                      joinedload(models.ForumPost.promise), selectinload(models.ForumPost.supports))
             .filter(models.Session.course_id == course.course_id, models.ForumPost.student_email != course.lecturer_email,
                     or_(models.Session.id.in_(recent), models.ForumPost.id.in_(ids["question"]))))
    found = []
    for post in posts:
        status, me_too = question_status(post), len(post.supports)
        found.append(candidate("question", post.id, post.session, post.slide, post.message,
                               me_too if status in OPEN and status != "promised" else None, at=post.created_at,
                               me_too=me_too, status=status))
    return found


def from_polls(db, course, recent, ids) -> list[dict]:
    """The vote in class, and what students answered when they practised the same question at home."""
    polls = (db.query(models.Poll).join(models.Session)
             .options(joinedload(models.Poll.session), selectinload(models.Poll.votes), joinedload(models.Poll.slide_check),
                      selectinload(models.Poll.practice_attempts))
             .filter(models.Session.course_id == course.course_id, closed_concept(),
                     or_(models.Session.id.in_(recent), models.Poll.id.in_(ids["poll"] + ids["practice"]))))
    found = []
    for poll in polls:
        result = last_round(poll)
        # A slide check is told on its slide, so the same topic is not suggested twice.
        in_class = None if poll.slide_check else wrong_share(result["correct"], result["voters"])
        found.append(candidate("poll", poll.id, poll.session, poll.slide, poll.question, in_class,
                               plan_item_id=poll.plan_item_id, **result, both=both_rounds(poll)))
        if poll.in_practice:
            tried = len(poll.practice_attempts)
            right = sum(attempt.first_option == poll.correct_option for attempt in poll.practice_attempts)
            numbers = {"correct": right, "students": tried} if tried >= MIN_GROUP else {
                "correct": None, "students": None, **FEW}
            # A question that was hard in class too is suggested once, by its vote.
            at_home = wrong_share(numbers["correct"], numbers["students"]) if in_class is None else None
            found.append(candidate("practice", poll.id, poll.session, poll.slide, poll.question, at_home,
                                   plan_item_id=poll.plan_item_id, **numbers))
    return found


def from_lost_slides(db, course, recent, ids) -> list[dict]:
    """The largest group that was lost on a slide, with its last check."""
    checks = {(poll.session_id, poll.slide): check_view(poll) for poll in checked_polls(db, {*recent, *ids["lost"]})}
    pulses = (db.query(models.SlidePulse).join(models.Session).options(joinedload(models.SlidePulse.session))
              .filter(models.Session.course_id == course.course_id,
                      or_(models.Session.id.in_(recent), models.Session.id.in_(ids["lost"]))))
    texts, found = {}, []  # texts: one file per lecture
    for pulse in pulses:
        if pulse.session_id not in texts:
            texts[pulse.session_id] = media.slide_names(pulse.session_id)
        check = checks.get((pulse.session_id, pulse.slide))
        # A slide that was marked as clear keeps its story, after the slides that still wait for something.
        strength = 0 if check and check["decision"] == "clear" else pulse.peak
        found.append(candidate("lost", f"{pulse.session_id}:{pulse.slide}", pulse.session, pulse.slide,
                               slide_label(pulse.session, pulse.slide, texts[pulse.session_id]), strength,
                               peak=pulse.peak, **({"check": check} if check else {})))
    return found


def from_preparations(db, course, recent, ids) -> list[dict]:
    """The open preparation counts too: its needs are what the next class is about."""
    preps = (db.query(models.Prep).options(selectinload(models.Prep.responses))
             .filter(models.Prep.course_id == course.course_id,
                     or_(models.Prep.session_id.in_(recent), models.Prep.is_open, models.Prep.id.in_(ids["prep"]))))
    lectures = {lecture.id: lecture for lecture in db.query(models.Session).join(
        models.Prep, models.Prep.session_id == models.Session.id).filter(models.Session.course_id == course.course_id)}
    found = []
    for prep in preps:
        totals = prep_totals(prep)
        for index, topic in enumerate(totals["topics"]):
            few = {} if totals["totals_visible"] else FEW
            found.append(candidate("prep", f"{prep.id}:{index}", lectures.get(prep.session_id), None, topic["text"],
                                   topic["needs"] or None, at=prep.created_at, needs=topic["needs"],
                                   answered=totals["answered"], **few))
    return found


def find_evidence(db, course, recent=(), wanted=()) -> dict:
    """{(kind, source_id): candidate} for the recent lectures and for the wanted sources of plan items.

    One query per table whatever the number of lectures. A source outside the course is never found."""
    ids = {"question": [], "poll": [], "practice": [], "prep": [], "lost": []}
    for kind, source in wanted:
        if re.fullmatch(r"\d{1,15}(:\d{1,6})?", source or "") and kind in ids:
            ids[kind].append(int(source.split(":")[0]))
    return {(item["kind"], item["source_id"]): item
            for source in (from_questions, from_polls, from_lost_slides, from_preparations)
            for item in source(db, course, recent, ids)}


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
        waiting = [item for item in items if not item.done and item.place == (session_id, slide)]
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
