"""Questions of students, and the replies to them."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class ForumPost(Base):
    __tablename__ = "forum_posts"
    __table_args__ = {"sqlite_autoincrement": True}  # an open screen must never reach a newer question
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)
    student_email = Column(String(254), nullable=False)
    student_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    slide = Column(Integer)                       # slide the question is about, None = general
    asker_status = Column(String(10))             # None = not confirmed, "got_it" or "unclear"
    created_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="forum_posts")
    replies = children("ForumReply", "post")
    supports = children("QuestionSupport", "post")


class ForumReply(Base):
    __tablename__ = "forum_replies"
    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("forum_posts.id"), nullable=False, index=True)
    author_email = Column(String(254), nullable=False)
    author_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    post = relationship("ForumPost", back_populates="replies")


class QuestionSupport(Base):
    """"Me too" on a question. The email only prevents double counting; the app shows a number, never who."""
    __tablename__ = "question_supports"
    __table_args__ = (UniqueConstraint("post_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("forum_posts.id"), nullable=False)
    student_email = Column(String(254), nullable=False)

    post = relationship("ForumPost", back_populates="supports")
