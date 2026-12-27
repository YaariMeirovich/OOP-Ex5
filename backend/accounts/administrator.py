"""The sign-in of the super admin. auth.py opens it only after the correct code from the email of SUPER_ADMIN_EMAIL.

It has a cookie of its own, which the browser sends only to /api/admin. So an ordinary sign-in never becomes an
administrator, and the administrator does not need a lecturer or student account."""
import hashlib
import secrets
import time

from fastapi import Response
from sqlalchemy import delete
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from backend.core import access, config, models

COOKIE, PATH = "admin_session", "/api/admin"
SESSION_SECONDS = 8 * 3600


def digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def open_session(db: Session, email: str, response: Response):
    """The caller checked the code. Commits."""
    now, secret = int(time.time()), secrets.token_urlsafe(32)
    db.execute(delete(models.AdminSession).where(models.AdminSession.expires <= now))
    db.add(models.AdminSession(digest=digest(secret), email=email, expires=now + SESSION_SECONDS))
    db.commit()
    response.set_cookie(COOKIE, secret, max_age=SESSION_SECONDS, path=PATH, secure=not config.demo(), httponly=True,
                        samesite="strict")


def forget_browser(response: Response):
    """Whoever signs in or out here as an ordinary person never finds the portal of the person before them open."""
    response.delete_cookie(COOKIE, path=PATH, secure=not config.demo(), httponly=True, samesite="strict")


def signed_in(conn: HTTPConnection, db: Session) -> str:
    """The email of the administrator, or an empty text. A changed setting ends the sign-in at once."""
    secret = conn.cookies.get(COOKIE, "")
    login = db.get(models.AdminSession, digest(secret)) if secret else None
    if not login or login.expires <= time.time() or not access.is_super_admin(login.email):
        return ""
    return login.email


def close_sessions(db: Session, email: str):
    """All of them, on every computer. The caller commits."""
    db.execute(delete(models.AdminSession).where(models.AdminSession.email == email))


def forget_former(db: Session):
    """At the start: sign-ins of an address that is not the administrator any more never come back."""
    db.execute(delete(models.AdminSession).where(models.AdminSession.email != access.super_admin()))
