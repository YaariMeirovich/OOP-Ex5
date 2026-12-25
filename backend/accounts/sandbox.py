"""What the public test accounts may do, and how much. Everything that is not listed here is refused.

The public test lecturer runs lectures with the sample slides. Files, courses, homework, names and paid services
are outside the list, so a new route is closed to visitors until somebody adds it here on purpose.
"""
import logging
import re
from datetime import timedelta

from fastapi import HTTPException

from backend.core import config, invites, models

log = logging.getLogger("smartclass.sandbox")
SAMPLE_SLIDES = config.EXAMPLES / "demo.pdf"
REFUSED = "This is turned off for public test accounts"
ALLOWED = re.compile("/api/(" + "|".join([
    r"attendance/scan", r"sessions/start",
    r"sessions/\d+/(qr-control|headcount|approve|reset-attendance|close|slide|lost|polls|forum|summary|visit|check)",
    r"sessions/\d+/(from-home|exceptions|exceptions/decide|exceptions/\d+)", r"sessions/\d+/(notes|another-look)/\d+", r"sessions/\d+/another-look/\d+/ask", r"forum/\d+/(replies|status|me-too|promise)", r"promises/\d+(/(answer|wait))?",
    r"polls/\d+/(vote|revote|close|comments|practice)", r"(practice|retry)/\d+/(answer|reveal)",
    r"checks/\d+/(explain|decide)", r"courses/join", r"courses/[\w-]+/(prep|prep/answer|plan|promises|parts|parts/order)", r"plan/\d+", r"parts/\d+(/(start|end|extend|leave|signal))?",
    r"notifications(/.*)?"]) + ")")
KEPT_LECTURES = 20
KEPT_PROMISES = 5  # promises said aloud, when a new lecture starts
LONGEST_LECTURE = timedelta(hours=3)
LIMITS = {models.ForumPost: 100, models.ForumReply: 30, models.PollComment: 50, models.Poll: 20,
          models.PlanItem: 30, models.Prep: 50, models.Promise: 30, models.ClassPart: 30}


def check_action(method: str, path: str):
    if method not in ("GET", "HEAD") and not ALLOWED.fullmatch(path):
        raise HTTPException(403, REFUSED)


def check_room(db, user, table, **where):
    """A public lecture holds a limited number of questions, polls and topics."""
    if invites.is_open(user.email) and db.query(table).filter_by(**where).count() >= LIMITS[table]:
        raise HTTPException(429, "The public test course is full. Start a new lecture to continue")


def tidy(db, course_id: str, keep: tuple = (), finish=lambda db, lecture: None) -> tuple[list[int], list[int]]:
    """Before a public lecture starts, inside its transaction: ends a forgotten lecture and deletes the oldest ones.
    Lectures with a title in keep stay. finish(db, lecture) runs for a lecture that ends here.

    Returns the deleted and the ended lectures; the caller removes slides and tells open screens after the commit."""
    now, ended = models.utcnow(), []
    lectures = db.query(models.Session).filter_by(course_id=course_id).order_by(models.Session.id.desc()).all()
    for lecture in lectures:
        if lecture.is_active and now - lecture.started_at > LONGEST_LECTURE:
            finish(db, lecture)
            lecture.is_active = lecture.attendance_open = False
            lecture.photo_token, lecture.ended_at = None, now
            ended.append(lecture.id)
            db.query(models.Poll).filter_by(session_id=lecture.id, closes_at=None).update(
                {models.Poll.is_active: False}, synchronize_session=False)
    gone = [lecture for lecture in lectures if not lecture.is_active and lecture.title not in keep][KEPT_LECTURES - 1:]
    ids = [lecture.id for lecture in gone]
    for lecture in gone:
        db.delete(lecture)
    db.query(models.Prep).filter_by(course_id=course_id, is_open=False, session_id=None).delete(
        synchronize_session=False)
    # What a visitor promised aloud must not fill the course for the next visitor.
    aloud = db.query(models.Promise).filter_by(course_id=course_id, post_id=None).order_by(models.Promise.id.desc()).offset(KEPT_PROMISES).all()
    for promise in aloud:
        db.delete(promise)
    db.query(models.Notification).filter(
        models.Notification.course_id == course_id,
        (models.Notification.created_at < now - timedelta(days=1))
        | (models.Notification.target_type == "session") & models.Notification.target_id.in_(ids)).delete(
        synchronize_session=False)
    db.flush()
    return ids, ended
