"""What happens by itself when a due date comes near or passes. One look every minute, in the one server process."""
import asyncio
import logging
from datetime import timedelta

from starlette.concurrency import run_in_threadpool

from backend.core import models
from backend.core.common import begin_write, course_members
from backend.core.database import SessionLocal
from backend.homework import email_updates
from backend.homework.publishing import publish_grades
from backend.homework.due import due_utc

log = logging.getLogger("smartclass.deadlines")
EVERY_SECONDS = 60


async def run():
    while True:
        await asyncio.sleep(EVERY_SECONDS)
        try:
            await run_in_threadpool(look)
        except Exception:
            log.exception("Could not look at the due dates, trying again in a minute")


def look():
    with SessionLocal() as db:
        begin_write(db)
        publish_waiting(db)
        remind(db)
        db.commit()
    email_updates.send_waiting()


def publish_waiting(db):
    waiting = db.query(models.Assignment).join(models.Submission).join(models.HeldGrade).distinct()
    for assignment in waiting.all():
        publish_grades(db, assignment)


def is_soon(due: str) -> bool:
    return timedelta(0) < due_utc(due) - models.utcnow() <= email_updates.REMIND_BEFORE


def remind(db):
    """One reminder in the last day, only to a student who still has something to hand in."""
    for assignment in db.query(models.Assignment).all():
        members, mine = course_members(db, assignment.course_id), {row.student_email: row for row in assignment.submissions}
        soon = is_soon(assignment.due_date)
        for email in members:
            asked = email in mine and mine[email].open_revision
            if asked and asked["due_date"] and is_soon(asked["due_date"]):
                email_updates.add(db, assignment, email, "revision_soon", asked["due_date"])
            elif soon and email not in mine:
                email_updates.add(db, assignment, email, "due_soon", assignment.due_date)
