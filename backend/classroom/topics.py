"""The slide that a topic of the plan goes over, and the last question that the class had about this slide."""
from datetime import datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import selectinload

from backend.core import models


def place_of(item: models.PlanItem) -> tuple[int, int] | None:
    """The slide that a topic goes over. A question of one student is its own topic, not the whole slide, and without a
    slide only a request for the whole lecture has a place."""
    if not item.session_id or item.kind == "question" or not (item.slide or item.kind == "asked"):
        return None
    return item.session_id, item.slide or 0


def closed_concept():
    """Condition for a query that joins Poll and Session: the answer was already shown in class."""
    return and_(models.Poll.is_concept, models.Poll.correct_option.is_not(None),
                or_(models.Poll.is_active.is_(False), models.Session.is_active.is_(False)))


def last_questions(db, items) -> dict[int, models.Poll]:
    """{topic: the last question with a correct answer that the class got about its slide}, so it can be asked again."""
    polls = {}
    lectures = {place[0] for item in items if (place := place_of(item))}
    for poll in (db.query(models.Poll).join(models.Session).options(selectinload(models.Poll.votes))
                 .filter(models.Poll.session_id.in_(lectures), closed_concept()).order_by(models.Poll.id)):
        polls[str(poll.id)] = polls[poll.session_id, poll.slide or 0] = poll
    # A topic that is a question keeps its own words, also when the slide had more questions later.
    found = {item.id: polls.get(item.source_id if item.kind in ("poll", "practice") else place_of(item)) for item in items}
    return {item_id: poll for item_id, poll in found.items() if poll}


def covered_places(items) -> dict[tuple[int, int], datetime]:
    """When the class last went back to a slide. Only a later request counts again."""
    covered = {}
    for item in items:
        if item.done and item.covered_at and place_of(item):
            covered[place_of(item)] = max(item.covered_at, covered.get(place_of(item), item.covered_at))
    return covered
