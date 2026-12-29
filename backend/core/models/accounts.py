"""People, sign-in codes and sessions."""
from sqlalchemy import Boolean, Column, DateTime, Integer, LargeBinary, String

from backend.core.models.base import Base, utcnow


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(254), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    role = Column(String(10), nullable=False)  # "lecturer" or "student"


class Member(Base):
    """A person managed by institution/*.csv. Not active: removed from the files, so no sign-in, but all history stays."""
    __tablename__ = "members"
    email = Column(String(254), primary_key=True)
    role = Column(String(10), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    changed_at = Column(DateTime, nullable=False, default=utcnow)


class LoginChallenge(Base):
    """The latest one-time code of an email. Only an HMAC of the code is stored."""
    __tablename__ = "login_challenges"
    email = Column(String(254), primary_key=True)
    digest = Column(LargeBinary, nullable=False)
    issued = Column(Integer, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)


class MailCount(Base):
    """Emails of one day (UTC): sign-in codes and updates. Stored, so a restart does not reset the daily limit."""
    __tablename__ = "mail_counts"
    day = Column(Integer, primary_key=True)
    sent = Column(Integer, nullable=False, default=0)
    to_new = Column(Integer, nullable=False, default=0)  # to new addresses and to students who signed up alone


class LoginSession(Base):
    """Lets the server end a JWT before it expires (sign-out)."""
    __tablename__ = "login_sessions"
    id = Column(String(64), primary_key=True)
    email = Column(String(254), nullable=False, index=True)
    expires = Column(Integer, nullable=False)
