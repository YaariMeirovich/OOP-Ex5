"""What was not clear in a lecture, practice questions, and the page of a course."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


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


class UnclearReport(Base):
    """What Gemini wrote about the flags, notes and questions of one lecture. The numbers are never taken from it."""
    __tablename__ = "unclear_reports"
    session_id = Column(Integer, ForeignKey("sessions.id"), primary_key=True)
    overview = Column(Text, nullable=False)
    topics = Column(JSON, nullable=False)         # [{"title", "slides", "why", "idea"}]
    created_at = Column(DateTime, nullable=False, default=utcnow)

    session = relationship("Session", back_populates="unclear_report")


class PracticeQuestion(Base):
    """One question of the training zone. kind says how it is answered: choice, code, text or math."""
    __tablename__ = "practice_questions"
    __table_args__ = {"sqlite_autoincrement": True}
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    student_email = Column(String(254), index=True)  # made by this student for themselves. None = for the whole course
    kind = Column(String(10), nullable=False)
    question = Column(Text, nullable=False)
    options = Column(JSON)                        # only for choice
    correct_option = Column(Integer)              # index in options
    solution = Column(Text, nullable=False)       # leaves the server only after an answer, or when the student asks
    source = Column(String(200), nullable=False, default="")  # the title of the lecture or the assignment
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="SET NULL"))
    slide = Column(Integer)
    by_ai = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    course = relationship("Course", back_populates="practice_questions")
    answers = children("PracticeAnswer", "question_row")


class PracticeAnswer(Base):
    """The last answer of a student to a question. Shown to nobody else. A photo is checked and not kept."""
    __tablename__ = "practice_answers"
    __table_args__ = (UniqueConstraint("question_id", "student_email"),)
    id = Column(Integer, primary_key=True)
    question_id = Column(Integer, ForeignKey("practice_questions.id"), nullable=False)
    student_email = Column(String(254), nullable=False, index=True)
    option = Column(Integer)
    text = Column(Text, nullable=False, default="")
    result = Column(String(10))                   # right, partly or wrong. None = not checked
    opened = Column(Boolean, nullable=False, default=False)  # the student has seen the solution
    feedback = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime, nullable=False, default=utcnow)

    question_row = relationship("PracticeQuestion", back_populates="answers")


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
