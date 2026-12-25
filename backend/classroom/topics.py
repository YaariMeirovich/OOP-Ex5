"""The slide that a topic of the plan goes over, and the last question that the class had about this slide."""
from datetime import datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import selectinload

from backend.core import models


def closed_concept():
    """Condition for a query that joins Poll and Session: the answer was already shown in class."""
    return and_(models.Poll.is_concept, models.Poll.correct_option.is_not(None),
                or_(models.Poll.is_active.is_(False), models.Session.is_active.is_(False)))


def last_questions(db, items) -> dict[int, models.Poll]:
    """{topic: the last question with a correct answer that the class got about its slide}, so it can be asked again."""
    polls = {}
    lectures = {place[0] for item in items if (place := item.place)}
    for poll in (db.query(models.Poll).join(models.Session).options(selectinload(models.Poll.votes))
                 .filter(models.Poll.session_id.in_(lectures), closed_concept()).order_by(models.Poll.id)):
        polls[str(poll.id)] = polls[poll.session_id, poll.slide or 0] = poll
    # A topic that is a question keeps its own words, also when the slide had more questions later.
    found = {item.id: polls.get(item.source_id if item.kind in ("poll", "practice") else item.place) for item in items}
    return {item_id: poll for item_id, poll in found.items() if poll}


def covered_places(items) -> dict[tuple[int, int], datetime]:
    """When the class last went back to a slide. Only a later request counts again."""
    covered = {}
    for item in items:
        if item.done and item.covered_at and item.place:
            covered[item.place] = max(item.covered_at, covered.get(item.place, item.covered_at))
    return covered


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
