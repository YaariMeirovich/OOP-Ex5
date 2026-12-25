"""The student's next steps on the course page: one short list, from what cannot wait to what can."""
from collections import Counter
from datetime import date

from fastapi import APIRouter
from sqlalchemy import and_, func

from backend.accounts import auth
from backend.classroom import exceptions, promises
from backend.classroom.attendance import open_prep
from backend.classroom.topic_visibility import SHARED_PREPS, shared_preps, topic_key
from backend.classroom.topics import closed_concept
from backend.core import models
from backend.core.common import lecture_title, member_course, require_student
from backend.learning import resume

router = APIRouter(prefix="/api", tags=["steps"])

MISSED_SHOWN = 2  # practice questions answered wrong, as separate next steps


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


def practice_steps(db, in_course, email: str) -> tuple[Counter, Counter, list[dict]]:
    """How many practice questions every lecture has, how many I solved, and a step for each that I tried and missed."""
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
    return total, solved, missed


def homework_steps(db, course_id: str, email: str, today: str) -> tuple[list[dict], list[dict]]:
    """(what should be done first: revisions and late homework, homework that is still in time)."""
    homework = (db.query(models.Assignment, models.Submission)
                .outerjoin(models.Submission, and_(models.Submission.assignment_id == models.Assignment.id,
                                                   models.Submission.student_email == email))
                .filter(models.Assignment.course_id == course_id)
                .order_by(models.Assignment.due_date, models.Assignment.id).all())
    revise, late, due = [], [], []
    for assignment, submission in homework:
        if not submission:
            is_late = assignment.due_date < today
            (late if is_late else due).append(step(
                "overdue" if is_late else "due", assignment.title, f"Due {assignment.due_date}",
                "assignment", assignment.id, due_date=assignment.due_date))
        elif submission.revision and submission.final_grade_approved:  # a new upload waits for the lecturer
            until = submission.revision.get("due_date")
            revise.append(step("revision", assignment.title, f"Due {until}" if until else "Your lecturer asked for changes",
                               "assignment", assignment.id, due_date=until))
    return revise + late, due


def answered_questions(db, in_course, email: str) -> list[dict]:
    """My questions that got an answer, and I did not say yet if it helped."""
    answered = (db.query(models.ForumPost).join(models.Session)
                .filter(in_course, models.ForumPost.student_email == email, models.ForumPost.asker_status.is_(None),
                        models.ForumPost.replies.any(models.ForumReply.author_email != email),
                        ~models.ForumPost.promise.has(models.Promise.status == "open"))
                .order_by(models.ForumPost.id.desc()))
    return [step("confirm", post.message[:120], "Your question has an answer. Is it clear now?",
                   "question", post.session_id, slide=post.slide, post_id=post.id) for post in answered]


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
    total, solved, missed = practice_steps(db, in_course, email)

    def at_the_door(session_id):
        row = apart.get(session_id)
        if session_id in checked_in or (row and row.status == "accepted"):
            return "You are checked in"
        return "Your lecturer decides about your attendance from home" if row and row.status == "waiting" else "Open it to check in"
    steps = [step("live", lecture_title(s), at_the_door(s.id), "session", s.id) for s in sessions if s.is_active]

    first, due = homework_steps(db, course_id, email, today)
    steps += first

    prep = open_prep(db, course_id)
    mine = prep and db.query(models.PrepResponse).filter_by(prep_id=prep.id, student_email=email).first()
    if prep and not mine:
        steps.append(step("prep", prep.goal or "Prepare for the next class",
                          "Say which topics you need help with" if prep.topics else "Tell your lecturer you are ready",
                          "prep", prep.id))
    steps += due

    steps += answered_questions(db, in_course, email)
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
