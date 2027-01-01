"""One-time codes by email, test accounts, and the signed session cookie.

The browser never tells the server who the user is: every route depends on current_user().
"""
import hmac
import logging
import os
import secrets
import smtplib
import tempfile
import time
from typing import Annotated

import httpx
import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, update
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from backend.accounts import administrator, limits, roster, sandbox
from backend.core import access, config, hub, invites, models
from backend.core.common import FICTIONAL, begin_write, valid_email
from backend.core.database import SessionLocal, get_db
from backend.services import mail

router = APIRouter(prefix="/api/auth", tags=["sign-in"])
log = logging.getLogger("smartclass.auth")
_random_key = secrets.token_bytes(32)
SECRET_FILE = config.ROOT_DIR / "jwt_secret"  # only when the hosting service has no JWT_SECRET
_saved_key = b""
OTP_SECONDS = 300
OTP_WAIT_SECONDS = 60
OTP_ATTEMPTS = 5
ADMIN_ATTEMPTS = 50  # for one code of the administrator, from all places together
SESSION_SECONDS = 8 * 3600
# A whole class usually shares one campus address, so the address limit is deliberately wide.
ADDRESS_LIMIT, ADDRESS_WINDOW = 400, 600
INVITE_FAILURES = 10  # wrong invite codes from one address in ADDRESS_WINDOW
CODES_PER_DAY, CODES_PER_EMAIL = 10, 30  # for one email: from one address, and from all addresses together
NEW_PER_ADDRESS, NEW_WINDOW = 60, 3600  # new accounts asked for from one address: a class shares one
WRITES_PER_ADDRESS, WRITES_IN_ALL, WRITE_WINDOW = 300, 3000, 600  # by test accounts that need no code
WRITES_PER_DAY = 20_000  # one address gets ten times its short limit


def demo() -> bool:
    return config.demo()


def key() -> bytes:
    secret = os.getenv("JWT_SECRET", "").encode()
    if len(secret) >= 32:
        return secret
    if demo():
        return _random_key
    if config.on_railway() and not secret:
        return saved_key()
    raise RuntimeError("Set JWT_SECRET to at least 32 random characters, or DEMO=1 for a local demo.")


def saved_key() -> bytes:
    """A random secret, created once on the volume, so sign-ins survive a restart. It is never logged."""
    global _saved_key
    if not _saved_key:
        if not SECRET_FILE.exists():
            SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
            handle, temp = tempfile.mkstemp(dir=SECRET_FILE.parent, prefix=".jwt-")  # readable by this user only
            with os.fdopen(handle, "w") as file:
                file.write(secrets.token_urlsafe(48))
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp, SECRET_FILE)  # a crash leaves no file or a complete one, never half a secret
        saved = SECRET_FILE.read_bytes().strip()
        if len(saved) < 32:
            raise RuntimeError(f"{SECRET_FILE} is damaged. Delete it to create a new secret; everyone signs in again.")
        _saved_key = saved
    return _saved_key


def open_signup() -> bool:
    """OPEN_STUDENT_SIGNUP=1: an unknown address becomes a student after it proved that it receives the code.
    ADMIN_MANAGED_ACCESS=1 is stronger: then only the administrator adds people."""
    return os.getenv("OPEN_STUDENT_SIGNUP") == "1" and not demo() and mail.ready() and not config.managed_access()


def init():
    key()
    invites.check()
    mail.daily_limit()
    with SessionLocal.begin() as db:
        invites.seed(db)
        administrator.forget_former(db)
    for problem in access.problems():
        log.warning(problem)
    if demo():
        with SessionLocal() as db:
            if not db.query(models.User).filter_by(email="lecturer@example.com").first():
                roster.import_csv(config.EXAMPLES / ("demo-he.csv" if config.demo_language() == "he" else "demo.csv"))


# ---- One-time codes ----
def digest(email: str, code: str) -> bytes:
    return hmac.digest(key(), f"otp:{email}:{code}".encode(), "sha256")


def deliver(email: str, code: str, day: int, stranger: bool):
    """Runs after the response, so response time does not reveal whether an email is registered."""
    try:
        mail.send_code(email, code)
    except (KeyError, ValueError, OSError, smtplib.SMTPException, httpx.HTTPError) as error:
        status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else ""
        log.error("Sign-in email failed: %s %s", type(error).__name__, status)
        with SessionLocal.begin() as db:  # a code nobody received must not stay valid
            db.execute(delete(models.LoginChallenge).where(
                models.LoginChallenge.email == email, models.LoginChallenge.digest == digest(email, code)))
            if mail.surely_not_sent(error):  # a service that is down for a few minutes does not use up the emails of the day
                db.execute(update(models.MailCount).where(models.MailCount.day == day).values(
                    sent=models.MailCount.sent - 1, to_new=models.MailCount.to_new - stranger))


def limit_address(address: str):
    if limits.count_and_check("address", address, ADDRESS_LIMIT, ADDRESS_WINDOW):
        raise HTTPException(429, "Too many sign-in requests. Try again in a few minutes")


def limit_email(email: str, address: str):
    """One request a minute for any email, registered or not, so this answer reveals nothing."""
    if limits.count_and_check("code of this minute", email, 1, OTP_WAIT_SECONDS):
        raise HTTPException(429, "Wait one minute before requesting a new code")
    # Asking from one place does not use up all the codes of somebody else.
    if not demo() and (limits.count_and_check("codes", f"{email} {address}", CODES_PER_DAY, 86400)
                       or limits.count_and_check("codes", email, CODES_PER_EMAIL, 86400)):
        limits.take_back("code of this minute", email)  # no code was sent
        raise HTTPException(429, "Too many codes for this email today. Try again tomorrow")


class Address(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class Login(Address):
    code: str = Field(pattern=r"^[0-9]{8}$")
    name: str = Field("", max_length=100)  # used only when this creates a new student


@router.post("/request-otp")
def request_otp(body: Address, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    address = limits.client_address(request)
    limit_address(address)
    if not demo() and not mail.ready():
        raise HTTPException(503, "Email delivery is not configured on the server")
    email, now = body.email.strip().lower(), int(time.time())
    answer = {"message": "If this email is registered, a code is on its way", "expires_in_seconds": OTP_SECONDS}
    limit_email(email, address)
    begin_write(db)  # the daily count is exact, also for parallel requests
    mails = db.get(models.MailCount, now // 86400) or models.MailCount(day=now // 86400, sent=0, to_new=0)
    if not demo() and mails.sent >= mail.daily_limit():  # before the lookup, so it says nothing about this email
        log.warning("The daily limit of sign-in emails is reached")
        raise HTTPException(503, "The daily email limit is reached. Try again tomorrow")
    known = db.query(models.User).filter_by(email=email).first()
    admin = access.is_super_admin(email)
    if not admin and (invites.is_test(email) or access.blocked(db, email)
                      or not known and not may_sign_up(db, email, address)):
        return answer
    stranger = not admin and (not known or signed_up_alone(db, known))
    if not demo() and stranger and mails.to_new >= mail.daily_limit() // 2:
        log.warning("The daily limit of sign-in emails to people outside the lists is reached")
        return answer
    code = f"{secrets.randbelow(100_000_000):08d}"
    if not demo():
        mails.sent, mails.to_new = mails.sent + 1, mails.to_new + stranger
        db.add(mails)
    db.execute(delete(models.LoginChallenge).where(models.LoginChallenge.issued <= now - OTP_SECONDS))
    db.merge(models.LoginChallenge(email=email, digest=digest(email, code), issued=now, attempts=0))
    db.commit()
    if demo():
        return {**answer, "demo_code": code}
    tasks.add_task(deliver, email, code, now // 86400, stranger)
    return answer


def signed_up_alone(db: Session, user: models.User) -> bool:
    """A student whom nobody listed or accepted yet. Together with new addresses they get at most half of the daily
    emails, so they never lock out the people of the institution.

    A refusal is only logged: a different answer would reveal which emails are registered."""
    return (user.role == "student" and db.get(models.Member, user.email) is None and not access.managed(db, user.email)
            and not db.query(models.StudentCourse).filter_by(student_email=user.email).first())


def invited(db: Session, email: str) -> bool:
    """A lecturer added this email to a course, so it may become a student after it proved that it receives the code."""
    return db.query(models.CourseInvite.id).filter_by(email=email).first() is not None


def may_sign_up(db: Session, email: str, address: str) -> bool:
    if not valid_email(email) or not (invited(db, email) or open_signup() and not email.endswith(FICTIONAL)):
        return False
    return not limits.count_and_check("new", address, NEW_PER_ADDRESS, NEW_WINDOW)


def display_name(name: str, email: str) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in name).split()) or email.split("@")[0]


def guesses(challenge: models.LoginChallenge, request: Request) -> tuple[str, str]:
    return "guesses", f"{challenge.digest} {limits.client_address(request)}"


def used_up(challenge: models.LoginChallenge, request: Request) -> bool:
    """A code stops working after a few wrong guesses. There is only one administrator, so for that code the guesses are
    counted for each place: a stranger who guesses badly does not cancel the code of the administrator."""
    if not access.is_super_admin(challenge.email):
        return challenge.attempts >= OTP_ATTEMPTS
    return challenge.attempts >= ADMIN_ATTEMPTS or limits.is_over(*guesses(challenge, request), OTP_ATTEMPTS, OTP_SECONDS)


@router.post("/verify-otp")
def verify_otp(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    email, now = body.email.strip().lower(), int(time.time())
    begin_write(db)  # two parallel guesses cannot share one attempt
    challenge = db.get(models.LoginChallenge, email)
    user = db.query(models.User).filter_by(email=email).first()
    allowed = access.is_super_admin(email) or not access.blocked(db, email) and (
        user or (open_signup() or invited(db, email)) and valid_email(email) and not invites.is_test(email))
    if not allowed or not challenge or used_up(challenge, request) or now - challenge.issued >= OTP_SECONDS:
        raise HTTPException(401, "Invalid or expired code")
    if not hmac.compare_digest(challenge.digest, digest(email, body.code)):
        challenge.attempts += 1
        limits.count_and_check(*guesses(challenge, request), OTP_ATTEMPTS, OTP_SECONDS)
        db.commit()
        raise HTTPException(401, "Invalid or expired code")
    db.delete(challenge)
    limits.take_back("code of this minute", email)  # the owner may sign out and ask for the next code at once
    if access.is_super_admin(email):  # never creates an ordinary account; portal.py opens one that already exists
        administrator.open_session(db, email, response)
        return {"administrator": True}
    administrator.forget_browser(response)
    if not user:  # only here, after the correct code: always a student
        user = models.User(email=email, name=display_name(body.name, email), role="student")
        db.add(user)
        db.flush()
    accept_invites(db, user)
    return open_session(user, response, db)


def accept_invites(db: Session, user: models.User):
    """The courses whose lecturer listed this email open at the sign-in."""
    for invite in db.query(models.CourseInvite).filter_by(email=user.email).all():
        if not access.may_join(db, invite.course, user.email):
            continue  # another institution: the invitation waits, and opens nothing
        key = {"course_id": invite.course_id, "student_email": user.email}
        if user.role == "student" and not db.query(models.StudentCourse).filter_by(**key).first():
            db.query(models.JoinRequest).filter_by(**key).delete()
            db.add(models.StudentCourse(**key))
        db.delete(invite)
    db.flush()


class Invite(BaseModel):
    account: str = Field(max_length=40)
    code: str = Field("", max_length=200)


@router.get("/invite")
def invite_accounts():
    """The names of the fictional test accounts: open to every visitor, or with a private code."""
    names = {"open": [], "code": []}
    for email in invites.accounts():
        names["open" if invites.is_open(email) else "code"].append(email.removesuffix(invites.DOMAIN))
    return names


@router.post("/invite")
def use_invite(body: Invite, request: Request, response: Response, db: Session = Depends(get_db)):
    if not invites.accounts():
        raise HTTPException(404, "Invite codes are not in use on this server")
    address = limits.client_address(request)
    limit_address(address)
    email = body.account + invites.DOMAIN
    user = db.query(models.User).filter_by(email=email).first()
    administrator.forget_browser(response)
    if user and invites.is_open(email):
        return open_session(user, response, db)
    if limits.is_over("wrong invite", address, INVITE_FAILURES, ADDRESS_WINDOW):
        raise HTTPException(429, "Too many wrong codes. Try again in a few minutes")
    if not invites.matches(email, body.code) or not user:
        limits.count_and_check("wrong invite", address, INVITE_FAILURES, ADDRESS_WINDOW)
        raise HTTPException(401, "This invite code does not open this account")
    return open_session(user, response, db)


def invite_mark(email: str) -> str:
    """Ties a test sign-in to the present code: a changed or removed code ends it."""
    code = "open" if invites.is_open(email) else invites.code_for(email)
    return hmac.digest(key(), f"invite:{email}:{code}".encode(), "sha256").hex() if code else ""


def open_session(user: models.User, response: Response, db: Session) -> dict:
    email, now = user.email, int(time.time())
    db.execute(delete(models.LoginSession).where(models.LoginSession.expires <= now))
    login = models.LoginSession(id=secrets.token_urlsafe(24), email=email, expires=now + SESSION_SECONDS)
    db.add(login)
    db.commit()
    claims = {"sub": email, "jti": login.id, "exp": login.expires}
    if email.endswith(invites.DOMAIN):
        claims["invite"] = invite_mark(email)
    token = jwt.encode(claims, key(), algorithm="HS256")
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
    if not user or not login or login.email != user.email or login.expires <= time.time() or access.blocked(
            db, user.email):
        raise HTTPException(401, "Session ended. Sign in again")
    if user.email.endswith(invites.DOMAIN) and not (
            token.get("invite") and hmac.compare_digest(token["invite"], invite_mark(user.email))):
        raise HTTPException(401, "Session ended. Sign in again")
    method = conn.scope.get("method", "GET")  # a WebSocket has none, and only listens
    if invites.is_open(user.email) and method not in ("GET", "HEAD"):
        address = limits.client_address(conn)  # its own limits come first, so refused requests use up nothing shared
        if (limits.count_and_check("writes", address, WRITES_PER_ADDRESS, WRITE_WINDOW)
                or limits.count_and_check("day", address, WRITES_PER_ADDRESS * 10, 86400)
                or limits.count_and_check("writes", "", WRITES_IN_ALL, WRITE_WINDOW)
                or limits.count_and_check("day", "", WRITES_PER_DAY, 86400)):
            raise HTTPException(429, "The test accounts are very busy. Try again in a few minutes")
        if conn.headers.get("content-type", "").startswith("multipart/"):
            sandbox.check_upload(address)
    return user


def current_user(conn: HTTPConnection, db: Session = Depends(get_db)) -> models.User:
    return identify(conn, db)


CurrentUser = Annotated[models.User, Depends(current_user)]
Db = Annotated[Session, Depends(get_db)]


def profile(user: models.User) -> dict:
    person = {"email": user.email, "name": user.name, "role": user.role}
    if access.is_super_admin(user.email):
        return {**person, "administrator": True}  # only shows the way back to the portal, and opens nothing
    return {**person, "public": True} if invites.is_open(user.email) else person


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
        login = db.get(models.LoginSession, token["jti"])
        if login and access.is_super_admin(login.email):
            administrator.close_sessions(db, login.email)  # "Sign out" on a shared computer leaves no portal open
        db.execute(delete(models.LoginSession).where(models.LoginSession.id == token["jti"]))
        db.commit()
        hub.kick(token["sub"], login_id=token["jti"])
    response.delete_cookie("session", secure=not demo(), httponly=True, samesite="lax")
    administrator.forget_browser(response)
    return {"message": "Signed out"}
