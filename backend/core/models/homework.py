"""Assignments and submissions."""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.core.models.base import Base, children, utcnow


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = {"sqlite_autoincrement": True}  # an open page must never send work to a newer assignment
    id = Column(Integer, primary_key=True)
    course_id = Column(String(40), ForeignKey("courses.course_id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False, default="")
    due_date = Column(String(20), nullable=False)
    rubric = Column(Text, nullable=False, default="")
    reference_name = Column(String(255))
    reference_path = Column(Text)
    reference_text = Column(Text, nullable=False, default="")
    reference_note = Column(Text)
    comparison_report = Column(Text)              # JSON, lecturer only
    comparison_at = Column(DateTime)

    course = relationship("Course", back_populates="assignments")
    submissions = children("Submission", "assignment")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_email"), {"sqlite_autoincrement": True})
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    student_email = Column(String(254), nullable=False)
    filename = Column(String(255), nullable=False)
    stored_path = Column(Text, nullable=False)
    extracted_text = Column(Text, nullable=False, default="")
    extraction_note = Column(Text)
    submitted_at = Column(DateTime, nullable=False, default=utcnow)
    ai_status = Column(String(32), nullable=False, default="pending")
    ai_error = Column(Text)
    llm_review = Column(Text)                     # JSON review; shown to students only after approval
    llm_grade = Column(String(10))                # suggestion, or the lecturer's value once approved
    final_grade_approved = Column(Boolean, nullable=False, default=False)
    feedback = Column(Text)                       # the lecturer's own words; for this student only, after approval
    # Targeted revision: {"items": [{"text", "done", "note"}], "due_date"}; None = no revision requested
    revision = Column(JSON)
    # Earlier approved versions, oldest first: [{"grade", "review", "feedback", "text", "filename", "submitted_at"}]
    history = Column(JSON, nullable=False, default=list)

    assignment = relationship("Assignment", back_populates="submissions")
