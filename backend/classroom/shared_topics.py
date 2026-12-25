"""Which topics of the lecturer's plan students may know about, and which slides these topics go over.

Used by the plan of the lecturer and by the private list of a student."""
from datetime import datetime

from backend.classroom.attendance import open_prep
from backend.core import models

SHARED_PREPS = 3  # topics that came back, on the page of a student


def topic_key(label: str) -> str:
    """The same topic in the plan and in a preparation, where a topic has up to 120 characters."""
    return " ".join(label.casefold().split())[:120].rstrip()


def shared_preps(db, course_id: str) -> list:
    """The last preparations that a lecture took, each with its lecture."""
    return (db.query(models.Prep, models.Session).join(models.Session, models.Prep.session_id == models.Session.id)
            .filter(models.Prep.course_id == course_id).order_by(models.Prep.id.desc()).limit(SHARED_PREPS).all())


def place_of(item: models.PlanItem) -> tuple[int, int] | None:
    """The slide that a topic goes over. A question of one student is its own topic, not the whole slide, and without a
    slide only a request for the whole lecture has a place."""
    if not item.session_id or item.kind == "question" or not (item.slide or item.kind == "asked"):
        return None
    return item.session_id, item.slide or 0


def covered_places(items) -> dict[tuple[int, int], datetime]:
    """When the class last went back to a slide. Only a later request counts again."""
    covered = {}
    for item in items:
        if item.done and item.covered_at and place_of(item):
            covered[place_of(item)] = max(item.covered_at, covered.get(place_of(item), item.covered_at))
    return covered


def shown_places(db, course_id: str) -> tuple[set, dict, dict]:
    """What students may know about the slides of the plan: (planned, {covered: when}), and every covered place.

    The last one answers only the students who asked for that slide themselves: they were in the class that went back to it.

    A topic is visible only while its words are in a preparation, so other topics of the plan stay private."""
    items = db.query(models.PlanItem).filter_by(course_id=course_id).all()
    prep = open_prep(db, course_id)
    waiting = {topic_key(text) for text in prep.topics} if prep else set()
    back = [(lecture.started_at, {topic_key(text) for text in prep.topics}) for prep, lecture in shared_preps(db, course_id)]
    planned = {place_of(item) for item in items if not item.done and topic_key(item.label) in waiting} - {None}
    covered = covered_places(item for item in items if item.covered_at and any(
        topic_key(item.label) in topics and item.covered_at >= start for start, topics in back))
    return planned, covered, covered_places(items)
