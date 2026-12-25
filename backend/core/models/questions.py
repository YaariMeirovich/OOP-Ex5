"""Questions of students, and the answers that the lecturer still owes."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class ForumPost(Base):
    __tablename__ = "forum_posts"
    __table_args__ = {"sqlite_autoincrement": True}  # plan topics remember this number, so it is never reused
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
    promise = relationship("Promise", back_populates="post", uselist=False, cascade="all, delete-orphan")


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


class Promise(Base):
    """"I'll check and get back to you": an answer the lecturer still owes the class, about a question or said aloud.

    It is closed only with words that everybody can read, also when the lecturer cannot answer."""
    __tablename__ = "promises"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))  # the lecture where it was promised
    post_id = Column(Integer, ForeignKey("forum_posts.id", ondelete="CASCADE"), unique=True)  # None = said aloud
    text = Column(String(300))                    # only for a promise that was said aloud
    status = Column(String(10), nullable=False, default="open")  # open, answered or cannot
    answer = Column(Text)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    closed_at = Column(DateTime)

    course = relationship("Course", back_populates="promises")
    post = relationship("ForumPost", back_populates="promise")
    waits = children("PromiseWait", "promise")


class PromiseWait(Base):
    """"I'm waiting too" on a promise that was said aloud. On a question the same tap is "Me too"."""
    __tablename__ = "promise_waits"
    __table_args__ = (UniqueConstraint("promise_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    promise_id = Column(Integer, ForeignKey("promises.id"), nullable=False)
    student_email = Column(String(254), nullable=False)

    promise = relationship("Promise", back_populates="waits")
