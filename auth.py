"""CSV roster, one-time codes by email, and the signed session cookie.

The browser never tells the server who the user is: every route depends on current_user().
"""
import argparse
import csv
import hmac
import logging
import os
import re
import secrets
import smtplib
import ssl
import time
from collections import defaultdict, deque
from email.message import EmailMessage
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

import hub
import config
import models
from database import SessionLocal, get_db

router = APIRouter(prefix="/api/auth", tags=["sign-in"])
log = logging.getLogger("smartclass.auth")
_random_key = secrets.token_bytes(32)
OTP_SECONDS = 300
OTP_WAIT_SECONDS = 60
OTP_ATTEMPTS = 5
SESSION_SECONDS = 8 * 3600
# A whole class usually shares one campus address, so the address limit is deliberately wide.
ADDRESS_LIMIT, ADDRESS_WINDOW = 400, 600
CSV_HEADER = ["email", "name", "course_id", "course_title", "role"]
_requests: dict[str, deque] = defaultdict(deque)
_last_code: dict[str, float] = {}


def demo() -> bool:
    return config.demo()


def key() -> bytes:
    secret = os.getenv("JWT_SECRET", "").encode()
    if len(secret) >= 32:
        return secret
    if demo():
        return _random_key
    raise RuntimeError("Set JWT_SECRET to at least 32 random characters, or DEMO=1 for a local demo.")


def email_ready() -> bool:
    return all(os.getenv(name) for name in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM"))


def init():
    key()
    if demo():
        with SessionLocal() as db:
            if not db.query(models.User).first():
                import_csv(Path(__file__).with_name("demo.csv"))


# ---- Roster ----
def valid_email(email: str) -> bool:
    return len(email) <= 254 and bool(re.fullmatch(r"[a-z0-9][a-z0-9._%+-]*@[a-z0-9.-]+\.[a-z]{2,}", email))


def import_csv(path) -> int:
    """Merge a UTF-8 roster of users and courses. Any bad row cancels the whole import."""
    rows, people, titles, lecturers, seen = [], {}, {}, {}, set()
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != CSV_HEADER:
            raise ValueError("Expected header " + ",".join(CSV_HEADER))
        for raw in reader:
            where = f"row {reader.line_num}"
            if None in raw or None in raw.values():
                raise ValueError(f"Wrong number of columns at {where}")
            email, name, course, title, role = (raw[column].strip() for column in CSV_HEADER)
            email = email.lower()
            if not valid_email(email) or not 1 <= len(name) <= 100 or role not in ("student", "lecturer"):
                raise ValueError(f"Invalid email, name or role at {where}")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", course) or not 1 <= len(title) <= 100:
                raise ValueError(f"Invalid course at {where}")
            if people.setdefault(email, (name, role)) != (name, role):
                raise ValueError(f"Conflicting name or role for the same email at {where}")
            if titles.setdefault(course, title) != title or (email, course) in seen:
                raise ValueError(f"Conflicting title or duplicate enrollment at {where}")
            if role == "lecturer" and lecturers.setdefault(course, email) != email:
                raise ValueError(f"A course has one lecturer; second lecturer at {where}")
            seen.add((email, course))
            rows.append((email, course, role))
    with SessionLocal.begin() as db:
        for email, (name, role) in people.items():
            user = db.query(models.User).filter_by(email=email).first()
            if user and user.role != role:
                raise ValueError(f"{email} is already registered as {user.role}")
            if user:
                user.name = name
            else:
                db.add(models.User(email=email, name=name, role=role))
        for course_id, title in titles.items():
            course = db.query(models.Course).filter_by(course_id=course_id).first()
            owner = lecturers.get(course_id)
            if not course and not owner:
                raise ValueError(f"New course {course_id} needs a lecturer row")
            if course and owner and course.lecturer_email != owner:
                raise ValueError(f"{course_id} already belongs to another lecturer")
            if course:
                course.title = title
            else:
                db.add(models.Course(course_id=course_id, title=title, description="", lecturer_email=owner))
        db.flush()
        for email, course_id, role in rows:
            if role == "student" and not db.query(models.StudentCourse).filter_by(
                    student_email=email, course_id=course_id).first():
                db.add(models.StudentCourse(student_email=email, course_id=course_id))
    return len(rows)


# ---- One-time codes ----
def digest(email: str, code: str) -> bytes:
    return hmac.digest(key(), f"otp:{email}:{code}".encode(), "sha256")


def send_code(email: str, code: str):
    message = EmailMessage()
    message["From"], message["To"] = os.environ["SMTP_FROM"], email
    message["Subject"] = "SmartClass sign-in code"
    message.set_content(f"Your SmartClass code is {code}. It is valid for 5 minutes. Do not share it.")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=12) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


def deliver(email: str, code: str):
    """Runs after the response, so response time does not reveal whether an email is registered."""
    try:
        send_code(email, code)
    except (KeyError, ValueError, OSError, smtplib.SMTPException) as error:
        log.error("Sign-in email failed: %s", type(error).__name__)
        with SessionLocal.begin() as db:  # a code nobody received must not stay valid
            db.execute(delete(models.LoginChallenge).where(
                models.LoginChallenge.email == email, models.LoginChallenge.digest == digest(email, code)))


def limit_address(address: str):
    now, recent = time.time(), _requests[address]
    while recent and recent[0] < now - ADDRESS_WINDOW:
        recent.popleft()
    if len(recent) >= ADDRESS_LIMIT:
        raise HTTPException(429, "Too many sign-in requests. Try again in a few minutes")
    recent.append(now)


def limit_email(email: str):
    """One request a minute for any email, registered or not, so this answer reveals nothing."""
    now = time.time()
    if now - _last_code.get(email, 0) < OTP_WAIT_SECONDS:
        raise HTTPException(429, "Wait one minute before requesting a new code")
    if len(_last_code) > 5000:
        for old in [e for e, at in _last_code.items() if now - at >= OTP_WAIT_SECONDS]:
            del _last_code[old]
    _last_code[email] = now


class Address(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class Login(Address):
    code: str = Field(pattern=r"^[0-9]{8}$")


@router.post("/request-otp")
def request_otp(body: Address, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    limit_address(request.client.host if request.client else "")
    if not demo() and not email_ready():
        raise HTTPException(503, "Email delivery is not configured on the server")
    email, now = body.email.strip().lower(), int(time.time())
    answer = {"message": "If this email is registered, a code is on its way", "expires_in_seconds": OTP_SECONDS}
    limit_email(email)
    if not db.query(models.User).filter_by(email=email).first():
        return answer
    code = f"{secrets.randbelow(100_000_000):08d}"
    db.merge(models.LoginChallenge(email=email, digest=digest(email, code), issued=now, attempts=0))
    db.commit()
    if demo():
        return {**answer, "demo_code": code}
    tasks.add_task(deliver, email, code)
    return answer


@router.post("/verify-otp")
def verify_otp(body: Login, response: Response, db: Session = Depends(get_db)):
    email, now = body.email.strip().lower(), int(time.time())
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")  # two parallel guesses cannot share one attempt
    challenge = db.get(models.LoginChallenge, email)
    user = db.query(models.User).filter_by(email=email).first()
    if not user or not challenge or challenge.attempts >= OTP_ATTEMPTS or now - challenge.issued >= OTP_SECONDS:
        raise HTTPException(401, "Invalid or expired code")
    if not hmac.compare_digest(challenge.digest, digest(email, body.code)):
        challenge.attempts += 1
        db.commit()
        raise HTTPException(401, "Invalid or expired code")
    db.delete(challenge)
    db.execute(delete(models.LoginSession).where(models.LoginSession.expires <= now))
    login = models.LoginSession(id=secrets.token_urlsafe(24), email=email, expires=now + SESSION_SECONDS)
    db.add(login)
    db.commit()
    token = jwt.encode({"sub": email, "jti": login.id, "exp": login.expires}, key(), algorithm="HS256")
    response.set_cookie("session", token, max_age=SESSION_SECONDS, secure=not demo(), httponly=True, samesite="lax")
    return profile(user)


# ---- Identity ----
def read_token(conn: HTTPConnection) -> dict:
    try:
        return jwt.decode(conn.cookies.get("session", ""), key(), algorithms=["HS256"],
                          options={"require": ["exp", "sub", "jti"]})
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in required") from None


def identify(conn: HTTPConnection, db: Session) -> models.User:
    """The only source of identity: signed cookie + a login that was not signed out."""
    token = read_token(conn)
    login = db.get(models.LoginSession, token["jti"])
    user = db.query(models.User).filter_by(email=token["sub"]).first()
    if not user or not login or login.email != user.email or login.expires <= time.time():
        raise HTTPException(401, "Session ended. Sign in again")
    return user


def current_user(conn: HTTPConnection, db: Session = Depends(get_db)) -> models.User:
    return identify(conn, db)


CurrentUser = Annotated[models.User, Depends(current_user)]
Db = Annotated[Session, Depends(get_db)]


def profile(user: models.User) -> dict:
    return {"email": user.email, "name": user.name, "role": user.role}


@router.get("/me")
def me(user: CurrentUser):
    return profile(user)


@router.post("/logout")
def logout(conn: HTTPConnection, response: Response, db: Db):
    try:
        token = read_token(conn)
    except HTTPException:
        pass
    else:
        db.execute(delete(models.LoginSession).where(models.LoginSession.id == token["jti"]))
        db.commit()
        hub.kick(token["sub"], login_id=token["jti"])
    response.delete_cookie("session", secure=not demo(), httponly=True, samesite="lax")
    return {"message": "Signed out"}


if __name__ == "__main__":
    import database
    parser = argparse.ArgumentParser(description="Merge users, courses and enrollments into SmartClass")
    parser.add_argument("csv", type=Path, help="Columns: " + ",".join(CSV_HEADER))
    args = parser.parse_args()
    database.Base.metadata.create_all(database.engine)
    try:
        print(f"Imported {import_csv(args.csv)} enrollments into {database.DB_PATH}")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
