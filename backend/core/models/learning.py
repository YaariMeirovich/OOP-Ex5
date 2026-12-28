"""What was not clear in a lecture, and the page of a course."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, utcnow


class SlideFlag(Base):
    """A student pressed "I'm lost" on a slide, maybe with a few words. The lecturer gets numbers and words, never who."""
    __tablename__ = "slide_flags"
    __table_args__ = (UniqueConstraint("session_id", "student_email", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    slide = Column(Integer, nullable=False)       # 0 only in old data: a lecture without slides
    note = Column(String(300), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="flags")


class UnderstoodSlide(Base):
    """What a student says about a slide that they marked: now I understand it, or it is still not clear.
    Without a row, a right answer to a practice question about the slide decides. The lecturer's numbers do not change."""
    __tablename__ = "understood_slides"
    __table_args__ = (UniqueConstraint("session_id", "student_email", "slide"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    slide = Column(Integer, nullable=False)
    understood = Column(Boolean, nullable=False)

    session = relationship("Session", back_populates="understood")


class UnclearReport(Base):
    """What Gemini wrote about the flags, notes and questions of one lecture. The numbers are never taken from it."""
    __tablename__ = "unclear_reports"
    session_id = Column(Integer, ForeignKey("sessions.id"), primary_key=True)
    overview = Column(Text, nullable=False)
    topics = Column(JSON, nullable=False)         # [{"title", "slides", "why", "idea"}]
    created_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="unclear_report")


class CoursePage(Base):
    """The page of a course, made from its syllabus. Students see it after the lecturer publishes it."""
    __tablename__ = "course_pages"
    course_id = Column(String(40), ForeignKey("courses.course_id"), primary_key=True)
    sections = Column(JSON, nullable=False, default=list)  # [{"title", "kind", "items": [{"name", "detail"}]}]
    published = Column(Boolean, nullable=False, default=False)
    by_ai = Column(Boolean, nullable=False, default=False)
    file_name = Column(String(255))               # the syllabus itself, for download
    stored_path = Column(Text)
    updated_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="page")
