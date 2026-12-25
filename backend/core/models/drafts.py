"""A lecture that the lecturer prepares before class.

It is not a Session, so nothing that students can open, count or search ever meets it. When the class starts, start() in
classroom/drafts.py makes the lecture out of it."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow
from backend.core.rules import refuse


class LectureDraft(Base):
    __tablename__ = "lecture_drafts"
    __table_args__ = {"sqlite_autoincrement": True}  # the number is also the folder of its slides
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    title = Column(String(200))
    slide_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    session_id = Column(Integer, ForeignKey("sessions.id"), unique=True)  # the lecture that was made from it

    course = relationship("Course", back_populates="drafts")
    session = relationship("Session", back_populates="draft")
    polls = children("DraftPoll", "draft")

    def require_not_started(self):
        if self.session_id:
            refuse(409, "STARTED", "This lecture has already started")


class DraftPoll(Base):
    """A poll that waits for the lecturer to open it. Opening makes a Poll of it, and this row is deleted."""
    __tablename__ = "draft_polls"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    draft_id = Column(Integer, ForeignKey("lecture_drafts.id"), nullable=False, index=True)
    question = Column(String(300), nullable=False)
    options = Column(JSON, nullable=False)
    allow_multiple = Column(Boolean, nullable=False, default=False)
    is_concept = Column(Boolean, nullable=False, default=False)
    correct_option = Column(Integer)

    draft = relationship("LectureDraft", back_populates="polls")
