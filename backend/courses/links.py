"""The invitation link of a course. Whoever opens it as a student is in the course at once, without a request.

The course code only asks to join, because it is short and easy to guess. The link holds a long random token instead. The
lecturer can replace it or turn it off at any time, and then the old link opens nothing."""
import secrets

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend.accounts import auth, limits
from backend.core import access, invites, models
from backend.core.common import lecturer_course, refuse, require, same_world, write_lock
from backend.courses.courses import enroll, show_in_live_lectures

router = APIRouter(prefix="/api/courses", tags=["courses"])
TRIES_PER_HOUR = 60  # wrong links, for one account
TRIES_PER_ADDRESS = 300  # the same before the sign-in: a class shares one address
OLD_LINK = "This link does not work any more. Ask your lecturer for a new one"


class LinkToken(BaseModel):
    token: str = Field(min_length=1, max_length=80)


@router.get("/{course_id}/link")
def get_link(course_id: str, user: auth.CurrentUser, db: auth.Db):
    link = lecturer_course(db, course_id, user).link
    return {"token": link.token if link else None}


@router.post("/{course_id}/link")
def new_link(course_id: str, user: auth.CurrentUser, db: auth.Db):
    """The first link, or another one instead of it."""
    token = secrets.token_urlsafe(24)
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        require(not course.trial, 409, "A trial course has no invitation link. Only you can see it")
        if course.link:
            course.link.token = token
        else:
            db.add(models.CourseLink(course_id=course.course_id, token=token))
    return {"token": token}


@router.delete("/{course_id}/link")
def turn_off(course_id: str, user: auth.CurrentUser, db: auth.Db):
    with write_lock(db):
        course = lecturer_course(db, course_id, user)
        if course.link:
            db.delete(course.link)
    return {"token": None}


@router.post("/link-title")
def link_title(body: LinkToken, request: Request, db: auth.Db):
    """For the sign-in page, so nobody is signed in yet: the name of the course and nothing else about it."""
    address = limits.client_address(request)
    require(
        not limits.is_over("wrong links before sign-in", address, TRIES_PER_ADDRESS, 3600),
        429,
        "Too many attempts. Try again later",
    )
    link = db.query(models.CourseLink).filter_by(token=body.token).first()
    if not link or access.blocked(db, link.course.lecturer_email):
        limits.count_and_check("wrong links before sign-in", address, TRIES_PER_ADDRESS, 3600)
        refuse(404, "NO_LINK", OLD_LINK)
    return {"title": link.course.title}


@router.post("/join-link")
def join_by_link(body: LinkToken, user: auth.CurrentUser, db: auth.Db):
    require(user.role == "student", 403, "This link is for students. Sign in with a student account to join")
    require(not limits.is_over("wrong links", user.email, TRIES_PER_HOUR, 3600), 429, "Too many attempts. Try again later")
    with write_lock(db):
        link = db.query(models.CourseLink).filter_by(token=body.token).first()
        if not link or access.blocked(db, link.course.lecturer_email):
            limits.count_and_check("wrong links", user.email, TRIES_PER_HOUR, 3600)
            refuse(404, "NO_LINK", OLD_LINK)
        course = link.course
        require(same_world(course, user.email), 403,
                "This link opens a course of a test account. Sign in as a test student to join"
                if invites.is_test(course.lecturer_email) else "Test accounts cannot join a real course")
        require(access.same_institution(db, course, user.email), 403, "This course belongs to another institution")
        asked = db.query(models.JoinRequest).filter_by(course_id=course.course_id, student_email=user.email).first()
        if asked and asked.declined:
            refuse(403, "DECLINED", "Your request was declined. Please speak to your lecturer")
        joined = enroll(db, course, user.email, "Added to a course", "You have been enrolled in")
        answer = {"course_id": course.course_id, "title": course.title, "description": course.description, "joined": joined}
    show_in_live_lectures(db, answer["course_id"])
    return answer
