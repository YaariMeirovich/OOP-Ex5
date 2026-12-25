"""What the public test accounts may do, and how much. Everything that is not listed here is refused.

Visitors create, change and delete their own courses, lectures and homework, as with a real account. The sample course
stays as it is, so the next visitor finds it. Files, links and paid services are outside the list, so a new route is
closed to visitors until somebody adds it here on purpose.
"""
import logging
import re
from datetime import timedelta

from fastapi import HTTPException

from backend.accounts import limits
from backend.core import hub, invites, models
from backend.core.rules import refuse, require

log = logging.getLogger("smartclass.sandbox")
REFUSED = "This is turned off for public test accounts"
ALLOWED = re.compile("/api/(" + "|".join([
    r"attendance/scan", r"sessions/start",
    r"sessions/\d+/(qr-control|headcount|approve|reset-attendance|close|slide|lost|polls|forum|summary|visit|check)",
    r"sessions/\d+/(from-home|exceptions|exceptions/decide|exceptions/\d+)", r"sessions/\d+/(notes|another-look)/\d+", r"sessions/\d+/another-look/\d+/ask", r"forum/\d+/(replies|status|me-too|promise)", r"promises/\d+(/(answer|wait))?",
    r"polls/\d+/(vote|revote|close|comments|practice)", r"(practice|retry)/\d+/(answer|reveal)",
    r"checks/\d+/(explain|decide)", r"courses/join", r"courses/[\w-]+/(prep|prep/answer|plan|promises|parts|parts/order)", r"plan/\d+", r"parts/\d+(/(start|end|extend|leave|signal))?",
    r"notifications(/.*)?", r"courses", r"courses/[\w-]+(/(students|students/[^/]+|join-requests|assignments))?", r"sessions/\d+",
    r"assignments/\d+(/submissions)?", r"submissions/\d+/grade"]) + ")")
SAMPLE_ONLY = "The sample course stays the same for every visitor. Create your own course to try this"
KEPT_COURSES = 10  # of all visitors together, besides the sample course
COURSES_PER_ADDRESS, COURSE_WINDOW = 5, 3600  # so one visitor cannot push out the courses of all others at once
JUST_STARTED = timedelta(minutes=10)
KEPT_LECTURES = 20
KEPT_PROMISES = 5  # promises said aloud, when a new lecture starts
LONGEST_LECTURE = timedelta(hours=3)
LIMITS = {models.ForumPost: 100, models.ForumReply: 30, models.PollComment: 50, models.Poll: 20,
          models.PlanItem: 30, models.Prep: 50, models.Promise: 30, models.ClassPart: 30, models.Assignment: 20}


def check_action(method: str, path: str):
    if method not in ("GET", "HEAD") and not ALLOWED.fullmatch(path):
        raise HTTPException(403, REFUSED)


def keep_sample(user, course_id: str):
    """For changes that would spoil the sample course for the next visitor."""
    if invites.is_open(user.email) and course_id == invites.COURSE:
        refuse(403, "SAMPLE_COURSE", SAMPLE_ONLY)


def no_files(user, files):
    """A visitor could publish anything here in the name of the site, so nobody uploads."""
    require(not (files and invites.is_open(user.email)), 403, REFUSED)


def in_use(course) -> bool:
    """A lecture that somebody teaches now. One that was left open with nobody in it does not keep its course."""
    return any(lecture.is_active and (models.utcnow() - lecture.started_at < JUST_STARTED or hub.online(lecture.id))
               for lecture in course.sessions)


def course_to_replace(db, user, address: str) -> models.Course | None:
    """The oldest course of the visitors when there is no room for a new one. A course in use stays."""
    if not invites.is_open(user.email):
        return None
    if limits.count_and_check("courses", address, COURSES_PER_ADDRESS, COURSE_WINDOW):
        raise HTTPException(429, "You created many courses in a short time. Use one of them, or try again in an hour")
    courses = (db.query(models.Course).filter(models.Course.lecturer_email == user.email, models.Course.course_id != invites.COURSE)
               .order_by(models.Course.id).all())
    if len(courses) < KEPT_COURSES:
        return None
    quiet = [course for course in courses if not in_use(course)]
    require(quiet, 429, "All test courses have a live lecture. Try again later")
    return quiet[0]


def check_room(db, user, table, **where):
    """A public lecture holds a limited number of questions, polls and topics."""
    if invites.is_open(user.email) and db.query(table).filter_by(**where).count() >= LIMITS[table]:
        raise HTTPException(429, "This course has the most assignments a test course can have. Delete one to continue"
                            if table is models.Assignment else "The public test course is full. Start a new lecture to continue")


def tidy(db, course_id: str, keep: tuple = (), finish=lambda db, lecture: None) -> tuple[list[int], list[int]]:
    """Before a public lecture starts, inside its transaction: ends a forgotten lecture and deletes the oldest ones.
    Lectures with a title in keep stay. finish(db, lecture) runs for a lecture that ends here.

    Returns the deleted and the ended lectures; the caller removes slides and tells open screens after the commit."""
    now, ended = models.utcnow(), []
    lectures = db.query(models.Session).filter_by(course_id=course_id).order_by(models.Session.id.desc()).all()
    for lecture in lectures:
        if lecture.is_active and now - lecture.started_at > LONGEST_LECTURE:
            finish(db, lecture)
            lecture.end()
            ended.append(lecture.id)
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
