"""Courses, enrollment and the notification list."""
import secrets
from collections import Counter
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.accounts import auth, limits, sandbox
from backend.classroom import exceptions, media
from backend.core import access, config, hub, invites, models
from backend.core.common import (course_members, course_people, CourseRef, iso, lecturer_course, limited_title, member_course,
                                 notify, refuse, require, same_world, valid_email, write_lock)
from backend.core.rules import visible
from backend.homework import assignments
from backend.services import uploads

router = APIRouter(tags=["courses"])
CourseTitle = limited_title(100)


class NewCourse(BaseModel):
    title: CourseTitle
    description: str = Field("", max_length=2000)
    trial: bool = False  # only the lecturer sees it (models.TrialCourse)


class CourseName(BaseModel):
    title: CourseTitle


class StudentRef(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class StudentEmails(BaseModel):
    emails: list[Annotated[str, Field(max_length=254)]] = Field(min_length=1, max_length=200)
    # email -> name, kept only in a trial course
    names: dict[str, Annotated[str, Field(max_length=100)]] = Field({}, max_length=200)


class JoinAnswer(StudentRef):
    approve: bool


# ---- Courses ----
@router.get("/api/courses")
def my_courses(user: auth.CurrentUser, db: auth.Db):
    query = db.query(models.Course)
    if user.role == "lecturer":
        query = query.filter_by(lecturer_email=user.email)
    else:
        query = query.join(models.StudentCourse).filter(models.StudentCourse.student_email == user.email)
    courses = query.order_by(models.Course.id).all()
    live = {lecture.course_id: {"session_id": lecture.id, "title": lecture.title, "number": lecture.number}
            for lecture in db.query(models.Session).filter(models.Session.is_active.is_(True),
                                                           models.Session.course_id.in_([c.course_id for c in courses]))}
    return [
        {
            "course_id": c.course_id,
            "title": c.title,
            "description": c.description,
            "trial": c.trial is not None,
            "live": live.get(c.course_id),
        }
        for c in courses
    ]


@router.post("/api/courses")
def create_course(body: NewCourse, request: Request, user: auth.CurrentUser, db: auth.Db):
    require(user.role == "lecturer", 403, "Lecturer account required")
    with write_lock(db):
        sandbox.check_new_course(db, user, limits.client_address(request))
        for _ in range(20):
            course_id = f"CRS-{secrets.randbelow(900_000) + 100_000}"
            if not db.query(models.Course).filter_by(course_id=course_id).first():
                break
        else:
            raise HTTPException(503, "Could not allocate a course ID")
        db.add(models.Course(course_id=course_id, title=body.title, description=visible(body.description),
                             lecturer_email=user.email, trial=models.TrialCourse() if body.trial else None))
    return {"course_id": course_id}


def enroll(db, course, email: str, title: str, message: str) -> bool:
    """Add the student inside the open transaction. False if already enrolled."""
    require(access.may_join(db, course, email), 404, "Student is not registered in the institution")
    # An invitation from before the account would bring a removed student back at the next sign-in.
    db.query(models.CourseInvite).filter_by(course_id=course.course_id, email=email).delete()
    if db.query(models.StudentCourse).filter_by(course_id=course.course_id, student_email=email).first():
        return False
    db.query(models.JoinRequest).filter_by(course_id=course.course_id, student_email=email).delete()
    db.add(models.StudentCourse(student_email=email, course_id=course.course_id))
    notify(db, [email], course.course_id, "enrolled", title, f"{message} {course.title}")
    return True


def show_in_live_lectures(db, course_id: str):
    """After the transaction: whoever has a lecture of this course on the screen sees the new students."""
    for lecture_id, in db.query(models.Session.id).filter_by(course_id=course_id, is_active=True):
        hub.publish(lecture_id)


@router.post("/api/courses/join")
def join_course(body: CourseRef, user: auth.CurrentUser, db: auth.Db):
    """A course ID can be guessed or forwarded, so it only creates a request for the lecturer."""
    require(user.role == "student", 403, "Student account required")
    with write_lock(db):
        course = db.query(models.Course).filter_by(course_id=body.course_id.strip()).first()
        require(course and not course.trial and access.may_join(db, course, user.email), 404,
                "We found no course with this code. Check it with your lecturer and try again")
        key = {"course_id": course.course_id, "student_email": user.email}
        if db.query(models.StudentCourse).filter_by(**key).first():
            return {"course_id": course.course_id, "status": "enrolled"}
        request = db.query(models.JoinRequest).filter_by(**key).first()
        if request and request.declined:
            refuse(403, "DECLINED", "Your request was declined. Please speak to your lecturer")
        if not request:
            db.add(models.JoinRequest(**key))
            notify(db, [course.lecturer_email], course.course_id, "join_request", "New request to join",
                   f"{user.name} asks to join {course.title}")
        return {"course_id": course.course_id, "status": "requested"}


@router.get("/api/join-requests")
def my_join_requests(user: auth.CurrentUser, db: auth.Db):
    """The course codes this student asked to join and nobody answered yet."""
    rows = db.query(models.JoinRequest.course_id).filter_by(student_email=user.email, declined=False)
    return [course_id for course_id, in rows.order_by(models.JoinRequest.id)]


@router.get("/api/courses/{course_id}/join-requests")
def join_requests(course_id: str, user: auth.CurrentUser, db: auth.Db):
    lecturer_course(db, course_id, user)
    rows = (db.query(models.JoinRequest, models.User.name)
            .join(models.User, models.User.email == models.JoinRequest.student_email)
            .filter(models.JoinRequest.course_id == course_id, models.JoinRequest.declined.is_(False))
            .order_by(models.JoinRequest.id))
    return [{"email": r.student_email, "name": name, "created_at": iso(r.created_at)} for r, name in rows]


@router.post("/api/courses/{course_id}/join-requests")
def answer_join_request(course_id: str, body: JoinAnswer, user: auth.CurrentUser, db: auth.Db):
    email = body.email.strip().lower()
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        request = db.query(models.JoinRequest).filter_by(
            course_id=course_id, student_email=email, declined=False).first()
        require(request, 404, "This request was already answered")
        if body.approve:
            enroll(db, course, email, "Request approved", "You are now enrolled in")
        else:
            request.declined = True
            notify(db, [email], course_id, "join_declined", "Request declined",
                   "Your request to join a course was declined. Please speak to your lecturer")
    show_in_live_lectures(db, course_id)
    return {"approved": body.approve}


@router.get("/api/courses/{course_id}")
def course_details(course_id: str, user: auth.CurrentUser, db: auth.Db):
    course = member_course(db, course_id, user)
    return {
        "course_id": course.course_id,
        "title": course.title,
        "description": course.description,
        "trial": course.trial is not None,
    }


@router.patch("/api/courses/{course_id}")
def rename_course(course_id: str, body: CourseName, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        course.title = body.title
        notify(db, course_members(db, course_id), course_id, "course_renamed", "Course name updated",
               f"Course is now called {body.title}")
        lecture_ids = [lecture.id for lecture in course.sessions]
    for lecture_id in lecture_ids:
        hub.publish(lecture_id)
    return {"course_id": course_id, "title": body.title}


def remove(db, course: models.Course) -> list[int]:
    """Inside the open transaction. Returns the lectures that ended with the course."""
    lecture_ids = [lecture.id for lecture in course.sessions]
    # Files first: the rows that say where they are disappear with the course.
    for assignment in course.assignments:
        assignments.remove_files(assignment)
    if course.page:
        uploads.remove(course.page.stored_path)
    for lecture_id in lecture_ids:
        media.remove(lecture_id)
    for draft in course.drafts:
        media.remove(media.DraftSlides(draft.id))
    db.delete(course)
    return lecture_ids


@router.delete("/api/courses/{course_id}")
def delete_course(course_id: str, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        lecture_ids = remove(db, course)
    for lecture_id in lecture_ids:
        hub.publish(lecture_id)
    return {"message": "Course deleted", "course_id": course_id}


@router.get("/api/courses/{course_id}/overview")
def course_overview(course_id: str, user: auth.CurrentUser, db: auth.Db):
    member_course(db, course_id, user)

    def count(table):
        return db.query(table).filter_by(course_id=course_id).count()
    return {"sessions_count": count(models.Session), "students_count": len(course_members(db, course_id)),
            "assignments_count": count(models.Assignment)}


@router.get("/api/courses/{course_id}/sessions")
def course_sessions(course_id: str, user: auth.CurrentUser, db: auth.Db):
    member_course(db, course_id, user)
    lectures = db.query(models.Session).filter_by(course_id=course_id).order_by(models.Session.id.desc()).all()
    missed = exceptions.missed(db, lectures, user.email) if user.role == "student" else ()
    return [{"id": s.id, "number": len(lectures) - place, "course_id": s.course_id, "title": s.title, "is_active": s.is_active,
             "missed": s.id in missed,
             "has_summary": bool(s.ai_summary or s.transcript_summary),
             "started_at": iso(s.started_at), "ended_at": iso(s.ended_at)} for place, s in enumerate(lectures)]


# ---- Students of a course ----
@router.get("/api/courses/{course_id}/students")
def course_students(course_id: str, user: auth.CurrentUser, db: auth.Db):
    lecturer_course(db, course_id, user)
    people = sorted(course_people(db, course_id).items())
    waiting = db.query(models.CourseInvite.email).filter_by(course_id=course_id).order_by(models.CourseInvite.email)
    return [{"email": email, "name": name or email, "waiting": False} for email, name in people] + [
        {"email": email, "name": email, "waiting": True} for email, in waiting]


@router.post("/api/courses/{course_id}/students")
def add_students(course_id: str, body: StudentEmails, user: auth.CurrentUser, db: auth.Db):
    """The way into a course: the lecturer lists emails. Who has an account is in at once, and the others wait for
    their first sign-in with that email. No email is sent from here.
    In a trial course everybody is only a line in the list of the lecturer: no account, no invitation, no news."""
    result = {"added": [], "already": [], "waiting": [], "refused": []}  # refused: [{"email", "reason"}]
    names = {email.strip().lower(): " ".join(name.split()) for email, name in body.names.items()}
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        for email in dict.fromkeys(text.strip().lower() for text in body.emails):
            reason = why_not(db, course, email)
            if reason:
                result["refused"].append({"email": email, "reason": reason})
            elif course.trial:
                result[add_to_trial(db, course, email, names.get(email, ""))].append(email)
            else:
                result[add_by_email(db, course, email)].append(email)
    show_in_live_lectures(db, course_id)
    return result


def why_not(db, course, email: str) -> str | None:
    """The reason why this email cannot be in the course. None when it can."""
    if not valid_email(email):
        return "not_an_email"
    if not same_world(course, email):
        return "real_person" if invites.is_test(course.lecturer_email) else "test_account"
    if course.trial:
        return None  # nobody gets access, so the account of the person does not matter
    known = db.query(models.User).filter_by(email=email).first()
    if known and known.role != "student":
        return "lecturer"
    if known and (access.blocked(db, email) or config.managed_access() and access.institution_of(db, email) is None):
        return "blocked"  # the institution switched this account off
    if not known and config.managed_access():
        return "not_listed"  # only the administrator adds people
    if not access.same_institution(db, course, email):
        return "other_institution"
    return "no_such_test_account" if not known and invites.is_test(email) else None


def add_by_email(db, course, email: str) -> str:
    """Inside the open transaction, for an email that why_not() accepted. Where it belongs in the answer of add_students()."""
    if db.query(models.User).filter_by(email=email).first():
        return "added" if enroll(db, course, email, "Added to a course", "You have been enrolled in") else "already"
    if not db.query(models.CourseInvite).filter_by(course_id=course.course_id, email=email).first():
        db.add(models.CourseInvite(course_id=course.course_id, email=email))
        db.flush()
    return "waiting"


def add_to_trial(db, course, email: str, name: str) -> str:
    """Adding somebody again corrects the name."""
    row = db.get(models.TrialStudent, (course.course_id, email))
    if row:
        row.name = name or row.name
        return "already"
    db.add(models.TrialStudent(course_id=course.course_id, email=email, name=name))
    db.flush()
    return "added"


@router.delete("/api/courses/{course_id}/students/{email}")
def remove_student(course_id: str, email: str, user: auth.CurrentUser, db: auth.Db):
    email = email.strip().lower()
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        enrollment = [*db.query(models.StudentCourse).filter_by(course_id=course_id, student_email=email),
                      *db.query(models.TrialStudent).filter_by(course_id=course_id, email=email),
                      *db.query(models.CourseInvite).filter_by(course_id=course_id, email=email)]
        require(enrollment, 404, "Student is not enrolled in this course")
        lecture_ids = {lecture.id for lecture in course.sessions}
        for row in enrollment:
            db.delete(row)
        live = [lecture.id for lecture in course.sessions if lecture.is_active]
        db.query(models.SlideFlag).filter(models.SlideFlag.session_id.in_(live), models.SlideFlag.student_email == email).delete()
    hub.kick(email, session_ids=lecture_ids)
    for lecture_id in lecture_ids:
        hub.publish(lecture_id)
    return {"message": "Student removed"}


# ---- Notifications ----
def unread(db, user):
    return db.query(models.Notification).filter_by(recipient_email=user.email, read_at=None)


def mark_read(db, query):
    updated = query.update({models.Notification.read_at: models.utcnow()}, synchronize_session=False)
    db.commit()
    return {"ok": True, "updated": updated}


@router.get("/api/notifications")
def list_notifications(user: auth.CurrentUser, db: auth.Db):
    by_course = Counter(course_id for (course_id,) in unread(db, user).with_entities(models.Notification.course_id))
    items = (db.query(models.Notification).filter_by(recipient_email=user.email)
             .order_by(models.Notification.id.desc()).limit(60).all())
    titles = dict(
        db.query(models.Course.course_id, models.Course.title)
        .filter(models.Course.course_id.in_({n.course_id for n in items}))
        .all()
    )
    return {
        "unread_total": sum(by_course.values()),
        "unread_by_course": by_course,
        "items": [
            {
                "id": n.id,
                "course_id": n.course_id,
                "course_title": titles.get(n.course_id),
                "kind": n.kind,
                "title": n.title,
                "message": n.message,
                "target_type": n.target_type,
                "target_id": n.target_id,
                "created_at": iso(n.created_at),
                "read": n.read_at is not None,
            }
            for n in items
        ],
    }


@router.post("/api/notifications/read-all")
def mark_all_read(user: auth.CurrentUser, db: auth.Db):
    return mark_read(db, unread(db, user))


@router.post("/api/notifications/read-course")
def mark_course_read(body: CourseRef, user: auth.CurrentUser, db: auth.Db):
    """Opening a course reads its news, except a new grade: that one waits until its assignment is opened."""
    member_course(db, body.course_id, user)
    return mark_read(db, unread(db, user).filter_by(course_id=body.course_id).filter(
        models.Notification.kind.notin_(("grade_approved", "revision_requested"))))


@router.post("/api/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, user: auth.CurrentUser, db: auth.Db):
    mine = db.query(models.Notification).filter_by(id=notification_id, recipient_email=user.email)
    require(mine.first(), 404, "Notification not found")
    return mark_read(db, mine.filter_by(read_at=None))


@router.delete("/api/notifications")
def delete_notifications(user: auth.CurrentUser, db: auth.Db):
    deleted = db.query(models.Notification).filter_by(recipient_email=user.email).delete(synchronize_session=False)
    db.commit()
    return {"ok": True, "deleted": deleted}
