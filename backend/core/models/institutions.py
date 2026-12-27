"""The admin portal: institutions, the accounts it manages, its sign-ins and its activity log.

An account stays one row in users. ManagedAccount only adds which institution it belongs to and whether it is on."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, utcnow


class Institution(Base):
    __tablename__ = "institutions"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    name_key = Column(String(100), nullable=False, unique=True)  # the name without case, spaces and signs: stops doubles
    english_name = Column(String(100), nullable=False, default="")
    short_name = Column(String(20), nullable=False, default="")
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow)


class ManagedAccount(Base):
    """One account has at most one institution. An account without a row here was never touched by the portal."""
    __tablename__ = "managed_accounts"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    institution_id = Column(Integer, ForeignKey("institutions.id"), index=True)  # empty: not assigned yet
    active = Column(Boolean, nullable=False, default=True)  # of this person; the institution has its own
    added_at = Column(DateTime)  # empty: the account is older than the portal
    changed_at = Column(DateTime, nullable=False, default=utcnow)

    institution = relationship("Institution")


class AdminSession(Base):
    """A sign-in to the admin portal. It is separate from LoginSession, and only a hash of its secret is stored."""
    __tablename__ = "admin_sessions"
    digest = Column(String(64), primary_key=True)
    email = Column(String(254), nullable=False)
    expires = Column(Integer, nullable=False)


class AdminAction(Base):
    """One change that was made in the portal. People appear by the number of their account, not by email."""
    __tablename__ = "admin_actions"
    id = Column(Integer, primary_key=True)
    at = Column(DateTime, nullable=False, default=utcnow, index=True)
    actor = Column(String(254), nullable=False)
    action = Column(String(40), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"))
    institution_id = Column(Integer, ForeignKey("institutions.id"))
    detail = Column(String(300), nullable=False, default="")

    user = relationship("User")
    institution = relationship("Institution")
