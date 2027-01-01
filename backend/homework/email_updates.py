"""Updates by email for students: a new assignment, a due date that is near, and a grade that came out.

An update is a row that waits (EmailUpdate). deadlines.py calls send_waiting() every minute. The words are written at that
moment, so an update that is not true any more is skipped. The email never says the grade itself.
Sign-in codes come first: updates use at most half of the daily limit, and the rest waits for the next day."""
import html
import logging
import smtplib
import time
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter
from pydantic import BaseModel, StrictBool
from sqlalchemy.orm import Session

from backend.accounts import auth
from backend.core import access, config, models
from backend.core.common import FICTIONAL, begin_write, course_members
from backend.core.database import SessionLocal
from backend.homework.due import ISRAEL, due_utc
from backend.services import mail

router = APIRouter(prefix="/api", tags=["email updates"])
log = logging.getLogger("smartclass.updates")

REMIND_BEFORE = timedelta(hours=24)
TOO_OLD = timedelta(days=3)  # after a problem with the mail service nobody gets last week's news
MAX_TRIES, IN_ONE_ROUND = 3, 30
# kind: (subject, sentence in Hebrew, sentence in English)
WORDS = {
    "new_assignment": ("מטלה חדשה: {title}", "פורסמה מטלה חדשה: {title}.", "New assignment: {title}."),
    "due_soon": ("תזכורת: מועד ההגשה של {title} מתקרב", "מועד ההגשה של {title} מתקרב, ועדיין לא הגשתם.",
                 "Reminder: {title} is due soon and you have not submitted it yet."),
    "revision_soon": ("תזכורת: מועד הגשת התיקון של {title} מתקרב", "מועד הגשת התיקון של {title} מתקרב.",
                      "Reminder: your revision of {title} is due soon."),
    "grade": ("פורסם ציון: {title}", "פורסם הציון שלכם ב{title}. הציון והמשוב מחכים לכם באתר.",
              "Your grade for {title} is out. The grade and the feedback are on the site."),
    "revision": ("פורסם ציון, ונדרש תיקון: {title}", "פורסם הציון שלכם ב{title}, והמרצה ביקש תיקון. הפרטים מחכים לכם באתר.",
                 "Your grade for {title} is out, and your lecturer asks for a revision. The details are on the site."),
}


def add(db: Session, assignment: models.Assignment, email: str, kind: str, about: str = "", state: str = "waiting"):
    """In the open transaction of the caller, who holds the write lock. The same news is never added twice.

    A grade that was withdrawn before its email went out and is approved again gets its email after all.
    Nobody ever gets an email about a trial course."""
    if assignment.course.trial:
        return
    old = db.query(models.EmailUpdate).filter_by(assignment_id=assignment.id, email=email, kind=kind, about=about).first()
    if old:
        if old.state == "skipped" and kind in ("grade", "revision"):
            old.state, old.tries, old.created_at = "waiting", 0, models.utcnow()
    else:
        db.add(models.EmailUpdate(assignment_id=assignment.id, email=email, kind=kind, about=about, state=state))
        db.flush()


def announce(db: Session, assignment: models.Assignment, due: datetime):
    left = due - models.utcnow()
    if left <= timedelta(0):
        return
    for email in course_members(db, assignment.course_id):
        add(db, assignment, email, "new_assignment")
        if left <= REMIND_BEFORE:  # the news itself says that it is due soon
            add(db, assignment, email, "due_soon", assignment.due_date, state="skipped")


def can_send() -> bool:
    """A demo on somebody's computer never writes to people, even when a key is set there."""
    return mail.ready() and config.services_allowed()


def may_get(db: Session, email: str) -> bool:
    return not email.endswith(FICTIONAL) and not access.blocked(db, email) and db.get(models.EmailOptOut, email) is None


def due_now(update: models.EmailUpdate, submission: models.Submission | None) -> str | None:
    """The date the update is about, or None when the update is not true any more."""
    asked = submission and submission.open_revision
    if update.kind in ("grade", "revision"):
        kind = "revision" if asked else "grade"
        return ((asked or {}).get("due_date") or "") if submission and submission.published and update.kind == kind else None
    due = (asked or {}).get("due_date") if submission else update.assignment.due_date
    if (
        not due
        or update.kind == "new_assignment"
        and submission
        or update.kind in ("due_soon", "revision_soon")
        and due != update.about
    ):
        return None
    return due if due_utc(due) > models.utcnow() else None


def still_true(db: Session, update: models.EmailUpdate) -> str | None:
    if (update.assignment.course.trial or models.utcnow() - update.created_at > TOO_OLD or not may_get(db, update.email)
            or update.email not in course_members(db, update.assignment.course_id)):
        return None
    submission = db.query(models.Submission).filter_by(assignment_id=update.assignment_id, student_email=update.email).first()
    return due_now(update, submission)


def lines_of(kind: str, title: str, course: str, due: str) -> tuple[str, list[str], str]:
    """The subject, the Hebrew lines and the English line."""
    subject, hebrew, english = (words.format(title=f'"{title}"') for words in WORDS[kind])
    first, second = (
        [f"בקורס {course} {hebrew}" if kind == "new_assignment" else f"{hebrew} הקורס: {course}."],
        f"{english} Course: {course}.",
    )
    if due:
        local = due_utc(due).replace(tzinfo=timezone.utc).astimezone(ISRAEL)
        day, hour = f"{local.day}.{local.month}.{local.year}", f"{local:%H:%M}"
        first.append(f"להגשה עד: {day} בשעה {hour} (שעון ישראל).")
        second += f" Due: {local:%Y-%m-%d} at {hour} (Israel time)."
    return subject, first, second


OFF = ("אפשר לכבות את העדכונים במייל בחלונית ההתראות באתר.", "You can turn off email updates in the notifications panel.")


def write(update: models.EmailUpdate, due: str) -> tuple[str, str, str]:
    """Subject, text and HTML: Hebrew first, and the same in one English line."""
    names = [" ".join(text.split()) for text in (update.assignment.title, update.assignment.course.title)]
    subject, first, second = lines_of(update.kind, *names, due)
    address = config.public_url()
    text = "\n".join(["שלום,", "", *first, *([address] if address else []), "", second, "", *OFF, ""])
    # <bdi>: a name with Hebrew and English words keeps its own order, whatever the language of the line.
    _, first, second = lines_of(update.kind, *(f"<bdi>{html.escape(name)}</bdi>" for name in names), due)
    link = f'<p><a href="{html.escape(address)}">כניסה ל-SmartClass</a></p>' if address else ""
    lines = "".join(f"<p>{line}</p>" for line in first)
    page = (
        f'<div dir="rtl" lang="he" style="font-family:Arial,sans-serif;font-size:16px;line-height:1.5"><p>שלום,</p>{lines}{link}'
        f'<p dir="ltr" lang="en" style="color:#555">{second}</p><p style="color:#555;font-size:13px">{OFF[0]}</p>'
        f'<p dir="ltr" lang="en" style="color:#555;font-size:13px">{OFF[1]}</p></div>'
    )
    return subject, text, page


class LimitReached(Exception):
    """Updates used their part of the daily emails."""


def claim(db: Session, update_id: int) -> tuple | None:
    """Checks one update and counts it before it is sent, so a crash cannot send it again and again. None = nothing to send."""
    begin_write(db)
    update = db.get(models.EmailUpdate, update_id)
    if not update or update.state != "waiting":
        return None
    due = still_true(db, update) if can_send() else None  # without a mail service nothing waits for the day there is one
    if due is None:
        update.state = "skipped"
        db.commit()
        return None
    today = int(time.time()) // 86400
    mails = db.get(models.MailCount, today) or models.MailCount(day=today, sent=0, to_new=0)
    if mails.sent >= mail.daily_limit() // 2:
        db.rollback()
        raise LimitReached
    mails.sent, update.tries = mails.sent + 1, update.tries + 1
    db.add(mails)
    message = (update.email, *write(update, due))
    db.commit()
    return message


def send_waiting():
    with SessionLocal() as db:
        waiting = [row for row, in db.query(models.EmailUpdate.id).filter_by(state="waiting").order_by(
            models.EmailUpdate.tries, models.EmailUpdate.id).limit(IN_ONE_ROUND)]
        db.rollback()
        for update_id in waiting:
            day = int(time.time()) // 86400
            try:
                message = claim(db, update_id)
            except LimitReached:
                log.warning("Half of the daily email limit is used, so the other updates wait until tomorrow")
                return
            if not message:
                continue
            try:
                mail.send(*message)
                state = "sent"
            except (KeyError, ValueError, OSError, smtplib.SMTPException, httpx.HTTPError) as error:
                status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else ""
                log.error("An update by email failed: %s %s", type(error).__name__, status)
                state = "waiting"
                not_sent = mail.surely_not_sent(error)
            else:
                not_sent = False
            begin_write(db)
            if not_sent:  # it does not use up the emails of the day
                db.query(models.MailCount).filter_by(day=day).update({"sent": models.MailCount.sent - 1})
            update = db.get(models.EmailUpdate, update_id)
            if update:  # the assignment may have been deleted meanwhile
                update.state = "failed" if state == "waiting" and update.tries >= MAX_TRIES else state
            db.commit()
            if state == "waiting":
                return  # the mail service has a problem: try again in a minute


# ---- The switch in the notifications panel ----
class Choice(BaseModel):
    on: StrictBool


def choice_of(db: Session, user: models.User) -> dict:
    return {"available": user.role == "student" and can_send(), "on": db.get(models.EmailOptOut, user.email) is None,
            "has_mailbox": not user.email.endswith(FICTIONAL)}


@router.get("/email-updates")
def email_choice(user: auth.CurrentUser, db: auth.Db):
    return choice_of(db, user)


@router.post("/email-updates")
def choose_email(body: Choice, user: auth.CurrentUser, db: auth.Db):
    email = user.email
    begin_write(db)
    off = db.get(models.EmailOptOut, email)
    if body.on and off:
        db.delete(off)
    elif not body.on and not off:
        db.add(models.EmailOptOut(email=email))
    db.commit()
    return choice_of(db, user)
